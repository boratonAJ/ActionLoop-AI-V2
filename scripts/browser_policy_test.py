"""Native browser policy checks. No bridge, request interception, or TLS bypass.
Uses a dedicated test account: logout revokes that account's existing sessions.
"""
from __future__ import annotations
import argparse,json,os,platform,time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base-url',default='http://localhost:8080');p.add_argument('--email',default='admin@actionloop.local');p.add_argument('--credentials',type=Path,default=ROOT/'.local/credentials.json');p.add_argument('--browser',choices=['chromium','firefox','webkit'],default='chromium');p.add_argument('--browser-executable');p.add_argument('--output',type=Path,default=ROOT/'artifacts/native-browser-policy.json');a=p.parse_args();a.base_url=a.base_url.rstrip('/')
 checks=[];errors=[];report={'transport':'native browser navigation and fetch; no interception','browser':a.browser,'platform':platform.platform(),'checks':checks,'status':'failed'};browser=None
 try:
  from playwright.sync_api import sync_playwright,expect
  password=os.getenv('ACTIONLOOP_TEST_PASSWORD') or json.loads(a.credentials.read_text())[a.email]
  with sync_playwright() as pw:
   try:
    kw={'headless':True}
    if a.browser_executable:kw['executable_path']=a.browser_executable
    browser=getattr(pw,a.browser).launch(**kw);context=browser.new_context();page=context.new_page();page.set_default_timeout(15000);page.on('pageerror',lambda error:errors.append(str(error)))
    response=page.goto(a.base_url,wait_until='domcontentloaded');assert response and response.ok
    assert 'content-security-policy' in response.headers;checks.append('Landing page loads over actual target origin with CSP')
    expect(page.get_by_role('button',name='Open workspace',exact=True)).to_be_visible()
    # Fetch below is native browser fetch on the actual origin, not Python HTTP.
    login=page.evaluate("""async c=>{const r=await fetch('/api/v1/auth/login',{method:'POST',headers:{'Content-Type':'application/json','X-Requested-With':'ActionLoop'},body:JSON.stringify(c)});return {status:r.status,body:await r.json()}}""",{'email':a.email,'password':password});assert login['status']==200
    cookies=context.cookies();session=next(c for c in cookies if c['name']=='actionloop_session')
    assert session['httpOnly'] and session['sameSite']=='Strict' and session['path']=='/api/v1/auth'
    assert session['secure']==a.base_url.startswith('https://')
    assert 'actionloop_session' not in page.evaluate('document.cookie');checks.append('Native session cookie HttpOnly, path, SameSite and secure mode match the origin')
    result=page.evaluate("""async()=>{const r=await fetch('/api/v1/auth/refresh',{method:'POST'});return r.status}""");assert result==403;checks.append('Refresh without required request header is rejected')
    refresh=page.evaluate("""async()=>{const r=await fetch('/api/v1/auth/refresh',{method:'POST',headers:{'X-Requested-With':'ActionLoop'}});return {status:r.status,body:await r.json()}}""");assert refresh['status']==200
    current=next(c for c in context.cookies() if c['name']=='actionloop_session');assert current['value']!=session['value'];checks.append('Native cookie is sent and refresh rotates its value')
    token=refresh['body']['access_token']
    authorized=page.evaluate("""async token=>{const r=await fetch('/api/v1/bootstrap',{headers:{Authorization:'Bearer '+token}});return r.status}""",token);assert authorized==200
    logout=page.evaluate("""async token=>{const r=await fetch('/api/v1/auth/logout',{method:'POST',headers:{Authorization:'Bearer '+token,'X-Requested-With':'ActionLoop'}});return r.status}""",token);assert logout==200
    replay=page.evaluate("""async token=>{const r=await fetch('/api/v1/bootstrap',{headers:{Authorization:'Bearer '+token}});return r.status}""",token);assert replay==401
    assert not any(c['name']=='actionloop_session' for c in context.cookies());checks.append('Logout removes session cookie and rejects old bearer token')
    assert not errors,errors;report.update(status='passed',check_count=len(checks),scope='Native same-origin session and CSP checks. Separate hostile-origin, concurrency, expiry and full workflow suites are still required.')
   finally:
    if browser:browser.close()
 except Exception as exc:
  text=str(exc)
  blocked=any(s in text for s in ['ERR_BLOCKED_BY_ADMINISTRATOR','Executable doesn\'t exist','No module named','No such file or directory'])
  report.update(status='blocked' if blocked else 'failed',reason=(type(exc).__name__+': '+text)[:700])
 a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(json.dumps(report,indent=2));print(json.dumps(report,indent=2));return 0 if report['status']=='passed' else 1
if __name__=='__main__':raise SystemExit(main())
