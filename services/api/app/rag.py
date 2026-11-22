"""Versioned, authorized retrieval. Default vectors are explicitly LEXICAL.

PostgreSQL uses native pgvector distance; SQLite uses the same vectors in numpy.
No embedding mode is mislabeled as a semantic language model.
"""
from __future__ import annotations
import hashlib, math, re, os
from pathlib import Path
from functools import lru_cache
from datetime import datetime, timezone
import numpy as np
from sklearn.feature_extraction.text import HashingVectorizer
from sqlalchemy import select, text, bindparam, delete
from fastapi import HTTPException
from .models import Document, Chunk
from .security import scope, entity

VECTORIZER=HashingVectorizer(n_features=384,alternate_sign=False,norm='l2',ngram_range=(1,2),stop_words='english')

@lru_cache(maxsize=4)
def model_fingerprint(path_string):
    path=Path(path_string)
    if not path.is_dir(): raise HTTPException(503,'The configured semantic model directory is unavailable.')
    manifest=[]
    for file in sorted(path.rglob('*')):
        if not file.is_file() or any(x.startswith('.') for x in file.relative_to(path).parts): continue
        if file.name=='actionloop-model-manifest.json': continue
        digest=hashlib.sha256()
        with file.open('rb') as stream:
            for block in iter(lambda:stream.read(1024*1024),b''): digest.update(block)
        manifest.append((file.relative_to(path).as_posix(),digest.hexdigest()))
    if not manifest:raise HTTPException(503,'The semantic model directory is empty.')
    import json
    return hashlib.sha256(json.dumps(manifest,separators=(',',':')).encode()).hexdigest()

def embedding_metadata():
    provider=os.getenv('EMBEDDING_PROVIDER','hash')
    if provider not in ('hash','sentence-transformers'):raise HTTPException(503,'Unknown embedding provider.')
    digest=model_fingerprint(os.getenv('EMBEDDING_MODEL_PATH','/nonexistent')) if provider=='sentence-transformers' else None
    return {'provider':provider,'dimensions':384,'model_artifact_sha256':digest,
        'normalization':'l2','chunk_version':'chars-1100-overlap-120-v1','preprocessing_version':'v1',
        'semantic':provider=='sentence-transformers'}

def embedding_name():
    meta=embedding_metadata()
    return 'local-sentence-384-v2:'+meta['model_artifact_sha256'][:40] if meta['semantic'] else 'hash-384-v1 (lexical)'

@lru_cache(maxsize=1)
def semantic_model():
    path=Path(os.getenv('EMBEDDING_MODEL_PATH','/nonexistent'))
    if not path.is_dir():raise HTTPException(503,'Install an approved local 384-dimensional sentence-transformer model; runtime downloads are disabled.')
    try:
        from sentence_transformers import SentenceTransformer
        model=SentenceTransformer(str(path),local_files_only=True,trust_remote_code=False,device='cpu')
        if model.get_sentence_embedding_dimension()!=384: raise HTTPException(422,'The configured semantic model must produce 384-dimensional vectors.')
        return model
    except ImportError:raise HTTPException(503,'Install requirements-semantic.txt to enable local semantic embeddings.')

def vectorize(texts):
    if embedding_name().startswith('local-sentence'):
        values=semantic_model().encode(texts,normalize_embeddings=True,show_progress_bar=False)
        if values.shape[1]!=384:raise HTTPException(422,'The configured local embedding model must produce 384 dimensions.')
        return values.astype(float).tolist()
    return VECTORIZER.transform(texts).toarray().astype(float).tolist()

def chunk_text(body,max_chars=1100,overlap=120):
    body=body.replace('\x00','')
    parts=[];start=0
    while start<len(body):
        end=min(len(body),start+max_chars)
        if end<len(body):
            cut=body.rfind(' ',start+max_chars//2,end)
            if cut>start: end=cut
        parts.append(body[start:end])
        if end==len(body):break
        start=max(start+1,end-overlap)
    return parts

def index_document(db,doc):
    db.execute(delete(Chunk).where(Chunk.document_id==doc.id,Chunk.org_id==doc.org_id))
    parts=chunk_text(doc.body);vectors=vectorize(parts)
    for i,(part,v) in enumerate(zip(parts,vectors)):
        c=Chunk(id=f'{doc.id}_c{i}',org_id=doc.org_id,document_id=doc.id,position=i,content=part,embedding=v,embedding_model=embedding_name())
        db.add(c);db.flush()
        if db.bind.dialect.name=='postgresql':
            db.execute(text('UPDATE chunks SET embedding_vector = CAST(:v AS vector) WHERE id=:id AND org_id=:org'),{'v':'['+','.join(map(str,v))+']','id':c.id,'org':doc.org_id})

def eligible_documents(db,user):
    allowed=set(scope(db,user));now=datetime.now(timezone.utc).isoformat()
    docs=db.scalars(select(Document).where(Document.org_id==user.org_id,Document.state=='approved')).all()
    return [d for d in docs if (not d.roles or user.role in d.roles) and (not d.team_ids or set(d.team_ids).issubset(allowed)) and (not d.expires_at or d.expires_at>now)]

def accessible_document(db,user,id):
    d=entity(db,Document,id,user)
    if d.roles and user.role not in d.roles: raise HTTPException(404,'Document not found.')
    # Drafts visible only to owner or governance personnel, never to retrieval.
    if d.state!='approved' and d.owner_id!=user.id and user.role not in ['platform_admin','org_admin','hr_partner','people_analyst','approver']:
        raise HTTPException(404,'Document not found.')
    return d

def retrieve(db,user,query,limit=5):
    if not 1<=limit<=50:raise HTTPException(422,'Choose between one and fifty retrieval results.')
    docs=eligible_documents(db,user)
    if not docs:return []
    ids=[d.id for d in docs];byid={d.id:d for d in docs}
    # Complete authorized lexical corpus; there is no arbitrary 5,000-chunk truncation.
    chunks=list(db.scalars(select(Chunk).where(Chunk.org_id==user.org_id,Chunk.document_id.in_(ids)).order_by(Chunk.id)))
    if not chunks:return []
    identity=embedding_name()
    if any(c.embedding_model!=identity for c in chunks):raise HTTPException(409,'Embedding artifact changed. Reindex this organization before retrieval.')
    q=np.array(vectorize([query])[0]);tokens=set(re.findall(r'[a-z]+',query.lower()))
    corpus=[re.findall(r'[a-z]+',c.content.lower()) for c in chunks]
    avg=sum(map(len,corpus))/len(corpus);N=len(corpus)
    dfreq={t:sum(t in ts for ts in corpus) for t in tokens};bm=[]
    for words in corpus:
        score=0.
        for t in tokens:
            tf=words.count(t);idf=math.log(1+(N-dfreq[t]+.5)/(dfreq[t]+.5))
            score+=idf*tf*2.5/(tf+1.5*(.25+.75*len(words)/max(avg,1)))
        bm.append(score)
    requested=os.getenv('RETRIEVAL_VECTOR_BACKEND','auto')
    if requested not in ('auto','numpy','pgvector'):raise HTTPException(503,'Unknown vector retrieval backend.')
    use_pg=requested=='pgvector' or (requested=='auto' and db.bind.dialect.name=='postgresql')
    if use_pg and db.bind.dialect.name!='postgresql':raise HTTPException(503,'pgvector retrieval requires a PostgreSQL database; no silent fallback.')
    k=min(len(chunks),max(100,limit*10));bychunk={c.id:i for i,c in enumerate(chunks)}
    if use_pg:
        stmt=text("""SELECT id, 1 - (embedding_vector <=> CAST(:v AS vector)) AS similarity
            FROM chunks WHERE org_id=:org AND document_id IN :ids AND embedding_model=:model
            AND embedding_vector IS NOT NULL
            ORDER BY embedding_vector <=> CAST(:v AS vector) LIMIT :k""").bindparams(bindparam('ids',expanding=True))
        pg=db.execute(stmt,{'v':'['+','.join(map(str,q.tolist()))+']','org':user.org_id,'ids':ids,'model':identity,'k':k}).all()
        vector_scores={bychunk[cid]:float(score or 0) for cid,score in pg}
        vector_order=[bychunk[cid] for cid,_ in pg if vector_scores[bychunk[cid]]>0]
        storage='postgresql-pgvector-top-k'
    else:
        vector_scores={i:float(np.dot(np.asarray(c.embedding),q)) for i,c in enumerate(chunks)}
        vector_order=sorted([i for i in vector_scores if vector_scores[i]>0],key=lambda i:(-vector_scores[i],chunks[i].id))[:k]
        storage='numpy-exact'
    lexical_order=sorted([i for i,b in enumerate(bm) if b>0],key=lambda i:(-bm[i],chunks[i].id))[:k]
    scores={}
    for order in (lexical_order,vector_order):
        for rank,i in enumerate(order,1):scores[i]=scores.get(i,0)+1/(60+rank)
    ranked=sorted(scores,key=lambda i:(-scores[i],chunks[i].id))[:limit];results=[]
    for i in ranked:
        c=chunks[i];d=byid[c.document_id]
        results.append({'source_id':d.id,'chunk_id':c.id,'title':d.title,'version':d.version,'excerpt':c.content,
            'score':round(scores[i],6),'content_hash':d.content_hash,'embedding_model':identity,
            'storage_path':storage,'eligible_chunk_count':len(chunks),'vector_candidate_count':len(vector_order),
            'retrieval_mode':('BM25 + local semantic vectors' if identity.startswith('local-sentence') else 'BM25 + hashed lexical vectors (not semantic embeddings)'),
            'untrusted_content':True})
    return results
