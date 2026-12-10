"""Copy a stopped native ActionLoop installation into a clean release folder.
Supports the original, management-reporting and competition release histories.
Never copies its virtual environment, compiled code, or live process files.
"""
from pathlib import Path
import argparse,os,shutil,sqlite3
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--from-directory',type=Path,required=True);p.add_argument('--confirm-app-stopped',action='store_true');a=p.parse_args();source=a.from_directory.resolve()
 if not a.confirm_app_stopped:p.error('Stop both installations and supply --confirm-app-stopped.')
 if source==ROOT or ROOT in source.parents or source in ROOT.parents:p.error('Use two separate, non-nested application folders.')
 if not (source/'.local/actionloop.db').exists():p.error('No native SQLite database found. PostgreSQL migration uses the same Compose volumes instead.')
 if (ROOT/'.local/actionloop.db').exists() or (ROOT/'.env').exists():p.error('Destination is already initialized. Extract a clean release folder first.')
 # Preflight private paths before making a destination database.
 copied=['.local/actionloop.db','.env','.env.connectors','credentials.local.txt','config/email.env','models']
 copied += ['.local/'+name for name in ('credentials.json','source-systems.json','reports','artifacts','models')]
 for name in copied:
  path=source/name
  if path.is_symlink() or (path.is_dir() and any(child.is_symlink() for child in path.rglob('*'))):
   p.error('Refusing a symlink in private installation data.')
 local=ROOT/'.local';local.mkdir(exist_ok=True)
 with sqlite3.connect(source/'.local/actionloop.db') as src,sqlite3.connect(local/'actionloop.db') as dst:
  src.backup(dst);assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 for name in ('credentials.json','source-systems.json','reports','artifacts','models'):
  path=source/'.local'/name
  if path.is_symlink():p.error('Refusing a symlink in private installation data.')
  if path.is_dir():shutil.copytree(path,local/name)
  elif path.is_file():shutil.copy2(path,local/name)
 for name in ('.env','.env.connectors','credentials.local.txt','config/email.env'):
  path=source/name
  if path.is_file():
   destination=ROOT/name;destination.parent.mkdir(parents=True,exist_ok=True)
   shutil.copy2(path,destination)
   try:destination.chmod(0o600)
   except OSError:pass
 if (source/'models').is_dir():shutil.copytree(source/'models',ROOT/'models',dirs_exist_ok=True)
 print('Private native data and email settings copied; the original installation remains untouched. Launch the new release to apply its additive migrations. Do not run both installations against the copied credentials concurrently.')
if __name__=='__main__':main()
