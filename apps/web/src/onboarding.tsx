import {api,post,useQuery} from './api.js';
import {focusAssistant,refresh,setState} from './store.js';
import type {Bootstrap} from './types.js';

const base = '/data/onboarding';
const datasetFileTypes='.csv,.xlsx,text/csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet';
const profiles = {
 aggregate: 'One row per team and quarter',
 respondent_wide: 'One row per respondent with scores in separate columns',
 respondent_long: 'One row per respondent and survey question',
};
const statusLabels: Record<string,string> = {
 uploaded: 'Mapping required', needs_changes: 'Changes required', validated: 'Ready for independent review', published: 'Published',
};
type Choice = {
 profile: keyof typeof profiles;
 columns: Record<string,string|null>;
 instrument_id: string;
 identifier_type: 'none'|'anonymous'|'employee';
 period_format: 'quarter'|'iso_date';
 score_scale: '0–100'|'1–5';
 team_aliases: Record<string,string>;
 dimension_aliases: Record<string,string>;
 synthetic_confirmed: boolean;
};
interface BatchSummary { id:string; filename:string; actor_id:string; status:string; created_at:string; }
interface Source {
 headers:string[]; row_count:number; suggestions:Choice['columns']; suggested_profile:Choice['profile'];
 fields:{key:string;label:string}[]; private_columns:string[];
 samples:{record:number;populated_fields:number}[];
}
interface Report {
 errors:{record:number|null;message:string}[]; error_count:number; minimum_group_size:number;
 released_rows:number; protected_groups:number; protected_dimensions:number;
 samples:{team:string;period:string;responses:number;headcount:number;engagement:number|null;measures?:Record<string,number>}[];
 questions:{question:string;available:boolean;requirements:string}[];
 missing_metrics:Record<string,number>;
}
interface Batch extends BatchSummary {
 version:number; uploader:string; approver:string|null; review_note:string|null;
 source:Source; mapping:Choice|null; report:Report|null; imported_at:string|null; sha256:string;
}
const measureUnits:Record<string,string> = {
 absence_days:' days', scheduled_days:' days', quality:'%', leavers:' departures',
 productivity:' index points', safety_incidents:' incidents',
};
const timestamp=(value:string)=>new Date(value).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'});
const dimensionKey=(label:string)=>label.toLowerCase().replace(/[^a-z0-9]+/g,'_');

export function DatasetOnboarding({b,canUpload,canReview}:{b:Bootstrap;canUpload:boolean;canReview:boolean}){
 const batches=useQuery<BatchSummary[]>(base);
 const [selected,setSelected]=React.useState('');
 const [batch,setBatch]=React.useState<Batch|null>(null);
 const [file,setFile]=React.useState<File|null>(null);
 const [busy,setBusy]=React.useState(false);
 const [message,setMessage]=React.useState('');
 const [error,setError]=React.useState('');
 const account=React.useRef(b.user.id);
 React.useEffect(()=>{account.current=b.user.id;return()=>{account.current='';};},[b.user.id]);
 React.useEffect(()=>{
  setState({onboardingContext:{dataset_id:batch?.id??null,version:batch?.version??null}});
  return ()=>setState({onboardingContext:null});
 },[b.user.id,batch?.id,batch?.version]);
 async function run(work:()=>Promise<void>){
  setBusy(true);setError('');setMessage('');
  try{await work();}catch(err){if(account.current)setError(err instanceof Error?err.message:'Unable to complete this step.');}
  finally{if(account.current)setBusy(false);}
 }
 function accept(next:Batch,dataset:File|null){
  if(!account.current)return;
  setSelected(next.id);setBatch(next);setFile(dataset);
 }
 function stage(dataset:File){
  void run(async()=>{
   const body=new FormData();body.append('file',dataset);
   accept(await api<Batch>(base,{method:'POST',body}),dataset);batches.reload();
  });
 }
 return <section className="panel onboarding">
  <div className="panel-heading onboarding-heading">
   <div><h2>Dataset onboarding</h2><p className="muted">Confirm the column mapping and review validation before publishing team-level results.</p></div>
   <button className="button secondary" type="button" onClick={focusAssistant}>Ask about this step</button>
  </div>
  {b.organization.synthetic&&<p className="inline-note amber">Use fictional data in this workspace.</p>}
  <div className="form-grid onboarding-controls">
   {canUpload&&<div className="onboarding-upload"><label>Stage a dataset<input type="file" accept={datasetFileTypes} disabled={busy} onChange={(event:any)=>{
    const dataset=event.target.files?.[0] as File|undefined;
    if(dataset){stage(dataset);event.target.value='';}
   }}/><small>UTF-8 CSV or single-sheet Excel (.xlsx) · up to 5 MB and 20,000 records</small></label>
    {b.organization.id==='org_demo'&&b.organization.synthetic&&<a className="link" href="/assets/actionloop-sample.csv" download>Download sample CSV</a>}
   </div>}
   <label>Open a staged dataset<select value={selected} disabled={busy} onChange={(event:any)=>{
    const id=event.target.value;
    if(!id){setSelected('');setBatch(null);setFile(null);return;}
    void run(async()=>accept(await api<Batch>(base+'/'+id),null));
   }}>
    <option value="">{batches.loading?'Loading datasets…':'Select a dataset'}</option>
    {batch&&!batches.data?.some(item=>item.id===batch.id)&&<option value={batch.id}>{batch.filename}</option>}
    {batches.data?.map(item=><option key={item.id} value={item.id}>{item.filename} · {statusLabels[item.status]} · {timestamp(item.created_at)}</option>)}
   </select></label>
  </div>
  {(error||batches.error)&&<p className="error-box" role="alert">{error||batches.error}</p>}
  {busy&&<p role="status">Working…</p>}
  {message&&<p className="inline-note" role="status">{message}</p>}
  {batch&&<BatchReview key={batch.id+':'+batch.version} batch={batch} b={b} canUpload={canUpload} canReview={canReview}
    file={file} setFile={setFile} busy={busy}
    validate={choice=>{if(!file)return;void run(async()=>{
     const body=new FormData();body.append('file',file);body.append('mapping',JSON.stringify({...choice,confirmed:true,version:batch.version}));
     accept(await api<Batch>(base+'/'+batch.id+'/validate',{method:'POST',body}),file);batches.reload();
    });}}
    approve={note=>void run(async()=>{
     accept(await post<Batch>(base+'/'+batch.id+'/approve',{note,version:batch.version}),null);
     batches.reload();refresh();setMessage('Approved aggregates are available in the published reporting quarters.');
    })}
   />}
 </section>;
}

function BatchReview({batch,b,canUpload,canReview,file,setFile,busy,validate,approve}:{
 batch:Batch;b:Bootstrap;canUpload:boolean;canReview:boolean;file:File|null;setFile:(file:File|null)=>void;
 busy:boolean;validate:(choice:Choice)=>void;approve:(note:string)=>void;
}){
 const source=batch.source, report=batch.report, saved=batch.mapping;
 const instrument=b.instruments?.find((item:any)=>item.id===saved?.instrument_id);
 const canEdit=canUpload&&batch.actor_id===b.user.id&&batch.status!=='published';
 const [choice,setChoice]=React.useState<Choice>(batch.mapping??{
  profile:source.suggested_profile,columns:source.suggestions,instrument_id:'',identifier_type:'none',
  period_format:'quarter',score_scale:'0–100',team_aliases:{},dimension_aliases:{},synthetic_confirmed:false,
 });
 const [confirmed,setConfirmed]=React.useState(false);
 const [note,setNote]=React.useState('');
 const change=(next:Partial<Choice>)=>{setChoice(old=>({...old,...next}));setConfirmed(false);};
 return <div className="onboarding-review">
  <div className="panel-heading"><div><h3>{batch.filename}</h3><p className="muted">{source.row_count.toLocaleString()} source records · Staged {timestamp(batch.created_at)} by {batch.uploader}</p></div><span className="badge">{statusLabels[batch.status]}</span></div>
  {canEdit&&<form className="form-stack" onSubmit={(event:any)=>{event.preventDefault();if(confirmed&&file)validate(choice);}}>
   <fieldset disabled={busy}>
    <legend>Confirm the column mapping</legend>
    <p>Review each suggested field. Choose <strong>Not provided</strong> when your file lacks that field. Teams resolve to the hierarchy registered in {b.organization.name}. Feedback and measure labels help document the export. Released outcomes need the corresponding numeric fields.</p>
    <div className="form-grid">
     <label>File layout<select value={choice.profile} onChange={(event:any)=>change({profile:event.target.value})}>
      {Object.entries(profiles).map(([key,label])=><option key={key} value={key}>{label}</option>)}
     </select></label>
     <label>Respondent identifier type<select value={choice.identifier_type} onChange={(event:any)=>change({identifier_type:event.target.value})}>
      <option value="none">None (team aggregates)</option><option value="anonymous">Anonymous code</option><option value="employee">Pseudonymous employee code</option>
     </select></label>
     <label>Reporting period format<select value={choice.period_format} onChange={(event:any)=>change({period_format:event.target.value})}>
      <option value="quarter">Quarter (2026-Q4)</option><option value="iso_date">Date (2026-10-01)</option>
     </select></label>
     <label>Survey score scale<select value={choice.score_scale} onChange={(event:any)=>change({score_scale:event.target.value})}>
      <option value="0–100">0–100</option><option value="1–5">1–5</option>
     </select></label>
     {!choice.columns.instrument&&<label>Survey instrument<select value={choice.instrument_id} onChange={(event:any)=>change({instrument_id:event.target.value})}>
      <option value="">Choose a registered instrument</option>
      {b.instruments?.filter((instrument:any)=>instrument.active).map((instrument:any)=><option key={instrument.id} value={instrument.id}>{instrument.name} · {instrument.version}</option>)}
     </select></label>}
    </div>
    <div className="onboarding-mappings">{source.fields.map(field=><label key={field.key}>{field.label}
     <select value={choice.columns[field.key]??''} onChange={(event:any)=>change({columns:{...choice.columns,[field.key]:event.target.value||null}})}>
      <option value="">Not provided</option>
      {source.headers.map(header=><option key={header} value={header} disabled={source.private_columns.includes(header)}>{header}{source.suggestions[field.key]===header?' · suggested':''}</option>)}
     </select>
    </label>)}</div>
    {!!source.private_columns.length&&<p>Excluded personal fields · {source.private_columns.join(', ')}</p>}
    <details>
     <summary>Match custom team or dimension labels</summary>
     <AliasEditor key="teams" label="Team" choices={b.teams.map(team=>({id:team.id,label:team.name}))} aliases={choice.team_aliases} onChange={team_aliases=>change({team_aliases})}/>
     {choice.profile==='respondent_long'&&<AliasEditor key="dimensions" label="Dimension" choices={b.dimensions.map((name:string)=>({id:dimensionKey(name),label:name}))} aliases={choice.dimension_aliases} onChange={dimension_aliases=>change({dimension_aliases})}/>}
    </details>
    <details>
     <summary>Source record preview</summary>
     <p>Source samples show populated field counts. Validation produces a team-level preview with values when the privacy thresholds are met.</p>
     <table><thead><tr><th>Source row</th><th>Populated columns</th></tr></thead><tbody>{source.samples.map(sample=><tr key={sample.record}><td>{sample.record}</td><td>{sample.populated_fields} of {source.headers.length}</td></tr>)}</tbody></table>
    </details>
    {!file&&<label>Select the original file to validate again<input type="file" accept={datasetFileTypes} onChange={(event:any)=>{setFile(event.target.files?.[0]??null);setConfirmed(false);}}/></label>}
    {b.organization.synthetic&&<label className="onboarding-check"><input type="checkbox" checked={choice.synthetic_confirmed} onChange={(event:any)=>change({synthetic_confirmed:event.target.checked})}/> This file contains only fictional demonstration data.</label>}
    <label className="onboarding-check"><input type="checkbox" checked={confirmed} onChange={(event:any)=>setConfirmed(event.target.checked)}/> I confirm these mappings, including fields marked “Not provided.” Any aggregate survey scores have at least {b.minimum_cell_size} contributors per reported dimension.</label>
    <button className="button" type="submit" disabled={!file||!confirmed||(b.organization.synthetic&&!choice.synthetic_confirmed)}>Validate and preview</button>
   </fieldset>
  </form>}
  {saved&&<details open={!canEdit}>
   <summary>{canEdit?'Saved mapping':'Confirmed mapping'}</summary>
   <p>{profiles[saved.profile]} · Survey scale {saved.score_scale} · {saved.period_format==='quarter'?'Quarter field':'Date converted to quarter'}</p>
   <dl className="onboarding-facts">
    {source.fields.map(field=><div key={field.key}><dt>{field.label}</dt><dd>{saved.columns[field.key]??
     (field.key==='instrument'&&instrument?instrument.name+' · '+instrument.version:'Not provided')}</dd></div>)}
    {Object.entries(saved.team_aliases).map(([label,id])=><div key={'team:'+label}><dt>Team alias · {label}</dt><dd>{b.teams.find(team=>team.id===id)?.name??'Outside current scope'}</dd></div>)}
    {Object.entries(saved.dimension_aliases).map(([label,id])=><div key={'dimension:'+label}><dt>Dimension alias · {label}</dt><dd>{source.fields.find(field=>field.key===id)?.label}</dd></div>)}
   </dl>
  </details>}
  {report&&<ValidationReport report={report} source={source}/>}
  {batch.status==='validated'&&(!canReview||batch.actor_id===b.user.id)&&<p className="inline-note">Ask another authorized reviewer to open this dataset and approve publication.</p>}
  {batch.status==='validated'&&canReview&&batch.actor_id!==b.user.id&&<form className="form-stack" onSubmit={(event:any)=>{event.preventDefault();approve(note.trim());}}>
   <h3>Approve publication</h3>
   <p>Approval adds new team-quarters to the dashboard and assistant. Existing observations remain in place.</p>
   <label>Review rationale<textarea required minLength={12} maxLength={2000} value={note} onChange={(event:any)=>setNote(event.target.value)}/></label>
   <button className="button" type="submit" disabled={busy||note.trim().length<12}>Approve and publish</button>
  </form>}
  <details>
   <summary>Source lineage</summary>
   <dl className="onboarding-facts">
    <div><dt>File</dt><dd>{batch.filename}</dd></div>
    <div><dt>Uploaded</dt><dd>{timestamp(batch.created_at)} · {batch.uploader}</dd></div>
    {batch.imported_at&&<div><dt>Published</dt><dd>{timestamp(batch.imported_at)} · {batch.approver}</dd></div>}
    {batch.review_note&&<div><dt>Approval rationale</dt><dd>{batch.review_note}</dd></div>}
    <div><dt>File fingerprint</dt><dd className="onboarding-fingerprint">{batch.sha256}</dd></div>
   </dl>
  </details>
 </div>;
}
function AliasEditor({label,choices,aliases,onChange}:{label:string;choices:{id:string;label:string}[];aliases:Record<string,string>;onChange:(next:Record<string,string>)=>void}){
 const [from,setFrom]=React.useState('');
 const [to,setTo]=React.useState('');
 return <div className="onboarding-alias">
  <div className="form-grid">
   <label>{label} label in the file<input maxLength={100} value={from} onChange={(event:any)=>setFrom(event.target.value)}/></label>
   <label>Registered {label.toLowerCase()}<select value={to} onChange={(event:any)=>setTo(event.target.value)}><option value="">Choose a match</option>{choices.map(item=><option key={item.id} value={item.id}>{item.label}</option>)}</select></label>
  </div>
  <button className="button secondary" type="button" disabled={!from.trim()||!to} onClick={()=>{onChange({...aliases,[from.trim()]:to});setFrom('');setTo('');}}>Add {label.toLowerCase()} match</button>
  {Object.entries(aliases).map(([key,value])=><div className="onboarding-alias-row" key={key}><span>{key} → {choices.find(item=>item.id===value)?.label??'Outside current scope'}</span>
   <button className="link" type="button" onClick={()=>onChange(Object.fromEntries(Object.entries(aliases).filter(([alias])=>alias!==key)))}>Remove</button>
  </div>)}
 </div>;
}
function ValidationReport({report,source}:{report:Report;source:Source}){
 const questions=report.questions.filter(item=>item.available);
 const blocked=report.questions.filter(item=>!item.available);
 return <section className="onboarding-result">
  <h3>Validation and sample records</h3>
  <p>{report.released_rows} eligible team-quarters · {report.protected_groups} withheld groups · {report.protected_dimensions} withheld dimension scores</p>
  <p>Team-quarters need at least {report.minimum_group_size} eligible staff and survey responses. Respondent details and raw feedback stay out of the preview and published data.</p>
  {!!report.error_count&&<div className="inline-note amber"><strong>{report.error_count} issue{report.error_count===1?'':'s'} block publication</strong><ul>{report.errors.map((issue,index)=><li key={index}>{issue.record?('Source row '+issue.record+' · '):''}{issue.message}</li>)}</ul>{report.error_count>report.errors.length&&<p>Showing the first {report.errors.length} issues.</p>}</div>}
  {!!report.samples.length&&<div className="onboarding-table"><table>
   <thead><tr><th>Team</th><th>Quarter</th><th>Eligible staff</th><th>Responses</th><th>Engagement index</th></tr></thead>
   <tbody>{report.samples.map((sample,index)=><tr key={index}><td>{sample.team}</td><td>{sample.period}</td><td>{sample.headcount}</td><td>{sample.responses}</td><td>{sample.engagement==null?'Unavailable':sample.engagement.toFixed(1)+' points'}</td></tr>)}</tbody>
  </table></div>}
  {report.samples.some(sample=>Object.keys(sample.measures??{}).length>0)&&<details>
   <summary>Preview mapped measures</summary>
   {report.samples.map((sample,index)=><div key={index}>
    <h4>{sample.team} · {sample.period}</h4>
    <dl className="onboarding-facts">
     {Object.entries(sample.measures??{}).map(([key,value])=><div key={key}><dt>{source.fields.find(field=>field.key===key)?.label}</dt><dd>{value.toLocaleString()}{measureUnits[key]??' points'}</dd></div>)}
    </dl>
   </div>)}
  </details>}
  {report.released_rows>0&&<details><summary>Missing metric values</summary><ul>
   {Object.entries(report.missing_metrics).map(([key,count])=><li key={key}>{source.fields.find(field=>field.key===key)?.label??'Engagement index'} · {count} of {report.released_rows} team-quarters</li>)}
  </ul></details>}
  <h3>Questions this dataset can answer</h3>
  {questions.length?<ul>{questions.map(item=><li key={item.question}>{item.question}</li>)}</ul>:<p>Finish validation with at least one eligible team-quarter to release answers from this batch.</p>}
  <details>
   <summary>What needs more data ({blocked.length})</summary>
   <ul className="onboarding-questions">{blocked.map(item=><li key={item.question}><strong>{item.question}</strong><p>{item.requirements}</p></li>)}</ul>
  </details>
 </section>;
}
