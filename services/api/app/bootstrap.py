"""Explicit initialization job; ordinary API restarts never reseed a database."""
import os
from pathlib import Path
from . import config as C

def main():
    C.validate()
    if os.getenv('SEED_SYNTHETIC','false').lower()=='true':
        if C.DATA_MODE!='synthetic':raise RuntimeError('Fictional seeding cannot initialize a real-data deployment.')
        from .seed import seed
        seed(export=False)
    else:print('Schema initialized without seed data. Use scripts/provision_tenant.py for a new real-data tenant.')
    # Reindex only mismatched model artifacts in this explicit initialization job.
    from sqlalchemy import select
    from .db import SessionLocal
    from .models import Document,Chunk
    from .rag import embedding_name,index_document
    identity=embedding_name()
    with SessionLocal() as db:
        changed=0
        for doc in db.scalars(select(Document).where(Document.state!='deleted')):
            names=set(db.scalars(select(Chunk.embedding_model).where(Chunk.document_id==doc.id)))
            if names!={identity}:index_document(db,doc);changed+=1
        db.commit()
    print(f'Knowledge model consistency checked; {changed} documents reindexed.')
if __name__=='__main__':main()
