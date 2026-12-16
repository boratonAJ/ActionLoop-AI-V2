"""Clean-runner native startup and real-browser suite; produces no fake passes."""
from pathlib import Path
import os,subprocess,sys,time,urllib.request
ROOT=Path(__file__).resolve().parents[1]
def run(args,**kw):return subprocess.run([sys.executable,*map(str,args)],cwd=kw.pop('cwd',ROOT),check=True,**kw)
def main():
 env={**os.environ,'ENVIRONMENT':'local','DATABASE_URL':'sqlite:///'+(ROOT/'.local/actionloop.db').as_posix(),'ENABLE_LIVE_AI':'false','REDIS_URL':''}
 run(['scripts/setup.py']);run(['-m','alembic','upgrade','head'],cwd=ROOT/'services/api',env=env);run(['-m','app.bootstrap'],cwd=ROOT/'services/api',env=env)
 api=subprocess.Popen([sys.executable,'-m','uvicorn','app.main:app','--host','127.0.0.1','--port','8080'],cwd=ROOT/'services/api',env=env,stdout=subprocess.DEVNULL)
 source=subprocess.Popen([sys.executable,str(ROOT/'scripts/source_simulator.py')],cwd=ROOT,env=env,stdout=subprocess.DEVNULL)
 try:
  for attempt in range(120):
   try:
    with urllib.request.urlopen('http://localhost:8080/api/health',timeout=2) as response:
     if response.status==200:break
   except Exception:time.sleep(.5)
  else:raise RuntimeError('Native API did not become healthy.')
  run(['scripts/acceptance.py','--gate','api','--output','artifacts/native-api.json'])
  run(['scripts/browser_test.py'])
  run(['scripts/browser_test.py','--platform-workspaces'])
  browser = 'firefox' if sys.platform.startswith('linux') else 'chromium'
  run(['scripts/browser_policy_test.py','--browser',browser])
  run(['scripts/platform_http_test.py','--confirm-synthetic-writes'])
 finally:
  for process in (api,source):
   process.terminate()
   try:process.wait(timeout=15)
   except subprocess.TimeoutExpired:process.kill();process.wait()
if __name__=='__main__':main()
