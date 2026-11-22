"""Copy a stopped native v1 installation into a new v2 folder without editing v1.
Never copies its virtual environment, compiled code, or live process files.
"""
from pathlib import Path
import argparse,os,shutil,sqlite3
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--from-directory',type=Path,required=True);p.add_argument('--confirm-app-stopped',action='store_true');a=p.parse_args();source=a.from_directory.resolve()
 if not a.confirm_app_stopped:p.error('Stop both installations and supply --confirm-app-stopped.')
 if source==ROOT or ROOT in source.parents or source in ROOT.parents:p.error('Use two separate, non-nested application folders.')
 if not (source/'.local/actionloop.db').exists():p.error('No native v1 SQLite database found. PostgreSQL migration uses the same Compose volumes instead.')
 if (ROOT/'.local/actionloop.db').exists() or (ROOT/'.env').exists():p.error('Destination is already initialized. Extract a clean v2 folder first.')
 local=ROOT/'.local';local.mkdir(exist_ok=True)
 with sqlite3.connect(source/'.local/actionloop.db') as src,sqlite3.connect(local/'actionloop.db') as dst:
  src.backup(dst);assert dst.execute('PRAGMA integrity_check').fetchone()[0]=='ok'
 for name in ('credentials.json','source-systems.json','reports','artifacts','models'):
  path=source/'.local'/name
  if path.is_symlink():p.error('Refusing a symlink in private installation data.')
  if path.is_dir():shutil.copytree(path,local/name)
  elif path.is_file():shutil.copy2(path,local/name)
 for name in ('.env','.env.connectors','credentials.local.txt'):
  path=source/name
  if path.is_file():shutil.copy2(path,ROOT/name)
 if (source/'models').is_dir():shutil.copytree(source/'models',ROOT/'models',dirs_exist_ok=True)
 print('Private native data copied; v1 remains untouched. Launch v2 normally to apply the additive migration. Do not run both installations against the copied credentials concurrently.')
if __name__=='__main__':main()
