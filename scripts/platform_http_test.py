"""Exercise real HTTP source-sync, trial-review and finance-review lifecycles.
Writes records and source corrections: use a disposable synthetic installation.
No mocks, paid provider calls, or claims of actual corporate impact.
"""
from pathlib import Path
import argparse,json,time,uuid
import httpx
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base-url',default='http://localhost:8080');p.add_argument('--confirm-synthetic-writes',action='store_true');p.add_argument('--credentials-file',type=Path,default=ROOT/'.local/credentials.json');p.add_argument('--output',type=Path,default=ROOT/'artifacts/platform-http-acceptance.json');a=p.parse_args()
 if not a.confirm_synthetic_writes:p.error('--confirm-synthetic-writes is required; this changes test data.')
 credentials=json.loads(a.credentials_file.read_text());checks=[];clients={};report={'transport':'actual HTTP to running API and synthetic source service','checks':checks,'status':'failed'}
 try:
  for role in ('admin','approver'):
   c=httpx.Client(base_url=a.base_url,timeout=90,trust_env=False,headers={'Origin':a.base_url,'X-Requested-With':'ActionLoop'});r=c.post('/api/v1/auth/login',json={'email':role+'@actionloop.local','password':credentials[role+'@actionloop.local']});r.raise_for_status();c.headers['Authorization']='Bearer '+r.json()['access_token'];clients[role]=c
  admin=clients['admin'];approver=clients['approver']
  def call(c,method,path,data=None,status=200):
   r=c.request(method,'/api/v1'+path,json=data);assert r.status_code==status,(path,r.status_code,r.text[:400]);return r.json()
  bootstrap=call(admin,'GET','/bootstrap');assert bootstrap['organization']['synthetic'] is True
  connector=call(admin,'POST','/connectors',{'name':'HTTP acceptance source '+str(int(time.time())),'kind':'simulator'})
  cid=connector['id'];key='accept-'+uuid.uuid4().hex
  run=call(admin,'POST',f'/connectors/{cid}/pull',{'idempotency_key':key});assert run['report']['accepted']>0 and run['report']['rejected']==0
  again=call(admin,'POST',f'/connectors/{cid}/pull',{'idempotency_key':key});assert again['id']==run['id'];checks.append('Authenticated real HTTP source pull stages a complete validated page; retry is idempotent')
  published=call(admin,'POST',f'/connectors/runs/{run["id"]}/publish');assert published['status']=='published'
  assert call(admin,'POST',f'/connectors/runs/{run["id"]}/publish')['id']==run['id'];checks.append('Explicit source publication and repeat publication succeed without duplicate records')
  follow=call(admin,'POST',f'/connectors/{cid}/pull',{'idempotency_key':'accept-'+uuid.uuid4().hex});assert follow['proposed_checkpoint']!=run['proposed_checkpoint']
  call(admin,'POST',f'/connectors/runs/{follow["id"]}/publish');checks.append('Incremental next-cursor page publishes a new source revision through the same correction workflow')
  protocol=call(admin,'GET','/experiments/template?scenario=beneficial');trial=call(admin,'POST','/experiments',protocol);assert trial['result']['confidence_interval_95'][1]<0
  decision={'approve':True,'note':'Independent account review of synthetic inputs, assumptions and reproducible calculation; not organizational validation.'}
  call(admin,'POST',f'/experiments/{trial["id"]}/review',decision,status=403)
  reviewed=call(approver,'POST',f'/experiments/{trial["id"]}/review',decision);assert reviewed['state']=='reviewed';checks.append('Multi-team trial is calculated from a submitted panel, self-review is denied, and separate reviewer approves')
  payload=call(admin,'GET',f'/benefits/template/{trial["id"]}');ledger=call(admin,'POST','/benefits',payload);assert ledger['result']['reported_net_cash_benefit_usd']=='17300.00'
  call(admin,'POST',f'/benefits/{ledger["id"]}/review',decision,status=403)
  final=call(approver,'POST',f'/benefits/{ledger["id"]}/review',decision);assert final['state']=='reviewed' and final['result']['verified_organizational_savings'] is False
  call(admin,'POST','/benefits',payload,status=409);checks.append('Financial ledger reconciles cents, excludes capacity from cash ROI, enforces independent review and prevents double counting')
  dashboard=call(admin,'GET','/dashboard?period='+bootstrap['default_period']);assert dashboard
  checks.append('Dashboard remains available after source correction and review workflows')
  report.update(status='passed',check_count=len(checks),source_rows=run['report']['accepted'],trial_effect=trial['result']['effect'],trial_interval=trial['result']['confidence_interval_95'],reported_synthetic_net_cash='17300.00',organizational_impact_verified=False,organizational_savings_verified=False)
 except Exception as exc:report['failure']=(type(exc).__name__+': '+str(exc))[:700]
 finally:
  for c in clients.values():c.close()
  a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2))
 return 0 if report['status']=='passed' else 1
if __name__=='__main__':raise SystemExit(main())
