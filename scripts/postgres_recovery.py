"""PostgreSQL backup and isolated restore drill for the Compose stack.
Backups contain sensitive records: encrypt them using your approved storage.
No live database is overwritten; a restore drill uses a temporary database.
"""
from pathlib import Path
from datetime import datetime,timezone
import argparse,hashlib,io,json,os,subprocess,uuid,zipfile
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['backup','verify-restore']);p.add_argument('--target',choices=['local','production'],default='local');p.add_argument('--file',type=Path,required=True);p.add_argument('--confirm-writers-stopped',action='store_true');a=p.parse_args()
 env=ROOT/('.env.production' if a.target=='production' else '.env');cmd=['docker','compose','--project-directory',str(ROOT),'--env-file',str(env),'-f',str(ROOT/'deployment/compose/docker-compose.yml')]
 if a.target=='production':cmd+=['-f',str(ROOT/'deployment/compose/compose.production.yml')]
 def run(tail,data=None):return subprocess.run(cmd+tail,input=data,stdout=subprocess.PIPE,stderr=subprocess.PIPE,check=True,cwd=ROOT).stdout
 if a.action=='backup':
  if not a.confirm_writers_stopped:p.error('Stop web/API/worker/scheduler writers first; supply --confirm-writers-stopped.')
  if a.file.exists():p.error('Choose a new backup path; no overwrites.')
  dump=run(['exec','-T','db','pg_dump','-U','actionloop','-d','actionloop','-Fc','--no-owner','--no-privileges'])
  counts=run(['exec','-T','db','psql','-U','actionloop','-d','actionloop','-Atc',"SELECT (SELECT count(*) FROM observations)||','||(SELECT count(*) FROM interventions)||','||(SELECT count(*) FROM users)"]).decode().strip()
  code="""from pathlib import Path
import io,sys,zipfile
root=Path('/app/.local');out=io.BytesIO()
with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED) as z:
 for name in ('reports','artifacts','models'):
  for p in (root/name).rglob('*'):
   if p.is_symlink():raise RuntimeError('No symlinks in artifact snapshot')
   if p.is_file():z.write(p,p.relative_to(root).as_posix())
sys.stdout.buffer.write(out.getvalue())"""
  artifacts=run(['run','--rm','--no-deps','-T','api','python','-c',code]);manifest={'format':'actionloop-pg-backup-v2','created_at':datetime.now(timezone.utc).isoformat(),'counts_observations_interventions_users':counts,'files':{name:hashlib.sha256(data).hexdigest() for name,data in [('database.dump',dump),('artifacts.zip',artifacts)]},'notice':'Unencrypted sensitive backup; protect and encrypt externally. Server secrets are not included.'}
  a.file.parent.mkdir(parents=True,exist_ok=True)
  with zipfile.ZipFile(a.file,'w',zipfile.ZIP_DEFLATED) as z:z.writestr('database.dump',dump);z.writestr('artifacts.zip',artifacts);z.writestr('manifest.json',json.dumps(manifest,indent=2))
  try:a.file.chmod(0o600)
  except OSError:pass
  print(json.dumps({'status':'created','backup':str(a.file),'sha256':hashlib.sha256(a.file.read_bytes()).hexdigest(),'counts':counts},indent=2))
 else:
  with zipfile.ZipFile(a.file) as z:
   if set(z.namelist())!={'database.dump','artifacts.zip','manifest.json'}:p.error('Unexpected backup members.')
   if sum(i.file_size for i in z.infolist())>8_000_000_000:p.error('Backup exceeds this restore-drill size limit.')
   manifest=json.loads(z.read('manifest.json'));dump=z.read('database.dump');artifacts=z.read('artifacts.zip')
  if manifest['format']!='actionloop-pg-backup-v2':p.error('Unsupported backup.')
  for name,data in [('database.dump',dump),('artifacts.zip',artifacts)]:
   if hashlib.sha256(data).hexdigest()!=manifest['files'][name]:p.error('Backup checksum mismatch.')
  with zipfile.ZipFile(io.BytesIO(artifacts)) as files:
   bad=files.testzip()
   if bad:p.error('Artifact checksum failure.')
   artifact_count=len(files.infolist())
  database='actionloop_restore_'+uuid.uuid4().hex[:12]
  run(['exec','-T','db','createdb','-U','actionloop',database])
  try:
   run(['exec','-T','db','pg_restore','-U','actionloop','-d',database,'--exit-on-error','--no-owner','--no-privileges'],dump)
   counts=run(['exec','-T','db','psql','-U','actionloop','-d',database,'-Atc',"SELECT (SELECT count(*) FROM observations)||','||(SELECT count(*) FROM interventions)||','||(SELECT count(*) FROM users)"]).decode().strip()
   assert counts==manifest['counts_observations_interventions_users'],'Restore row-count mismatch'
   report={'status':'passed','isolated_database_restore':True,'counts':counts,'artifact_files_verified':artifact_count,'scope':'Dump restored and key row counts verified; restored application workflow and recovery-time objectives require an isolated application deployment.'}
   print(json.dumps(report,indent=2))
  finally:run(['exec','-T','db','dropdb','-U','actionloop',database])
if __name__=='__main__':
 try:main()
 except subprocess.CalledProcessError as exc:raise SystemExit(f'Docker recovery command failed (exit {exc.returncode}); no live database was overwritten.')
