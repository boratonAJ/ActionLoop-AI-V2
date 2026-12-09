"""Versioned, authorized retrieval. Default vectors are explicitly LEXICAL.

PostgreSQL uses native pgvector distance; SQLite uses the same vectors in numpy.
No embedding mode is mislabeled as a semantic language model.
"""
from __future__ import annotations
from collections import Counter
from dataclasses import dataclass
import hashlib, math, re, os
from pathlib import Path
from functools import lru_cache
from datetime import datetime, timezone
import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, HashingVectorizer
from sqlalchemy import select, text, bindparam, delete
from fastapi import HTTPException
from .models import Document, Chunk
from .security import scope, entity
from .schemas import RetrievalDetails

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

def lesson_source_current(db,user,doc):
    # New reviewed lessons use a deterministic source-linked document ID.
    # Existing documents keep their original IDs and historical behavior.
    if not doc.id.startswith('lesson_source_'):
        return True
    from .workflows import authorized_lesson
    try:authorized_lesson(db,user,doc.id.removeprefix('lesson_source_'))
    except HTTPException as error:
        if error.status_code in (403,404,409):return False
        raise
    return True


def eligible_documents(db,user):
    allowed=set(scope(db,user));now=datetime.now(timezone.utc).isoformat()
    docs=db.scalars(select(Document).where(Document.org_id==user.org_id,Document.state=='approved')).all()
    return [d for d in docs if (not d.roles or user.role in d.roles) and (not d.team_ids or set(d.team_ids).issubset(allowed)) and (not d.expires_at or d.expires_at>now) and lesson_source_current(db,user,d)]

def accessible_document(db,user,id):
    d=entity(db,Document,id,user)
    if d.roles and user.role not in d.roles: raise HTTPException(404,'Document not found.')
    if not lesson_source_current(db,user,d):raise HTTPException(409,'The lesson source changed or is no longer released. Re-evaluate and review the learning record before reuse.')
    # Drafts visible only to owner or governance personnel, never to retrieval.
    if d.state!='approved' and d.owner_id!=user.id and user.role not in ['platform_admin','org_admin','hr_partner','people_analyst','approver']:
        raise HTTPException(404,'Document not found.')
    return d

# Keep prompt boilerplate and the demonstration footer out of the relevance gate.
SEARCH_STOP = ENGLISH_STOP_WORDS | {
    'actionloop', 'approved', 'guidance', 'policy', 'policies', 'document', 'documents',
    'source', 'sources', 'fictional', 'synthetic', 'demonstration', 'dataset', 'know',
    'explain', 'tell', 'mean', 'recommend', 'next', 'look', 'current', 'period', 'quarter',
    'team', 'teams', 'result', 'results', 'based', 'organization', 'organizational',
    'question', 'see', 'help', 'show', 'say',
}
WORD = re.compile(r'[a-z][a-z0-9]+')
HEADING = re.compile(r'(?m)^[ \t]{0,3}#{1,6}[ \t]+(.+?)[ \t]*#*[ \t]*$')
DIRECTIVE = re.compile(
    r'(?:^|[.\n!?])\s*(?P<subject>[\w ]{1,70}?)\s+'
    r'(?:(?:must|shall|should|may|can)\s+(?P<negation>not\s+)?|(?P<cannot>cannot)\s+)'
    r'(?P<action>[^\n.;!?]+)', re.I,
)


@dataclass
class GuidanceResult:
    citations: list[dict]
    details: RetrievalDetails
    embedding_model: str | None


def search_terms(value):
    return set(WORD.findall(value.casefold())) - SEARCH_STOP


def document_sections(body):
    """Offsets into the saved body, including an explicit fallback for plain text."""
    matches = list(HEADING.finditer(body))
    if not matches:
        return [(0, len(body), 'Document body')]
    sections = [(0, matches[0].start(), 'Document body')] if matches[0].start() else []
    for left, right in zip(matches, [*matches[1:], None]):
        sections.append((left.end(), right.start() if right else len(body), left[1].strip()))
    return sections


def relevant_passage(chunk, body, sections, title_terms, query_terms, known_start=-1):
    # The displayed text must still exist verbatim in the approved version.
    start = body.find(chunk, max(0, known_start + 1))
    if start < 0:
        start = body.find(chunk)
    if start < 0 or not chunk:
        return None
    stop = start + len(chunk)
    minimum = 1 if len(query_terms) == 1 else max(2, math.ceil(.4 * len(query_terms)))
    best = None
    for left, right, title in sections:
        if left >= stop or right <= start:
            continue
        excerpt = body[max(start, left):min(stop, right)].strip()
        words = WORD.findall(excerpt.casefold())
        shared = query_terms.intersection(words)
        heading_terms = title_terms if len(sections) == 1 and title == 'Document body' else search_terms(title)
        # A title or heading may confirm the topic of a supporting passage, but
        # the passage itself must carry a substantial part of the query.
        if (excerpt and len(shared) >= max(1, minimum - 1)
                and len(shared | (heading_terms & query_terms)) >= minimum):
            candidate = (len(shared), title, excerpt, words, start)
            if best is None or candidate[0] > best[0]:
                best = candidate
    return best


def applicable_documents(db, user, team_ids=None):
    documents = eligible_documents(db, user)
    if team_ids is None:
        return documents
    selected = set(team_ids)
    return [doc for doc in documents
            if not doc.team_ids or (selected and selected.issubset(doc.team_ids))]


def citation_is_current(citation, documents):
    document = documents.get(citation.get('source_id'))
    return bool(
        document and document.version == citation.get('version')
        and document.title == citation.get('title')
        and document.content_hash == citation.get('content_hash')
        and citation.get('excerpt') and citation['excerpt'] in document.body.replace('\x00', '')
    )


def has_conflicting_guidance(citations):
    """Flag explicit opposing directives with the same subject and action."""
    directives = {}
    for citation in citations:
        for match in DIRECTIVE.finditer(citation['excerpt']):
            key = tuple(' '.join(WORD.findall(match[group].casefold())) for group in ('subject', 'action'))
            if not all(key):
                continue
            polarity = bool(match['negation'] or match['cannot'])
            previous = directives.setdefault(key, {})
            if any(doc_id != citation['source_id'] for doc_id in previous.get(not polarity, ())):
                return True
            previous.setdefault(polarity, set()).add(citation['source_id'])
    return False


def source_status(citations):
    if not citations:
        return 'no_match'
    return 'conflict' if has_conflicting_guidance(citations) else 'matched'


def guidance_summary(status):
    return {
        'matched': 'I found relevant approved guidance. Open Why this answer? to read the supporting passages and check which guidance applies.',
        'conflict': 'Relevant approved passages give opposing directions. Review both sources with the policy owner before applying them.',
        'no_match': 'No sufficiently relevant approved guidance was found.',
    }[status]


def vector_backend(db):
    requested = os.getenv('RETRIEVAL_VECTOR_BACKEND', 'auto')
    if requested not in ('auto', 'numpy', 'pgvector'):
        raise HTTPException(503, 'Unknown vector retrieval backend.')
    is_postgres = db.bind.dialect.name == 'postgresql'
    if requested == 'pgvector' and not is_postgres:
        raise HTTPException(503, 'pgvector retrieval requires a PostgreSQL database; no silent fallback.')
    return requested == 'pgvector' or (requested == 'auto' and is_postgres)


def vector_ranking(db, user, ids, chunks, candidates, query_vector, identity, use_pg, limit):
    if use_pg:
        candidate_ids = {chunks[i].id: i for i in candidates}
        stmt = text("""SELECT id, 1 - (embedding_vector <=> CAST(:v AS vector)) AS similarity
            FROM chunks WHERE org_id=:org AND document_id IN :ids AND id IN :candidates AND embedding_model=:model
            AND embedding_vector IS NOT NULL
            ORDER BY embedding_vector <=> CAST(:v AS vector), id LIMIT :k""").bindparams(
                bindparam('ids', expanding=True), bindparam('candidates', expanding=True))
        pg = db.execute(stmt, {'v': '[' + ','.join(map(str, query_vector.tolist())) + ']',
                               'org': user.org_id, 'ids': ids, 'candidates': list(candidate_ids),
                               'model': identity, 'k': limit}).all()
        return [candidate_ids[cid] for cid, score in pg if score is not None and score > 0]
    scores = {i: float(np.dot(chunks[i].embedding, query_vector)) for i in candidates}
    return sorted((i for i in scores if scores[i] > 0), key=lambda i: (-scores[i], chunks[i].id))[:limit]


def retrieve_guidance(db, user, query, limit=5, *, team_ids=None):
    if not 1 <= limit <= 50:
        raise HTTPException(422, 'Choose between one and fifty retrieval results.')
    use_pg = vector_backend(db)
    documents = applicable_documents(db, user, team_ids)
    ids = [doc.id for doc in documents]
    documents_by_id = {doc.id: doc for doc in documents}
    chunks = list(db.scalars(select(Chunk).where(Chunk.org_id == user.org_id, Chunk.document_id.in_(ids))
                            .order_by(Chunk.document_id, Chunk.position, Chunk.id))) if ids else []
    method, identity, fallback_reason = 'lexical', None, None
    try:
        identity = embedding_name()
        if identity.startswith('local-sentence'):
            method = 'hybrid'
    except (HTTPException, OSError, RuntimeError, ValueError, ImportError):
        method, fallback_reason = 'lexical_fallback', 'embedding_unavailable'

    terms = search_terms(query)
    if not chunks or not terms:
        return GuidanceResult([], RetrievalDetails(method=method, status='no_match', fallback_reason=fallback_reason), identity)

    bodies = {doc.id: doc.body.replace('\x00', '') for doc in documents}
    sections = {key: document_sections(body) for key, body in bodies.items()}
    titles = {doc.id: search_terms(doc.title) for doc in documents}
    positions = {}
    candidates = {}
    corpus = []
    for index, chunk in enumerate(chunks):
        body = bodies[chunk.document_id]
        candidate = relevant_passage(chunk.content, body, sections[chunk.document_id], titles[chunk.document_id], terms,
                                     positions.get(chunk.document_id, -1))
        if candidate:
            candidates[index] = candidate
            positions[chunk.document_id] = candidate[4]
        corpus.append(set(WORD.findall(chunk.content.casefold())) & terms)

    vector_order = []
    if identity and any(chunk.embedding_model != identity or len(chunk.embedding) != 384 for chunk in chunks):
        method, fallback_reason = 'lexical_fallback', 'index_mismatch'
    if candidates and method != 'lexical_fallback':
        try:
            vector = np.asarray(vectorize([query])[0], dtype=float)
            if vector.shape != (384,) or not np.isfinite(vector).all():
                raise ValueError('Invalid query embedding')
        except (HTTPException, OSError, RuntimeError, ValueError, ImportError, TypeError):
            method, fallback_reason = 'lexical_fallback', 'embedding_unavailable'
        else:
            try:
                vector_order = vector_ranking(db, user, ids, chunks, candidates, vector, identity, use_pg,
                                              max(100, limit * 10))
            except (ValueError, TypeError):
                method, fallback_reason = 'lexical_fallback', 'index_mismatch'

    frequency = Counter(word for words in corpus for word in words)
    average = sum(len(item[3]) for item in candidates.values()) / max(1, len(candidates))
    ordered_terms = sorted(terms)

    def bm25(index):
        counts = Counter(candidates[index][3])
        size = max(1., average)
        return sum(math.log1p((len(corpus)-frequency[word]+.5)/(frequency[word]+.5))
                   * counts[word] * 2.5 / (counts[word] + 1.5 * (.25 + .75 * len(candidates[index][3])/size))
                   for word in ordered_terms if counts[word])

    lexical_order = sorted(candidates, key=lambda i: (-bm25(i), chunks[i].id))
    scores = {}
    for order in (lexical_order, vector_order):
        for rank, index in enumerate(order, 1):
            scores[index] = scores.get(index, 0.) + 1 / (60 + rank)
    ranked = sorted(scores, key=lambda i: (-scores[i], chunks[i].id))
    citations = []
    seen = set()
    mode = {'lexical': 'BM25 + hashed lexical vectors', 'hybrid': 'BM25 + local semantic vectors',
            'lexical_fallback': 'BM25 keyword fallback'}[method]
    storage = ('keyword-only' if method == 'lexical_fallback' else
               'postgresql-pgvector-top-k' if use_pg else 'numpy-exact')
    for index in ranked:
        chunk = chunks[index]
        doc = documents_by_id[chunk.document_id]
        if doc.id in seen:
            continue
        seen.add(doc.id)
        _, section, excerpt, _, _ = candidates[index]
        citations.append({'source_id': doc.id, 'chunk_id': chunk.id, 'title': doc.title,
                          'section': section, 'version': doc.version, 'excerpt': excerpt,
                          'score': round(scores[index], 6), 'content_hash': doc.content_hash,
                          'embedding_model': identity, 'storage_path': storage,
                          'eligible_chunk_count': len(chunks), 'vector_candidate_count': len(vector_order),
                          'retrieval_mode': mode, 'untrusted_content': True})
        if len(citations) == limit:
            break
    return GuidanceResult(citations, RetrievalDetails(method=method, status=source_status(citations),
                                                       fallback_reason=fallback_reason), identity)


def retrieve(db, user, query, limit=5):
    """Passage-only interface used by existing callers."""
    return retrieve_guidance(db, user, query, limit).citations
