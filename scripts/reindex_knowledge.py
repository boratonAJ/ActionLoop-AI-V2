"""Privileged local maintenance. Stop application writers and back up first."""
import argparse, json, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services/api'))
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--organization',required=True);p.add_argument('--confirm',action='store_true');args=p.parse_args()
    if not args.confirm:p.error('Back up first; pass --confirm to rebuild embeddings in one transaction.')
    from sqlalchemy import select
    from app.db import SessionLocal
    from app.models import Document, Organization
    from app.rag import index_document,embedding_name
    with SessionLocal() as db:
        if not db.get(Organization,args.organization):raise SystemExit('Unknown organization')
        docs=list(db.scalars(select(Document).where(Document.org_id==args.organization)))
        for doc in docs:index_document(db,doc)
        db.commit()
    print(json.dumps({'documents_reindexed':len(docs),'organization':args.organization,'embedding':embedding_name()}))
if __name__=='__main__':main()
