/* Actual compiled React controls + real FastAPI TestClient over pipes.
 * This is functional DOM coverage, not native-browser, CSS, cookie, or CORS acceptance.
 * All mail remains local console simulation. */
const fs = require('node:fs');
const path = require('node:path');
const os = require('node:os');
const {spawn,execFileSync} = require('node:child_process');
const readline = require('node:readline');
const assert = require('node:assert/strict');
const {JSDOM, VirtualConsole} = require('jsdom');
const ROOT = path.resolve(__dirname, '../..');
const OUT=process.env.ACTIONLOOP_TEST_OUTPUT?path.resolve(process.env.ACTIONLOOP_TEST_OUTPUT):path.join(ROOT,'docs/testing/growth-release/dom');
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
w.eval('(()=>{'+code+'\nwindow.__releaseTestStore={getState,filters,applyAgent,api,post,refresh};})()');
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
async function waitFor(fn,label,timeout=20000){const start=Date.now();while(Date.now()-start<timeout){const result=fn();if(result)return result;await delay(30)}throw new Error('Timed out: '+label+'; alerts='+[...d.querySelectorAll('[role=alert]')].map(e=>e.textContent).join('; '));}
function button(text,scope=d){return [...scope.querySelectorAll('button')].find(e=>e.textContent.trim()===text)}
async function click(text,scope=d){const el=await waitFor(()=>button(text,scope), 'button '+text);assert(!el.disabled,'Button disabled: '+text);el.click();await delay(40);}
function field(label,scope=d){return [...scope.querySelectorAll('label')].find(e=>e.textContent.trim().startsWith(label))?.querySelector('input,select,textarea')}
function fill(el,value){assert(el,'Required field exists');const proto=el.tagName==='TEXTAREA'?w.HTMLTextAreaElement.prototype:el.tagName==='SELECT'?w.HTMLSelectElement.prototype:w.HTMLInputElement.prototype;Object.getOwnPropertyDescriptor(proto,'value').set.call(el,value);el.dispatchEvent(new w.Event(el.tagName==='SELECT'?'change':'input',{bubbles:true}));}
async function type(label,value,scope=d){const el=await waitFor(()=>field(label,scope),'field '+label);if(el.tagName==='SELECT')await waitFor(()=>[...el.options].some(option=>option.value===value),'option '+label+' '+value);fill(el,value);await delay(40)}
async function login(role){await type('Email',role+'@actionloop.local');await type('Password',credentials[role+'@actionloop.local']);await click('Enter workspace');await waitFor(()=>d.querySelector('nav[aria-label="Main navigation"]'),'workspace login '+role);await delay(150);}
async function logout(){d.querySelector('button[aria-label="Your account"]').click();await click('Sign out');await waitFor(()=>field('Password'),'logged out');}
async function nav(label){await click(label,d.querySelector('nav[aria-label="Main navigation"]'));}
const latest=(method,url)=>payloads.findLast(x=>x.method===method&&x.url.includes(url)&&x.status<300)?.body;
const result={transport:'Compiled growth release React in jsdom + real FastAPI TestClient over local pipes',
 native_browser:'Not exercised: native browser binary unavailable in verification environment',
 limitations:['Functional DOM/API evidence only; no browser layout, native cookie, CORS or CSP acceptance.','Synthetic data only; live AI, external models and real email are disabled.'],checks,browser_errors:errors};
async function summary(text,scope=d){const el=await waitFor(()=>[...scope.querySelectorAll('summary')].find(e=>e.textContent.trim().startsWith(text)),'summary '+text);el.click();await delay(50)}
async function waitRecord(title){await type('Find an intervention',title);const el=await waitFor(()=>[...d.querySelectorAll('.record')].find(e=>e.textContent.includes(title)),'intervention '+title);el.click();await waitFor(()=>[...d.querySelectorAll('.panel h2')].some(e=>e.textContent===title),'selected intervention');await delay(100)}
async function decide(label){await type('Decision reason','Reviewed fictional evidence, operational constraints and the stated attribution limitations.');await click(label);await delay(150)}
async function ask(question){const count=payloads.filter(p=>p.method==='POST'&&p.url==='/api/v1/agent/ask').length;fill(d.querySelector('[data-testid=ask-input]'),question);await delay(50);d.querySelector('[data-testid=send-question]').click();await waitFor(()=>payloads.filter(p=>p.method==='POST'&&p.url==='/api/v1/agent/ask').length>count,'assistant response',30000);await waitFor(()=>d.querySelector('.conversation .assistant-answer'),'current answer');await delay(100);return latest('POST','/agent/ask')}
const teamIds=Array.from({length:8},(_,i)=>'org_demo_t'+String(i).padStart(3,'0'));
const waveIds=Array.from({length:4},(_,i)=>'growth_demo_wave_'+(i+1));
const note='Independently inspected the fictional sources, native scales, valid contributor counts and stated limitations.';
function panel(title){return [...d.querySelectorAll('section.panel')].find(el=>el.querySelector('h2')?.textContent===title)}
async function growthTab(name){await nav('Growth');await click(name,d.querySelector('nav[aria-label="Growth workspace"]'));await delay(100)}
async function multi(label,values,scope=d){const el=await waitFor(()=>field(label,scope),'multi-select '+label);assert(el.multiple);for(const option of el.options)option.selected=values.includes(option.value);el.dispatchEvent(new w.Event('change',{bubbles:true}));await delay(40)}
async function chooseRecord(title){const el=await waitFor(()=>[...d.querySelectorAll('.growth-record-list>button')].find(e=>e.textContent.includes(title)),'record '+title);el.click();await delay(100)}
async function review(){const form=await waitFor(()=>d.querySelector('form.growth-review'),'review form');await type('Review rationale',note,form);await click('Approve record',form);await waitFor(()=>!d.querySelector('form.growth-review'),'completed independent review');await delay(80)}
async function submitAndGet(label,route,scope=d){const count=payloads.filter(p=>p.method==='POST'&&p.url===route).length;const file=scope.querySelector('input[type=file]');if(file?.files?.length&&route.endsWith('/imports/upload')){const form=button(label,scope).form;assert(file.files[0] instanceof w.File);form.dispatchEvent(new w.Event('submit',{bubbles:true,cancelable:true}));}else await click(label,scope);await waitFor(()=>payloads.filter(p=>p.method==='POST'&&p.url===route).length>count,'saved '+route);const item=payloads.findLast(p=>p.method==='POST'&&p.url===route);assert(item.status<300,JSON.stringify(item.body));await delay(100);return item.body}
function saveDom(name){
 if(d.querySelector('input[type=password]'))return;
 const copy=d.documentElement.cloneNode(true),head=copy.querySelector('head'),body=copy.querySelector('body');
 const originalControls=[...d.querySelectorAll('input,select,textarea')];[...copy.querySelectorAll('input,select,textarea')].forEach((field,index)=>{const original=originalControls[index];if(field.tagName==='SELECT'){[...field.options].forEach((option,i)=>{if(original.options[i].selected)option.setAttribute('selected','');else option.removeAttribute('selected')})}else if(field.tagName==='TEXTAREA')field.textContent=original.value;else if(field.type!=='file'){field.setAttribute('value',original.value);if(original.checked)field.setAttribute('checked','');else field.removeAttribute('checked')}});
 const style=d.createElement('style');style.textContent=fs.readFileSync(path.join(ROOT,'apps/web/dist/assets/styles.css'),'utf8')+'\n.snapshot-notice{padding:12px 20px;background:#fff7dd;color:#5d4c22;border-bottom:1px solid #dbc991;font:13px/1.6 system-ui,sans-serif}.snapshot-notice strong{font-weight:700}';head.appendChild(style);
 const meta=d.createElement('meta');meta.name='viewport';meta.content='width=device-width, initial-scale=1';head.appendChild(meta);
 const notice=d.createElement('aside');notice.className='snapshot-notice';notice.innerHTML='<strong>Verified functional DOM snapshot.</strong> Actual compiled React markup populated by the isolated synthetic API test. This static preview has no active controls. Native browser layout, cookies and rendering could not be tested in the verification environment.';body.prepend(notice);
 for(const script of copy.querySelectorAll('script'))script.remove();
 fs.writeFileSync(path.join(OUT,name+'.html'),'<!doctype html>'+copy.outerHTML);
}
async function backend(role,method,url,body){
 const signed=await bridge({request:{method:'POST',url:'/api/v1/auth/login',body:JSON.stringify({email:role+'@actionloop.local',password:credentials[role+'@actionloop.local']}),headers:{'Content-Type':'application/json','X-Requested-With':'ActionLoop'}}});assert.equal(signed.status,200);
 const token=JSON.parse(signed.body).access_token;
 const response=await bridge({request:{method,url:'/api/v1'+url,body:body===undefined?undefined:JSON.stringify(body),headers:{'Content-Type':'application/json','X-Requested-With':'ActionLoop',Authorization:'Bearer '+token}}});
 const parsed=JSON.parse(response.body);assert(response.status<300,method+' '+url+' '+JSON.stringify(parsed));return parsed;
}
function workbook(rows){
 const program=`import base64,io,json,sys,zipfile
from xml.sax.saxutils import escape
rows=json.loads(sys.argv[1]); parts=[]
for number,row in enumerate(rows,1):
 cells=[]
 for index,value in enumerate(row):
  ref=chr(65+index)+str(number)
  cells.append('<c r="'+ref+'"><v>'+str(value)+'</v></c>' if isinstance(value,(int,float)) else '<c r="'+ref+'" t="inlineStr"><is><t>'+escape(str(value))+'</t></is></c>')
 parts.append('<row r="'+str(number)+'">'+''.join(cells)+'</row>')
stream=io.BytesIO()
with zipfile.ZipFile(stream,'w',zipfile.ZIP_DEFLATED) as archive:
 archive.writestr('[Content_Types].xml','<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/><Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/></Types>')
 archive.writestr('_rels/.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="xl/workbook.xml"/></Relationships>')
 archive.writestr('xl/workbook.xml','<workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"><sheets><sheet name="Measurements" sheetId="1" r:id="rId1"/></sheets></workbook>')
 archive.writestr('xl/_rels/workbook.xml.rels','<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/></Relationships>')
 archive.writestr('xl/worksheets/sheet1.xml','<worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData>'+''.join(parts)+'</sheetData></worksheet>')
print(base64.b64encode(stream.getvalue()).decode())`;
 return Buffer.from(execFileSync(process.env.ACTIONLOOP_TEST_PYTHON||'python3',['-c',program,JSON.stringify(rows)],{encoding:'utf8'}).trim(),'base64');
}
async function main(){
 credentials=await bridge({command:'credentials'});
 await waitFor(()=>button('Open workspace'),'landing');await click('Open workspace');await login('analyst');await waitFor(()=>d.querySelector('.kpi-card'),'dashboard');
 for(const name of ['Teams','Interventions','Feedback','Analytics','Impact & learning','Reporting','Governance','Dashboard']){await nav(name);await delay(130);assert.equal(d.querySelectorAll('[role=alert]').length,0,name)}
 checks.push('All eight established workspaces render through the compiled React controls with actual API data.');
 await growthTab('Results & coverage');await waitFor(()=>d.querySelector('.growth-native-chart svg'),'legacy growth trend');await type('Growth measure','growth_demo_definition_v1::development_opportunity');await waitFor(()=>d.querySelector('.growth-measure-identity')?.textContent.includes('native points (1–5)'),'native growth identity');await waitFor(()=>latest('GET','/growth/measurements?')?.measure?.id==='growth_demo_definition_v1::development_opportunity','registered measurements');
 const measurement=latest('GET','/growth/measurements?');assert(measurement.rows.some(row=>row.value>1&&row.value<5));await waitFor(()=>d.querySelector('.growth-native-chart')?.textContent.includes('1–5'),'rendered native growth chart');
 const frozen=await submitAndGet('Save measurement evidence','/api/v1/growth/evidence');assert(frozen.id.startsWith('ev_growth_'));saveDom('01-native-growth-results');
 checks.push('Registered 1–5 growth measures retain native chart units, valid counts and source lineage; the UI freezes actual released evidence.');
 await type('Chart scope',teamIds[0]);const countGrowth=payloads.filter(item=>item.method==='POST'&&item.url==='/api/v1/agent/ask').length;await click('Ask about growth');await waitFor(()=>payloads.filter(item=>item.method==='POST'&&item.url==='/api/v1/agent/ask').length>countGrowth,'structured growth answer');const growthAnswer=latest('POST','/agent/ask');assert.equal(growthAnswer.growth_context.measure_id,'growth_demo_definition_v1::development_opportunity');assert.deepEqual(growthAnswer.growth_context.wave_ids,waveIds);assert.deepEqual(growthAnswer.context.team_ids,[teamIds[0]]);assert.equal(growthAnswer.data.growth.measure.id,'growth_demo_definition_v1::development_opportunity');const followup=await ask('What are the limitations of this growth comparison?');assert.equal(followup.growth_context.measure_id,growthAnswer.growth_context.measure_id);assert.deepEqual(followup.growth_context.wave_ids,waveIds);saveDom('11-growth-assistant-context');checks.push('The Growth question action sends the exact selected native metric, waves and chart team; follow-up questions preserve that structured reference rather than substituting the legacy index.');


 await growthTab('Measure definitions');await click('New measure definition');let form=panel('Define a growth instrument');
 await type('Instrument name','DOM verified development pulse',form);await type('Instrument key','dom_development_pulse',form);await type('Purpose and interpretation','A fictional development pulse used to verify item, composite and native-scale publication contracts.',form);await type('Source or scoring reference','Fictional approved source specification version 1',form);
 await click('Add another item',form);let second=form.querySelectorAll('.growth-item-editor')[1];await type('Item label','Skill application opportunity',second);await type('Item key','skill_application',second);await click('Add composite',form);await type('Composite label','Development practice composite',form);saveDom('12-measure-definition-editor');
 const definition=await submitAndGet('Save definition for review','/api/v1/growth/definitions',form);assert.equal(definition.state,'draft');assert.equal(definition.items.length,2);assert.equal(definition.composites.length,1);await waitFor(()=>d.body.textContent.includes('This is your record.'),'author publication blocked');
 await logout();await login('approver');await growthTab('Measure definitions');await chooseRecord(definition.label);await review();assert.equal(latest('POST','/definitions/'+definition.id+'/review').state,'approved');saveDom('13-approved-measure-definition');
 checks.push('The instrument editor creates two items and a native composite, blocks author self-review, and publishes the version through a separate reviewer.');

 await logout();await login('analyst');await growthTab('Waves & imports');await click('Create measurement wave');form=panel('Register a measurement wave');await type('Approved instrument version',definition.id,form);await type('Wave name','DOM baseline collection',form);await type('Collection start','2026-01-01',form);await type('Collection end','2026-01-31',form);const wave=await submitAndGet('Save measurement wave','/api/v1/growth/waves',form);
 form=panel('Stage growth measurements');await type('Approved instrument',definition.id,form);await waitFor(()=>[...field('Measurement wave',form).options].some(option=>option.value===wave.id),'new wave option');await type('Measurement wave',wave.id,form);await type('Source name or export reference','Fictional DOM native CSV export',form);await type('Composite scoring evidence','The native composite uses the equal-weight mean of both complete approved native items.',form);
 const csv=['team_id,item_key,native_mean,eligible_n,responded_n,valid_n,unscored_n,missing_n',...teamIds.flatMap(team=>[['development_opportunities',3.4],['skill_application',3.8],['development_composite_1',3.6]].map(([key,score])=>[team,key,score,40,30,30,0,0].join(',')))].join('\n');
 const input=field('Measurement export',form);Object.defineProperty(input,'files',{configurable:true,value:[new w.File([csv],'fictional-growth.csv',{type:'text/csv'})]});input.dispatchEvent(new w.Event('change',{bubbles:true}));await delay(70);
 const batch=await submitAndGet('Validate and stage measurements','/api/v1/growth/imports/upload',form);assert.equal(batch.report.released_cells,24);assert(batch.report.preview.some(cell=>cell.native_mean===3.4));await waitFor(()=>panel(batch.source_name),'native preview');assert(panel(batch.source_name).textContent.includes('3.4'));saveDom('02-native-import-preview');
 await logout();await login('approver');await growthTab('Waves & imports');await chooseRecord(batch.source_name);await review();assert.equal(latest('POST','/imports/'+batch.id+'/review').status,'published');await click('Open published growth results');await waitFor(()=>d.querySelector('.growth-kpis')?.textContent.includes('3.40'),'published native results');
 checks.push('Dated waves and real multipart CSV uploads stage 24 native item/composite cells, show reviewable aggregate coverage, and independently publish into the Growth results view.');

 await logout();await login('analyst');const protectedWave=await backend('analyst','POST','/growth/waves',{definition_id:definition.id,label:'DOM privacy coverage collection',start_date:'2026-02-01',end_date:'2026-02-28'});w.__releaseTestStore.refresh();await growthTab('Waves & imports');form=panel('Stage growth measurements');await type('Approved instrument',definition.id,form);await type('Measurement wave',protectedWave.id,form);await type('Input method','json',form);await type('Source name or export reference','Fictional protected JSON export',form);await type('Measurement rows (JSON)',JSON.stringify([{team_id:teamIds[0],item_key:'development_opportunities',native_mean:4.2,eligible_n:20,responded_n:9,valid_n:9,unscored_n:0}]),form);
 const protectedBatch=await submitAndGet('Validate and stage measurements','/api/v1/growth/imports',form);assert(protectedBatch.report.protected_cells>0);assert(protectedBatch.report.preview.every(cell=>cell.native_mean===null&&cell.valid_n===null));saveDom('03-protected-import-preview');
 checks.push('JSON imports share the governed staging pipeline; a nine-person cell withholds both native values and counts from the UI preview.');

 await growthTab('Waves & imports');form=panel('Stage growth measurements');await type('Approved instrument',definition.id,form);await type('Measurement wave',wave.id,form);await type('Input method','file',form);await type('Source name or export reference','Fictional corrected Excel export',form);await type('Composite scoring evidence','The corrected native composite is the equal-weight mean of both complete approved native items.',form);await type('Correct a published import',batch.id,form);
 const excel=workbook([['team_id','item_key','native_mean','eligible_n','responded_n','valid_n','unscored_n','missing_n'],...teamIds.flatMap(team=>[['development_opportunities',3.5],['skill_application',3.9],['development_composite_1',3.7]].map(([key,score])=>[team,key,score,40,30,30,0,0]))]);
 const excelInput=field('Measurement export',form);Object.defineProperty(excelInput,'files',{configurable:true,value:[new w.File([excel],'fictional-correction.xlsx',{type:'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'})]});excelInput.dispatchEvent(new w.Event('change',{bubbles:true}));await delay(50);
 const correction=await submitAndGet('Validate and stage measurements','/api/v1/growth/imports/upload',form);assert.equal(correction.supersedes_id,batch.id);assert.equal(correction.report.released_cells,24);await logout();await login('approver');await growthTab('Waves & imports');await chooseRecord(correction.source_name);await review();await click('Open published growth results');await waitFor(()=>d.querySelector('.growth-kpis')?.textContent.includes('3.50'),'corrected native results');const prior=await backend('approver','GET','/growth/imports/'+batch.id);assert.equal(prior.source_sha256,batch.source_sha256);saveDom('09-reviewed-excel-correction');
 checks.push('The XLSX upload path publishes a reviewed correction, updates current native results and retains the prior immutable source digest and correction link.');
 await logout();await login('analyst');

 await growthTab('Pilot protocols');await click('Create growth protocol');form=panel('Plan a growth pilot');await type('Protocol title','DOM verified development pilot',form);
 const prose={
 'Growth objective':'Improve development opportunity in a fictional coached-practice pilot with explicit measurement limits.',
 'How the intervention should help':'Protected coaching time may improve opportunity to develop and practice an agreed capability.',
 'Skill or capability to develop':'Demonstrate a development conversation capability against a recorded assessment standard.',
 'Delivery and participation plan':'Offer weekly fictional coached practice with an accountable coordinator and voluntary access.',
 'Opportunity to apply the skill':'Provide protected work opportunities to practise the selected skill during the pilot.',
 'Evidence of application':'Record independent aggregate assessment against the planned application criterion and source.',
 'Guardrails and unintended effects':'Monitor workload, fairness of access and quality concerns throughout the fictional pilot.',
 'Why this is a meaningful target':'This contextual native-unit target is a pilot decision criterion, not a universal improvement cutoff.',
 'Assignment record':'The existing fictional team assignment is prespecified; actual random allocation is not claimed.',
 'Comparison rationale':'Select comparable fictional teams before follow-up review, acknowledging possible confounding.',
 'Assumptions and concurrent changes':'Stable scoring and plausible parallel trends remain unverified; workload, staffing and spillovers are recorded limitations.',
 'Precision and sample-size plan':'Four teams in each arm meet only the computational floor and do not establish sufficient statistical power.',
 'Continue when':'Continue cautiously when coverage, corroboration and the prespecified target support another reviewed pilot.',
 'Adapt when':'Adapt delivery if access or assessment evidence indicates uneven opportunities or implementation gaps.',
 'Stop when':'Stop when agreed guardrails identify unacceptable burden or contradictory implementation evidence.',
 'Collect more evidence when':'Collect another approved wave when missing coverage or wide uncertainty prevents a supported conclusion.'};
 for(const [label,value] of Object.entries(prose))await type(label,value,form);
 await type('Registered growth outcome','growth_demo_definition_v1::development_opportunity',form);await type('Study design','difference_in_differences',form);await multi('Baseline waves',waveIds.slice(0,2),form);await multi('Follow-up waves',waveIds.slice(2),form);await type('Improvement magnitude','0.2',form);await type('Target basis','adjusted_effect',form);await multi('Target teams',teamIds.slice(0,4),form);await multi('Comparison teams',teamIds.slice(4),form);await type('Intervention start','2026-03-01',form);await type('Intervention end','2026-03-31',form);await type('Decision review date','2026-05-29',form);await type('Source evidence references',frozen.id,form);saveDom('15-pilot-and-decision-rubric-editor');
 const protocol=await submitAndGet('Save protocol draft','/api/v1/growth/protocols',form);assert.equal(protocol.state,'draft');await submitAndGet('Submit protocol for review','/api/v1/growth/protocols/'+protocol.id+'/submit');await logout();await login('approver');await growthTab('Pilot protocols');await chooseRecord(protocol.title);await review();assert.equal(latest('POST','/protocols/'+protocol.id+'/review').state,'approved');saveDom('04-reviewed-growth-protocol');
 checks.push('The complete protocol form persists delivery, skill/application rules, waves, native target, team assignment, uncertainty and decision rubric, then obtains independent approval.');

 await logout();await login('analyst');await growthTab('Delivery evidence');await type('Growth protocol',protocol.id);await click('Record delivery evidence');form=panel('Record implementation evidence');await type('Team',teamIds[0],form);await type('Evidence stage','application',form);await type('Date recorded','2026-04-15',form);await type('Eligible participants','40',form);await type('Participants assessed','30',form);await type('Participants meeting the stage criterion','20',form);await type('Authorized source evidence references',frozen.id,form);await type('Source and assessment procedure','A fictional approved practice record was independently assessed against the declared application rule.',form);await type('Interpretation and limitations','These fictional counts verify the application workflow; they are not observed organizational transfer or impact.',form);saveDom('14-delivery-evidence-editor');
 const delivery=await submitAndGet('Save evidence for review','/api/v1/growth/protocols/'+protocol.id+'/evidence',form);assert.equal(delivery.state,'pending');await logout();await login('approver');await growthTab('Delivery evidence');await type('Growth protocol',protocol.id);await review();assert.equal(latest('POST','/evidence/'+delivery.id+'/review').state,'verified');saveDom('05-reviewed-application-evidence');
 checks.push('Aggregate application evidence uses a frozen authorized source and independent corroboration; delivery and application claims remain separate from outcome measurement.');

 await logout();await login('analyst');await growthTab('Pilot protocols');await chooseRecord(protocol.title);const trial=await submitAndGet('Run governed trial analysis','/api/v1/growth/protocols/'+protocol.id+'/evaluate');assert.equal(trial.result.status,'calculated');assert.equal(trial.result.unit,'native points (1–5)');await waitFor(()=>d.body.textContent.includes('Independent-team interval'),'governed trial UI');if(trial.result.confidence_interval_95)assert(d.body.textContent.includes(trial.result.confidence_interval_95.map(value=>w.Intl.NumberFormat(undefined,{maximumFractionDigits:2,minimumFractionDigits:2}).format(value)).join(' to ')));else assert(d.body.textContent.includes('No defensible interval released'));saveDom('06-governed-growth-trial');
 checks.push('The approved protocol runs a real registered-source multi-team calculation and displays its native-unit effect, independent-team uncertainty or explicit unavailable interval, provenance and explicit synthetic limitations.');

 async function completed(title,followup){
  const plan={outcome:'registered_growth',method:'difference_in_differences',measure_reference:{measure_id:'growth_demo_definition_v1::development_opportunity',definition_version:'1.0'},baseline_periods:[],followup_periods:[],baseline_wave_ids:waveIds.slice(0,2),followup_wave_ids:followup,comparison_team_ids:[teamIds[4]],assumptions:'Fictional descriptive comparison with unverified parallel trends and causal attribution.',target:{value:.2,unit:'native points (1–5)',direction:'higher',basis:'adjusted_effect',rationale:'Contextual pilot target recorded before evaluation, not a universal cutoff.'}};
  let iv=await backend('analyst','POST','/interventions',{team_id:teamIds[0],title,problem:'The fictional team needs clearer development opportunities and a supported chance to apply learning.',mechanism:'Offer coached practice and review direct growth measures with independent implementation records.',owner:'Fictional DOM coordinator',start_date:'2026-03-01',end_date:'2026-03-31',review_date:'2026-06-30',safeguards:'Preserve voluntary participation, independent review and privacy-screened reporting.',costs:{delivery:100},evidence_ids:[frozen.id],evaluation_plan:plan,risks:'Concurrent changes and missing observations limit the descriptive evaluation.'});
  const task=await backend('analyst','POST','/interventions/'+iv.id+'/tasks',{title:'Confirm fictional coached-practice receipt',owner:iv.owner,due_date:iv.end_date});
  for(const [status,role] of [['submitted','analyst'],['under_review','approver'],['approved','approver'],['active','analyst']])iv=await backend(role,'POST','/interventions/'+iv.id+'/transition',{status,version:iv.version,reason:note});
  await backend('analyst','PATCH','/tasks/'+task.id,{done:true,completion_note:'Fictional practice receipt recorded for acceptance only.'});
  return backend('analyst','POST','/interventions/'+iv.id+'/transition',{status:'completed',version:iv.version,reason:note,fidelity:80,completion_evidence:'Fictional execution completed with a recorded receipt; no real employee intervention occurred.'});
 }
 const calculated=await completed('DOM direct growth outcome',waveIds.slice(2));const missingWave=await backend('analyst','POST','/growth/waves',{definition_id:'growth_demo_definition_v1',label:'Uncollected DOM follow-up',start_date:'2026-06-01',end_date:'2026-06-28'});const incomplete=await completed('DOM inconclusive growth outcome',[waveIds[2],missingWave.id]);
 w.__releaseTestStore.refresh();await nav('Interventions');await waitRecord(calculated.title);const evaluation=await submitAndGet('Run planned evaluation','/api/v1/interventions/'+calculated.id+'/evaluate');assert.equal(evaluation.result.status,'calculated');await waitFor(()=>d.querySelector('.metric-grid.four'),'native evaluation metrics');assert(d.querySelector('.metric-grid.four').textContent.includes('native points (1–5)'));assert(d.body.textContent.includes('Prespecified target assessment'));saveDom('07-standard-growth-evaluation');
 await nav('Interventions');await waitRecord(incomplete.title);const withheld=await submitAndGet('Run planned evaluation','/api/v1/interventions/'+incomplete.id+'/evaluate');assert.equal(withheld.result.status,'inconclusive');assert.equal(withheld.result.estimated_incremental_effect,null);await waitFor(()=>field('Lesson category'),'inconclusive lesson form');assert(![...field('Lesson category').options].some(option=>option.value==='outcome'));await type('Lesson category','measurement_gap');await type('What was implemented, what changed, and what remains uncertain?','The final follow-up wave has no released data. The completed fictional activity does not establish a growth outcome; measurement coverage must be addressed.');await type('Next action','The fictional coordinator will collect and independently publish the missing follow-up wave before the next review.');const lesson=await submitAndGet('Submit lesson for review','/api/v1/lessons');assert.equal(lesson.category,'measurement_gap');saveDom('08-inconclusive-measurement-lesson');
 await logout();await login('approver');await nav('Impact & learning');await click('Reviewed learning');const lessonRow=await waitFor(()=>[...d.querySelectorAll('.lesson')].find(el=>el.textContent.includes(lesson.text)),'lesson in reviewer scope');await click('Approve lesson',lessonRow);await waitFor(()=>latest('POST','/lessons/'+lesson.id+'/review')?.state==='approved','lesson approval');assert(d.body.textContent.includes('Source evaluation: inconclusive'));
 checks.push('Standard intervention evaluation displays native growth, observed and adjusted change; a missing follow-up releases no estimate and supports an independently approved measurement-gap lesson with a next action.');

 const draftFields=['team_id','title','problem','mechanism','owner','start_date','end_date','review_date','safeguards','insight_id','costs','evidence_ids','evaluation_plan','risks'];const draftPayload=Object.fromEntries(draftFields.map(key=>[key,calculated[key]]));draftPayload.title='DOM registered growth selector draft';const draft=await backend('analyst','POST','/interventions',draftPayload);
 await logout();await login('analyst');await nav('Interventions');await waitRecord(draft.title);await click('Edit current draft');const modal=await waitFor(()=>d.querySelector('[role=dialog]'),'existing draft editor');const metric=field('Success metric (primary outcome)',modal);await waitFor(()=>metric.options.length>5,'registered outcome choices');for(const key of ['absence_rate','engagement','turnover_rate','productivity','quality','custom_growth_development','growth_demo_definition_v1::development_opportunity'])assert([...metric.options].some(option=>option.value===key));assert.equal(metric.value,'growth_demo_definition_v1::development_opportunity');await type('Linked growth protocol',protocol.id,modal);assert.equal(field('Review date',modal).value,'2026-05-29');assert.equal(field('Target basis',modal).value,'adjusted_effect');assert.equal(field('Comparison teams',modal).selectedOptions.length,4);saveDom('10-registered-outcome-proposal');await click('Save intervention draft',modal);await waitFor(()=>latest('PUT','/interventions/'+draft.id),'saved linked protocol');const linked=latest('PUT','/interventions/'+draft.id);assert.equal(linked.evaluation_plan.protocol_id,protocol.id);assert.deepEqual(linked.evaluation_plan.followup_wave_ids,waveIds.slice(2));
 checks.push('The existing intervention draft editor retains all five old outcomes, exposes approved native measures and copies the exact reviewed protocol target, dates, waves and comparison assignment into a valid saved draft.');
 assert.deepEqual(errors,[]);const unexpected=calls.filter(call=>call.status>=400&&!(call.path==='/api/v1/auth/refresh'&&call.status===401));assert.deepEqual(unexpected,[]);result.status='passed';result.check_count=checks.length;result.api_call_count=calls.length;
}
main().catch(error=>{result.status='failed';result.failure=error.stack;result.invalid_fields=[...d.querySelectorAll('input,select,textarea')].filter(el=>el.type!=='password'&&!el.checkValidity()).map(el=>({label:el.closest('label')?.textContent.slice(0,80),message:el.validationMessage}));result.last_requests=calls.slice(-20);const last=payloads.findLast(item=>item.status>=400&&!item.url.includes('/auth/'));if(last)result.last_api_error={url:last.url,status:last.status,detail:last.body};process.exitCode=1;try{saveDom('failure-state')}catch{}}).finally(()=>{fs.writeFileSync(path.join(OUT,'growth-dom-results.json'),JSON.stringify(result,null,2)+'\n');console.log(JSON.stringify({status:result.status,checks:checks.length,failure:result.failure,output:OUT},null,2));child.stdin.end();dom.window.close();setTimeout(()=>child.kill(),3000).unref()});
