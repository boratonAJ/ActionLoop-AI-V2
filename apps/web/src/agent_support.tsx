import {download} from './api.js';
import type {GuidancePassage,RetrievalDetails,Row} from './types.js';

function timeLabel(value:string|undefined){if(!value)return 'Not recorded';const d=new Date(value);return Number.isFinite(d.getTime())?d.toLocaleString():value;}

export function LiveIssue({issue}:{issue:Row}){
 return <div className="live-issue" data-testid="stored-live-issue">
  <strong>{issue.code}</strong><p>{issue.operator_action}</p>
  <p className="muted">Reference: <code>{issue.diagnostic_id}</code></p>
  {(issue.contract_field||issue.contract_rule)&&<p className="muted">Field: {issue.contract_field??'not supplied'} · Rule: {issue.contract_rule??'not supplied'}{issue.contract_passage_index!==undefined?` · Passage index: ${issue.contract_passage_index}`:''}</p>}
  <small>No intervention was executed. Invalid live wording is not displayed or retained in this history.</small>
 </div>
}

export function LiveStatusPanel({value,loading,error,expanded,onExpanded,onRefresh,selected}:{value:Row|null;loading:boolean;error:string|null;expanded:boolean;onExpanded:(v:boolean)=>void;onRefresh:()=>void;selected:boolean}){
 const latest=value?.last_attempt;
 const stateLabel=!latest?'No recorded live attempt':latest.state==='success'?'Last live answer accepted':latest.state==='skipped'?'Last live request skipped':latest.state==='blocked'?'Last live request blocked':'Last live attempt failed';
 return <section className="live-status-panel" aria-label="Saved live AI status" data-testid="live-status-panel">
  <button type="button" className="live-status-heading" aria-expanded={expanded} onClick={()=>onExpanded(!expanded)}>
   <span>{stateLabel}</span><span aria-hidden="true">{expanded?'−':'+'}</span>
  </button>
  <small>{selected?(value?.model_mode==='mock'?'Offline preview requested':'Live model requested'):'Local analytics selected'} · Saved status</small>
  {expanded&&<div className="live-status-content">
   <p>Send a supported question with the model option selected to request a presentation of the calculated evidence.</p>
   {loading&&<p role="status">Loading your saved status…</p>}
   {error&&<p role="alert">Could not load saved status: {error}</p>}
   {value&&<><p>Server configuration: <strong>{value.configured?(value.model_mode==='mock'?'offline model preview enabled':'live requests enabled'):'optional model unavailable'}</strong></p>
    {latest&&<p>Last attempt: {timeLabel(latest.checked_at)} · {latest.state}</p>}
    {value.last_success&&<p>{value.last_success.model_mode==='mock'?'Last accepted offline preview':'Last accepted live response'} · {timeLabel(value.last_success.checked_at)}</p>}
    {value.last_failure&&<div><h4>Most recent saved error</h4><p className="muted">{timeLabel(value.last_failure.checked_at)}{latest?.state==='success'?' · Historical error; a later attempt succeeded.':''}</p><LiveIssue issue={value.last_failure.issue}/></div>}
    {!value.last_failure&&<p>No live errors have been recorded for your account since this feature was installed.</p>}
    {(value.attempts?.length??0)>1&&<details><summary>Recent attempts ({value.attempts.length})</summary><div className="attempt-list">{value.attempts.map((a:Row)=><details key={a.id}><summary>{timeLabel(a.checked_at)} · {a.state}</summary>{a.issue?<LiveIssue issue={a.issue}/>:<p>{a.model_mode==='mock'?'Offline preview accepted.':'Live answer accepted after evidence checks.'}</p>}</details>)}</div></details>}
   </>}
   <button type="button" className="link" onClick={onRefresh} disabled={loading}>Refresh saved status (no paid call)</button>
   <p className="muted">Only your account’s events are shown. Clearing chat history does not erase audit events. Questions, rejected answers, API keys and raw employee data are not saved in this diagnostic history.</p>
  </div>}
 </section>
}

// References are developer-maintained, not arbitrary model output or HTML.
const readingHosts=new Set(['docs.scipy.org','www.itl.nist.gov','bcallaway11.github.io']);
function checkedURL(value:unknown):string|null{
 if(typeof value!=='string')return null;
 try{const u=new URL(value);return u.protocol==='https:'&&readingHosts.has(u.hostname)&&!u.username&&!u.password?u.href:null}catch{return null}
}

export function LearningSupport({support,openDocument}:{support:Row;openDocument:(id:string)=>void}){
 const [error,setError]=React.useState('');
 return <details className="learning-support" data-testid="learning-support">
  <summary>Terms, calculations & supporting readings</summary>
  <p>{support.boundary}</p>
  <h4>Understand this analysis</h4>
  {support.terms.map((term:Row)=><details className="glossary-term" key={term.id}><summary>{term.label}</summary>
   <p>{term.definition}</p><dl><dt>Unit</dt><dd>{term.unit}</dd><dt>Denominator / eligible units</dt><dd>{term.denominator}</dd><dt>Calculation</dt><dd>{term.calculation}</dd><dt>How to interpret it</dt><dd>{term.interpretation}</dd></dl>
   <p className="muted">Method references: {term.reference_ids.join(', ')}</p>
  </details>)}
  <h4>Approved document references</h4>
  {support.supporting_documents.length?<div className="evidence-pills">{support.supporting_documents.map((d:Row)=><button type="button" key={d.chunk_id} onClick={()=>openDocument(d.source_id)}>{d.title} · v{d.version}</button>)}</div>:<p>No approved document matched this query. No supporting document was invented.</p>}
  <h4>Calculation definitions and further reading</h4>
  {support.references.map((r:Row)=>{const url=checkedURL(r.url);return <div className="reading-reference" key={r.id}><strong>{url?<a href={url} target="_blank" rel="noopener noreferrer" referrerPolicy="no-referrer">{r.title} ↗</a>:r.title}</strong><p>{r.publisher} · {r.kind.replaceAll('_',' ')}</p>{r.path&&<code>{r.path}</code>}<p>{r.note}</p></div>})}
  <p className="muted">Public links checked {support.references_checked_at}. External pages require internet access and may change. Definitions are bundled for offline use.</p>
  <button type="button" className="link" onClick={async()=>{setError('');try{await download('/agent/learning-guide','ActionLoop_Analytics_Reading_Companion.md')}catch(e:any){setError(e.message)}}}>Download analytics reading companion (.md)</button>
  {error&&<p role="alert">{error}</p>}
 </details>
}

const retrievalLabels:Record<RetrievalDetails['method'],string>={
 lexical:'Lexical retrieval ranks approved sources using keywords (BM25) and hashed term vectors.',
 hybrid:'Hybrid retrieval combines keyword ranking (BM25) with local semantic embeddings.',
 lexical_fallback:'Lexical fallback ranks approved sources using keywords (BM25).',
 not_run:'No guidance search was needed for this answer.',
};
export function ApprovedGuidance({passages,retrieval,openDocument}:{passages:GuidancePassage[];retrieval?:RetrievalDetails|null;openDocument:(id:string)=>void}){
 if(!passages.length&&(!retrieval||retrieval.status==='not_requested'))return null;
 return <section className="approved-guidance" aria-label="Retrieved approved guidance">
  <h4>Supporting sources</h4>
  {retrieval?.status==='conflict'&&<p className="inline-note amber"><strong>Conflicting guidance.</strong> These passages give opposing directions. Check with the policy owner before applying them.</p>}
  {passages.length>0?passages.map(p=><article key={p.chunk_id} className="guidance-passage">
   <header><h5>{p.title}</h5><small>{p.section??'Document body'} · Version {p.version}</small></header>
   <blockquote>{p.excerpt}</blockquote>
   <button className="link" type="button" onClick={()=>openDocument(p.source_id)}>Open approved document</button>
  </article>):<p>No sufficiently relevant approved guidance was found.</p>}
  {retrieval&&<details className="retrieval-method"><summary>How sources were found</summary>
   <p>{retrievalLabels[retrieval.method]}</p>
   {retrieval.fallback_reason&&<p>{retrieval.fallback_reason==='index_mismatch'?'The stored vector index needs to be refreshed.':'Local embeddings are unavailable.'}</p>}
  </details>}
 </section>
}
