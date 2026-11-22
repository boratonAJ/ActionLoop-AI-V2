"""Download an immutable public embedding-model revision before runtime starts."""
from pathlib import Path
import argparse,hashlib,json,os,sys
ROOT=Path(__file__).resolve().parents[1]
DEFAULT_REVISION='1110a243fdf4706b3f48f1d95db1a4f5529b4d41'
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--destination',default=str(ROOT/'models/embedding'));p.add_argument('--model',default='sentence-transformers/all-MiniLM-L6-v2');p.add_argument('--revision',default=DEFAULT_REVISION);p.add_argument('--env-file',default=str(ROOT/'.env'));p.add_argument('--no-config',action='store_true');a=p.parse_args()
    if len(a.revision)!=40 or any(c not in '0123456789abcdef' for c in a.revision.lower()):p.error('Use an immutable 40-character model revision, not main/latest.')
    from huggingface_hub import snapshot_download
    from sentence_transformers import SentenceTransformer
    destination=Path(a.destination);destination.mkdir(parents=True,exist_ok=True)
    snapshot_download(repo_id=a.model,revision=a.revision,local_dir=str(destination),
        allow_patterns=['*.json','*.safetensors','*.txt','1_Pooling/*','README.md'],ignore_patterns=['onnx/*','openvino/*'])
    model=SentenceTransformer(str(destination),local_files_only=True,trust_remote_code=False,device='cpu')
    if model.get_sentence_embedding_dimension()!=384:raise SystemExit('Model width is incompatible with this database migration.')
    vectors=model.encode(['Workload and scheduling concerns','Employees have too much work'],normalize_embeddings=True)
    assert vectors.shape==(2,384)
    files=[]
    for f in sorted(destination.rglob('*')):
        if f.is_file() and not any(s.startswith('.') for s in f.relative_to(destination).parts) and f.name!='actionloop-model-manifest.json':
            files.append({'path':f.relative_to(destination).as_posix(),'sha256':hashlib.sha256(f.read_bytes()).hexdigest()})
    manifest={'model':a.model,'revision':a.revision,'dimensions':384,'files':files,'downloaded_from':'Hugging Face model repository','semantic_quality_accepted':False}
    (destination/'actionloop-model-manifest.json').write_text(json.dumps(manifest,indent=2))
    if not a.no_config:
        sys.path.insert(0,str(ROOT/'scripts'));from configure_live import set_values
        set_values(Path(a.env_file),{'EMBEDDING_PROVIDER':'sentence-transformers','EMBEDDING_MODEL_PATH':destination.resolve().as_posix(),'INSTALL_SEMANTIC':'true'})
    print(json.dumps({'status':'model installed','revision':a.revision,'dimensions':384,'next':'Reindex existing knowledge, then run semantic and pgvector acceptance separately.'}))
if __name__=='__main__':main()
