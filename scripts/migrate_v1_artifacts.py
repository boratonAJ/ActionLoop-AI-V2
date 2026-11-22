"""One-time copy of v1 bind-mounted artifact directories into v2 appdata.
Use before normal v2 startup, while all writers are stopped. No overwrite.
"""
from pathlib import Path
import argparse,hashlib,json,os,shutil

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--source',type=Path,required=True);p.add_argument('--destination',type=Path,required=True);p.add_argument('--confirm-writers-stopped',action='store_true');p.add_argument('--container-owner',action='store_true');a=p.parse_args()
 if not a.confirm_writers_stopped:p.error('Stop all writers and explicitly confirm.')
 src=a.source.resolve();dst=a.destination.resolve()
 if not src.is_dir() or src==dst or src in dst.parents or dst in src.parents:p.error('Use existing, separate source and destination directories.')
 for name in ('reports','artifacts','models'):
  if (dst/name).exists():p.error('Destination already has artifact directories; no overwrite is permitted.')
 files=[];dst.mkdir(parents=True,exist_ok=True)
 for name in ('reports','artifacts','models'):
  root=src/name
  if not root.exists():continue
  for source in sorted(root.rglob('*')):
   if source.is_symlink():p.error('Refusing source symlinks.')
   if source.is_file():
    target=dst/source.relative_to(src);target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,target)
    digest=hashlib.sha256(source.read_bytes()).hexdigest();assert hashlib.sha256(target.read_bytes()).hexdigest()==digest
    files.append({'path':source.relative_to(src).as_posix(),'sha256':digest})
 if a.container_owner:
  if getattr(os,'geteuid',lambda:1)()!=0:p.error('--container-owner requires the initialization container user.')
  for path in [dst,*dst.rglob('*')]:os.chown(path,1000,1000)
 print(json.dumps({'status':'copied','artifact_files':len(files),'source_untouched':True,'credentials_copied':False,'files':files},indent=2))
if __name__=='__main__':main()
