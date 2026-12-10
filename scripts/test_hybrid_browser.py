#!/usr/bin/env python3
"""Disposable UI + API integration acceptance, with an explicitly MOCKED provider.

Runs the actual compiled frontend and backend. Never uses your API key, current
DB, or live OpenAI. Native browser networking is the default. An explicitly
labeled --isolated-transport option exists for sandbox browser restrictions.
"""
from __future__ import annotations
import argparse, base64, json, os, re, secrets, socket, sys, tempfile, threading, time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services'/'api'))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--chromium',default=None)
    parser.add_argument('--provider',choices=('openai','azure'),default='openai')
    parser.add_argument('--isolated-transport',action='store_true')
    parser.add_argument('--run-workflow-regression',action='store_true')
    parser.add_argument('--output',default=str(ROOT/'artifacts'/'hybrid-browser'))
    args=parser.parse_args();out=Path(args.output);out.mkdir(parents=True,exist_ok=True)
    data=Path(tempfile.mkdtemp(prefix='actionloop-hybrid-browser-'))
    with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
    base=f'http://127.0.0.1:{port}'
    # Prevent any caller's secret-file environment from taking precedence.
    for key in ['JWT_SECRET_KEY','DATABASE_URL','REDIS_URL','OPENAI_API_KEY','GW_AZURE_OPENAI_KEY']:
        os.environ[key+'_FILE']=''
    os.environ.update(ENVIRONMENT='test',DATA_MODE='synthetic',ACTIONLOOP_DATA_DIR=str(data),
        DATABASE_URL=f'sqlite:///{data / "test.db"}',REDIS_URL='',JWT_SECRET_KEY=secrets.token_urlsafe(64),
        ALLOWED_ORIGINS=base,COOKIE_SECURE='false',ENABLE_LIVE_AI='true',AI_PROVIDER_MODE=args.provider,
        APPROVE_SYNTHETIC_EGRESS='true',OPENAI_API_KEY='offline-test-fixture',
        OPENAI_MODEL='offline-test-model',AI_INPUT_USD_PER_MILLION='1',AI_OUTPUT_USD_PER_MILLION='2',
        AI_DAILY_REQUESTS='10000',AI_DAILY_USD='1000',AGENT_REQUESTS_PER_MINUTE='10000',
        EMBEDDING_PROVIDER='hash',RETRIEVAL_VECTOR_BACKEND='numpy',MIN_CELL_SIZE='10',
        SEED_CREDENTIALS_JSON='',SEED_CREDENTIALS_FILE=str(data/'credentials.json'),
        GW_AZURE_OPENAI_RESOURCE='gw-sb-02',GW_AZURE_OPENAI_DEPLOYMENT='offline-test-deployment',
        GW_AZURE_OPENAI_KEY='offline-test-fixture')
    import httpx, uvicorn
    from app.db import Base,engine
    from app.seed import seed,ACCOUNTS
    from app import provider
    from app.main import app
    password=secrets.token_urlsafe(22)
    (data/'credentials.json').write_text(json.dumps({a[0]:password for a in ACCOUNTS}))
    Base.metadata.create_all(engine);seed(export=False)
    fixture={'behavior':'cause','calls':0}
    def mock_response(request):
        if args.provider=='azure':
            assert str(request.url)=='https://gw-sb-02.openai.azure.com/openai/v1/responses'
            assert request.headers['api-key']=='offline-test-fixture' and 'authorization' not in request.headers
            assert json.loads(request.content)['model']=='offline-test-deployment'
        else:
            assert request.url == httpx.URL(provider.ENDPOINT)
        fixture['calls']+=1
        facts=json.loads(json.loads(request.content)['input'])['facts']
        first=facts[0]
        value={'summary':{'text':'For interpretation, review the calculated evidence: {{F1}}','fact_ids':['F1']},
            'observations':[{'text':'{{F1}}','fact_ids':['F1']}], 'possible_explanations':[],
            'uncertainties':[{'text':'These observations do not establish a causal effect.','fact_ids':['F1']}],
            'recommended_next_steps':[], 'selected_evidence_ids':first['evidence_ids']}
        if fixture['behavior']=='cause':value['summary']['text']='This caused PRIVATE-REJECTED-WORDING.'
        return httpx.Response(200,json={'id':'resp_browser_fixture','status':'completed','output':[{
            'type':'message','role':'assistant','content':[{'type':'output_text','text':json.dumps(value)}]}],
            'usage':{'input_tokens':1234,'output_tokens':300}},headers={'x-request-id':'req_browser_fixture'})

    provider._transport=lambda: httpx.MockTransport(mock_response)
    server=uvicorn.Server(uvicorn.Config(app,host='127.0.0.1',port=port,log_level='warning'))
    worker=threading.Thread(target=server.run,daemon=True);worker.start()
    for _ in range(100):
        if server.started:break
        time.sleep(.1)
    if not server.started:raise RuntimeError('Isolated test server did not start')
    from playwright.sync_api import sync_playwright,expect
    import platform
    checks=[];errors=[]
    result={'provider':args.provider+' mocked only; no external calls','database':'disposable SQLite',
        'transport':'isolated React + real HTTP bridge' if args.isolated_transport else 'native browser HTTP',
        'checks':checks,'browser_errors':errors,'status':'FAIL'}
    transport=httpx.Client(base_url=base,timeout=60)
    try:
      with sync_playwright() as p:
        opts={'headless':True,'args':['--no-sandbox']}
        if args.chromium:opts['executable_path']=args.chromium
        # Use Firefox on Linux (better compatibility), Chromium on other platforms
        if platform.system()=='Linux' and not args.chromium:
          browser=p.firefox.launch(**opts)
        else:
          browser=p.chromium.launch(**opts)
        page=browser.new_page(viewport={'width':1600,'height':1050});page.set_default_timeout(20000)
        page.on('pageerror',lambda e:errors.append(str(e)))
        def mount():
            if not args.isolated_transport:page.goto(base);return
            def bridge(a):
                h=a.get('headers',{});h['Origin']=base
                r=transport.request(a.get('method','GET'),a['url'],headers=h,content=a.get('body'))
                return {'status':r.status_code,'body':r.text,'headers':dict(r.headers)}
            page.expose_function('__hybridTransport',bridge)
            page.set_content('<html><head><title>ActionLoop AI</title></head><body><div id="root"></div></body></html>')
            page.add_style_tag(content=(ROOT/'apps/web/dist/assets/styles.css').read_text())
            page.add_script_tag(content=(ROOT/'apps/web/dist/assets/react-runtime.js').read_text())
            page.add_script_tag(content="""window.fetch=async(url,o={})=>{if(o.signal?.aborted)throw new DOMException('Aborted','AbortError');const r=await __hybridTransport({url:String(url),method:o.method||'GET',headers:o.headers||{},body:o.body});if(o.signal?.aborted)throw new DOMException('Aborted','AbortError');return new Response(r.body,{status:r.status,headers:r.headers})};""")
            code='\n'.join((ROOT/f'apps/web/dist/assets/{f}.js').read_text() for f in ['api','store','charts','platform','agent_support','onboarding','reporting','main'])
            code=re.sub(r'^import .*?;\s*$','',code,flags=re.M);code=re.sub(r'\bexport (?=(?:function|const|let|class|async))','',code)
            code=code.replace('/assets/favicon.svg','data:image/svg+xml;base64,'+base64.b64encode((ROOT/'apps/web/public/favicon.svg').read_bytes()).decode())
            page.add_script_tag(content='(()=>{'+code+'\nwindow.__hybridStore={getState,filters,applyAgent};})()')
        def login(role='admin'):
            page.get_by_label('Email',exact=True).fill(role+'@actionloop.local')
            page.get_by_label('Password',exact=True).fill(password)
            page.get_by_role('button',name='Enter workspace',exact=True).click()
            expect(page.get_by_role('heading',name='Ask ActionLoop',exact=True)).to_be_visible()
        def logout():
            page.get_by_role('button',name='Your account',exact=True).click()
            page.get_by_role('button',name='Sign out',exact=True).click()
            expect(page.get_by_label('Email',exact=True)).to_be_visible()
        def ask(text='Which team needs attention this quarter, and why?'):
            current=page.locator('.conversation .assistant-answer')
            previous=current.element_handle() if current.count() else None
            page.get_by_test_id('ask-input').fill(text);page.get_by_test_id('send-question').click()
            if previous:
                previous.wait_for_element_state('hidden')
            expect(current).to_be_visible()
            return current
        try:
            mount();page.get_by_role('button',name='Open workspace',exact=True).click();login()
            toggle=page.get_by_test_id('live-ai-toggle');expect(toggle).to_be_enabled()
            toggle.check();expect(page.get_by_role('button',name='Refresh saved status (no paid call)',exact=True)).to_be_visible()
            if not args.isolated_transport:
                page.reload()
                expect(toggle).to_be_checked()
            toggle.uncheck()
            expect(ask('What changed in engagement this quarter?').get_by_role('heading',name='What the evidence shows',exact=True)).to_be_visible()
            assert fixture['calls']==0
            toggle.check();assert fixture['calls']==0
            checks.append('Live mode survives a reload, and toggling or asking with the switch Off makes zero provider requests')
            card=ask();expect(card.get_by_text('Local answer retained — live explanation not used',exact=True)).to_be_visible()
            expect(card.get_by_test_id('stored-live-issue').get_by_text('EVIDENCE_CAUSAL_CLAIM_REJECTED',exact=True)).to_be_visible()
            expect(page.get_by_label('Team',exact=True)).to_have_value('org_demo_t000')
            assert 'PRIVATE-REJECTED-WORDING' not in page.locator('body').inner_text()
            assert fixture['calls']==1
            checks.append('Causal-claim rejection retains local answer, evidence and chart focus; rejected wording stays hidden')
            toggle.uncheck();toggle.check()
            status=page.get_by_test_id('live-status-panel');expect(status.get_by_text('Most recent saved error',exact=True)).to_be_visible()
            page.get_by_role('button',name='Refresh saved status (no paid call)',exact=True).click();page.wait_for_timeout(250)
            assert fixture['calls']==1
            checks.append('Stored error reappears after off/on toggles and status refresh without a retry')
            status.scroll_into_view_if_needed();page.screenshot(path=str(out/'saved-error.png'))
            # Re-login exercises a new mounted sidebar and server-backed state.
            logout();login();expect(toggle).not_to_be_checked();toggle.check()
            expect(page.get_by_test_id('live-status-panel').get_by_text('Most recent saved error',exact=True)).to_be_visible()
            assert fixture['calls']==1
            checks.append('Saved error survives logout and login through server-side audit persistence')
            fixture['behavior']='success';card=ask()
            expect(card.get_by_role('heading',name='AI-assisted evidence presentation',exact=True)).to_be_visible()
            expect(card.get_by_test_id('local-reference')).to_be_visible()
            assert fixture['calls']==2
            checks.append('Successful live attempt shows live interpretation and the unchanged local analytical reference together')
            card.get_by_role('heading',name='AI-assisted evidence presentation',exact=True).scroll_into_view_if_needed()
            page.screenshot(path=str(out/'live-local-comparison.png'))
            page.get_by_test_id('live-ai-toggle').uncheck();page.get_by_test_id('live-ai-toggle').check()
            expect(page.get_by_test_id('live-status-panel').get_by_text('Last live answer accepted',exact=True)).to_be_visible()
            expect(page.get_by_test_id('live-status-panel').get_by_text(re.compile('Historical error; a later attempt succeeded'))).to_be_visible()
            assert fixture['calls']==2
            checks.append('Later success is distinguished from the retained historical error')
            learn=card.get_by_test_id('learning-support');learn.locator('> summary').click()
            learn.get_by_text('Percentage points versus relative change',exact=True).click()
            expect(learn.get_by_text(re.compile('Teaching example only, not current data:'))).to_be_visible()
            for link in learn.locator('a[href]').all():
                assert link.get_attribute('href').startswith('https://')
                assert link.get_attribute('rel')=='noopener noreferrer'
            expect(learn.get_by_role('button',name='Download analytics reading companion (.md)',exact=True)).to_be_visible()
            assert fixture['calls']==2
            checks.append('Contextual glossary, formulas, cautions, curated readings and guide control render without extra model requests')
            if not args.isolated_transport:
                with page.expect_download() as download:
                    learn.get_by_role('button',name='Download analytics reading companion (.md)',exact=True).click()
                doc=download.value;doc.save_as(str(out/'downloaded-reading-guide.md'))
                assert '## Source index' in (out/'downloaded-reading-guide.md').read_text()
                checks.append('Reading companion downloads through authenticated native browser fetch')
            # Existing document control invokes the same governed document endpoint.
            docs=learn.locator('.evidence-pills button')
            if docs.count():
                docs.first.click();expect(page.get_by_role('dialog')).to_be_visible()
                page.get_by_role('button',name='Close dialog',exact=True).click()
                checks.append('Supporting document opens via the existing authorized document viewer')
            page.screenshot(path=str(out/'hybrid-answer.png'),full_page=True)
            for w,h in [(768,1024),(390,844)]:
                page.set_viewport_size({'width':w,'height':h});page.wait_for_timeout(200)
                assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 2')
            checks.append('Expanded hybrid answer and readings fit tablet and mobile widths')
            page.screenshot(path=str(out/'mobile-hybrid.png'),full_page=True)
            page.set_viewport_size({'width':1600,'height':1050})
            logout();login('manager');expect(toggle).not_to_be_checked();toggle.check()
            expect(page.get_by_test_id('live-status-panel').get_by_text(re.compile('No live errors have been recorded'))).to_be_visible()
            assert fixture['calls']==2
            checks.append('A different account cannot see the prior user’s saved error history')
            assert not errors,errors
            result['status']='PASS';result['check_count']=len(checks);result['mock_provider_call_count']=fixture['calls']
        except Exception as exc:
            result['failure']=str(exc);page.screenshot(path=str(out/'failure.png'),full_page=True);raise
        finally:browser.close()
      if args.run_workflow_regression:
        import subprocess
        command=[sys.executable,str(ROOT/'scripts/browser_test.py'),'--base-url',base,
                 '--credentials-file',str(data/'credentials.json')]
        if args.chromium:command+=['--chromium',args.chromium]
        if args.isolated_transport:command+=['--isolated-transport']
        run=subprocess.run(command,capture_output=True,text=True,timeout=180)
        (out/'workflow-regression.txt').write_text(run.stdout+'\n'+run.stderr)
        result['original_workflow_regression']='PASS' if run.returncode==0 else 'FAIL'
        if run.returncode:result['status']='FAIL';raise RuntimeError('Original workflow regression failed; inspect workflow-regression.txt')
    finally:
        server.should_exit=True;worker.join(timeout=10);transport.close();engine.dispose()
        (out/'results.json').write_text(json.dumps(result,indent=2))
        print(json.dumps(result,indent=2))
if __name__=='__main__':main()
