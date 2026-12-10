"""Reproducible loopback HTTP acceptance using only disposable synthetic data.

Runs real Uvicorn and source-simulator processes, applies shipped migrations,
checks compiled assets/session renewal and executes the governed platform flow.
No installation configuration, production database, real email or AI is used.
"""
from __future__ import annotations
import argparse
import json
import os
from pathlib import Path
import secrets
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

import httpx

ROOT = Path(__file__).resolve().parents[2]


def port():
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        return server.getsockname()[1]


def stop(process):
    if process and process.poll() is None:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=5)


def await_health(url, process):
    until = time.monotonic() + 30
    with httpx.Client(timeout=2, trust_env=False) as client:
        while time.monotonic() < until:
            if process.poll() is not None:
                raise RuntimeError('Isolated service exited before startup.')
            try:
                response = client.get(url)
                if response.status_code == 200 and response.json().get('status') == 'ok':
                    return response.json()
            except httpx.HTTPError:
                pass
            time.sleep(.1)
    raise RuntimeError('Isolated loopback service did not become healthy.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    checks = []
    result = {'transport': 'Real loopback HTTP: Uvicorn, compiled assets and synthetic source service',
              'checks': checks, 'live_email_sent': False, 'external_ai_called': False, 'status': 'failed'}
    api = source = None
    with TemporaryDirectory(prefix='actionloop-final-http-') as directory:
        data = Path(directory)
        api_port, source_port = port(), port()
        base = f'http://127.0.0.1:{api_port}'
        source_base = f'http://127.0.0.1:{source_port}'
        env = {key: value for key, value in os.environ.items() if not key.startswith(
            ('EMAIL_', 'ACTIONLOOP_', 'SEED_', 'DATABASE_URL', 'JWT_SECRET_KEY', 'REDIS_URL',
             'OPENAI_', 'AI_', 'AGENT_', 'SOURCE_SIMULATOR_', 'CONNECTOR_', 'AZURE_'))}
        env.update(PYTHONPATH=str(ROOT/'services/api'), PYTHONDONTWRITEBYTECODE='1',
                   PYTHON_DOTENV_DISABLED='1', ACTIONLOOP_DATA_DIR=str(data),
                   DATABASE_URL='sqlite:///'+str(data/'test.db'), ENVIRONMENT='test',
                   DATA_MODE='synthetic', JWT_SECRET_KEY=secrets.token_urlsafe(64),
                   REDIS_URL='', ALLOWED_ORIGINS=base, COOKIE_SECURE='false',
                   ENABLE_LIVE_AI='false', APPROVE_SYNTHETIC_EGRESS='false',
                   OPENAI_API_KEY='', MIN_CELL_SIZE='10', EMAIL_PROVIDER='console',
                   EMAIL_LIVE_ENABLED='false', EMAIL_WORKER_ENABLED='false',
                   EMAIL_APP_BASE_URL=base, EMAIL_FROM_ADDRESS='notifications@example.invalid',
                   ACTIONLOOP_EMAIL_CONFIG_FILE=str(data/'email.env'),
                   SOURCE_SIMULATOR_URL=source_base, SOURCE_SIMULATOR_TOKEN=secrets.token_urlsafe(32),
                   SEED_CREDENTIALS_FILE=str(data/'credentials.json'))
        (data/'email.env').write_text('EMAIL_PROVIDER=console\nEMAIL_LIVE_ENABLED=false\n')
        prepare = '''
import json, secrets
from alembic import command
from alembic.config import Config
from app.config import ROOT, DATA
from app.seed import seed, ACCOUNTS
from app.db import engine
configuration=Config(str(ROOT/'services/api/alembic.ini'))
configuration.set_main_option('script_location', str(ROOT/'services/api/migrations'))
command.upgrade(configuration, 'head')
(DATA/'credentials.json').write_text(json.dumps({item[0]:secrets.token_urlsafe(24) for item in ACCOUNTS}))
seed(export=False)
engine.dispose()
'''
        try:
            setup = subprocess.run([sys.executable, '-c', prepare], cwd=ROOT/'services/api',
                                   env=env, capture_output=True, text=True, timeout=60)
            if setup.returncode:
                raise RuntimeError('Isolated database preparation failed.')
            credentials = json.loads((data/'credentials.json').read_text())
            logs = (data/'service.log').open('w')
            source = subprocess.Popen([sys.executable, str(ROOT/'scripts/source_simulator.py'),
                                       '--port', str(source_port)], cwd=ROOT, env=env,
                                      stdout=logs, stderr=logs)
            await_health(source_base+'/health', source)
            command = [sys.executable, '-m', 'uvicorn', 'app.main:app', '--host', '127.0.0.1',
                       '--port', str(api_port), '--log-level', 'warning']
            api = subprocess.Popen(command, cwd=ROOT/'services/api', env=env, stdout=logs, stderr=logs)
            health = await_health(base+'/api/health', api)
            assert health['database'] == 'sqlite' and health['synthetic_only']
            assert not health['external_model_enabled']
            checks.append('Fresh additive migrations, synthetic seeding and actual Uvicorn/source startup succeed')
            with httpx.Client(base_url=base, timeout=30, trust_env=False,
                              headers={'Origin':base,'X-Requested-With':'ActionLoop'}) as client:
                page = client.get('/')
                assert page.status_code == 200 and 'ActionLoop' in page.text
                assert "script-src 'self'" in page.headers['content-security-policy']
                assets = ['main.js','api.js','store.js','charts.js','platform.js','agent_support.js',
                          'onboarding.js','reporting.js','growth.js','react-runtime.js','styles.css','actionloop-sample.csv']
                for asset in assets:
                    response = client.get('/assets/'+asset)
                    assert response.status_code == 200 and response.content, asset
                assert client.get('/api/v1/dashboard?period=2026-Q3').status_code == 401
                checks.append('Compiled application and all merged assets serve over HTTP with security headers; anonymous dashboard is denied')
                login = client.post('/api/v1/auth/login',json={'email':'admin@actionloop.local',
                    'password':credentials['admin@actionloop.local']})
                assert login.status_code == 200
                old_cookie = client.cookies.get('actionloop_session')
                assert old_cookie and 'HttpOnly' in login.headers['set-cookie']
                refresh = client.post('/api/v1/auth/refresh')
                assert refresh.status_code == 200 and client.cookies.get('actionloop_session') != old_cookie
                client.headers['Authorization'] = 'Bearer '+refresh.json()['access_token']
                assert client.get('/api/v1/dashboard?period=2026-Q3').status_code == 200
                assert client.post('/api/v1/auth/refresh',headers={'Origin':'https://untrusted.example.invalid'}).status_code == 403
                checks.append('HTTP sign-in, HttpOnly session issuance, session rotation, bearer access and origin rejection behave as expected')
            run = subprocess.run([sys.executable, str(ROOT/'scripts/platform_http_test.py'),
                '--base-url',base,'--credentials-file',str(data/'credentials.json'),
                '--confirm-synthetic-writes','--output',str(args.output/'platform-http-results.json')],
                cwd=ROOT,env=env,capture_output=True,text=True,timeout=120)
            platform = json.loads((args.output/'platform-http-results.json').read_text())
            if run.returncode:
                raise RuntimeError('Platform HTTP acceptance failed: '+platform.get('failure','unknown'))
            checks.extend(platform['checks'])
            with httpx.Client(base_url=base,timeout=30,trust_env=False,
                headers={'Origin':base,'X-Requested-With':'ActionLoop'}) as client:
                response=client.post('/api/v1/auth/login',json={'email':'admin@actionloop.local',
                    'password':credentials['admin@actionloop.local']})
                response.raise_for_status();client.headers['Authorization']='Bearer '+response.json()['access_token']
                before=client.get('/api/v1/connectors').json()
                assert before
            stop(api)
            api = subprocess.Popen(command,cwd=ROOT/'services/api',env=env,stdout=logs,stderr=logs)
            await_health(base+'/api/health',api)
            with httpx.Client(base_url=base,timeout=30,trust_env=False,
                headers={'Origin':base,'X-Requested-With':'ActionLoop'}) as client:
                response=client.post('/api/v1/auth/login',json={'email':'admin@actionloop.local',
                    'password':credentials['admin@actionloop.local']})
                response.raise_for_status();client.headers['Authorization']='Bearer '+response.json()['access_token']
                assert client.get('/api/v1/connectors').json()==before
                assert client.get('/api/v1/reporting/overview?period=2026-Q3').status_code==200
            checks.append('Actual API restart preserves corrected connector state and keeps management reporting available')
            result.update(status='passed',check_count=len(checks),platform_checks=platform['check_count'],
                          source_rows=platform['source_rows'],native_browser_exercised=False)
        except Exception as exc:
            result['failure']=type(exc).__name__+': '+str(exc)
        finally:
            stop(api);stop(source)
            if 'logs' in locals():logs.close()
    (args.output/'final-release-http-results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    return 0 if result['status']=='passed' else 1


if __name__=='__main__':
    raise SystemExit(main())
