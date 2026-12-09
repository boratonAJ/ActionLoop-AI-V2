"""Canonical native launcher: same API and compiled React app, SQLite/local jobs."""
from pathlib import Path
import argparse,hashlib,os,signal,socket,subprocess,sys,time,venv
ROOT=Path(__file__).resolve().parents[1]
def run(command,**kw):
    print('> '+' '.join(map(str,command)),flush=True)
    subprocess.run(list(map(str,command)),check=True,**kw)

def port_in_use(port):
    with socket.socket() as connection:
        connection.settimeout(.4)
        return connection.connect_ex(('127.0.0.1',port))==0

def stop_workspace_server(port):
    if not port_in_use(port):
        return
    if not sys.platform.startswith('linux'):
        raise SystemExit('Stop the existing ActionLoop server in its terminal before restarting.')
    api=ROOT/'services/api'
    args=['-m','uvicorn','app.main:app','--host','127.0.0.1','--port',str(port)]
    matches=[]
    for process in Path('/proc').iterdir():
        if not process.name.isdecimal():
            continue
        try:
            if process.stat().st_uid!=os.getuid() or (process/'cwd').resolve()!=api:
                continue
            command=(process/'cmdline').read_bytes().rstrip(b'\0').decode().split('\0')
            if command[1:]==args:
                matches.append(int(process.name))
        except (OSError, UnicodeError):
            continue
    if len(matches)!=1:
        raise SystemExit(f'Port {port} is occupied. Stop that server in its terminal before starting ActionLoop.')
    try:os.kill(matches[0],signal.SIGTERM)
    except ProcessLookupError:pass
    for _ in range(100):
        if not port_in_use(port):
            return
        time.sleep(.15)
    raise SystemExit(f'The existing ActionLoop server is still using port {port}. Stop it in its terminal.')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--port',type=int,default=8080);parser.add_argument('--semantic',action='store_true',help='Install local semantic dependencies. Supply EMBEDDING_MODEL_PATH.');parser.add_argument('--no-simulator',action='store_true');parser.add_argument('--skip-install',action='store_true',help='Use only after dependencies are installed in .venv.');parser.add_argument('--restart',action='store_true',help='On Linux or WSL, stop the native server for this workspace before starting.');args=parser.parse_args()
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
    # File settings otherwise take precedence over the explicit native URLs.
    env['DATABASE_URL_FILE']='';env['REDIS_URL_FILE']=''
    if args.restart:stop_workspace_server(args.port)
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
