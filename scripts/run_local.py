"""Canonical native launcher: same API and compiled React app, SQLite/local jobs."""
from pathlib import Path
import argparse,hashlib,os,subprocess,sys,venv
ROOT=Path(__file__).resolve().parents[1]
def run(command,**kw):
    print('> '+' '.join(map(str,command)),flush=True)
    subprocess.run(list(map(str,command)),check=True,**kw)
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8080);parser.add_argument('--semantic',action='store_true',help='Install local semantic dependencies. Supply EMBEDDING_MODEL_PATH.');parser.add_argument('--no-simulator',action='store_true');parser.add_argument('--skip-install',action='store_true',help='Use only after dependencies are installed in .venv.');args=parser.parse_args()
    if sys.version_info<(3,11):raise SystemExit('Use Python 3.13 (3.11+ required by dependencies).')
    run([sys.executable,ROOT/'scripts/setup.py'])
    envdir=ROOT/'.venv';python=envdir/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    if not python.exists():venv.EnvBuilder(with_pip=True).create(envdir)
    req=ROOT/'services/api/requirements-core.txt';digest=hashlib.sha256(req.read_bytes()).hexdigest();marker=envdir/'.actionloop-requirements'
    if not args.skip_install and (not marker.exists() or marker.read_text()!=digest):
        run([python,'-m','pip','install','-r',req]);marker.write_text(digest)
    if args.semantic and not args.skip_install:run([python,'-m','pip','install','-r',ROOT/'services/api/requirements-semantic.txt'])
    env=dict(os.environ);env['ENVIRONMENT']='local';env['COOKIE_SECURE']='false';env['ALLOWED_ORIGINS']=f'http://localhost:{args.port},http://127.0.0.1:{args.port}'
    # Native mode intentionally selects its own SQLite database, not a Docker container address.
    env['DATABASE_URL']='sqlite:///'+(ROOT/'.local/actionloop.db').as_posix();env['REDIS_URL']=''
    cwd=ROOT/'services/api';run([python,'-m','alembic','upgrade','head'],cwd=cwd,env=env);run([python,'-m','app.bootstrap'],cwd=cwd,env=env)
    print(f'\nOpen http://localhost:{args.port}\nSign in using credentials.local.txt. Stop with Ctrl+C.\n',flush=True)
    simulator=None
    try:
        if not args.no_simulator:simulator=subprocess.Popen([str(python),str(ROOT/'scripts/source_simulator.py')],cwd=ROOT,env=env)
        run([python,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(args.port)],cwd=cwd,env=env)
    finally:
        if simulator:simulator.terminate();simulator.wait(timeout=10)
if __name__=='__main__':
    try:main()
    except subprocess.CalledProcessError as e:raise SystemExit(f'Startup stopped (exit {e.returncode}). No data were reset. Read docs/OPERATIONS.md for recovery steps.')
    except KeyboardInterrupt:print('\nActionLoop stopped; persisted data retained.')
