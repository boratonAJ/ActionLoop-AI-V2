"""Browser workflow test against a running local installation.
Default: ordinary browser navigation and native fetch/cookie handling.
--isolated-transport: only for environments whose browser policy forbids navigation;
uses the SAME built React UI and real loopback HTTP backend through an explicit
Python HTTP transport. This mode does NOT verify browser cookie/CORS enforcement.
No deployment, provider or Docker verification is implied by either mode.
"""
from pathlib import Path
import argparse,base64,json,re,time,sys
import httpx
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parents[1]

def main():
 parser=argparse.ArgumentParser();parser.add_argument('--base-url',default='http://localhost:8080');parser.add_argument('--chromium',default=None);parser.add_argument('--isolated-transport',action='store_true');parser.add_argument('--smoke-only',action='store_true');parser.add_argument('--platform-workspaces',action='store_true');parser.add_argument('--credentials-file',default=str(ROOT/'.local/credentials.json'));args=parser.parse_args()
 credentials=json.loads(Path(args.credentials_file).read_text());out=ROOT/'artifacts';out.mkdir(exist_ok=True)
 checks=[];errors=[];results={'transport':'isolated React rendering + real HTTP bridge' if args.isolated_transport else 'native browser HTTP','checks':checks,'browser_errors':errors,'started_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
 with sync_playwright() as p:
  options={'headless':True}
  if args.chromium:options['executable_path']=args.chromium
  browser=p.chromium.launch(**options);page=browser.new_page(viewport={'width':1600,'height':1050});page.set_default_timeout(12000);page.on('pageerror',lambda e:errors.append(str(e)))
  transport=httpx.Client(base_url=args.base_url,timeout=30)
  try:
   if args.isolated_transport:
    def bridge(a):
     headers=a.get('headers',{});headers['Origin']=args.base_url;r=transport.request(a.get('method','GET'),a['url'],headers=headers,content=a.get('body'))
     return {'status':r.status_code,'body':r.text,'headers':dict(r.headers)}
    page.expose_function('__testTransport',bridge)
    page.set_content('<html><head><title>ActionLoop AI</title></head><body><div id="root"></div></body></html>')
    page.add_style_tag(content=(ROOT/'apps/web/dist/assets/styles.css').read_text())
    page.add_script_tag(content=(ROOT/'apps/web/public/react-runtime.js').read_text())
    page.add_script_tag(content="""window.fetch=async(url,o={})=>{if(o.signal?.aborted)throw new DOMException('Aborted','AbortError');const r=await __testTransport({url:String(url),method:o.method||'GET',headers:o.headers||{},body:o.body});if(o.signal?.aborted)throw new DOMException('Aborted','AbortError');return new Response(r.body,{status:r.status,headers:r.headers})};""")
    code='\n'.join((ROOT/f'apps/web/dist/assets/{f}.js').read_text() for f in ['api','store','charts','platform','agent_support','main']);code=re.sub(r'^import .*?;\s*$','',code,flags=re.M);code=re.sub(r'\bexport (?=(?:function|const|let|class|async))','',code)
    code=code.replace('/assets/favicon.svg','data:image/svg+xml;base64,'+base64.b64encode((ROOT/'apps/web/public/favicon.svg').read_bytes()).decode())
    page.add_script_tag(content='(()=>{'+code+'\nwindow.__testStore={getState,filters,applyAgent};\n})()')
   else:page.goto(args.base_url)
   expect(page.get_by_role('button',name='Open workspace',exact=True)).to_be_visible();checks.append('Branded landing page renders')
   page.screenshot(path=str(out/'landing.png'),full_page=True)
   page.get_by_role('button',name='Open workspace',exact=True).click()
   def login(role):
    page.get_by_label('Email',exact=True).fill(role+'@actionloop.local');page.get_by_label('Password',exact=True).fill(credentials[role+'@actionloop.local']);page.get_by_role('button',name='Enter workspace',exact=True).click();expect(page.get_by_role('navigation',name='Main navigation')).to_be_visible();expect(page.get_by_role('heading',name='Ask ActionLoop',exact=True)).to_be_visible()
   def logout():
    page.get_by_role('button',name='Your account',exact=True).click();page.get_by_role('button',name='Sign out',exact=True).click();expect(page.get_by_label('Email',exact=True)).to_be_visible()
   def nav(label):
    page.get_by_role('navigation',name='Main navigation').get_by_role('button',name=label,exact=True).click()
   login('admin');expect(page.locator('.kpi-card').first).to_be_visible();checks.append('Authenticated dashboard and persistent assistant render')
   page.screenshot(path=str(out/'dashboard.png'),full_page=True)
   for label in ['Teams','Feedback','Analytics','Interventions','Impact & learning','Governance','Dashboard']:
    nav(label);page.wait_for_timeout(450);assert not page.get_by_role('alert').count(),page.get_by_role('alert').all_text_contents();assert not errors,errors
   checks.append('All seven workspaces navigate without React exceptions or API alerts')
   if args.platform_workspaces:
    suffix=str(int(time.time()));trial_title='Browser team trial '+suffix;ledger_title='Browser finance ledger '+suffix
    nav('Impact & learning');page.get_by_role('button',name='Multi-team trials',exact=True).click();page.get_by_label('Trial simulation scenario',exact=True).select_option('null');page.get_by_role('button',name='Load synthetic trial',exact=True).click()
    field=page.get_by_label('Trial protocol and team-period observations (JSON)',exact=True);expect(field).not_to_have_value('');payload=json.loads(field.input_value());payload['title']=trial_title;field.fill(json.dumps(payload));page.get_by_role('button',name='Calculate & save trial',exact=True).click();expect(page.get_by_role('heading',name=trial_title,exact=True)).to_be_visible();checks.append('New trial workspace loads fictional panel, calculates null-effect trial and renders its result')
    logout();login('approver');nav('Impact & learning');page.get_by_role('button',name='Multi-team trials',exact=True).click();record=page.locator('section.panel').filter(has=page.get_by_role('heading',name=trial_title,exact=True));page.once('dialog',lambda d:d.accept('Independent UI review of this synthetic null-effect evaluation.'));record.get_by_role('button',name='Approve reviewed record',exact=True).click();expect(record.get_by_text('reviewed',exact=True)).to_be_visible();checks.append('Separate reviewer approves the submitted multi-team trial through the actual React controls');page.screenshot(path=str(out/'v2-trials.png'),full_page=True)
    logout();login('admin');nav('Impact & learning');page.get_by_role('button',name='Finance reconciliation',exact=True).click();page.get_by_label('Reviewed trial for benefit ledger',exact=True).select_option(label=trial_title);page.get_by_role('button',name='Load synthetic cost ledger',exact=True).click();field=page.get_by_label('Source ledger and reconciliation inputs (JSON)',exact=True);expect(field).not_to_have_value('');payload=json.loads(field.input_value());payload['title']=ledger_title;field.fill(json.dumps(payload));page.get_by_role('button',name='Reconcile & submit ledger',exact=True).click();expect(page.get_by_role('heading',name=ledger_title,exact=True)).to_be_visible()
    logout();login('approver');nav('Impact & learning');page.get_by_role('button',name='Finance reconciliation',exact=True).click();record=page.locator('section.panel').filter(has=page.get_by_role('heading',name=ledger_title,exact=True));page.once('dialog',lambda d:d.accept('Independent UI review of fictional ledger arithmetic only; null effect does not support causal savings.'));record.get_by_role('button',name='Approve reviewed record',exact=True).click();expect(record.get_by_text('reviewed',exact=True)).to_be_visible();checks.append('New finance workspace submits, reconciles and independently reviews the ledger without claiming attribution');page.screenshot(path=str(out/'v2-finance.png'),full_page=True)
    logout();login('admin');nav('Governance');page.get_by_role('button',name='Source systems',exact=True).click();page.get_by_label('Name',exact=True).fill('Browser source '+suffix);page.get_by_role('button',name='Add source connector',exact=True).click();expect(page.get_by_role('button',name='Pull next source page',exact=True)).to_be_visible();page.get_by_role('button',name='Pull next source page',exact=True).click();expect(page.get_by_role('button',name='Publish validated source page',exact=True)).to_be_visible();page.once('dialog',lambda d:d.accept());page.get_by_role('button',name='Publish validated source page',exact=True).click();expect(page.get_by_role('heading',name='Source run · published',exact=True)).to_be_visible();checks.append('Source workspace pulls real HTTP feed, displays validation and explicitly publishes its page');page.screenshot(path=str(out/'v2-source-systems.png'),full_page=True)
    for width,height in [(768,1024),(390,844)]:
     page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(200);assert not page.evaluate('document.documentElement.scrollWidth > innerWidth + 2'),f'Horizontal overflow at {width}px'
    checks.append('New source workspace fits tablet and mobile widths');assert not errors,errors;results['status']='passed';results['check_count']=len(checks);return
   page.get_by_test_id('ask-input').fill('Which team needs attention this quarter, and why?');page.get_by_test_id('send-question').click();expect(page.locator('.assistant-answer').last).to_be_visible();expect(page.get_by_label('Team',exact=True)).to_have_value('org_demo_t000');expect(page.get_by_role('heading',name='Team health & performance',exact=True)).to_be_visible();checks.append('Natural-language attention question filters the dashboard and opens team diagnosis')
   page.screenshot(path=str(out/'assistant.png'),full_page=True)
   page.locator('.assistant-answer').last.get_by_role('button',name='Evidence 1',exact=True).click();expect(page.get_by_role('dialog',name='Source evidence')).to_be_visible();page.get_by_role('button',name='Close dialog',exact=True).click();checks.append('Source evidence opens from the assistant citation')
   page.get_by_test_id('ask-input').fill('What factors are associated with performance?');page.get_by_test_id('send-question').click();expect(page.locator('.clarification-card')).to_be_visible();expect(page.get_by_text('Interpreted question:',exact=False).last).to_be_visible();checks.append('Ambiguous association outcome asks for one confirmed clarification')
   page.get_by_role('button',name='Turnover',exact=True).click();expect(page.locator('.assistant-answer').last).to_be_visible();expect(page.locator('.assistant-answer').last).to_contain_text('turnover');checks.append('Clickable clarification runs the supported turnover association')
   page.get_by_test_id('ask-input').fill('What factors are associated with performance?');page.get_by_test_id('send-question').click();expect(page.locator('.clarification-card')).to_be_visible();page.get_by_label('Reporting quarter',exact=True).select_option('2026-Q2');expect(page.locator('.clarification-card')).not_to_be_visible();checks.append('Pending clarification choices invalidate when reporting context changes')
   if args.isolated_transport:
    stale=page.evaluate("""()=>{const t=window.__testStore,r=t.getState().result; t.filters({period:'2026-Q2'}); const revision=t.getState().context.revision; const applied=t.applyAgent(r);return {applied,period:t.getState().context.period,unchanged:revision===t.getState().context.revision}}""")
    assert stale=={'applied':False,'period':'2026-Q2','unchanged':True};checks.append('Stale assistant output cannot overwrite newer user filters')
   quarter=page.get_by_label('Reporting quarter',exact=True)
   quarter.select_option('2026-Q3')
   ask_input=page.get_by_test_id('ask-input')
   send_question=page.get_by_test_id('send-question')
   answers=page.locator('.assistant-answer')
   answer_count=answers.count()
   clarification=page.get_by_role('group',name='Answer clarification')
   delayed_question='What factors are associated with overall performance?'
   # Hold the real API response at the browser boundary until the UI changes quarter.
   page.evaluate("""() => {
    const originalFetch=window.fetch;
    window.fetch=async (url,options) => {
     if(url!=='/api/v1/agent/ask')return originalFetch(url,options);
     window.fetch=originalFetch;
     const response=await originalFetch(url,options);
     const payload=await response.clone().json();
     return new Promise(resolve => {
      window.heldClarification={period:payload.context.period,type:payload.clarification?.type};
      window.releaseClarification=()=>resolve(response);
     });
    };
   }""")
   ask_input.fill(delayed_question)
   send_question.click()
   page.wait_for_function("() => typeof window.releaseClarification === 'function'")
   assert page.evaluate('window.heldClarification')=={'period':'2026-Q3','type':'association_outcome'}
   working=page.get_by_role('button',name='Cancel request',exact=True)
   expect(working).to_be_visible()
   quarter.select_option('2026-Q2')
   expect(quarter).to_have_value('2026-Q2')
   page.evaluate('() => window.releaseClarification()')
   expect(working).not_to_be_visible()
   expect(clarification).to_have_count(0)
   expect(page.get_by_role('button',name='Turnover',exact=True)).to_have_count(0)
   expect(page.get_by_text(delayed_question,exact=True)).to_have_count(0)
   expect(answers).to_have_count(answer_count)
   expect(quarter).to_have_value('2026-Q2')
   checks.append('A delayed clarification and its answer are discarded after changing the reporting quarter')
   ask_input.fill('What factors are associated with performance?')
   send_question.click()
   expect(clarification).to_be_visible()
   clarification.get_by_role('button',name='Turnover',exact=True).click()
   expect(answers).to_have_count(answer_count+2)
   expect(answers.last).to_contain_text('turnover')
   expect(quarter).to_have_value('2026-Q2')
   checks.append('A new clarification and its chosen analysis work in the new quarter')
   quarter.select_option('2026-Q3')
   if not args.smoke_only:
    title='Browser acceptance pilot '+str(int(time.time()));answers.get_by_role('button',name='Review & create draft',exact=True).last.click();expect(page.get_by_role('dialog',name='Review intervention proposal')).to_be_visible();page.get_by_label('Intervention title',exact=True).fill(title);page.get_by_label('Accountable owner',exact=True).fill('Fictional case owner');page.get_by_role('button',name='Save intervention draft',exact=True).click();expect(page.get_by_role('button',name='Submit for approval',exact=True)).to_be_visible();checks.append('Editable evidence-linked proposal persists as an unapproved draft')
    page.get_by_label('Task title',exact=True).fill('Confirm fictional workload pilot delivery');page.get_by_label('Task owner',exact=True).fill('Fictional case owner');page.get_by_role('button',name='Add execution task',exact=True).click();expect(page.get_by_text('Confirm fictional workload pilot delivery',exact=True)).to_be_visible()
    def decide(label):
     page.get_by_label('Decision reason',exact=True).fill('Recorded for an explicitly fictional browser acceptance replay.');page.get_by_role('button',name=label,exact=True).click()
    decide('Submit for approval');expect(page.get_by_role('button',name='Begin review',exact=True)).to_be_visible()
    # Admin is proposer: server must prohibit self-review despite reviewer privileges.
    decide('Begin review');expect(page.locator('.toast')).to_contain_text('Independent review required');checks.append('Backend rejects proposer self-review through the browser')
    logout();login('approver');nav('Interventions');page.get_by_label('Find an intervention',exact=True).fill(title);page.locator('.record').filter(has_text=title).click();expect(page.get_by_role('button',name='Begin review',exact=True)).to_be_visible();decide('Begin review');expect(page.get_by_role('button',name='Approve proposal',exact=True)).to_be_visible();decide('Approve proposal');expect(page.locator('.toast')).to_contain_text('Approved');checks.append('A separate authorized account reviews and approves the same versioned proposal')
    logout();login('admin');nav('Interventions');page.get_by_label('Find an intervention',exact=True).fill(title);page.locator('.record').filter(has_text=title).click();expect(page.get_by_role('button',name='Activate intervention',exact=True)).to_be_visible();decide('Activate intervention');expect(page.get_by_role('button',name='Confirm done',exact=True)).to_be_visible()
    page.once('dialog',lambda dialog:dialog.accept('Confirmed fictional execution for the browser acceptance test.'));page.get_by_role('button',name='Confirm done',exact=True).click();expect(page.get_by_role('button',name='Reopen',exact=True)).to_be_visible()
    page.get_by_label('Progress note',exact=True).fill('Fictional pilot delivered; this is not organizational execution evidence.');page.get_by_label('Fidelity at this check-in (%)',exact=True).fill('85');page.get_by_role('button',name='Record check-in',exact=True).click();expect(page.locator('.toast')).to_contain_text('Progress check-in recorded')
    page.get_by_label('Implementation fidelity (%)',exact=True).fill('85');page.get_by_label('Completion evidence',exact=True).fill('The defined tasks were confirmed in this fictional replay; no real employees or intervention were involved.');decide('Confirm completed');expect(page.get_by_role('button',name='Run planned evaluation',exact=True)).to_be_visible();checks.append('Task confirmation, fidelity check-in and completion evidence are recorded before evaluation')
    page.get_by_role('button',name='Run planned evaluation',exact=True).click();expect(page.get_by_label('Choose an evaluated intervention',exact=True)).to_be_visible();option=page.get_by_label('Choose an evaluated intervention',exact=True).locator('option').filter(has_text=title).first;page.get_by_label('Choose an evaluated intervention',exact=True).select_option(value=option.get_attribute('value'));expect(page.get_by_text('Not defensible with one treated team.',exact=False)).to_be_visible();checks.append('Evaluation uses persisted baseline/follow-up data and discloses attribution limits')
    lesson='Browser-reviewed learning '+title+': recorded implementation fidelity and an observed descriptive estimate; causal attribution remains unproven.';page.get_by_label('What was implemented, what changed, and what remains uncertain?',exact=True).fill(lesson);page.get_by_role('button',name='Submit lesson for review',exact=True).click();expect(page.get_by_text(lesson,exact=True)).to_be_visible()
    logout();login('approver');nav('Impact & learning');page.get_by_role('button',name='Reviewed learning',exact=True).click();record=page.locator('.lesson').filter(has_text=lesson);expect(record).to_be_visible();page.once('dialog',lambda dialog:dialog.accept('Reviewed the synthetic limitation and source evaluation; no organizational validation implied.'));record.get_by_role('button',name='Approve lesson',exact=True).click();expect(record.locator('.badge')).to_have_text('Approved');checks.append('A separate reviewer approves the evaluation-linked lesson for governed reuse')
    page.screenshot(path=str(out/'reviewed-learning.png'),full_page=True)
   # Responsive checks on the actual mounted UI, not a mock HTML reconstruction.
   for width,height in [(768,1024),(390,844)]:
    page.set_viewport_size({'width':width,'height':height});page.wait_for_timeout(200);overflow=page.evaluate('document.documentElement.scrollWidth > innerWidth + 2');assert not overflow,f'Horizontal overflow at {width}px'
   checks.append('Tablet and mobile layouts have no document-level horizontal overflow')
   page.screenshot(path=str(out/'mobile.png'),full_page=True)
   assert not errors,errors;results['status']='passed';results['check_count']=len(checks)
  except Exception as e:
   results['status']='failed';results['failure']=str(e);page.screenshot(path=str(out/'browser-failure.png'),full_page=True);raise
  finally:
   (out/('platform-browser-results.json' if args.platform_workspaces else 'browser-results.json')).write_text(json.dumps(results,indent=2));transport.close();browser.close();print(json.dumps(results,indent=2),flush=True)
if __name__=='__main__':main()
