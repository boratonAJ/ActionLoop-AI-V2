/* Actual compiled React controls + real FastAPI TestClient over pipes.
 * This is functional DOM coverage, not native-browser, CSS, cookie, or CORS acceptance.
 * All mail remains local console simulation. */
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawn} = require('node:child_process');
const readline = require('node:readline');
const assert = require('node:assert/strict');
const {JSDOM, VirtualConsole} = require('jsdom');
const ROOT = path.resolve(__dirname, '../..');
const OUT = process.env.ACTIONLOOP_TEST_OUTPUT
  ? path.resolve(process.env.ACTIONLOOP_TEST_OUTPUT)
  : fs.mkdtempSync(path.join(os.tmpdir(), 'actionloop-reporting-results-'));
fs.mkdirSync(OUT, {recursive:true});
process.env.TZ = 'UTC'; // Keep datetime-local fixture input deterministic across hosts.
let credentials;
const child = spawn(process.env.ACTIONLOOP_TEST_PYTHON || 'python3',
  ['-u', path.join(__dirname, 'reporting_test_bridge.py')], {stdio:['pipe','pipe','pipe']});
const pending = new Map(); let nextId=0; let bridgeFailure=null;
child.stderr.on('data',()=>{}); // Do not persist Python diagnostics or generated account material.
function rejectPending(error){bridgeFailure=error;for(const item of pending.values()){clearTimeout(item.timer);item.reject(error)}pending.clear()}
child.on('error',()=>rejectPending(new Error('Cannot start the API test interpreter. Set ACTIONLOOP_TEST_PYTHON to the API virtual environment Python.')));
readline.createInterface({input:child.stdout}).on('line',line=>{
  let value;try {value=JSON.parse(line)}catch {return;}
  const item=pending.get(value.id);
  if(item){pending.delete(value.id);clearTimeout(item.timer);value.error?item.reject(new Error(value.error)):item.resolve(value.result)}
});
child.on('exit',code=>rejectPending(new Error('Test API bridge exited ('+code+'). Check the API requirements and migration files.')));
function bridge(message){return new Promise((resolve,reject)=>{
  if(bridgeFailure){reject(bridgeFailure);return;}
  const id=++nextId;
  const timer=setTimeout(()=>{pending.delete(id);reject(new Error('Isolated API test request timed out.'))},45000);
  pending.set(id,{resolve,reject,timer});
  child.stdin.write(JSON.stringify({id,...message})+'\n');
})}
const errors=[],calls=[],payloads=[],checks=[];
const virtualConsole=new VirtualConsole();virtualConsole.on('jsdomError',e=>errors.push(e.message));
let confirmations=[];
const dom=new JSDOM('<!doctype html><html><head><title>ActionLoop AI</title></head><body><div id="root"></div></body></html>', {url:'http://127.0.0.1:8096/',runScripts:'outside-only',pretendToBeVisual:true,virtualConsole});
const w=dom.window,d=w.document;
w.structuredClone=structuredClone;
w.ResizeObserver=class {observe(){}unobserve(){}disconnect(){}};
w.matchMedia=()=>({matches:true,addEventListener(){},removeEventListener(){},addListener(){},removeListener(){}});
w.HTMLElement.prototype.scrollIntoView=function(){};
w.confirm=text=>{confirmations.push(text);return true};w.prompt=()=>null;
w.fetch=async(url,options={})=>{
  if(options.signal?.aborted)throw new w.DOMException('Aborted','AbortError');
  const r=await bridge({request:{url:String(url),method:options.method||'GET',headers:options.headers||{},body:options.body}});
  calls.push({method:options.method||'GET',path:String(url).split('?')[0],status:r.status});
  let body;try{body=JSON.parse(r.body)}catch{body=r.body}
  payloads.push({url:String(url),method:options.method||'GET',status:r.status,body});
  if(options.signal?.aborted)throw new w.DOMException('Aborted','AbortError');
  return new Response(r.body,{status:r.status,headers:r.headers});
};
w.eval(fs.readFileSync(ROOT+'/apps/web/dist/assets/react-runtime.js','utf8'));
const modules=['api','store','charts','platform','agent_support','onboarding','reporting','growth','main'];
let code=modules.map(name=>fs.readFileSync(ROOT+'/apps/web/dist/assets/'+name+'.js','utf8')).join('\n');
code=code.replace(/^import .*?;\s*$/gm,'').replace(/\bexport (?=(?:function|const|let|class|async))/g,'');
w.eval('(()=>{'+code+'\n})()');
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function waitFor(fn,label,timeout=20000){const start=Date.now();while(Date.now()-start<timeout){const result=fn();if(result)return result;await delay(30)}throw new Error('Timed out: '+label+'; alerts='+[...d.querySelectorAll('[role=alert]')].map(e=>e.textContent).join('; '));}
function button(text,scope=d){return [...scope.querySelectorAll('button')].find(e=>e.textContent.trim()===text)}
async function click(text,scope=d){const el=await waitFor(()=>button(text,scope), 'button '+text);assert(!el.disabled,'Button disabled: '+text);el.click();await delay(40);}
function field(label){return [...d.querySelectorAll('label')].find(e=>e.textContent.trim().startsWith(label))?.querySelector('input,select,textarea')}
function fill(el,value){assert(el,'Required field exists');const proto=el.tagName==='TEXTAREA'?w.HTMLTextAreaElement.prototype:el.tagName==='SELECT'?w.HTMLSelectElement.prototype:w.HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(el,value);el.dispatchEvent(new w.Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}));}
async function type(label,value){const el=await waitFor(()=>field(label),'field '+label);fill(el,value);await delay(40)}
async function login(role){await type('Email',role+'@actionloop.local');await type('Password',credentials[role+'@actionloop.local']);await click('Enter workspace');await waitFor(()=>d.querySelector('nav[aria-label="Main navigation"]'),'workspace login '+role);await delay(150);}
async function logout(){d.querySelector('button[aria-label="Your account"]').click();await click('Sign out');await waitFor(()=>field('Password'),'logged out');}
async function nav(label){await click(label,d.querySelector('nav[aria-label="Main navigation"]'));}
const latest=(method,url)=>payloads.findLast(x=>x.method===method&&x.url.includes(url)&&x.status<300)?.body;
async function reporting(){await nav('Reporting');await waitFor(()=>d.querySelector('[data-testid="reporting-workspace"]'),'reporting workspace');await type('Team','org_demo_t000');await waitFor(()=>latest('GET','/reporting/recipients?')?.items.some(p=>p.id==='usr_manager'),'scoped manager recipient');await delay(200)}
async function openReport(subject){await click('Reports & review');await waitFor(()=>[...d.querySelectorAll('.report-list-item')].some(e=>e.textContent.includes(subject)),'report list');[...d.querySelectorAll('.report-list-item')].find(e=>e.textContent.includes(subject)).click();await waitFor(()=>d.querySelector('[data-testid="report-detail"] h3')?.textContent===subject,'report review');await delay(100);}
async function recipient(){const label=await waitFor(()=>[...d.querySelectorAll('.report-recipient')].find(el=>el.textContent.includes('manager@actionloop.local')),'authorized manager checkbox');label.querySelector('input').click();await delay(40);}
const result={transport:'Compiled React in jsdom + real FastAPI TestClient over local pipes',native_browser:'not exercised by this DOM harness',limitations:['No native browser rendering, responsive layout, cookie, CORS or CSP acceptance is claimed.','No external provider or real email delivery is used.'],checks,browser_errors:errors};
async function main(){
 credentials=await bridge({command:'credentials'});
 await waitFor(()=>button('Open workspace'),'landing');await click('Open workspace');await login('admin');await reporting();
 assert(d.querySelector('.report-trust-strip').textContent.includes('Preview delivery mode'));
 const baseline=JSON.parse(JSON.stringify(latest('GET','/reporting/overview?')));
 checks.push('Original workspace login, scoped Reporting navigation and independent communication/action/outcome overview render with real server data');
 await click('Email settings');await waitFor(()=>d.querySelector('.report-configuration-guide'),'redacted server email configuration');assert(d.body.textContent.includes('config/email.env'));assert(d.body.textContent.includes('Twilio SendGrid'));assert(d.body.textContent.includes('Amazon SES'));assert(d.body.textContent.includes('Company SMTP'));checks.push('Separate email settings UI shows three provider alternatives and console-only mode');
 await click('+ Create report');await recipient();await type('Manager’s context or requested response','Review fictional workload coverage and record the agreed next action.');await click('Create draft & preview');await waitFor(()=>d.querySelector('[data-testid="report-detail"]'),'created report preview');
 let detail=latest('POST','/reporting/reports');let report=detail.report;const reportId=report.id;
 assert.equal(report.status,'draft');assert.equal(detail.permissions.approve,false);assert.equal(d.querySelector('[data-testid="approve-report"]'),null);assert(d.querySelector('.report-preview pre').textContent.includes('2026-Q3'));
 checks.push('Actual report builder persists selected authorized recipient, manager context and frozen evidence; author cannot approve the draft');
 const frozen=JSON.stringify(detail.snapshot);const subject='DOM acceptance manager briefing '+Date.now();
 await click('Edit subject & manager’s note');await type('Email subject',subject);await type('Manager’s note','Fictional follow-up: discuss coverage, assign an owner, and record evidence.');await click('Save draft changes');await waitFor(()=>d.querySelector('.report-detail h3')?.textContent===subject,'saved edited draft');detail=latest('PATCH','/reporting/reports/'+reportId);assert.equal(JSON.stringify(detail.snapshot),frozen);report=detail.report;
 checks.push('Draft editor changes subject and note while retaining original evidence snapshot');
 await click('Open supporting evidence');const evidenceDialog=await waitFor(()=>d.querySelector('[role=dialog]'),'supporting evidence dialog');
 const savedEvidence=latest('GET','/evidence/');assert.equal(savedEvidence.metric,'management_report');assert.equal(savedEvidence.value.schema_version,'management-report-v2');assert(savedEvidence.value.growth?.measures?.length,'Native growth measures are frozen in the versioned report');
 const snapshotSection=evidenceDialog.querySelector('[data-testid="saved-evidence"]');assert(snapshotSection,'Saved evidence and provenance are inspectable');snapshotSection.querySelector('summary').click();assert(snapshotSection.open);
 assert.deepEqual(JSON.parse(evidenceDialog.querySelector('[data-testid="saved-evidence-payload"]').textContent),savedEvidence.value);
 assert.equal(evidenceDialog.querySelector('[data-testid="saved-evidence-fingerprint"]').textContent,savedEvidence.dataset_fingerprint);assert(/^[a-f0-9]{64}$/.test(savedEvidence.dataset_fingerprint));
 assert(!evidenceDialog.textContent.includes('The original finding is unavailable'));d.querySelector('button[aria-label="Close dialog"]').click();await delay(50);
 checks.push('Report evidence drawer exposes the exact authorized stored snapshot and its SHA-256 fingerprint, preserving provenance inspection');
 await logout();await login('approver');await reporting();await openReport(subject);await type('Review / delivery decision note','Independently reviewed fictional evidence and the authorized manager recipient.');await waitFor(()=>d.querySelector('[data-testid="approve-report"]'),'reviewer approval control');await click('Approve this version');await waitFor(()=>d.querySelector('.report-detail-head .report-status')?.textContent==='Approved','independent approval');assert.equal(latest('POST','/approve').report.reviewer_id,'usr_approver');checks.push('A separate reviewer approves the exact edited report through the actual React action');
 await logout();await login('admin');await reporting();await openReport(subject);await type('Review / delivery decision note','Queue approved fictional report in local console preview mode only.');await click('Queue delivery preview');await waitFor(()=>d.querySelector('.report-detail-head .report-status')?.textContent==='Queued','queue action');assert(confirmations.at(-1).includes('manager@actionloop.local'));const tick=await bridge({command:'tick'});assert.equal(tick.deliveries,1);await waitFor(()=>d.querySelector('.report-delivery-ledger')?.textContent.includes('Simulated'),'simulated outbox result',16000);assert(!d.querySelector('.report-delivery-ledger').textContent.includes('Delivered'));checks.push('Coordinator confirms exact recipients, queues approved report and sees console-simulated delivery after real worker tick');
 await click('Schedules & triggers');await click('+ Add schedule');const scheduleName='DOM weekly follow-up '+Date.now();await type('Schedule name',scheduleName);await type('Schedule time zone','America/New_York');await type('First eligible run',new Date(Date.now()-120000).toISOString().slice(0,16));await recipient();await click('Create draft schedule');await waitFor(()=>d.querySelector('.report-schedule-list')?.textContent.includes(scheduleName),'schedule created');let schedule=latest('POST','/reporting/schedules');assert.equal(schedule.period_strategy,'latest');assert.equal(schedule.cadence,'weekly');await click('Pause');await waitFor(()=>button('Resume'),'paused schedule');await click('Resume');await waitFor(()=>button('Pause'),'resumed schedule');const scheduleTick=await bridge({command:'tick'});assert.equal(scheduleTick.drafts,1);assert.equal(scheduleTick.deliveries,0);checks.push('Schedule controls persist latest-published-quarter weekly preparation, pause/resume, and worker generates only an unapproved draft');
 await logout();const link=(await bridge({command:'link',report_id:reportId})).url;w.history.replaceState({},'',link);await login('manager');await waitFor(()=>d.querySelector('.report-detail h3')?.textContent===subject,'authenticated manager deep link');assert(!w.location.search.includes('report_token'));detail=latest('GET','/reporting/reports/'+reportId);assert.equal(detail.acknowledgments.length,0);assert(!payloads.some(x=>x.method==='POST'&&x.url.includes('/acknowledge')));checks.push('Manager authenticates independently before the signed deep link resolves; opening the link does not acknowledge or mutate the report');
 await type('Response or follow-up context','Reviewed. I will log the agreed work in the intervention workspace.');await click('I have reviewed this report');await waitFor(()=>d.querySelector('[data-testid="acknowledge-report"]')===null,'explicit acknowledgement');detail=latest('POST','/acknowledge');assert.equal(detail.acknowledgments.length,1);assert.equal(detail.acknowledgments[0].recipient_id,'usr_manager');await click('Accountability');await type('Team','org_demo_t000');await waitFor(()=>{const last=payloads.findLast(x=>x.method==='GET'&&x.url.includes('/reporting/overview?')&&x.status===200);return last?.url.includes('team_ids=org_demo_t000')&&last?.body.communication.acknowledged===1},'updated scoped acknowledgment KPI');const after=latest('GET','/reporting/overview?');assert.deepEqual(after.actions,baseline.actions);assert.deepEqual(after.outcomes,baseline.outcomes);assert(d.querySelector('.report-kpis').textContent.includes('Recipient acknowledgments'));checks.push('Explicit manager acknowledgment updates only communication evidence; action completion and outcome counts remain unchanged');
 await click('Reports & review');await openReport(subject);const timeline=d.querySelector('.report-timeline').textContent;assert(timeline.includes('Approved')&&timeline.includes('Queued')&&timeline.includes('Acknowledged'));checks.push('Delivery evidence, immutable snapshot inspection and chronological audit events render for the authorized manager');
 await nav('Dashboard');fill(d.querySelector('[data-testid=ask-input]'),'Which managers acknowledged their reports and which actions are overdue?');await delay(50);d.querySelector('[data-testid=send-question]').click();await waitFor(()=>d.querySelector('[data-testid=reporting-workspace]'),'assistant accountability navigation');await waitFor(()=>d.querySelector('.assistant-answer'),'evidence-linked assistant response');assert(d.querySelector('.assistant-answer').textContent.toLowerCase().includes('acknowledg'));checks.push('Embedded assistant answers accountability question from current records and opens the Reporting workspace without sending messages');
 assert.deepEqual(errors,[]);assert(!calls.some(c=>c.status>=500));result.status='passed';result.check_count=checks.length;
}
main().catch(error=>{
 result.status='failed';result.failure=error.stack;result.last_requests=calls.slice(-15);process.exitCode=1;
}).finally(()=>{
 const filename=path.join(OUT,'reporting-dom-results.json');
 fs.writeFileSync(filename,JSON.stringify(result,null,2)+'\n');
 console.log(JSON.stringify(result,null,2));console.log('Result JSON: '+filename);
 dom.window.close();child.stdin.end();
 // EOF allows the bridge to close its database and remove its temporary directory.
 const guard=setTimeout(()=>{child.kill();process.exit(process.exitCode||0)},5000);
 child.once('exit',()=>{clearTimeout(guard);process.exit(process.exitCode||0)});
});
