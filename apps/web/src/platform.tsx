import {api,post,useQuery} from './api.js';
import {useStore,refresh} from './store.js';
import {DataTable,LineChart,ReadableValue,fieldLabel,fmt} from './charts.js';
import type {Bootstrap,Row} from './types.js';

const editors=['org_admin','platform_admin','people_analyst','hr_partner'];
const reviewers=['org_admin','platform_admin','approver','hr_partner'];
const financeLabels:Record<string,string>={cash_saving:'Cash savings',cost_avoidance:'Cost avoidance',capacity_value:'Capacity value',intervention_cost:'Intervention costs'};
const trialMethods:Record<string,string>={cluster_randomized:'Randomized team trial',difference_in_differences:'Difference-in-differences'};
const currency=new Intl.NumberFormat(undefined,{style:'currency',currency:'USD'});
const unitPrice=new Intl.NumberFormat(undefined,{style:'currency',currency:'USD',maximumFractionDigits:6});
function ledgerAmount(value:unknown,formatter:Intl.NumberFormat){
 return (typeof value==='number'||(typeof value==='string'&&value.trim()))&&Number.isFinite(Number(value))?formatter.format(Number(value)):'Unavailable';
}

function sourceRequestKey(){
 return typeof crypto.randomUUID==='function'?crypto.randomUUID():'source-'+Array.from(crypto.getRandomValues(new Uint8Array(16)),v=>v.toString(16).padStart(2,'0')).join('');
}
function localTime(value:string){
 const time=new Date(value);
 return Number.isNaN(time.getTime())?'Date unavailable':time.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
}
function useAction(){
 const [busy,setBusy]=React.useState(false),[message,setMessage]=React.useState('');
 return {busy,message,run:async(fn:()=>Promise<unknown>,write=true)=>{
  setBusy(true);setMessage('');
  try{await fn();if(write)refresh();setMessage(write?'Record saved.':'Inputs ready for review.')}
  catch(e:any){setMessage(e.message)}
  finally{setBusy(false)}
 }};
}
function Message({a}:{a:ReturnType<typeof useAction>}){
 return a.busy||a.message?<p role="status" className="inline-note">{a.busy?'Processing the request…':a.message}</p>:null;
}
function isRecord(value:unknown):value is Row{
 return !!value&&typeof value==='object'&&!Array.isArray(value);
}
function isTrialInput(value:Row){
 const protocol=value.protocol;
 return isRecord(protocol)&&['design','outcome_name','outcome_unit','assignment_document','implementation_evidence','assumptions'].every(key=>typeof protocol[key]==='string')&&
  typeof protocol.intervention_start==='number'&&Array.isArray(value.observations)&&value.observations.every((row:unknown)=>
   isRecord(row)&&typeof row.team_id==='string'&&typeof row.period==='number'&&typeof row.outcome==='number'&&typeof row.treated==='boolean');
}
function isLedgerInput(value:Row){
 return typeof value.experiment_id==='string'&&Array.isArray(value.lines)&&value.lines.every((line:unknown)=>
  isRecord(line)&&['kind','description','date','source_reference'].every(key=>typeof line[key]==='string')&&
  ['quantity','unit_amount_usd','booked_amount_usd'].every(key=>['string','number'].includes(typeof line[key])));
}
function InputFile({label,disabled,parse,onLoad}:{label:string;disabled:boolean;parse:(value:Row)=>boolean;onLoad:(value:Row)=>void}){
 const [error,setError]=React.useState('');
 return <div className="form-stack"><label>{label}<input type="file" accept=".json,application/json" aria-label={label} disabled={disabled} onChange={async(e:any)=>{
  const file:File|undefined=e.currentTarget.files?.[0];
  e.currentTarget.value='';
  if(!file)return;
  setError('');
  if(file.size>=5_000_000){setError('Select a data file smaller than 5 MB.');return}
  try{
   const value=JSON.parse(await file.text());
   if(!isRecord(value)||typeof value.title!=='string'||!parse(value))throw new Error();
   onLoad(value);
  }catch{setError('This file does not contain the expected title and records. Check the file and try again.')}
 }}/></label>{error&&<p role="alert">{error}</p>}</div>;
}

function StructuredInputEditor({label,value,disabled,parse,onApply}:{label:string;value:Row;disabled:boolean;parse:(value:Row)=>boolean;onApply:(value:Row)=>void}){
 const [draft,setDraft]=React.useState(()=>JSON.stringify(value,null,2)),[error,setError]=React.useState('');
 React.useEffect(()=>{setDraft(JSON.stringify(value,null,2));setError('')},[value]);
 return <details className="structured-input-editor"><summary>{label}</summary>
  <p>Edit the protocol or source records before saving. Applying edits updates this form; server-side validation still runs when you submit it.</p>
  <label>{label} (JSON)<textarea className="json-editor" rows={14} spellCheck={false} disabled={disabled} value={draft} onChange={(event:any)=>setDraft(event.currentTarget.value)}/></label>
  {error&&<p role="alert">{error}</p>}
  <button type="button" className="button secondary" disabled={disabled} onClick={()=>{
   setError('');
   if(new Blob([draft]).size>=5_000_000){setError('Keep the input smaller than 5 MB.');return}
   try{const edited=JSON.parse(draft);if(!isRecord(edited)||typeof edited.title!=='string'||!parse(edited))throw new Error();onApply(edited)}
   catch{setError('Use a valid JSON object with the required title and source records. Your previously loaded values are unchanged.')}
  }}>Apply input edits</button>
 </details>;
}
function ReviewButton({path,record,b,a}:{path:string;record:Row;b:Bootstrap;a:ReturnType<typeof useAction>}){
 const author=record.creator_id??record.actor_id;
 if(record.review_eligible===false)return <p className="inline-note amber">{record.review_eligibility_reason??'Registered source provenance is required before independent review.'}</p>;
 return reviewers.includes(b.user.role)&&author!==b.user.id?<div className="button-row">{[true,false].map(approve=><button key={String(approve)} disabled={a.busy} className="button secondary" onClick={()=>{
  const note=window.prompt('Enter your independent review rationale.');
  if(note)a.run(()=>post(path,{approve,note}));
 }}>{approve?'Approve reviewed record':'Reject record'}</button>)}</div>:<p className="source-note">A separate authorized reviewer can record a decision.</p>;
}

function SourceRunDetails({report}:{report:Row}){
 const validation:Row[]=report.row_report??[];
 const events:Row[]=report.events??[];
 const baselineCount=Object.keys(report.baseline_hashes??{}).length;
 return <details><summary>Validation and corrections</summary>
  <dl className="plain-details">
   <dt>Rows received</dt><dd>{report.total}</dd>
   <dt>Team-quarter records checked for corrections</dt><dd>{baselineCount}</dd>
   {report.publication_date&&<><dt>Publication</dt><dd>{report.publication_date} · {report.inserted} new · {report.updated} corrected</dd></>}
  </dl>
  {validation.length>0&&<DataTable rows={validation.map(r=>({...r,status:fieldLabel(r.status)}))} summary="View row checks" columns={[{key:'row',label:'Row'},{key:'status',label:'Status'},{key:'message',label:'Validation note'}]}/>}
  {events.length>0&&<DataTable rows={events} summary="View source events" columns={[{key:'event_id',label:'Event reference'},{key:'source_revision',label:'Source revision'}]}/>}
 </details>;
}
export function SourceSystems({b}:{b:Bootstrap}){
 const s=useStore(),a=useAction(),sources=useQuery<Row[]>('/connectors',s.refreshTick);
 const admin=['org_admin','platform_admin'].includes(b.user.role);
 const registry=useQuery<Row>(admin?'/connectors/registry':null,s.refreshTick);
 const [selected,setSelected]=React.useState(''),[kind,setKind]=React.useState(b.organization.synthetic?'simulator':'rest');
 const [name,setName]=React.useState('Contact-center source feed'),[key,setKey]=React.useState(b.organization.synthetic?'synthetic-contact-center':'');
 const chosen=selected||(sources.data??[])[0]?.id;
 const runs=useQuery<Row[]>(chosen?`/connectors/${chosen}/runs`:null,s.refreshTick);
 return <>
  <section className="panel"><h2>Source systems &amp; synchronization</h2><p>Review imported rows before publishing them. Corrections retain a record of the previous values.</p>
   {admin&&<form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();a.run(async()=>{
    const connector=await post<Row>('/connectors',{name,kind,source_key:key});setSelected(connector.id);
   })}}>
    <div className="form-grid">
     <label>Name<input value={name} required onChange={(e:any)=>setName(e.target.value)}/></label>
     <label>Adapter<select value={kind} onChange={(e:any)=>{setKind(e.target.value);setKey(e.target.value==='simulator'?'synthetic-contact-center':registry.data?.sources?.[0]??'')}}>
      {b.organization.synthetic&&<option value="simulator">Fictional source feed</option>}<option value="rest">Registered HTTPS source</option>
     </select></label>
     <label>Registered source key<input value={key} required onChange={(e:any)=>setKey(e.target.value)}/></label>
    </div>
    {kind==='rest'&&<small>{registry.data?.sources?.length?`Available keys · ${registry.data.sources.join(', ')}`:'An administrator must configure a registered source on the server.'}</small>}
    <button className="button" disabled={a.busy}>Add source connector</button>
   </form>}
   <Message a={a}/>{sources.error&&<p role="alert">{sources.error}</p>}
   <div className="button-row">{(sources.data??[]).map(c=><button key={c.id} className={'button '+(c.id===chosen?'':'secondary')} onClick={()=>setSelected(c.id)}>{c.name} · {c.checkpoint?'Previously synchronized':'Ready to import'}</button>)}</div>
   {chosen&&editors.includes(b.user.role)&&<button className="button" disabled={a.busy} onClick={()=>a.run(()=>post(`/connectors/${chosen}/pull`,{idempotency_key:sourceRequestKey()}))}>Pull next source page</button>}
  </section>
  {runs.error&&<p role="alert">{runs.error}</p>}
  {(runs.data??[]).map(r=><section className="panel" key={r.id}><h3>Source run · {r.status}</h3>
   <p>{r.report.accepted} accepted · {r.report.rejected} rejected · {fieldLabel(r.report.data_classification)} · {localTime(r.created_at)}</p>
   <SourceRunDetails report={r.report}/>
   {admin&&r.status==='staged'&&<button className="button" disabled={a.busy||r.report.rejected>0} onClick={()=>{
    if(window.confirm('Publish the validated source rows and record any corrections?'))a.run(()=>post(`/connectors/runs/${r.id}/publish`));
   }}>Publish validated source page</button>}
  </section>)}
 </>;
}

function TrialProtocol({protocol}:{protocol:Row}){
 return <dl className="plain-details">
  <dt>Trial design</dt><dd>{trialMethods[protocol.design]??fieldLabel(protocol.design)}</dd>
  <dt>Outcome</dt><dd>{protocol.outcome_name} · {protocol.outcome_unit} · {protocol.lower_is_better?'Lower values are better':'Higher values are better'}</dd>
  <dt>First intervention period</dt><dd>{protocol.intervention_start}</dd>
  <dt>Assignment evidence</dt><dd>{protocol.assignment_document}</dd>
  <dt>Implementation evidence</dt><dd>{protocol.implementation_evidence}</dd>
  <dt>Assumptions</dt><dd>{protocol.assumptions}</dd>
  <dt>Pre-registered design</dt><dd>{protocol.preregistered?'Yes':'No'}</dd>
 </dl>;
}
function TrialDetails({record}:{record:Row}){
 const r=record.result;
 return <details><summary>Trial design, uncertainty and review</summary>
  <TrialProtocol protocol={record.protocol}/>
  <DataTable rows={[
   {group:'Target teams',baseline:r.treated_baseline,followup:r.treated_followup},
   {group:'Comparison teams',baseline:r.control_baseline,followup:r.control_followup},
  ]} summary="View baseline and follow-up values" columns={[{key:'group',label:'Group'},{key:'baseline',label:'Baseline average'},{key:'followup',label:'Follow-up average'}]}/>
  <dl className="plain-details">
   <dt>Baseline periods</dt><dd>{r.baseline_periods?.join(', ')}</dd>
   <dt>Follow-up periods</dt><dd>{r.followup_periods?.join(', ')}</dd>
   {r.baseline_placebo!=null&&<><dt>Baseline placebo estimate</dt><dd>{fmt(r.baseline_placebo.effect,3)} · 95% interval {r.baseline_placebo.interval_95?.map((x:number)=>fmt(x,3)).join(' to ')} · p-value {fmt(r.baseline_placebo.p_value,4)}<p>{r.baseline_placebo.warning}</p></dd></>}
   {r.pretrend_slope_difference!=null&&<><dt>Difference in baseline slopes</dt><dd>{fmt(r.pretrend_slope_difference,3)} · 95% interval {r.pretrend_interval_95?.map((x:number)=>fmt(x,3)).join(' to ')}</dd></>}
   {r.leave_one_team_out_range&&<><dt>Effect range when omitting one team at a time</dt><dd>{r.leave_one_team_out_range.map((x:number)=>fmt(x,3)).join(' to ')}</dd></>}
   {record.review_note&&<><dt>Reviewer rationale</dt><dd>{record.review_note}</dd></>}
  </dl>
  {r.limitations?.length>0&&<ul>{r.limitations.map((item:string)=><li key={item}>{item}</li>)}</ul>}
  <details><summary>Complete calculation record</summary><ReadableValue value={r}/></details>
 </details>;
}
export function TrialWorkbench({b}:{b:Bootstrap}){
 const s=useStore(),a=useAction(),records=useQuery<Row[]>('/experiments',s.refreshTick);
 const [input,setInput]=React.useState<Row|null>(null),[scenario,setScenario]=React.useState('beneficial');
 return <><section className="panel"><h2>Multi-team impact evaluation</h2><p>Compare outcomes across target and comparison teams. Review how teams were assigned and how sensitive the estimate is to the design.</p>
  {editors.includes(b.user.role)&&<>
   {b.organization.synthetic&&<div className="button-row"><select aria-label="Trial simulation scenario" value={scenario} onChange={(e:any)=>setScenario(e.target.value)}>
    <option value="beneficial">Beneficial intervention</option><option value="null">No intervention effect</option><option value="harmful">Harmful intervention</option>
   </select><button className="button secondary" disabled={a.busy} onClick={()=>a.run(async()=>setInput(await api<Row>('/experiments/template?scenario='+scenario)),false)}>Load synthetic trial</button></div>}
   <InputFile label="Import a trial data file" disabled={a.busy} parse={isTrialInput} onLoad={setInput}/>
   {input&&<form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();a.run(()=>post('/experiments',input))}}>
    <label>Trial title<input value={input.title} required minLength={6} maxLength={160} onChange={(e:any)=>setInput({...input,title:e.target.value})}/></label>
    <details><summary>Review the trial inputs</summary><TrialProtocol protocol={input.protocol}/></details>
    <p>{input.observations.length.toLocaleString()} team-period observations loaded.</p>
    <DataTable rows={input.observations.slice(0,10).map((row:Row)=>({team:b.teams.find(team=>team.id===row.team_id)?.name??'Team name unavailable',period:row.period,group:row.treated?'Target':'Comparison',outcome:row.outcome}))}
     summary="Preview the first 10 observations" columns={[{key:'team',label:'Team'},{key:'period',label:'Period'},{key:'group',label:'Group'},{key:'outcome',label:'Observed outcome'}]}/>
    <StructuredInputEditor label="Edit trial inputs" value={input} disabled={a.busy} parse={isTrialInput} onApply={setInput}/>
    <button className="button" disabled={a.busy}>Calculate &amp; save trial</button>
   </form>}
  </>}
  <Message a={a}/>{records.error&&<p role="alert">{records.error}</p>}
 </section>{(records.data??[]).map(r=><section className="panel" key={r.id}><h3>{r.title}</h3>
  <p><b>{r.state}</b> · {r.result.synthetic?'Fictional demonstration':'Organizational data'} · {trialMethods[r.result.method]??fieldLabel(r.result.method)} · {r.result.treated_team_count} target teams · {r.result.comparison_team_count} comparison teams</p>
  <div className="metric-grid four">
   <div className="metric-box"><span>Estimated effect</span><strong>{fmt(r.result.effect,3)}</strong></div>
   <div className="metric-box"><span>95% uncertainty interval</span><strong>{r.result.confidence_interval_95.map((x:number)=>fmt(x,3)).join(' to ')}</strong></div>
   <div className="metric-box"><span>p-value</span><strong>{r.result.p_value.toPrecision(3)}</strong></div>
   <div className="metric-box"><span>Units</span><strong>{r.result.unit}</strong></div>
  </div>
  <LineChart data={r.result.trend} series={[{key:'treated',label:'Target teams'},{key:'comparison',label:'Comparison teams'}]} title="Trial outcomes by reporting period" sharedScale/>
  <TrialDetails record={r}/>
  {r.state==='calculated'&&<ReviewButton path={`/experiments/${r.id}/review`} record={r} b={b} a={a}/>}
 </section>)}</>;
}

function LedgerLines({lines,preview=false}:{lines:Row[];preview?:boolean}){
 return <DataTable rows={(preview?lines.slice(0,10):lines).map(line=>({...line,kind:financeLabels[line.kind]??fieldLabel(line.kind),unit:ledgerAmount(line.unit_amount_usd,unitPrice),amount:ledgerAmount(line.booked_amount_usd,currency)}))}
  summary={preview?'Preview the first 10 ledger lines':'View source ledger lines'} columns={[{key:'description',label:'Description'},{key:'kind',label:'Category'},{key:'date',label:'Date'},{key:'quantity',label:'Quantity'},{key:'unit',label:'Unit amount'},{key:'amount',label:'Booked amount'},{key:'source_line_id',label:'Source line ID'},{key:'source_reference',label:'Source reference'},{key:'source_document_id',label:'Source document'}]}/>;
}
export function BenefitLedger({b}:{b:Bootstrap}){
 const s=useStore(),a=useAction(),trials=useQuery<Row[]>('/experiments',s.refreshTick),records=useQuery<Row[]>('/benefits',s.refreshTick);
 const [input,setInput]=React.useState<Row|null>(null),[selected,setSelected]=React.useState('');
 const reviewed=(trials.data??[]).filter(r=>r.state==='reviewed'),chosen=selected||reviewed[0]?.id;
 return <><section className="panel"><h2>Finance reconciliation &amp; claim review</h2><p>Review quantities, unit costs and booked amounts. The ledger tracks cash savings, cost avoidance, capacity value and intervention costs in separate categories.</p>
  {editors.includes(b.user.role)&&<>
   <div className="button-row"><select aria-label="Reviewed trial for benefit ledger" value={chosen??''} onChange={(e:any)=>setSelected(e.target.value)}>
    <option value="">Choose a reviewed trial</option>{reviewed.map(r=><option key={r.id} value={r.id}>{r.title}</option>)}
   </select>{b.organization.synthetic&&<button className="button secondary" disabled={!chosen||a.busy} onClick={()=>a.run(async()=>setInput(await api<Row>('/benefits/template/'+chosen)),false)}>Load synthetic cost ledger</button>}</div>
   <InputFile label="Import a source ledger file" disabled={a.busy} parse={isLedgerInput} onLoad={value=>{setInput(value);setSelected(value.experiment_id)}}/>
   {input&&<form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();a.run(()=>post('/benefits',input))}}>
    <label>Ledger title<input value={input.title} required minLength={6} maxLength={160} onChange={(e:any)=>setInput({...input,title:e.target.value})}/></label>
    <p>{input.lines.length.toLocaleString()} ledger lines loaded · {reviewed.find(r=>r.id===input.experiment_id)?.title??'Reviewed trial from the imported file'}</p>
    <LedgerLines lines={input.lines} preview/>
    <StructuredInputEditor label="Edit ledger inputs" value={input} disabled={a.busy} parse={isLedgerInput} onApply={value=>{setInput(value);setSelected(value.experiment_id)}}/>
    <button className="button" disabled={a.busy}>Reconcile &amp; submit ledger</button>
   </form>}
  </>}
  <Message a={a}/>{records.error&&<p role="alert">{records.error}</p>}
 </section>
 {(records.data??[]).map(r=><section className="panel" key={r.id}><h3>{r.title}</h3><p><b>{r.state}</b> · {r.result.synthetic?'Fictional financial evidence':'Organizational source records'} · USD</p>
  <div className="definition-grid">{Object.entries(r.result.totals).map(([key,value])=><div key={key}><span>{financeLabels[key]??fieldLabel(key)}</span><strong>{currency.format(Number(value))}</strong></div>)}
   <div><span>Reported net cash benefit</span><strong>{currency.format(Number(r.result.reported_net_cash_benefit_usd))}</strong></div>
   <div><span>Reported cash ROI</span><strong>{r.result.reported_cash_roi_percent}%</strong></div>
  </div>
  <p className="inline-note amber">{r.result.interpretation}</p>
  <details><summary>Source lines and review</summary><LedgerLines lines={r.lines}/>
   {r.review_note&&<dl className="plain-details"><dt>Reviewer rationale</dt><dd>{r.review_note}</dd></dl>}
   {r.result.limitations?.length>0&&<ul>{r.result.limitations.map((item:string)=><li key={item}>{item}</li>)}</ul>}
   <details><summary>Complete reconciliation record</summary><ReadableValue value={r.result}/></details>
  </details>
  {r.state==='submitted'&&<ReviewButton path={`/benefits/${r.id}/review`} record={r} b={b} a={a}/>}
 </section>)}
 </>;
}
export function DeploymentStatus(){
 const s=useStore(),r=useQuery<Row>('/deployment/status',s.refreshTick),data=r.data;
 return <section className="panel"><h2>Deployment capabilities</h2>
  {r.error?<p role="alert">{r.error}</p>:r.loading?<p role="status">Loading configuration…</p>:data&&<>
   <dl className="plain-details">
    <dt>Version and environment</dt><dd>{data.release} · {fieldLabel(data.environment)}</dd>
    <dt>Database and background jobs</dt><dd>{data.database==='sqlite'?'SQLite':fieldLabel(data.database)} · {fieldLabel(data.job_backend)}</dd>
    <dt>Organization data</dt><dd>{data.organization_synthetic?'Fictional demonstration':'Organizational records'}</dd>
    <dt>Live AI</dt><dd>{data.live_model_configured?(data.live_model||'Configured'):'Disabled'}</dd>
    <dt>Guidance retrieval</dt><dd>{data.embedding_error??(data.embedding?.semantic?'Keywords and local semantic matching':'Local keyword matching')}</dd>
    <dt>HTTPS-only session cookies</dt><dd>{data.secure_cookie?'Enabled':'Local session configuration'}</dd>
    <dt>Saved observations</dt><dd>{Number(data.observations).toLocaleString()}</dd>
   </dl>
   <details><summary>Operational acceptance details</summary><ReadableValue value={data}/></details>
   <button className="button secondary" onClick={r.reload}>Refresh capability status</button>
  </>}
 </section>;
}
