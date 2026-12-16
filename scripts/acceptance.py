"""Run independent target-environment checks; missing prerequisites never pass.

Reports are sanitized. API gate is read-only. The paid live gate requires a
separate CLI opt-in. Sources/finance and browser lifecycle tests are separate.
"""
from __future__ import annotations
import argparse,json,os,platform,subprocess,sys,time
from datetime import datetime,timezone
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
class Blocked(Exception):pass

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base-url',default='http://localhost:8080');p.add_argument('--gate',choices=['api','live','semantic','pgvector','docker','browser','all'],default='api')
    p.add_argument('--email',default='admin@actionloop.local');p.add_argument('--credentials',type=Path,default=ROOT/'.local/credentials.json')
    p.add_argument('--allow-paid-live',action='store_true');p.add_argument('--browser',choices=['chromium','firefox','webkit'],default='chromium');p.add_argument('--browser-executable')
    p.add_argument('--target',choices=['local','production'],default='local');p.add_argument('--output',type=Path,default=ROOT/'artifacts/target-acceptance.json')
    a=p.parse_args();a.base_url=a.base_url.rstrip('/')
    if not a.base_url.startswith(('http://localhost:','http://127.0.0.1:','https://')):p.error('Use local HTTP or HTTPS. Never transmit credentials to a remote HTTP origin.')
    checks=[];report={'format':'actionloop-acceptance-v2','created_at':datetime.now(timezone.utc).isoformat(),'platform':platform.platform(),'python':platform.python_version(),'base_url':a.base_url,'gates':checks,'production_certified':False}
    client=httpx.Client(base_url=a.base_url,timeout=120,follow_redirects=False,trust_env=False)
    cache={}
    def password():
        value=os.getenv('ACTIONLOOP_TEST_PASSWORD')
        if not value and a.credentials.exists():value=json.loads(a.credentials.read_text()).get(a.email)
        if not value:raise Blocked('Provide a private credential file or ACTIONLOOP_TEST_PASSWORD.')
        return value
    def get(path):
        r=client.get('/api/v1'+path);r.raise_for_status();return r.json()
    def auth():
        if 'bootstrap' not in cache:
            r=client.post('/api/v1/auth/login',headers={'Origin':a.base_url,'X-Requested-With':'ActionLoop'},json={'email':a.email,'password':password()});r.raise_for_status();client.headers['Authorization']='Bearer '+r.json()['access_token'];cache['bootstrap']=get('/bootstrap')
        return cache['bootstrap']
    def status():auth();return get('/deployment/status')
    def api():
        r=client.get('/api/health');r.raise_for_status();h=r.json();b=auth();d=get('/dashboard?period='+b['default_period']);s=status()
        assert h['version']=='2.2.0' and b['teams'] and d and b['growth_measures']
        # Must not let an unauthenticated request retrieve platform data.
        with httpx.Client(base_url=a.base_url,trust_env=False) as other:assert other.get('/api/v1/experiments').status_code in (401,403)
        return {'health':h,'authorized_teams':len(b['teams']),'observations':s['observations'],'checks':['health and database connection','real credential authentication','authorized bootstrap and persisted dashboard','anonymous denial']}
    def live():
        if not a.allow_paid_live:raise Blocked('Supply --allow-paid-live to authorize one billable test request.')
        b=auth();s=status()
        if not s['live_model_configured']:raise Blocked('Server-side provider configuration is not enabled.')
        r=client.post('/api/v1/agent/ask',json={'question':'Which team needs attention this quarter, and why?','context':{'period':b['default_period']},'live':True});r.raise_for_status();v=r.json();meta=v.get('provider',{})
        assert meta.get('mode')=='live_grounded_narrative' and meta.get('response_id')
        assert v.get('evidence_ids') and v['answer']['summary'] and v['requires_human_approval'] is True
        assert '{{F' not in json.dumps(v['answer'])
        return {'provider':meta,'evidence_count':len(v['evidence_ids']),'checks':['real provider response ID','validated narrative rendered','authorized evidence IDs','approval boundary retained'],'scope':'one live question; run held-out adversarial evaluation before a provider release'}
    def semantic():
        s=status()
        if s['embedding'].get('provider')!='sentence-transformers':raise Blocked('Install and configure the actual sentence-transformer artifact first.')
        r=get('/knowledge/search?q=workload%20and%20manager%20support')
        assert r['results'] and r['retrieval']['method']=='hybrid','No approved passage retrieved with semantic scoring.'
        assert r['embedding_model'].startswith('st:') or 'sentence' in r['embedding_model']
        return {'model':s['embedding'],'result_count':len(r['results']),'scope':'actual semantic execution smoke test, not relevance/recall certification'}
    def pgvector():
        s=status()
        if s['database']!='postgresql':raise Blocked('The target database is not PostgreSQL.')
        r=get('/knowledge/search?q=workload');assert r['storage_path']=='postgresql' and r['results']
        assert all(x.get('storage_path')=='postgresql-pgvector-top-k' for x in r['results']),r['results'][0].keys()
        return {'result_count':len(r['results']),'embedding':s['embedding'],'scope':'actual PostgreSQL retrieval; query-plan, parity and restore gates remain independent'}
    def docker():
        env=ROOT/('.env.production' if a.target=='production' else '.env')
        cmd=['docker','compose','--project-directory',str(ROOT),'--env-file',str(env),'-f',str(ROOT/'deployment/compose/docker-compose.yml')]
        if a.target=='production':cmd+=['-f',str(ROOT/'deployment/compose/compose.production.yml')]
        try:r=subprocess.run(cmd+['ps','--format','json'],cwd=ROOT,capture_output=True,text=True,check=True)
        except FileNotFoundError:raise Blocked('Docker CLI is not installed.')
        raw=r.stdout.strip();rows=json.loads(raw) if raw.startswith('[') else [json.loads(line) for line in raw.splitlines() if line.strip()]
        required={'db','redis','api','worker','scheduler','web','source-simulator'}
        by={row['Service']:row for row in rows};assert required.issubset(by),{'missing':sorted(required-set(by))}
        for name in required:
            assert by[name]['State']=='running',(name,by[name]['State'])
            assert by[name].get('Health','') in ('','healthy'),(name,by[name].get('Health'))
        b=auth();assert status()['job_backend']=='celery'
        r=client.post('/api/v1/operations/refresh',params={'period':b['default_period']});r.raise_for_status();job=r.json();jid=job['id']
        if job.get('status')=='completed':raise Blocked('This day/period already has a completed report. Use an unreported period/account or a clean synthetic deployment to prove new worker execution; an old artifact is not a fresh pass.')
        for _ in range(60):
            r=client.get('/api/v1/operations/jobs/'+jid+'/report')
            if r.status_code==200:break
            time.sleep(1)
        r.raise_for_status();assert r.json()
        return {'running_services':sorted(required),'worker_artifact_received':True,'scope':'stack health and real report job; restart/recovery/restore and scheduler evidence require operations runbook'}
    def browser():
        command=[sys.executable,str(ROOT/'scripts/browser_policy_test.py'),'--base-url',a.base_url,'--email',a.email,'--credentials',str(a.credentials),'--browser',a.browser,'--output',str(a.output.with_name('native-browser-policy.json'))]
        if a.browser_executable:command+=['--browser-executable',a.browser_executable]
        done=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
        resultfile=a.output.with_name('native-browser-policy.json')
        if not resultfile.exists():raise Blocked('Native browser runner could not start. Install requirements-test.txt and Playwright browsers.')
        value=json.loads(resultfile.read_text())
        if value['status']=='blocked':raise Blocked(value['reason'])
        assert done.returncode==0 and value['status']=='passed',value.get('reason','Native browser checks failed.')
        return value
    actions={'api':api,'live':live,'semantic':semantic,'pgvector':pgvector,'docker':docker,'browser':browser}
    try:
        for gate in actions if a.gate=='all' else [a.gate]:
            start=time.monotonic();row={'gate':gate}
            try:row.update(status='passed',evidence=actions[gate]())
            except Blocked as exc:row.update(status='blocked',reason=str(exc))
            except httpx.HTTPStatusError as exc:row.update(status='failed',reason=f'HTTP {exc.response.status_code} on {exc.request.url.path}; inspect protected application logs.')
            except Exception as exc:row.update(status='failed',reason=f'{type(exc).__name__}: '+str(exc)[:350])
            row['seconds']=round(time.monotonic()-start,3);checks.append(row);print(gate+': '+row['status'])
    finally:
        client.close();a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2));print('Report: '+str(a.output))
    return 0 if checks and all(r['status']=='passed' for r in checks) else 1
if __name__=='__main__':raise SystemExit(main())
