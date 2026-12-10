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
  : fs.mkdtempSync(path.join(os.tmpdir(), 'actionloop-final-results-'));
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
w.matchMedia=query=>({matches:query.includes('prefers-reduced-motion'),addEventListener(){},removeEventListener(){},addListener(){},removeListener(){}});
w.HTMLElement.prototype.scrollIntoView=function(){};
w.confirm=text=>{confirmations.push(text);return true};w.prompt=()=> 'Independently checked the fictional execution and evidence limits.';
w.fetch=async(url,options={})=>{
  if(options.signal?.aborted)throw new w.DOMException('Aborted','AbortError');
  const request={url:String(url),method:options.method||'GET',headers:options.headers||{}};
  if(options.body instanceof w.FormData){
    request.multipart={fields:[],files:[]};
    for(const [name,value] of options.body.entries()){
      if(typeof value==='string')request.multipart.fields.push([name,value]);
      else {
        const bytes=await new Promise((resolve,reject)=>{const reader=new w.FileReader();reader.onload=()=>resolve(Buffer.from(reader.result));reader.onerror=reject;reader.readAsArrayBuffer(value)});
        request.multipart.files.push({name,filename:value.name,type:value.type||'application/octet-stream',base64:bytes.toString('base64')});
      }
    }
  }else request.body=options.body;
  const r=await bridge({request});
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
w.eval('(()=>{'+code+'\nwindow.__releaseTestStore={getState,filters,applyAgent};})()');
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
const result={transport:'Compiled React in jsdom + real FastAPI TestClient over local pipes',
 native_browser:'Not exercised: native browser binary unavailable in verification environment',
 limitations:['Functional DOM/API evidence only; no browser layout, native cookie, CORS or CSP acceptance.','Synthetic data only; live AI, external models and real email are disabled.'],checks,browser_errors:errors};
async function summary(text,scope=d){const el=await waitFor(()=>[...scope.querySelectorAll('summary')].find(e=>e.textContent.trim().startsWith(text)),'summary '+text);el.click();await delay(50)}
async function waitRecord(title){await type('Find an intervention',title);const el=await waitFor(()=>[...d.querySelectorAll('.record')].find(e=>e.textContent.includes(title)),'intervention '+title);el.click();await waitFor(()=>[...d.querySelectorAll('.panel h2')].some(e=>e.textContent===title),'selected intervention');await delay(100)}
async function decide(label){await type('Decision reason','Reviewed fictional evidence, operational constraints and the stated attribution limitations.');await click(label);await delay(150)}
async function ask(question){const count=payloads.filter(p=>p.method==='POST'&&p.url==='/api/v1/agent/ask').length;fill(d.querySelector('[data-testid=ask-input]'),question);await delay(50);d.querySelector('[data-testid=send-question]').click();await waitFor(()=>payloads.filter(p=>p.method==='POST'&&p.url==='/api/v1/agent/ask').length>count,'assistant response',30000);await waitFor(()=>d.querySelector('.conversation .assistant-answer'),'current answer');await delay(100);return latest('POST','/agent/ask')}
function saveDomSnapshot(name){
 const clone=d.body.cloneNode(true),originals=[...d.body.querySelectorAll('input,textarea,select')],copies=[...clone.querySelectorAll('input,textarea,select')];
 originals.forEach((element,index)=>{const copy=copies[index];if(!copy)return;if(element.tagName==='TEXTAREA')copy.textContent=element.value;else if(element.tagName==='SELECT')[...copy.options].forEach((option,i)=>{option.toggleAttribute('selected',element.options[i].selected)});else if(element.type==='password')copy.setAttribute('value','');else{copy.setAttribute('value',element.value);copy.toggleAttribute('checked',element.checked)}});
 clone.querySelectorAll('script').forEach(element=>element.remove());
 const css=fs.readFileSync(ROOT+'/apps/web/dist/assets/styles.css','utf8');
 const banner='<aside style="background:#132f3a;color:#fff;padding:12px 20px;font:14px system-ui;position:relative;z-index:99999">ActionLoop AI 2.2.0 · Static capture of compiled React after a real API interaction. Synthetic demonstration. Open the application for working controls. Native browser rendering was not verified.</aside>';
 const html='<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>'+name+' | ActionLoop AI feature tour</title><style>'+css+'</style></head><body>'+banner+clone.innerHTML+'</body></html>';
 fs.writeFileSync(path.join(OUT,name+'.html'),html);(result.dom_snapshots??=[]).push(name+'.html');
}
async function main(){
 credentials=await bridge({command:'credentials'});
 await waitFor(()=>button('Open workspace'),'landing');assert(d.body.textContent.includes('Intelligent Insights.'));
 assert(d.querySelector('[aria-label="Ask ActionLoop interactive demo"]'));
 await click('Open workspace');await login('admin');await waitFor(()=>d.querySelector('.kpi-card'),'dashboard metrics');
 checks.push('Established landing branding and interactive preview lead to authenticated live-data dashboard');
 for(const label of ['Teams','Feedback','Analytics','Interventions','Impact & learning','Reporting','Governance','Dashboard']){await nav(label);await delay(160);assert.equal(d.querySelectorAll('[role=alert]').length,0,'No alert in '+label);saveDomSnapshot('workspace-'+label.toLowerCase().replace(/[^a-z0-9]+/g,'-'))}
 checks.push('All eight original workspaces including management reporting remain navigable without React exceptions or API errors');
 await click('Full width');assert.equal(d.querySelector('.workspace').dataset.layout,'assistant');await click('Split view');await click('Hide');assert.equal(d.querySelector('#workspace-assistant').hidden,true);await click('Show assistant');assert.equal(d.querySelector('#workspace-assistant').hidden,false);
 checks.push('Incoming assistant full-width, split-view, hide and show controls preserve the active workspace');
 let answer=await ask('Which team needs attention this quarter, and why?');
 assert.equal(answer.intent,'attention');assert.equal(field('Team').value,'org_demo_t000');assert(answer.analytical_evidence);assert(answer.action_basis.options.length>=2);
 let card=d.querySelector('.conversation .assistant-answer');assert(card.querySelector('.analytical-evidence'));assert(card.querySelectorAll('.guidance-passage').length>0);
 const evidenceButton=[...card.querySelectorAll('button')].find(e=>e.textContent.trim().startsWith('View evidence'));evidenceButton.click();await waitFor(()=>d.querySelector('.calculated-source'),'readable evidence');assert(d.querySelector('.calculated-source').textContent.includes('How the result was calculated'));d.querySelector('button[aria-label="Close dialog"]').click();await delay(50);
 await summary('Why this answer?',card);await click('Open approved document',card);await waitFor(()=>d.querySelector('.knowledge-document'),'approved knowledge document');assert(d.querySelector('.knowledge-document').textContent.includes('Version'));d.querySelector('button[aria-label="Close dialog"]').click();
 checks.push('Attention diagnosis uses real authorized calculations, transparent retrieval, source versions, readable evidence and multiple action options');
 await summary('Verify & save insight',card);await type('Verification note','Checked the released team coverage, quarter comparison and uncertainty in the linked evidence.');await click('Save verified insight');await waitFor(()=>card.textContent.includes('Verified insight saved'),'verified insight');const insight=latest('POST','/insights');assert(insight.id&&insight.finding.classification==='synthetic');
 const title='Merged release lifecycle '+Date.now();await click('Review & create draft',card);await waitFor(()=>d.querySelector('[role=dialog]'),'proposal editor');await type('Intervention title',title);await type('Accountable owner','Fictional pilot coordinator');await click('Save intervention draft');await waitFor(()=>button('Submit for approval'),'saved draft');const proposal=latest('POST','/interventions');const iid=proposal.id;assert.equal(proposal.insight_id,insight.id);assert(proposal.review_date&&proposal.safeguards);
 checks.push('Verified finding persists separately, then links to an editable intervention with review date, safeguards, costs and evaluation plan');
 await type('Task title','Confirm fictional workload pilot delivery');await type('Task owner','Fictional pilot coordinator');await click('Add execution task');await waitFor(()=>d.body.textContent.includes('Confirm fictional workload pilot delivery'),'task assignment');await decide('Submit for approval');
 await waitFor(()=>d.body.textContent.includes('Awaiting independent review')||d.body.textContent.includes('Submitted'),'submitted handoff');await decide('Begin review');await waitFor(()=>d.querySelector('.toast')?.textContent.includes('Independent review required'),'server self-review rejection');assert.equal(payloads.findLast(p=>p.method==='POST'&&p.url.endsWith('/transition')).status,403);
 await logout();await login('approver');await nav('Interventions');await waitRecord(title);await decide('Begin review');await waitFor(()=>button('Approve proposal'),'review state');await decide('Approve proposal');await waitFor(()=>d.body.textContent.includes('Approved'),'approved proposal');
 checks.push('Separate account reviews and approves the versioned proposal; author self-review is rejected by the server');
 await logout();await login('admin');await nav('Interventions');await waitRecord(title);await decide('Activate intervention');await waitFor(()=>button('Confirm done'),'active tasks');await click('Confirm done');await waitFor(()=>button('Reopen'),'completed task');
 await type('Progress note','Fictional pilot delivered with recorded task confirmation and remaining uncertainty.');await type('Fidelity at this check-in (%)','85');await click('Record check-in');await waitFor(()=>d.querySelector('.toast')?.textContent.includes('Progress check-in recorded'),'progress recorded');
 await summary('Record a concurrent event');await type('What changed during the evaluation window?','Fictional staffing change occurred alongside the pilot and may affect the observed outcome.');await click('Save concurrent event');await waitFor(()=>d.querySelector('.toast')?.textContent.includes('Concurrent event recorded'),'concurrent event');
 await type('Implementation fidelity (%)','85');await type('Completion evidence','All defined tasks were confirmed in this synthetic historical replay; no real employee intervention occurred.');await decide('Confirm completed');await waitFor(()=>button('Run planned evaluation'),'completed intervention');
 checks.push('Approved activation, task confirmation, fidelity check-in, concurrent event and completion evidence remain distinct recorded steps');
 await click('Run planned evaluation');await waitFor(()=>field('Choose an evaluated intervention'),'evaluation UI');await waitFor(()=>latest('POST','/evaluate'),'evaluation response');const evaluation=latest('POST','/evaluate');assert.equal(evaluation.result.status,'calculated');assert.equal(evaluation.result.validated_attributable_impact,false);assert(evaluation.result.concurrent_events.length);assert(d.body.textContent.includes('Sample coverage'));assert(d.body.textContent.includes('Not defensible with one treated team.'));
 saveDomSnapshot('evaluation-record');
 const lesson='Merged release learning '+Date.now()+': fictional delivery was recorded at 85 percent fidelity; observed changes remain descriptive and causality is unproven.';
 await type('What was implemented, what changed, and what remains uncertain?',lesson);await click('Submit lesson for review');await waitFor(()=>[...d.querySelectorAll('.lesson')].some(e=>e.textContent.includes(lesson)),'lesson draft');
 checks.push('Evaluation renders baseline/follow-up coverage, concurrent events and attribution limits, then persists an evaluation-linked learning draft');
 await logout();await login('approver');await nav('Impact & learning');await click('Reviewed learning');const lessonRow=await waitFor(()=>[...d.querySelectorAll('.lesson')].find(e=>e.textContent.includes(lesson)),'independent lesson');await click('Approve lesson',lessonRow);await waitFor(()=>lessonRow.textContent.includes('Approved')||[...d.querySelectorAll('.lesson')].some(e=>e.textContent.includes(lesson)&&e.textContent.includes('Approved')),'lesson approval');
 await nav('Interventions');await waitRecord(title);await type('Final disposition','adapt');await decide('Record final disposition');await waitFor(()=>d.querySelector('.action-timeline')?.textContent.includes('Disposition: Adapt'),'closed timeline');const closed=latest('POST','/transition');assert.equal(closed.status,'closed');assert(d.querySelector('.action-timeline').textContent.includes('Evidence verified'));
 saveDomSnapshot('closed-intervention-timeline');
 checks.push('Independent lesson approval and final adapt disposition complete the linked observe-to-learn lifecycle with preserved timeline');
 await logout();await login('admin');await nav('Governance');await click('Data quality & ingestion');await type('Quarter (YYYY-Qn)','2034-Q3');await click('Register period');await waitFor(()=>latest('POST','/admin/periods'),'registered reporting quarter');await click('Dataset onboarding');await waitFor(()=>d.querySelector('.onboarding'),'onboarding workspace');
 answer=await ask('What file formats can I upload?');assert.equal(answer.intent,'onboarding');assert(d.querySelector('.conversation').textContent.includes('Dataset guidance'));
 const filename='merged-release-synthetic.csv';const csv=fs.readFileSync(ROOT+'/apps/web/public/actionloop-sample.csv','utf8');const fileInput=field('Stage a dataset');Object.defineProperty(fileInput,'files',{configurable:true,value:[new w.File([csv],filename,{type:'text/csv'})]});fileInput.dispatchEvent(new w.Event('change',{bubbles:true}));
 await waitFor(()=>d.querySelector('.onboarding-review'),'staged dataset');let batch=latest('POST','/data/onboarding');assert.equal(batch.status,'uploaded');assert.equal(batch.source.row_count,3);
 const checksToConfirm=[...d.querySelectorAll('.onboarding-check input')];assert.equal(checksToConfirm.length,2);checksToConfirm[0].click();await delay(50);checksToConfirm[1].click();await delay(50);await click('Validate and preview');await waitFor(()=>latest('POST','/validate')?.status==='validated','validated mapping');batch=latest('POST','/validate');assert.equal(batch.report.released_rows,3);assert(!button('Approve and publish'));
 saveDomSnapshot('reviewed-dataset-onboarding');
 checks.push('Dataset CSV stages through actual multipart upload, confirms mapping and privacy declarations, validates three rows, and blocks self-publication');
 await logout();await login('approver');await nav('Governance');await click('Dataset onboarding');await waitFor(()=>[...(field('Open a staged dataset')?.options??[])].some(option=>option.value===batch.id),'reviewable dataset option');await type('Open a staged dataset',batch.id);await waitFor(()=>button('Approve and publish'),'independent dataset review');await type('Review rationale','Independently checked the fictional mapped aggregates and contributor thresholds.');await click('Approve and publish');await waitFor(()=>d.querySelector('.onboarding')?.textContent.includes('Approved aggregates are available'),'published dataset');
 await nav('Dashboard');await waitFor(()=>[...field('Reporting quarter').options].some(o=>o.value==='2034-Q3'),'new reporting quarter');await type('Reporting quarter','2034-Q3');await waitFor(()=>latest('GET','/dashboard?')?.period==='2034-Q3','new quarter dashboard');const uploadedDashboard=latest('GET','/dashboard?');assert.equal(uploadedDashboard.teams.length,3);assert.equal(uploadedDashboard.empty,false);await type('Reporting quarter','2026-Q3');await waitFor(()=>latest('GET','/dashboard?')?.period==='2026-Q3','retained historic dashboard');assert(latest('GET','/dashboard?').teams.length>3);
 checks.push('Independent publication exposes the new quarter and three team aggregates while preserving historical dashboard records');
 await logout();await login('admin');await nav('Dashboard');answer=await ask('How has engagement changed?');const stale=w.__releaseTestStore.getState().result;w.__releaseTestStore.filters({period:'2026-Q2'});assert.equal(w.__releaseTestStore.applyAgent(stale),false);assert.equal(w.__releaseTestStore.getState().context.period,'2026-Q2');
 checks.push('Stale assistant result cannot overwrite newer user-selected filters after the interface merge');
 assert.deepEqual(errors,[]);assert(!calls.some(c=>c.status>=500));result.status='passed';result.check_count=checks.length;
}
main().catch(error=>{
 result.status='failed';result.failure=error.stack;result.last_requests=calls.slice(-15);process.exitCode=1;
}).finally(()=>{
 const filename=path.join(OUT,'final-release-dom-results.json');
 fs.writeFileSync(filename,JSON.stringify(result,null,2)+'\n');
 console.log(JSON.stringify(result,null,2));console.log('Result JSON: '+filename);
 dom.window.close();child.stdin.end();
 // EOF allows the bridge to close its database and remove its temporary directory.
 const guard=setTimeout(()=>{child.kill();process.exit(process.exitCode||0)},5000);
 child.once('exit',()=>{clearTimeout(guard);process.exit(process.exitCode||0)});
});
