import {GrowthWorkspace,GrowthPlanFields,GrowthEvaluationDetails,GrowthMeasureLabel,EvaluationTrend,evaluationMetric} from './growth.js';
import {ReportingWorkspace} from './reporting.js';
import {LiveStatusPanel,LiveIssue,LearningSupport,ApprovedGuidance} from './agent_support.js';
import {DatasetOnboarding} from './onboarding.js';
import {SourceSystems,TrialWorkbench,BenefitLedger,DeploymentStatus} from './platform.js';
import {APIError,api,post,useQuery,setSession,principal,renew,clearSession,download} from './api.js';
import type {OnboardingContext} from './store.js';
import {useStore,getState,setState,filters,resetFilters,restoreFilters,applyAgent,askQuestion,askDashboard,refresh,toast,clearStore,query} from './store.js';
import {LineChart,Bars,Scatter,Histogram,Heatmap,DataTable,ReadableValue,fmt,palette} from './charts.js';
import type {DistributionBin} from './charts.js';
import type {User,Row,View,Bootstrap,Dashboard,AgentResponse,AnalyticalEvidence,Clarification,DashboardContext,GrowthContext,Proposal,Context,VerifiedInsight} from './types.js';

const titles:Record<View,string>={overview:'Executive overview',teams:'Team health & performance',feedback:'Feedback intelligence',interventions:'Interventions & approvals',impact:'Impact & learning',analytics:'Analytics workbench',governance:'Data & governance',reporting:'Management reporting & accountability',growth:'Growth & development'};
const analystRoles=['org_admin','platform_admin','hr_partner','people_analyst'];
const reviewerRoles=['org_admin','platform_admin','hr_partner','approver'];
const editorRoles=[...analystRoles,'team_manager'];
const workflowRefreshInterval=10000;
const costLabels:Record<string,string>={software:'Software',implementation:'Implementation',integration:'Integration',training:'Training',management_time:'Management time',evaluation:'Evaluation',delivery:'Operational delivery'};
function human(s:string){return s.replaceAll('_',' ').replace(/^./,c=>c.toUpperCase())}
function money(n:number){return n.toLocaleString(undefined,{style:'currency',currency:'USD',maximumFractionDigits:0})}
function inSelectedScope(b:Bootstrap,context:Context,teamId:string){const team=b.teams.find(t=>t.id===teamId);if(!team)return false;const dep=b.departments.find(d=>d.id===team.department_id);return (!context.team_ids.length||context.team_ids.includes(teamId))&&(!context.department_id||team.department_id===context.department_id)&&(!context.unit_id||dep?.unit_id===context.unit_id)}
function scopeName(b:Bootstrap,context:Context){
 if(context.team_ids.length===1)return b.teams.find(team=>team.id===context.team_ids[0])?.name??'Selected team';
 if(context.team_ids.length)return `${context.team_ids.length} selected teams`;
 return b.departments.find(department=>department.id===context.department_id)?.name
  ??b.units.find(unit=>unit.id===context.unit_id)?.name??'All authorized teams';
}
function Brand({compact=false,dark=false}:{compact?:boolean;dark?:boolean}){return <a className={'brand '+(dark?'dark':'')} href="#" onClick={(e:any)=>e.preventDefault()} aria-label="ActionLoop AI"><img src="/assets/favicon.svg" alt=""/><span><strong>ActionLoop <em>AI</em></strong>{!compact&&<small>Engagement-to-Performance Intelligence</small>}</span></a>}
function Icon({name}:{name:string}){const paths:Record<string,ReactNode>={spark:<><path d="m12 3 2.3 6.7L21 12l-6.7 2.3L12 21l-2.3-6.7L3 12l6.7-2.3Z"/><path d="M20 2v4m-2-2h4"/></>,chart:<><path d="M4 20V4m0 16h16"/><path d="m7 14 4-4 4 2 5-7"/></>,team:<><circle cx="9" cy="7" r="3"/><path d="M3 21v-3a6 6 0 0 1 12 0v3M16 5a3 3 0 0 1 0 6m2 4a5 5 0 0 1 3 4v2"/></>,check:<><path d="m5 12 4 4L19 6"/></>,shield:<><path d="m12 3 8 3v6c0 5-8 9-8 9s-8-4-8-9V6Z"/><path d="m8 12 3 3 5-6"/></>,arrow:<path d="M4 12h16m-6-6 6 6-6 6"/>,close:<path d="m6 6 12 12M6 18 18 6"/>,send:<><path d="m3 3 18 9-18 9 4-9Z"/><path d="M7 12h14"/></>,book:<><path d="M3 4h7l2 2 2-2h7v16h-7l-2 2-2-2H3Z"/><path d="M12 6v16"/></>,bell:<><path d="M5 17h14l-2-3V9a5 5 0 0 0-10 0v5Z"/><path d="M10 21h4"/></>,target:<><circle cx="12" cy="12" r="9"/><circle cx="12" cy="12" r="5"/><circle cx="12" cy="12" r="1"/></>,chevron:<path d="m8 4 8 8-8 8"/>,expand:<path d="M9 4H4v5m11-5h5v5M4 15v5h5m11-5v5h-5"/>,split:<path d="M3 5h18v14H3zM14 5v14"/>,minimize:<path d="M5 12h14"/>,download:<><path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/></>};return <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]??paths.chart}</svg>}
function Button({children,onClick,secondary=false,disabled=false,type='button',className='',...rest}:any){return <button type={type} className={(secondary?'button secondary':'button')+' '+className} disabled={disabled} onClick={onClick} {...rest}>{children}</button>}
function Panel({title,eyebrow,action,children,className='',headingId}:{title:string;eyebrow?:string;action?:ReactNode;children?:ReactNode;className?:string;headingId?:string}){return <section className={'panel '+className}><div className="panel-heading"><div>{eyebrow&&<span className="eyebrow">{eyebrow}</span>}<h2 id={headingId} tabIndex={headingId?-1:undefined}>{title}</h2></div>{action}</div>{children}</section>}
function Badge({children,tone='neutral'}:{children?:ReactNode;tone?:string}){return <span className={'badge '+tone}>{children}</span>}
function Status({value}:{value:string}){return <Badge tone={['approved','active','completed','evaluated','closed','published','released_synthetic_only'].includes(value)?'teal':['rejected','failed','gate_failed'].includes(value)?'red':['submitted','under_review','review_required','revision_requested'].includes(value)?'amber':'neutral'}>{human(value)}</Badge>}
function ErrorBox({message,retry}:{message:string;retry?:()=>void}){return <div className="error-box" role="alert"><strong>Unable to complete this request</strong><p>{message}</p>{retry&&<Button secondary onClick={retry}>Try again</Button>}</div>}
function Loading({label='Loading authorized data…'}:{label?:string}){return <div className="loading" role="status"><span className="spinner"/>{label}</div>}
function Empty({title,children}:{title:string;children?:ReactNode}){return <div className="empty"><Icon name="book"/><h3>{title}</h3><p>{children}</p></div>}
function SourceNote({children}:{children?:ReactNode}){return <p className="source-note">{children??'Source: persisted fictional team aggregates. Small-cell suppression applied.'}</p>}
async function act(fn:()=>Promise<any>,message='Saved'){try{await fn();refresh();toast(message)}catch(e:any){toast(e.message)}}
type EvidenceFinding=Pick<AgentResponse['answer'],'summary'|'observations'>&{uncertainties?:string[]};
async function openEvidence(id:string,reading?:{analysis?:AnalyticalEvidence|null;finding?:EvidenceFinding|null}){
 const user=principal();
 try{
  const value=await api<Row>('/evidence/'+id);
  if(!user||principal()?.id!==user.id||principal()?.org_id!==user.org_id)return;
  setState({evidence:{...value,kind:'metric',...reading}});
 }catch(e:any){toast(e.message)}
}
async function openDocument(id:string,approvedOnly=false){
 try{const value=await api<Row>('/knowledge/'+id+(approvedOnly?'?approved_only=true':''));
  setState({evidence:{kind:'document',...value,showAuditDetails:!approvedOnly}});
 }catch(e:any){toast(e.message)}
}
const openApprovedDocument=(id:string)=>openDocument(id,true);

function Landing({onEnter}:{onEnter:()=>void}){
 return <div className="landing"><header className="landing-header"><Brand dark/><nav><a href="#how-it-works">How it works</a><a href="#governance">Built for trust</a><Button onClick={onEnter}>Open workspace <Icon name="arrow"/></Button></nav></header>
 <main><section className="hero"><div className="hero-copy"><span className="hero-kicker"><span/> HUMAN-GOVERNED DECISION INTELLIGENCE</span><h1>From engagement signals<br/>to <em>accountable action.</em></h1><p>Know where to focus. Understand the evidence. Put the right intervention in motion—and learn whether it worked.</p><div className="hero-actions"><Button onClick={onEnter}>Explore the live workspace <Icon name="arrow"/></Button><a href="#how-it-works">See the decision loop <span>↗</span></a></div><div className="hero-trust"><Icon name="shield"/><span>Fictional data. Real calculations. Human approval.</span></div></div>
 <div className="hero-visual"><div className="hero-glow"/><div className="mini-window"><div className="mini-toolbar"><i/><i/><i/><span>ACTIONLOOP / DECISION WORKSPACE</span></div><div className="mini-question"><span className="ai-glyph">✦</span><div><small>ASK ACTIONLOOP</small><strong>Which team needs attention—and why?</strong></div></div><div className="signal-line"><span/><span/><span/><span/><span/><span/><span/><span/></div><div className="mini-evidence"><span className="icon-tile teal"><Icon name="chart"/></span><div><b>Evidence, not assumptions</b><small>Comparable trends · Authorized scope · Source citations</small></div><Badge tone="teal">Grounded</Badge></div><div className="mini-evidence"><span className="icon-tile violet"><Icon name="target"/></span><div><b>A plan you can review</b><small>Named owner · Cost assumptions · Evaluation design</small></div></div><div className="approval-line"><Icon name="shield"/><span>Independent approval required</span><span>→</span></div><div className="mini-footer"><span>OBSERVE</span><i>→</i><span>ACT</span><i>→</i><span>LEARN</span></div></div><div className="floating-note"><span>✓</span><div><b>The loop stays open</b><small>Until impact is evaluated.</small></div></div></div></section>
 <section className="tagline"><span>Intelligent Insights.</span><span>Smarter Actions.</span><span>Measurable Impact.</span></section>
 <section id="how-it-works" className="landing-section"><div className="section-title"><span className="eyebrow">ONE CONNECTED WORKFLOW</span><h2>The answer is only the beginning.</h2><p>From the first analytical question to a reviewed organizational lesson, every action stays connected to its evidence.</p></div><div className="feature-grid">{[
  ['01','Observe & diagnose','chart','Explore engagement, business outcomes and feedback in one authorized view. Ask a question and watch the relevant charts respond.'],
  ['02','Recommend & intervene','target','Turn an evidence-backed suggestion into an editable proposal. Review, approve, assign and track it—with a person accountable at every step.'],
  ['03','Evaluate & learn','book','Compare baseline and follow-up outcomes, inspect limitations, and capture reviewed lessons. Never mistake a correlation for proven impact.']
 ].map(([n,title,icon,text])=><article key={n}><div className="feature-top"><Icon name={icon}/><span>{n}</span></div><h3>{title}</h3><p>{text}</p></article>)}</div></section>
 <section id="governance" className="trust-section"><div><span className="eyebrow">TRUST IS PART OF THE WORKFLOW</span><h2>Designed to support people.<br/>Not to surveil them.</h2></div><div className="trust-grid"><p><Icon name="shield"/><span><b>Scoped by design</b>Tenant and team permissions, aggregate reporting and small-cell suppression.</span></p><p><Icon name="check"/><span><b>People stay in control</b>Independent approvals. No autonomous employment decisions.</span></p><p><Icon name="book"/><span><b>Know the limits</b>Source-linked evidence, explicit uncertainty and synthetic-data labels.</span></p></div></section>
 <section className="landing-cta"><div><h2>Start with a better question.</h2><p>Follow a fictional business question from evidence through approval and evaluation.</p></div><Button onClick={onEnter}>Open ActionLoop AI <Icon name="arrow"/></Button></section></main><footer className="landing-footer"><Brand compact/><span>Synthetic demonstration · Not organizational validation or production acceptance</span></footer></div>
}
const demoAccounts = [
 ['admin','Administrator'], ['analyst','Analyst'], ['approver','Approver'], ['executive','Executive'],
 ['manager','Team manager'], ['hr','HR partner'], ['reviewer1','Reviewer 1'], ['reviewer2','Reviewer 2'],
 ['auditor','Auditor'], ['care','Northstar Care administrator'], ['factory','Atlas Manufacturing administrator'],
];
function Login({onSuccess,onBack}:{onSuccess:(u:User)=>void;onBack:()=>void}){
 const emailInput=React.useRef<HTMLInputElement|null>(null);
 const passwordInput=React.useRef<HTMLInputElement|null>(null);
 const credentialsInput=React.useRef<HTMLInputElement|null>(null);
 const [busy,setBusy]=React.useState(false),[error,setError]=React.useState('');
 const [filling,setFilling]=React.useState(false),[visible,setVisible]=React.useState(false),[fileNotice,setFileNotice]=React.useState('');
 const localDemo=['localhost','127.0.0.1','[::1]'].includes(window.location.hostname);

 function chooseRole(role:string){
  if(!role||!emailInput.current||!passwordInput.current)return;
  emailInput.current.value=role+'@actionloop.local';
  passwordInput.current.value='';
  setVisible(false);setError('');setFileNotice('');
  passwordInput.current.focus();
 }
 function chooseCredentialsFile(){
  if(!emailInput.current?.value.trim()){
   setError('Choose a workspace account or enter your email first.');
   emailInput.current?.focus();
   return;
  }
  credentialsInput.current?.click();
 }
 async function fillFromFile(input:HTMLInputElement){
  const file=input.files?.[0];
  input.value='';
  if(!file)return;
  const email=emailInput.current?.value.trim().toLowerCase();
  if(passwordInput.current)passwordInput.current.value='';
  setFilling(true);setError('');setFileNotice('');setVisible(false);
  try{
   if(file.size>32*1024)throw new Error();
   const contents=await file.text();
   const entry=contents.split(/\r?\n/).map(line=>line.trim().match(/^([^\s]+@actionloop\.local)[ \t]+([^\s]+)$/i))
    .filter(matches=>matches?.[1].toLowerCase()===email);
   if(entry.length!==1||!entry[0]){
    setError('The selected file has no unique entry for this email.');
    return;
   }
   if(emailInput.current?.value.trim().toLowerCase()!==email||!passwordInput.current)return;
   passwordInput.current.value=entry[0][2];
   setFileNotice('Password filled for '+email+'. Select Enter workspace to sign in.');
   passwordInput.current.focus();
  }catch{
   setError('Could not read the sign-in file. Try another file or enter your password.');
  }finally{setFilling(false);}
 }
 async function submit(e:{preventDefault:()=>void;currentTarget:HTMLFormElement}){
  e.preventDefault();
  if(busy||filling)return;
  const fields=new FormData(e.currentTarget);
  const email=fields.get('email'),password=fields.get('password');
  setBusy(true);setError('');setFileNotice('');setVisible(false);
  try{
   const r=await post('/auth/login',{email,password});
   setSession(r.access_token,r.user);onSuccess(r.user);
  }catch(err){
   if(err instanceof APIError&&err.status===401&&localDemo){
    setError('Email or password is incorrect. Check the account and try again.');
   }else setError(err instanceof Error?err.message:'Sign-in failed. Try again.');
  }finally{setBusy(false);}
 }

 return <div className="login-page">
  <div className="login-story"><Brand/><div><span className="eyebrow">THE NEXT STEP IS AN INFORMED ONE.</span><h1>Intelligent Insights.<br/><em>Smarter Actions.</em><br/>Measurable Impact.</h1><p>A secure, human-governed workspace connecting organizational signals to decisions, implementation and learning.</p></div><small>Every demonstration organization and observation is fictional.</small></div>
  <div className="login-form-wrap">
   <button className="link back" onClick={onBack}>← Back to ActionLoop AI</button>
   <form onSubmit={submit} className="login-form">
    <h2>Sign in to ActionLoop</h2>
    {!localDemo&&<p className="muted">Use the workspace account provided by your administrator.</p>}
    {localDemo&&<label>Workspace account<select defaultValue="" disabled={busy||filling} onChange={(event:any)=>{chooseRole(event.currentTarget.value);event.currentTarget.value='';}}>
     <option value="">Select an account or enter your email</option>
     {demoAccounts.map(([key,label])=><option key={key} value={key}>{label}</option>)}
    </select></label>}
    <label>Email<input ref={emailInput} autoFocus name="email" type="email" autoComplete="username" required readOnly={busy||filling} onInput={()=>{
     if(fileNotice&&passwordInput.current)passwordInput.current.value='';
     setFileNotice('');
    }}/></label>
    <label>Password<input ref={passwordInput} name="password" type={visible?'text':'password'} autoComplete="current-password" required readOnly={busy||filling}/></label>
    <div className="login-password-actions">
     <button className="link" type="button" aria-pressed={visible} onClick={()=>setVisible(value=>!value)}>{visible?'Hide password':'Show password'}</button>
     {localDemo&&<button className="link" type="button" disabled={busy||filling} onClick={chooseCredentialsFile}>{filling?'Reading file…':'Use a sign-in file'}</button>}
    </div>
    {localDemo&&<input ref={credentialsInput} type="file" accept=".txt,text/plain" hidden onChange={(event:any)=>void fillFromFile(event.currentTarget)}/>}
    {error&&<div className="error-inline" role="alert">{error}</div>}
    {fileNotice&&<p className="login-status" role="status">{fileNotice}</p>}
    <Button type="submit" disabled={busy||filling}>{busy?'Signing in…':'Enter workspace'}<Icon name="arrow"/></Button>
   </form>
  </div>
 </div>
}
function Filters({b}:{b:Bootstrap}){
 const s=useStore(),c=s.context;const deps=b.departments.filter(d=>!c.unit_id||d.unit_id===c.unit_id);const dids=new Set(deps.map(d=>d.id));const teams=b.teams.filter(t=>(!c.department_id||t.department_id===c.department_id)&&dids.has(t.department_id));
 return <div className="filter-bar"><label>Business unit<select aria-label="Business unit" value={c.unit_id??''} onChange={(e:any)=>filters({unit_id:e.target.value||null,department_id:null,team_ids:[]})}><option value="">All authorized units</option>{b.units.map(u=><option key={u.id} value={u.id}>{u.name}</option>)}</select></label><label>Department<select aria-label="Department" value={c.department_id??''} onChange={(e:any)=>filters({department_id:e.target.value||null,team_ids:[]})}><option value="">All eligible departments</option>{deps.map(d=><option key={d.id} value={d.id}>{d.name}</option>)}</select></label><label>Team<select aria-label="Team" value={c.team_ids.length===1?c.team_ids[0]:c.team_ids.length>1?'__many':''} onChange={(e:any)=>filters({team_ids:e.target.value?[e.target.value]:[]})}><option value="">All eligible teams</option>{c.team_ids.length>1&&<option value="__many">{c.team_ids.length} AI-selected teams</option>}{teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label><Button secondary onClick={resetFilters}>Reset filters</Button>{s.beforeAgent&&<button className="ai-filter" onClick={restoreFilters}><Icon name="spark"/> AI-applied view · Restore</button>}</div>
}
const contextualMetrics=new Set(['engagement','participation','productivity','quality','absence_rate','turnover_rate','customer_satisfaction','safety_incidents']);

function DashboardAsk({orgId,source,metric,period,lag,method}:{orgId:string;source:string;metric:string;period:string;lag?:number;method?:string}){
 const context=useStore().context;
 return <button type="button" className="link dashboard-ask" disabled={context.period!==period}
  onClick={()=>askDashboard({org_id:orgId,source_id:source,metric,lag,method})}>Ask ActionLoop about this</button>
}
function Kpi({metric,orgId}:{metric:Row;orgId:string}){
 const change=metric.change,good=typeof change==='number'&&(metric.direction==='lower'?change<0:change>0);const numeric=typeof metric.value==='number';
 return <article className="kpi-card"><div className="kpi-label"><span>{metric.label}</span><span className="metric-info" title={metric.definition} tabIndex={0}>i</span></div><div className="kpi-value">{numeric?fmt(metric.value,metric.unit==='actions'||metric.unit==='teams'||metric.unit==='count'?0:1):'—'}<small>{metric.unit==='%'?'%':metric.unit==='points'?' / 100':metric.unit==='index'?' index points':''}</small></div><div className="kpi-change">{typeof change==='number'?<span className={good?'positive':'negative'}>{change>=0?'↑':'↓'} {fmt(Math.abs(change),1)} {metric.unit==='%'?'percentage points':'points'} <small>vs. previous quarter</small></span>:<span className="muted">{metric.period==='current workflow state'?'Current workflow state':'No comparable previous value'}</span>}</div>{contextualMetrics.has(metric.key)&&<DashboardAsk orgId={orgId} source={'kpi:'+metric.key} metric={metric.key} period={metric.period}/>}<details><summary>Definition & coverage</summary><p>{metric.definition}</p><p>Denominator: {fmt(metric.denominator_value,0)} · {metric.denominator}</p><p>Period: {metric.period}. Target: {metric.target??'not configured'}.</p><p>Previous: {fmt(metric.previous)} · Relative change: {fmt(metric.relative_change)}%. Year ago: {fmt(metric.year_ago)}.</p><p>{metric.warning}</p></details></article>
}
function TeamTable({rows,b}:{rows:Row[];b:Bootstrap}){
 const [search,setSearch]=React.useState(''),[page,setPage]=React.useState(0);const selected=rows.filter(r=>(r.team+' '+r.department).toLowerCase().includes(search.toLowerCase()));const size=12;const safePage=Math.min(page,Math.max(0,Math.ceil(selected.length/size)-1));
 return <><div className="table-tools"><input aria-label="Search team table" placeholder="Find a team or department…" value={search} onChange={(e:any)=>{setSearch(e.target.value);setPage(0)}}/><span>{selected.length} released teams</span></div><div className="table-scroll"><table className="team-table"><thead><tr><th>Team</th><th>Engagement</th><th>Quarter change</th><th>Absence</th><th>Productivity</th><th>Attention</th><th/></tr></thead><tbody>{selected.slice(safePage*size,(safePage+1)*size).map(r=><tr key={r.team_id}><td><strong>{r.team}</strong><small>{r.department}</small></td><td><div className="table-score"><span style={{width:`${r.engagement??0}%`}}/><b>{fmt(r.engagement)}</b></div></td><td className={(r.delta??0)<0?'negative':'positive'}>{r.delta!==null?(r.delta>=0?'+':'')+fmt(r.delta)+' points':'Not comparable'}</td><td>{fmt(r.absence_rate,2)}%</td><td>{fmt(r.productivity)}</td><td><Badge tone={(r.score??0)>=35?'amber':'neutral'}>{fmt(r.score,0)} / 100</Badge></td><td><button className="icon-button" aria-label={'Inspect '+r.team} onClick={()=>{filters({team_ids:[r.team_id]});setState({view:'teams'})}}><Icon name="chevron"/></button></td></tr>)}</tbody></table></div><div className="pagination"><span>Showing {selected.length?safePage*size+1:0}–{Math.min((safePage+1)*size,selected.length)} of {selected.length}</span><button disabled={safePage===0} onClick={()=>setPage(safePage-1)}>Previous</button><button disabled={(safePage+1)*size>=selected.length} onClick={()=>setPage(safePage+1)}>Next</button></div></>
}
function Overview({d,b}:{d:Dashboard;b:Bootstrap}){
 const first=['engagement','productivity','turnover_rate','active_interventions'];const secondary=['participation','absence_rate','quality','teams_attention','completion_rate'];const top=d.teams[0];
 const scope=scopeName(b,useStore().context);
 return <><div className="kpi-grid primary-kpis">{first.map(k=><Kpi key={k} orgId={b.user.org_id} metric={d.kpis.find(m=>m.key===k)!}/>)}</div><div className="grid-two"><Panel title="Engagement & business performance" eyebrow="OBSERVE" action={<Badge tone="teal">Observed · {d.trend.length} quarters</Badge>}><LineChart data={d.trend} series={[{key:'engagement',label:'Engagement',unit:'points'},{key:'productivity',label:'Productivity',unit:'index'}]} title="Engagement and productivity by quarter" scope={scope} onPoint={r=>filters({period:r.period})}/><SourceNote>Separate axes and units. A shared trend is not evidence of a causal relationship.</SourceNote><DashboardAsk orgId={b.user.org_id} source="chart:engagement_trend" metric="engagement" period={d.period}/></Panel><Panel title="Where to focus" eyebrow="DIAGNOSE" action={<button className="link" onClick={()=>setState({view:'teams'})}>All teams →</button>}><Bars data={d.teams.slice(0,5)} label="team" value="score" title="Highest attention scores" max={100}/><div className="inline-note">Ranked using deterioration, persistence, operational change, dimensions and response coverage—not low engagement alone.</div></Panel></div>
 <div className="kpi-grid secondary-kpis">{secondary.map(k=><Kpi key={k} orgId={b.user.org_id} metric={d.kpis.find(m=>m.key===k)!}/>)}</div>
 <div className="grid-two"><Panel title="Department comparison" action={<Badge>{d.departments.length} eligible departments</Badge>}><Bars data={d.departments} label="department" value="engagement" title="Engagement by department" max={100}/><DashboardAsk orgId={b.user.org_id} source="chart:department_comparison" metric="engagement" period={d.period}/></Panel><Panel title="Organizational attention matrix" action={<button className="link" onClick={()=>askQuestion('Which team needs attention this quarter, and why?')}>Ask ActionLoop ↗</button>}><Scatter data={d.teams} title="Engagement versus absenteeism" context={`${scope} · ${d.period}`} onSelect={r=>{filters({team_ids:[r.team_id]});setState({view:'teams'})}}/><SourceNote>Each point represents one released team. Amber indicates a score at or above the review threshold.</SourceNote><div className="insight-callout"><span className="ai-glyph">✦</span><p><strong>Start with the evidence.</strong> {top?`${top.team} has the highest relative attention score in this view.`:'No teams are currently rankable.'} Ask the assistant to inspect the contributing factors.</p></div></Panel></div>
 <Panel title="Team comparison" eyebrow="EXPLORE THE ORGANIZATION" action={<DashboardAsk orgId={b.user.org_id} source="chart:team_comparison" metric="engagement" period={d.period}/>}><TeamTable rows={d.teams} b={b}/></Panel><Portfolio d={d}/><CoverageNotice d={d}/></>
}
function Portfolio({d}:{d:Dashboard}){return <Panel title="Intervention portfolio" action={<button className="link" onClick={()=>setState({view:'interventions'})}>Open intervention workspace →</button>}><div className="portfolio-strip">{Object.entries(d.portfolio as Record<string,number>).filter(([k,n])=>n>0).map(([k,n])=><div key={k}><strong>{n}</strong><Status value={k}/></div>)}</div><SourceNote>Current workflow state, not a historical-quarter reconstruction. Financial impact is not established.</SourceNote></Panel>}
function CoverageNotice({d}:{d:Dashboard}){return <div className="coverage-banner"><Icon name="shield"/><span><strong>{d.quality.released_rows.toLocaleString()} released team-quarter observations</strong> of {d.quality.total_authorized_rows.toLocaleString()} in the selected historical scope. {d.quality.suppressed_rows} protected cells stay out of every rollup. Missing values are not imputed.</span><button className="link" onClick={()=>setState({view:'governance'})}>Inspect coverage →</button></div>}
function Teams({d,b}:{d:Dashboard;b:Bootstrap}){
 const team=d.teams.length===1?d.teams[0]:null;
 const scope=scopeName(b,useStore().context);
 return <><div className="section-intro"><div><h2>{team?team.team:'From organization to team.'}</h2><p>{team?'Inspect the complete, authorized team context before proposing an action.':'Select a team to connect its trends, dimensions, business outcomes and feedback.'}</p></div><Button onClick={()=>askQuestion('Which team needs attention this quarter, and why?')}><Icon name="spark"/> Diagnose this view</Button></div>
 {team&&<div className="context-strip"><span>Eligible workforce <b>{team.headcount}</b></span><span>Survey responses <b>{team.responses}</b></span><span>Participation <b>{fmt(team.participation)}%</b></span><span>Work arrangement <b>{team.context?.work_arrangement??'Not available'}</b></span><span>Restructuring <b>{team.context?.restructuring?'Recorded':'Not recorded'}</b></span></div>}
 <div className="grid-two"><Panel title="Engagement history" action={<DashboardAsk orgId={b.user.org_id} source="chart:engagement_trend" metric="engagement" period={d.period}/>}><LineChart data={d.trend} series={[{key:'engagement',label:'Engagement',unit:'points'}]} title="Engagement index by quarter" scope={scope}/></Panel><Panel title="Engagement dimensions"><Bars data={d.dimensions} title="Dimension score" max={100}/></Panel></div>
 <div className="grid-two"><Panel title="Workforce outcomes" action={<DashboardAsk orgId={b.user.org_id} source="chart:workforce_outcomes" metric="absence_rate" period={d.period}/>}><LineChart data={d.trend} series={[{key:'absence_rate',label:'Absenteeism',unit:'%'},{key:'turnover_rate',label:'Turnover',unit:'%'}]} title="Absenteeism and voluntary turnover by quarter" scope={scope}/></Panel><Panel title="Approved aggregate concerns"><Bars data={d.feedback} label="theme" value="prevalence" title="Theme prevalence" max={100} unit="%"/><SourceNote>Simulated multi-label aggregates. Not results of an organizationally validated NLP model.</SourceNote></Panel></div>
 <Panel title="Dimension heatmap" action={<Badge>All released teams · Scroll to explore</Badge>}><Heatmap rows={d.heatmap} dimensions={b.dimensions} onSelect={id=>filters({team_ids:[id]})}/></Panel>
 <div className="grid-two"><Panel title="Tenure distribution"><Bars data={d.tenure} label="label" value="count" title="Eligible workforce by tenure"/><SourceNote>Whole team distributions are withheld when a nonzero tenure bucket is below the privacy threshold.</SourceNote></Panel><Panel title="Prioritization factors"><Bars data={team?Object.entries(team.components).map(([name,score])=>({name:human(name),score})):Object.entries(d.weights).map(([name,value])=>({name:human(name)+' weight',score:Number(value)*100}))} title={team?'Weighted points':'Configured weight (%)'} max={100}/><p className="muted">The final score is down-weighted for limited response coverage. Low-confidence or incompatible observations are not ranked.</p><Button onClick={()=>askQuestion('What intervention should we prioritize for this team?',true)}><Icon name="target"/> Review an intervention suggestion</Button></Panel></div>
 {!team&&<Panel title="Eligible teams"><TeamTable rows={d.teams} b={b}/></Panel>}<CoverageNotice d={d}/></>
}
function ModelReviewDetails({metrics}:{metrics:Row}){
 const classes=(metrics.class_order??[]) as string[];
 const rows=classes.flatMap(theme=>{
  const metric=metrics.classification_report?.[theme];
  return metric?[{theme,precision:metric.precision,recall:metric.recall,f1:metric['f1-score'],sample:metric.support}]:[];
 });
 const confusion=(metrics.confusion_matrix??[]).map((row:number[],index:number)=>({theme:classes[index],...Object.fromEntries(classes.map((name,column)=>[name,row[column]]))}));
 return <details><summary>Model performance and limits</summary>
  <dl className="plain-details"><dt>Training and test separation</dt><dd>{metrics.split}</dd>
   <dt>Groups of matching comments</dt><dd>{metrics.train_groups} in training · {metrics.test_groups} in testing</dd>
   <dt>Release checks</dt><dd>{metrics.release_gate_passed?'Passed. Independent review is still required.':'The model did not meet all release checks.'}</dd>
  </dl>
  {rows.length>0&&<DataTable rows={rows} summary="View scores by feedback theme" columns={[{key:'theme',label:'Feedback theme'},{key:'precision',label:'Precision'},{key:'recall',label:'Recall'},{key:'f1',label:'F1 score'},{key:'sample',label:'Test examples'}]}/>}
  {confusion.length>0&&<DataTable rows={confusion} summary="View assigned versus predicted themes" columns={[{key:'theme',label:'Reviewed theme'},...classes.map(name=>({key:name,label:name}))]}/>}
  {metrics.limitations?.length>0&&<ul>{metrics.limitations.map((text:string)=><li key={text}>{text}</li>)}</ul>}
 </details>;
}
function Feedback({d,b}:{d:Dashboard;b:Bootstrap}){
 const s=useStore(),canAnnotate=analystRoles.includes(b.user.role);const [mode,setMode]=React.useState('themes'),[theme,setTheme]=React.useState('Workload'),[page,setPage]=React.useState(0);
 const status=useQuery<Row>('/feedback/annotation-status',s.refreshTick);const comments=useQuery<Row[]>(canAnnotate&&mode==='review'?`/feedback/comments?offset=${page*6}&limit=6`:null,s.refreshTick);
 const adjudications=useQuery<Row[]>(b.user.role==='org_admin'&&mode==='adjudicate'?'/feedback/adjudication-queue':null,s.refreshTick);
 const trend=d.trend.map(r=>({...r,prevalence:d.theme_trend.find((t:Row)=>t.period===r.period&&t.theme===theme)?.prevalence??null}));
 return <><div className="subtabs"><button className={mode==='themes'?'active':''} onClick={()=>setMode('themes')}>Aggregate themes</button>{canAnnotate&&<button className={mode==='review'?'active':''} onClick={()=>setMode('review')}>Independent annotation</button>}{b.user.role==='org_admin'&&<button className={mode==='adjudicate'?'active':''} onClick={()=>setMode('adjudicate')}>Adjudication</button>}<button className={mode==='models'?'active':''} onClick={()=>setMode('models')}>Model evaluation</button></div>
 {mode==='themes'&&<><div className="inline-note amber"><strong>Simulation, not validated NLP.</strong> These approved demonstration aggregates are not predictions from the independent-review corpus. Individual comments never enter Ask ActionLoop.</div><div className="grid-two"><Panel title="Most prevalent released themes" action={<Badge>Multi-label · non-exclusive</Badge>}><Bars data={d.feedback} label="theme" value="prevalence" title="Theme prevalence" max={100} unit="%"/></Panel><Panel title="Theme & outcome history" action={<select aria-label="Theme trend" value={theme} onChange={(e:any)=>setTheme(e.target.value)}>{b.themes.map((t:string)=><option key={t}>{t}</option>)}</select>}><LineChart data={trend} series={[{key:'prevalence',label:theme,unit:'% released responses'},{key:'absence_rate',label:'Absenteeism',unit:'% scheduled days'}]} title="Theme prevalence and absence rate over time"/><SourceNote>Different denominators and axes. This overlay is exploratory, not causal evidence.</SourceNote></Panel></div><Panel title="Feedback evidence"><DataTable rows={d.feedback} columns={[{key:'theme',label:'Theme'},{key:'mentions',label:'Released mentions'},{key:'denominator',label:'Released denominator'},{key:'prevalence',label:'Prevalence (%)'},{key:'negative_mentions',label:'Negative mentions (privacy screened)'}]}/><p className="muted">Theme-specific denominator differences result from fixed source-cell suppression. No hidden small groups contribute to totals.</p><Button secondary onClick={()=>askQuestion('What are the most common concerns among employees in Customer Operations?')}><Icon name="spark"/> Explore Customer Operations</Button></Panel></>}
 {mode==='review'&&<><div className="section-intro"><div><h2>Independent human annotation</h2><p>{status.data?.comments?.toLocaleString()??'—'} newly generated fictional comments. Your submitted labels: {status.data?.your_submitted_labels??0}.</p></div><Badge tone="violet">Double blind</Badge></div><div className="inline-note">Sign in as your own reviewer. You cannot see another reviewer’s labels here, and submitted labels cannot be edited. A third reviewer must adjudicate.</div>{comments.loading&&<Loading/>}{comments.error&&<ErrorBox message={comments.error}/>}<div className="annotation-grid">{comments.data?.map(c=><AnnotationCard key={c.id} comment={c} themes={b.themes}/>)}</div><div className="pagination"><button disabled={!page} onClick={()=>setPage(p=>p-1)}>Previous six</button><span>Comments {page*6+1}–{page*6+(comments.data?.length??0)}</span><button disabled={(comments.data?.length??0)<6} onClick={()=>setPage(p=>p+1)}>Next six</button></div></>}
 {mode==='adjudicate'&&<Panel title="Third-reviewer adjudication"><p className="muted">A comment appears only after two distinct reviewers have submitted. Anyone who labeled it cannot adjudicate it.</p>{adjudications.loading?<Loading/>:adjudications.data?.length?adjudications.data.map(item=><AdjudicationCard key={item.comment.id} item={item} themes={b.themes}/>):<Empty title="No eligible comments awaiting adjudication">Independent labels have not been completed for this queue.</Empty>}</Panel>}
 {mode==='models'&&<Panel title="Leakage-aware model evaluation" action={<Status value={status.data?.status??'MODEL_UNAVAILABLE'}/>}><p>{status.data?.notice}</p><div className="context-strip"><span>Adjudicated labels <b>{status.data?.adjudicated_labels??'Restricted'}</b></span><span>Minimum evaluation corpus <b>80</b></span><span>Holdout <b>Disjoint exact-text groups</b></span></div>{canAnnotate&&<Button onClick={()=>act(()=>post('/feedback/model/evaluate'),'Evaluation completed; inspect the model release gates.')}>Evaluate reviewed labels</Button>}<div className="model-list">{status.data?.models?.map((m:Row)=><article key={m.id}><Status value={m.state}/><p>Macro F1: {fmt(m.metrics.classification_report?.['macro avg']?.['f1-score'],3)} · Train/test rows: {m.metrics.train_rows} / {m.metrics.test_rows}</p><ModelReviewDetails metrics={m.metrics}/>{reviewerRoles.includes(b.user.role)&&m.state==='review_required'&&<Button secondary onClick={()=>act(()=>post(`/feedback/models/${m.id}/review`,{approve:true,note:'Reviewed split, per-class metrics and synthetic-only limitations.'}),'Synthetic-only release reviewed.')}>Review synthetic-only release</Button>}</article>)}</div><SourceNote>Exact-text grouping does not prove absence of paraphrase leakage. Model results cannot be claimed as organizational validation.</SourceNote></Panel>}
 </>
}
function AnnotationCard({comment,themes}:{comment:Row;themes:string[]}){
 const [theme,setTheme]=React.useState(''),[sentiment,setSentiment]=React.useState('');
 return <article className="annotation-card"><span className="eyebrow">{comment.id} · SYNTHETIC</span><p>“{comment.text}”</p>{comment.your_annotation?.submitted?<Badge tone="teal">Your label submitted · {comment.your_annotation.theme}</Badge>:<form onSubmit={(e:any)=>{e.preventDefault();act(()=>post('/feedback/annotations',{comment_id:comment.id,theme,sentiment,submit:true}),'Independent label submitted.')}}><label>Primary theme<select required value={theme} onChange={(e:any)=>setTheme(e.target.value)}><option value="">Select independently…</option>{themes.map(t=><option key={t}>{t}</option>)}</select></label><label>Sentiment<select required value={sentiment} onChange={(e:any)=>setSentiment(e.target.value)}><option value="">Choose…</option>{['positive','neutral','negative'].map(t=><option key={t}>{t}</option>)}</select></label><Button type="submit" secondary>Submit independent label</Button></form>}</article>
}
function AdjudicationCard({item,themes}:{item:Row;themes:string[]}){
 const [theme,setTheme]=React.useState(''),[reason,setReason]=React.useState('');
 return <article className="annotation-card"><p>{item.comment.text}</p><div className="review-labels">{item.labels.map((l:Row)=><Badge key={l.id}>{l.reviewer_id}: {l.theme}</Badge>)}</div><form onSubmit={(e:any)=>{e.preventDefault();act(()=>post('/feedback/adjudications',{comment_id:item.comment.id,theme,reason}),'Adjudication recorded.')}}><label>Final theme<select required value={theme} onChange={(e:any)=>setTheme(e.target.value)}><option value="">Select after reviewing…</option>{themes.map(t=><option key={t}>{t}</option>)}</select></label><label>Adjudication rationale<textarea minLength={10} required value={reason} onChange={(e:any)=>setReason(e.target.value)}/></label><Button type="submit">Record adjudication</Button></form></article>
}
const teamDistributionDescriptions:Record<string,string>={
 engagement:'Survey engagement score for each team, in points.',
 participation:'Share of eligible team members who completed the survey.',
 turnover_rate:'Voluntary departures as a share of the team’s average headcount.',
 absence_rate:'Absence days as a share of the team’s scheduled working days.',
 productivity:'Team output on a standardized index, with 100 as the reference level.',
 quality:'Reported operational quality score for each team, shown as a percentage.',
 customer_satisfaction:'Reported customer satisfaction score for each team, in points.',
 safety_incidents:'Number of safety incidents recorded for each team in the quarter.',
};

function OutcomeDistributions({d,b}:{d:Dashboard;b:Bootstrap}){
 const privacyCount=d.quality.current_suppressed_teams;
 const scope=scopeName(b,useStore().context);
 return <section className="distribution-section" id="team-outcome-distributions" aria-labelledby="team-distribution-title">
  <div className="section-intro"><div><h2 id="team-distribution-title">How outcomes vary across teams</h2>
   <p>{scope} · {d.period}. Each team with a released value counts once for each metric.</p>
  </div></div>
  <p className="distribution-guide">Read across a row from the value range to the team count. A longer bar means a larger share of the teams included for that metric.</p>
  <div className="grid-two distributions">{Object.entries(d.distributions as Record<string,DistributionBin[]>).map(([key,data])=>{
   const title=b.metrics[key]?.label??human(key),unit=b.metrics[key]?.unit??'';
   const included=data.reduce((sum,range)=>sum+range.count,0);
   const missing=d.quality.current_eligible_teams-included;
   return <Panel key={key} title={title} className="distribution-card">
    <p className="distribution-description">{teamDistributionDescriptions[key]??b.metrics[key]?.definition}</p>
    <Histogram data={data} title={title} unit={unit}/>
    <p className="distribution-coverage">{privacyCount} {privacyCount===1?'team':'teams'} withheld for privacy · {missing} released {missing===1?'team':'teams'} missing this value</p>
   </Panel>
  })}</div>
 </section>
}

function Analytics({d,b}:{d:Dashboard;b:Bootstrap}){
 const s=useStore();const [outcome,setOutcome]=React.useState('turnover_rate'),[lag,setLag]=React.useState(0),[method,setMethod]=React.useState('correlation');
 React.useEffect(()=>{if(s.result?.intent==='association'){setOutcome(s.result.data.outcome??'turnover_rate');setLag(s.result.data.lag??0);setMethod(s.result.data.method??'correlation')}},[s.result]);
 const analysis=useQuery<Row>('/analytics/association?'+query(s.context)+`&outcome=${outcome}&lag=${lag}&method=${method}`,s.refreshTick);
 const associations=analysis.data?.rows??[];
 const scope=scopeName(b,s.context);
 const chartContext=`${scope} · ${d.period}`;
 return <><div className="section-intro"><div><h2>Explore relationships. Keep the caveats.</h2><p>All calculations use persisted, authorized observations. No employee-level risk scoring.</p></div><Badge tone="violet">Analytical, not causal</Badge></div>
 <Panel title="Engagement-to-performance associations" headingId="association-evidence"
  action={analysis.data&&!analysis.error&&<DashboardAsk orgId={b.user.org_id} source="chart:dimension_association" metric={outcome} period={d.period} lag={lag} method={method}/>}>
  <div className="control-row">
   <label>Outcome<select value={outcome} onChange={(e:any)=>{setOutcome(e.target.value);filters({})}}>{['turnover_rate','absence_rate','productivity','quality','customer_satisfaction'].map(k=><option key={k} value={k}>{b.metrics[k].label}</option>)}</select></label>
   <label>Outcome lag<select value={lag} onChange={(e:any)=>{setLag(Number(e.target.value));filters({})}}>
    <option value={0}>Same quarter</option>{[1,2,3,4].map(l=><option key={l} value={l}>{l} quarter{l!==1?'s':''} later</option>)}
   </select></label>
   <label>Method<select value={method} onChange={(e:any)=>{setMethod(e.target.value);filters({})}}><option value="correlation">Pearson and Spearman correlations</option><option value="fixed_effects">Team and quarter fixed effects</option></select></label>
  </div>
  {analysis.loading&&<Loading label="Calculating authorized associations…"/>}
  {analysis.error&&<ErrorBox message={analysis.error} retry={analysis.reload}/>}
  {analysis.data&&<figure className="labeled-chart association-chart">
   <figcaption>
    <strong>{b.metrics[outcome].label} by engagement dimension</strong>
    <span>{scope} · Historical observations through {d.period}</span>
   </figcaption>
   {associations.length>0&&<>
    <p className="chart-axis-description">Horizontal axis: Spearman rank correlation (unitless, −1 to +1). Vertical axis: engagement dimension.</p>
    <Bars data={associations} label="dimension" value="spearman" title="Spearman rank correlation by engagement dimension" max={1} signed showTable={false}/>
    <p className="source-note">Bars left of zero indicate an inverse relationship. Bars right of zero indicate the measures tend to rise together. Each pair uses team-level observations.</p>
    <DataTable rows={associations} columns={[{key:'dimension',label:'Dimension'},{key:'pearson',label:'Pearson correlation'},{key:'spearman',label:'Spearman rank correlation'},{key:'n',label:'Team-quarter pairs'},{key:'teams',label:'Teams'},...(method==='fixed_effects'?[{key:'coefficient',label:'Adjusted coefficient'},{key:'ci_low',label:'95% interval lower'},{key:'ci_high',label:'95% interval upper'}]:[])]}/>
   </>}
   {associations.length>0
    ?<><p className="inline-note amber">Use these associations to guide investigation. They cannot establish cause.</p>
     <details><summary>Data and method limits</summary><p>{analysis.data.limitation}</p></details></>
    :<p className="inline-note amber">{analysis.data.limitation}</p>}
  </figure>}
 </Panel>
 <div className="grid-two"><Panel title="Engagement–productivity quadrant"><Scatter data={d.teams} x="delta" y="productivity_delta" xLabel="Engagement change (points)" yLabel="Productivity change (index points)" title="Quarter-over-quarter engagement versus productivity change" context={chartContext} onSelect={r=>filters({team_ids:[r.team_id]})}/><SourceNote>Bottom-right teams improved engagement without productivity improvement. Incompatible comparisons are excluded.</SourceNote></Panel><Panel title="Operational quality & engagement"><Scatter data={d.teams} y="quality" yLabel="Operational quality (%)" title="Engagement versus operational quality" context={chartContext} onSelect={r=>filters({team_ids:[r.team_id]})}/></Panel></div>
 <Panel title="Workforce outcome history" action={<DashboardAsk orgId={b.user.org_id} source="chart:workforce_outcomes" metric="turnover_rate" period={d.period}/>}><LineChart data={d.trend} series={[{key:'turnover_rate',label:'Voluntary turnover',unit:'%'},{key:'absence_rate',label:'Absenteeism',unit:'%'}]} title="Voluntary turnover and absenteeism by quarter" scope={scope}/></Panel>
 <OutcomeDistributions d={d} b={b}/><CoverageNotice d={d}/></>
}
function narrate(text:string){
 if(!('speechSynthesis' in window)){toast('Speech narration is unavailable in this browser.');return}
 const local=speechSynthesis.getVoices().find(v=>v.localService&&v.lang.startsWith('en'));
 if(!local){toast('No local English speech voice is available. No text was sent to a speech service.');return}
 speechSynthesis.cancel();const utterance=new SpeechSynthesisUtterance(text);utterance.voice=local;utterance.rate=1;speechSynthesis.speak(utterance);
}
type AssistantTurn={id:string;question:string;response:AgentResponse;created_at?:string|null};
type WorkspaceLayout='split'|'assistant'|'dashboard';

const liveModeStorageKey='actionloop:live-mode';
function readLiveMode(){
 try{return sessionStorage.getItem(liveModeStorageKey)}catch{return null}
}
function rememberLiveMode(selection:string|null){
 try{
  if(selection)sessionStorage.setItem(liveModeStorageKey,selection);
  else sessionStorage.removeItem(liveModeStorageKey);
 }catch{
  // The switch still works when browser storage is unavailable.
 }
}

function QuestionTime({value}:{value?:string|null}){
 if(!value)return null;
 const date=new Date(value);
 if(!Number.isFinite(date.getTime()))return null;
 return <time className="question-time" dateTime={value}>{date.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})}</time>;
}

const nextInvestigation='What should I investigate next?';
function chartQuestions(item:DashboardContext){
 return item.source_id==='chart:dimension_association'
  ?['What does this result mean?',nextInvestigation,'What are the limitations of this comparison?']
  :['Why did this metric change?','Which team contributed most to this result?',nextInvestigation,'What are the limitations of this comparison?'];
}

function QuestionChoices({questions,onAsk,onEdit,disabled=false,highlightFirst=false}:{questions:string[];onAsk:(text:string)=>void;onEdit:(text:string)=>void;disabled?:boolean;highlightFirst?:boolean}){
 return <div className="starter-questions">{questions.map((text,index)=><div className="starter-option" key={text}>
  <Button secondary={!highlightFirst||index>0} disabled={disabled} onClick={()=>onAsk(text)}>{text}</Button>
  <button className="link" type="button" disabled={disabled} aria-label={`Edit question: ${text}`} onClick={()=>onEdit(text)}>Edit</button>
 </div>)}</div>
}

function AgentSidebar({b,d,layout,onLayoutChange,onNavigate}:{b:Bootstrap;d:Dashboard|null;layout:WorkspaceLayout;onLayoutChange:(layout:WorkspaceLayout)=>void;onNavigate:(view:View,target:string)=>void}){
 const s=useStore();const [tab,setTab]=React.useState('Insights'),[question,setQuestion]=React.useState(''),[busy,setBusy]=React.useState(false),[error,setError]=React.useState('');
 const [liveSelection,setLiveSelection]=React.useState(readLiveMode);
 const [messages,setMessages]=React.useState<AssistantTurn[]>([]),[activeTurnId,setActiveTurnId]=React.useState<string|null>(null),[deleting,setDeleting]=React.useState(false);
 const historyRequest=React.useRef<AbortController|null>(null),deletePending=React.useRef(false),deletedTurns=React.useRef(new Set<string>());
 const focusAfterAnswer=React.useRef<HTMLElement|null>(null);
 const liveHistory=useQuery<Row>('/agent/live-status');const [showLiveStatus,setShowLiveStatus]=React.useState(false);const statusAnchor=React.useRef<HTMLDivElement|null>(null);const controller=React.useRef<AbortController|null>(null);const historyGroup=React.useRef<HTMLDetailsElement|null>(null);const assistantBody=React.useRef<HTMLDivElement|null>(null);const lastRequest=React.useRef(0);
 const [dashboard,setDashboard]=React.useState<DashboardContext|null>(null);
 const [growthContext,setGrowthContext]=React.useState<GrowthContext|null>(null);
 const [starter,setStarter]=React.useState<{text:string;context:Context}|null>(null);
 const activeDataset=s.onboardingContext;
 const previousDataset=React.useRef(activeDataset);
 const activeDashboard=!activeDataset&&dashboard?.filters===s.context?dashboard:null;
 const activeGrowth=!activeDataset&&!activeDashboard&&growthContext?.filters===s.context?growthContext:null;
 const activeStarter=starter?.context===s.context?starter.text:null;
 const [clarification,setPendingClarification]=React.useState<{value:Clarification;context:Context;dataset:OnboardingContext|null}|null>(null);
 const thread=React.useRef<{conversationId:string;turnId:string;context:Context;dataset:OnboardingContext|null;growth:GrowthContext|null}|null>(null);
 const pendingClarification=clarification?.context===s.context&&clarification.dataset===activeDataset?clarification.value:null;
 const {id:userId,org_id:organizationId}=b.user;
 const liveIdentity=JSON.stringify([organizationId,userId,b.model_mode??'openai']);
 const live=b.live_ai_enabled&&liveSelection===liveIdentity;
 const mockPreview=b.model_mode==='mock';
 const liveModeLabel=mockPreview?'Offline model preview':'Live AI';

 function changeLiveMode(next:boolean){
  const selection=next?liveIdentity:null;
  setLiveSelection(selection);rememberLiveMode(selection);
  setShowLiveStatus(true);liveHistory.reload();
  requestAnimationFrame(()=>statusAnchor.current?.scrollIntoView({block:'nearest'}));
 }
 React.useEffect(()=>{
  const request=new AbortController();historyRequest.current=request;
  api<AssistantTurn[]>('/agent/history',{signal:request.signal}).then(saved=>{
   if(request.signal.aborted)return;
   saved=saved.filter(turn=>!deletedTurns.current.has(turn.id));
   setMessages(current=>[...saved.filter(turn=>!current.some(message=>message.id===turn.id)),...current]);
  }).catch(e=>{if(!request.signal.aborted)setError(e.message)});
  return ()=>request.abort();
 },[userId,organizationId]);
 React.useEffect(()=>{
  if(historyGroup.current)historyGroup.current.open=false;
  const body=assistantBody.current,origin=focusAfterAnswer.current;
  focusAfterAnswer.current=null;
  if(body)body.scrollTop=0;
  if(origin&&(document.activeElement===origin||document.activeElement===document.body)){
   body?.querySelector<HTMLElement>('.conversation [data-response-heading]')?.focus({preventScroll:true});
  }
 },[activeTurnId]);
 React.useEffect(()=>()=>{controller.current?.abort();if('speechSynthesis'in window)speechSynthesis.cancel()},[]);
 function cancelRequest(){controller.current?.abort();setBusy(false)}
 function editQuestion(text:string){
  setTab('Ask');setQuestion(text);
  requestAnimationFrame(()=>{
   const input=document.querySelector<HTMLTextAreaElement>('#ask-input');
   input?.focus();input?.setSelectionRange(text.length,text.length);
  });
 }
 async function deleteHistory(id?:string){
  if(busy||deletePending.current)return;
  if(!id&&!window.confirm('Delete all your saved Ask ActionLoop questions and answers?'))return;
  deletePending.current=true;
  setDeleting(true);setError('');
  try{
   await api(id?'/agent/history/'+encodeURIComponent(id):'/agent/history',{method:'DELETE'});
   if(principal()?.id!==userId||principal()?.org_id!==organizationId)return;
   if(id)deletedTurns.current.add(id);
   else historyRequest.current?.abort();
   setMessages(current=>id?current.filter(turn=>turn.id!==id):[]);
   if(!id||activeTurnId===id)setActiveTurnId(null);
   if(!id||thread.current?.turnId===id){thread.current=null;setPendingClarification(null)}
   if(!id||getState().result?.turn_id===id)setState({result:null});
   if(!id){setDashboard(null);setGrowthContext(null)}
   toast(id?'Question deleted.':'Conversation history cleared.');
  }catch(e:any){setError(e.message)}
  finally{deletePending.current=false;setDeleting(false)}
 }
 const send=React.useCallback(async(text:string,choiceId?:string,source:DashboardContext|null=activeDashboard,growthSource:GrowthContext|null=activeGrowth)=>{
  if(!text.trim()||deletePending.current)return;
  controller.current?.abort();
  const request=new AbortController();
  controller.current=request;
  const {context,questionRequest,onboardingContext}=getState();
  const requestLive=live&&!onboardingContext;
  const previousTurn=thread.current;
  const origin=document.activeElement instanceof HTMLElement?document.activeElement:null;
  if((source&&source.filters!==context)||(growthSource&&growthSource.filters!==context)){setBusy(false);return}
  const replyTo=!source&&previousTurn?.growth===growthSource&&previousTurn?.context===context&&previousTurn.dataset===onboardingContext?previousTurn.turnId:undefined;
  if(choiceId&&!replyTo){setBusy(false);return}
  const isCurrentRequest=()=>{
   const user=principal();
   return controller.current===request&&!request.signal.aborted&&user?.id===userId&&user.org_id===organizationId;
  };
  // Filter changes and workspace resets replace this snapshot, even if a revision number is reused.
  const hasCurrentContext=()=>getState().context===context&&getState().questionRequest===questionRequest&&getState().onboardingContext===onboardingContext;
  setBusy(true);setError('');setTab('Ask');setQuestion('');
  let refreshLiveStatus=false;
  try{
   const response=await api<AgentResponse>('/agent/ask',{method:'POST',body:JSON.stringify({
    question:text,context,live:requestLive,conversation_id:previousTurn?.conversationId,reply_to:replyTo,choice_id:choiceId,dashboard_context:source??undefined,growth_context:growthSource??undefined,onboarding_context:source||growthSource?undefined:onboardingContext??undefined
   }),signal:request.signal});
   if(!isCurrentRequest()||!hasCurrentContext()||!applyAgent(response))return;
   if(response.conversation_id&&response.turn_id){
    thread.current={conversationId:response.conversation_id,turnId:response.turn_id,context:getState().context,dataset:onboardingContext,growth:growthSource};
   }
   const id=response.turn_id??String(Date.now());
   focusAfterAnswer.current=origin?.closest('.agent-composer, .clarification-card, .dashboard-followups, .answer-guide, .question-starter')?origin:null;
   setMessages(old=>[...old,{id,question:text,response,created_at:response.created_at}]);
   setActiveTurnId(id);
   setPendingClarification(response.clarification?{value:response.clarification,context,dataset:onboardingContext}:null);
   refreshLiveStatus=true;
  }catch(e:any){
   if(isCurrentRequest()&&hasCurrentContext()&&e.name!=='AbortError'){
    setError(e.message);setQuestion(text);
    refreshLiveStatus=true;
   }
  }finally{
   if(isCurrentRequest()){
    setBusy(false);
    if(requestLive&&refreshLiveStatus){liveHistory.reload();setShowLiveStatus(true)}
   }
  }
 },[live,userId,organizationId,activeDashboard,activeGrowth]);
 function sendGeneralQuestion(text:string){setDashboard(null);setGrowthContext(null);send(text,undefined,null,null)}
 function editGeneralQuestion(text:string){setDashboard(null);setGrowthContext(null);editQuestion(text)}
 React.useEffect(()=>{
  if(previousDataset.current===activeDataset)return;
  previousDataset.current=activeDataset;
  controller.current?.abort();
  if(activeDataset)setTab('Ask');
  setBusy(false);setError('');setDashboard(null);setGrowthContext(null);setStarter(null);setPendingClarification(null);setActiveTurnId(null);
 },[activeDataset]);
 React.useEffect(()=>{
  if(!dashboard||activeDashboard)return;
  controller.current?.abort();setBusy(false);setDashboard(null);setQuestion('');
 },[dashboard,activeDashboard]);
 React.useEffect(()=>{
  if(!growthContext||activeGrowth)return;
  controller.current?.abort();setBusy(false);setGrowthContext(null);
 },[growthContext,activeGrowth]);
 React.useEffect(()=>{
  const pending=s.questionRequest;
  if(deleting||!pending||pending.id===lastRequest.current)return;
  lastRequest.current=pending.id;
  if('focus' in pending){
   setTab('Ask');
   requestAnimationFrame(()=>document.getElementById('ask-input')?.focus());
  }else if('dashboard' in pending){
   if(pending.dashboard.filters!==getState().context)return;
   cancelRequest();
   setDashboard(pending.dashboard);setGrowthContext(null);
   thread.current=null;setStarter(null);setPendingClarification(null);setActiveTurnId(null);
   setError('');setQuestion(chartQuestions(pending.dashboard)[0]);setTab('Ask');
   requestAnimationFrame(()=>assistantBody.current?.querySelector<HTMLElement>('.question-starter h3')?.focus());
  }else if('growth' in pending){
   if(pending.growth.filters!==getState().context)return;
   setDashboard(null);setGrowthContext(pending.growth);setStarter(null);thread.current=null;setPendingClarification(null);
   send(pending.text,undefined,null,pending.growth);
  }else if(pending.draft){
   cancelRequest();setDashboard(null);setGrowthContext(null);thread.current=null;setPendingClarification(null);setActiveTurnId(null);
   setError('');setStarter({text:pending.text,context:getState().context});setQuestion(pending.text);setTab('Ask');
   requestAnimationFrame(()=>assistantBody.current?.querySelector<HTMLElement>('.question-starter h3')?.focus());
  }else{
   setDashboard(null);setGrowthContext(null);setStarter(null);
   send(pending.text,undefined,null,null);
  }
 },[s.questionRequest,send,deleting]);
 const contextLabel=scopeName(b,s.context);
 const attentionQuestion='Which team needs attention this quarter, and why?';
 const recommendationQuestion='What intervention should we prioritize for this team?';
 const qlist=['What changed in engagement this quarter?',attentionQuestion,'Compare teams by engagement',
  'What feedback themes are increasing?','What does approved guidance say about workload scheduling?',
  'Which engagement dimensions changed the most?',
  'How has attendance changed?','How has productivity changed?','What factors are associated with performance?',
  'Which intervention should we evaluate?',recommendationQuestion,'What have we learned from previous interventions?'];
 const activeMessage=messages.find(turn=>turn.id===activeTurnId);
 const previousMessages=messages.filter(turn=>turn.id!==activeTurnId).reverse();
 const latest=(activeMessage??messages.at(-1))?.response;
 const currentTurn=thread.current?.context===s.context&&thread.current.dataset===activeDataset?activeMessage?.response:undefined;
 const openMatchingChart=currentTurn?.intent==='association'&&s.result===currentTurn
  ?()=>onNavigate('analytics','association-evidence'):undefined;
 const remove=(turn:AssistantTurn)=><button className="remove-question" type="button" aria-label={`Delete question: ${turn.question}`} title="Delete question" disabled={busy||deleting} onClick={()=>void deleteHistory(turn.id)}><Icon name="close"/></button>;
 const lastDashboard=currentTurn?.dashboard_context;
 const currentDashboardResult=activeDashboard&&lastDashboard&&
  lastDashboard.source_id===activeDashboard.source_id&&lastDashboard.metric===activeDashboard.metric&&
  (lastDashboard.lag??undefined)===activeDashboard.lag&&(lastDashboard.method??undefined)===activeDashboard.method;
 const showChartStarter=activeDashboard&&!currentDashboardResult;
 const startingQuestions=showChartStarter?chartQuestions(activeDashboard):activeStarter&&!activeMessage?[activeStarter]:[];
 const followUps=currentTurn?.follow_up_questions??[];
 const dashboardMetric=activeDashboard?b.metrics[activeDashboard.metric]?.label??human(activeDashboard.metric):null;
 const tabs=['Insights','Ask','Act','Plan'];
 return <aside id="workspace-assistant" className="agent-sidebar" hidden={layout==='dashboard'} aria-label="Ask ActionLoop persistent assistant">
 <div className="agent-header">
  <span className="assistant-symbol" aria-hidden="true">✦</span><h2>Ask ActionLoop</h2>
  <div className="assistant-layout-controls" role="group" aria-label="Workspace layout">
   <button type="button" data-layout-toggle aria-controls="workspace-dashboard workspace-assistant" onClick={()=>onLayoutChange(layout==='assistant'?'split':'assistant')}>
    <Icon name={layout==='assistant'?'split':'expand'}/>{layout==='assistant'?'Split view':'Full width'}
   </button>
   <button type="button" aria-controls="workspace-assistant" onClick={()=>onLayoutChange('dashboard')}>
    <Icon name="minimize"/>Hide
   </button>
  </div>
 </div>
 <div className="agent-context"><span className="status-dot"/><span>{activeDataset?(activeDataset.dataset_id?'Dataset onboarding · Open dataset':'Dataset onboarding'):`${s.context.period} · ${contextLabel}`}</span></div>
 <div className="agent-tabs" role="tablist" aria-label="Assistant views">{tabs.map((t,index)=><button key={t} id={`assistant-tab-${t}`} type="button" role="tab"
  aria-selected={tab===t} aria-controls="assistant-panel" tabIndex={tab===t?0:-1} onClick={()=>setTab(t)}
  onKeyDown={(event:KeyboardEvent)=>{
   const next:Record<string,number>={ArrowLeft:(index+tabs.length-1)%tabs.length,ArrowRight:(index+1)%tabs.length,Home:0,End:tabs.length-1};
   if(!Object.hasOwn(next,event.key))return;
   event.preventDefault();
   const target=tabs[next[event.key]];setTab(target);
   document.getElementById(`assistant-tab-${target}`)?.focus();
  }}>{t}</button>)}</div>
 <div className="agent-body" id="assistant-panel" role="tabpanel" aria-labelledby={`assistant-tab-${tab}`} ref={assistantBody}>
 <span className="sr-only" role="status">{!busy&&tab==='Ask'&&(pendingClarification?'Choose an answer to continue.':activeMessage?'ActionLoop answer ready.':'')}</span>
 <div ref={statusAnchor}><LiveStatusPanel value={liveHistory.data} loading={liveHistory.loading} error={liveHistory.error} expanded={showLiveStatus} onExpanded={setShowLiveStatus} onRefresh={liveHistory.reload} selected={live}/></div>
 {tab==='Insights'&&<><article className="assistant-card"><div className="card-caption"><span className="icon-tile amber"><Icon name="chart"/></span><h3>What’s happening?</h3></div><p>{d&&!d.empty?`${d.teams.length} teams have released current-quarter data in this view. ${d.quality.current_suppressed_teams} team cells are protected by the privacy threshold.`:'Choose an eligible scope to inspect its analytical signals.'}</p><p className="small muted">These are calculated summaries. Ask a question for a source-linked diagnosis.</p></article><article className="assistant-card"><div className="card-caption"><span className="icon-tile violet"><Icon name="target"/></span><h3>Move from signal to action</h3></div><p>Inspect contributing factors, review an editable proposal, and route it to a separate approver.</p><Button onClick={()=>sendGeneralQuestion(attentionQuestion)}>Find the team to review <Icon name="arrow"/></Button></article><div className="quick-questions"><h3>Good questions to start with</h3><QuestionChoices questions={qlist.slice(0,5)} onAsk={sendGeneralQuestion} onEdit={editGeneralQuestion} disabled={busy||deleting}/><details><summary>More questions for managers</summary><QuestionChoices questions={qlist.slice(5)} onAsk={sendGeneralQuestion} onEdit={editGeneralQuestion} disabled={busy||deleting}/></details></div></>}
 {tab==='Ask'&&<>
  {activeGrowth&&<div className="dashboard-anchor"><span>Selected growth measure · {activeGrowth.filters.period}</span><button className="link" type="button" onClick={()=>{cancelRequest();setGrowthContext(null);thread.current=null}}>Clear growth context</button></div>}
  {activeDashboard&&<div className="dashboard-anchor"><span>About <strong>{dashboardMetric}</strong> · {activeDashboard.filters.period}</span><button className="link" type="button" aria-label="Clear dashboard context" onClick={()=>{cancelRequest();setDashboard(null);setQuestion('')}}>Clear</button></div>}
  {!busy&&startingQuestions.length>0&&<section className="question-starter" aria-label="Start a guided question">
   <h3 tabIndex={-1}>{showChartStarter?'Explore this result':'Start with this question'}</h3>
   <p>Choose a question to start. You can edit the wording before sending.</p>
   <QuestionChoices questions={startingQuestions} onAsk={send} onEdit={editQuestion} disabled={deleting} highlightFirst/>
  </section>}
  {messages.length>0&&<div className="question-history">
   {previousMessages.length>0&&<details ref={historyGroup}><summary>Previous questions ({previousMessages.length})</summary>
    {previousMessages.map(turn=><div className="saved-question" key={turn.id}>
     <details><summary>{turn.question}<QuestionTime value={turn.created_at}/></summary><ResponseCard result={turn.response} canPropose={editorRoles.includes(b.user.role)} canVerify={analystRoles.includes(b.user.role)}/></details>
     {remove(turn)}
    </div>)}
   </details>}
   <button className="link clear-history" type="button" disabled={busy||deleting} onClick={()=>void deleteHistory()}>Clear history</button>
  </div>}
  {!activeMessage&&!busy&&!startingQuestions.length&&<Empty title="Ask in your own words">{activeDataset?'Ask about file formats, field mapping, validation or what your dataset can answer.':'Describe what you’re trying to understand. ActionLoop uses the current filters and asks for clarification when it needs a measure or comparison.'}</Empty>}
  {activeMessage&&<div className="conversation" key={activeMessage.id}>
   <div className="user-message"><div>{activeMessage.question}<QuestionTime value={activeMessage.created_at}/></div>
    <div className="question-controls"><button className="link" type="button" disabled={busy||deleting} onClick={()=>editQuestion(activeMessage.question)}>Edit question</button>{remove(activeMessage)}</div>
   </div>
   {pendingClarification?<article className="assistant-answer clarification-card" role="group" aria-label="Answer clarification">
    <span className="eyebrow">CLARIFY YOUR QUESTION</span><h3 tabIndex={-1} data-response-heading>{pendingClarification.prompt}</h3>
    <p className="interpreted-question"><b>Interpreted question:</b> {pendingClarification.interpreted_question}</p>
    <div className="clarification-choices">{pendingClarification.choices.map(choice=><button type="button" key={choice.id} disabled={busy||deleting}
     onClick={()=>send(choice.label,choice.id)}>{choice.label}</button>)}</div>
   </article>:<ResponseCard result={activeMessage.response} canPropose={editorRoles.includes(b.user.role)} canVerify={analystRoles.includes(b.user.role)} openMatchingChart={openMatchingChart}
    guide={currentTurn?{question:activeMessage.question,disabled:busy||deleting,onAsk:send,onEdit:editQuestion}:undefined}/>}
  </div>}
 </>}
 {tab==='Act'&&<><article className="assistant-card"><h3>Actions remain human-governed</h3><p>The assistant can propose—not approve or execute—an intervention. Every consequential state change is authorized by the backend.</p><Button secondary onClick={()=>setState({view:'interventions'})}>Open the approval & execution workspace</Button></article>{latest?.proposal?<ProposalSummary result={latest} canPropose={editorRoles.includes(b.user.role)}/>:<Button onClick={()=>sendGeneralQuestion(recommendationQuestion)}>Suggest an intervention for this view</Button>}</>}
 {tab==='Plan'&&<>{latest?.proposal?<ProposalSummary result={latest} canPropose={editorRoles.includes(b.user.role)}/>:<article className="assistant-card"><h3>A measurable plan starts with evidence.</h3><p>Ask for an intervention recommendation. The plan will include an owner, cost assumptions, dates, risks and an evaluation strategy.</p><Button onClick={()=>sendGeneralQuestion(recommendationQuestion)}>Build an evidence-linked suggestion</Button></article>}<div className="inline-note">Suggested replay dates and costs are editable fictional assumptions. They are never an automatic execution or a verified impact forecast.</div></>}
 {tab==='Ask'&&!pendingClarification&&followUps.length>0&&<details className="quick-questions dashboard-followups"><summary>More questions about this result</summary><QuestionChoices questions={followUps} onAsk={send} onEdit={editQuestion} disabled={busy||deleting}/></details>}
 {busy&&<div className="assistant-working"><Loading label="Analyzing authorized evidence…"/><button className="link" onClick={cancelRequest}>Cancel request</button></div>}{error&&<ErrorBox message={error}/>}
 </div><form className="agent-composer" onSubmit={(e:any)=>{e.preventDefault();send(question)}}><label className="sr-only" htmlFor="ask-input">Ask ActionLoop</label><div className="compose-box"><textarea id="ask-input" data-testid="ask-input" rows={2} value={question} maxLength={1200} onChange={(e:any)=>setQuestion(e.target.value)} placeholder={pendingClarification?'Type an answer or choose an option…':activeDataset?'What would you like to know about this step?':'Ask in your own words…'} onKeyDown={(e:any)=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();if(!busy)send(question)}}}/><button aria-label="Send question" data-testid="send-question" disabled={busy||deleting||!question.trim()}><Icon name="send"/></button></div><label className="live-toggle" hidden={!!activeDataset} data-available={b.live_ai_enabled}>
  <span className="live-mode-copy"><strong>{liveModeLabel}</strong><small id="live-mode-help">
   {b.live_ai_enabled&&b.model_mode==='azure'&&'Azure OpenAI · '}
   {b.live_ai_enabled?(live?(mockPreview?'Preview for your next question':'Eligible questions may use API credits'):'Local analysis is active')
    :'Local analysis is active. Live mode requires server setup and workspace approval.'}
  </small></span>
  <span className="live-mode-control">
   <span aria-hidden="true">{b.live_ai_enabled?(live?'On':'Off'):'Unavailable'}</span>
   <input type="checkbox" role="switch" aria-label={liveModeLabel} aria-describedby="live-mode-help"
    data-testid="live-ai-toggle" checked={live} disabled={!b.live_ai_enabled}
    onChange={(event:any)=>changeLiveMode(event.currentTarget.checked)}/>
  </span>
 </label> <div className="agent-footer"><span>Evidence first. Human approval always.</span></div></form></aside>
}
function AnswerText({value,showNextSteps=false}:{value:AgentResponse['answer'];showNextSteps?:boolean}){
 const steps=value.recommended_next_steps;
 return <>
  <p className="answer-summary">{value.summary}</p>
  {value.observations.length>0&&<div className="answer-observations">{value.observations.map((text,index)=><p key={index}>{text}</p>)}</div>}
  {value.possible_explanations.map((text,index)=><p key={index}>{text}</p>)}
  {value.uncertainties.length>0&&<details className="uncertainty"><summary>Evidence limitations</summary>{value.uncertainties.map((text,index)=><p key={index}>{text}</p>)}</details>}
  {steps.length>0&&(showNextSteps
   ? <div className="answer-next-steps"><strong>Next step{steps.length>1?'s':''}</strong><ul>{steps.map(text=><li key={text}>{text}</li>)}</ul></div>
   : <details><summary>Evidence-linked next steps</summary>{steps.map(text=><p key={text}>{text}</p>)}</details>)}
 </>;
}
function EvidenceSummary({value,association=false}:{value:AnalyticalEvidence;association?:boolean}){
 const [primaryLimit,...otherLimits]=value.limitations;
 const visibleLimit=association?'The same teams contribute observations across quarters. Use these associations to guide investigation. They cannot establish cause.':primaryLimit;
 return <section className="analytical-evidence" aria-label="Calculated evidence">
  <h4 tabIndex={-1} data-response-heading>Calculated evidence</h4>
  <dl className="evidence-at-a-glance">
   <div><dt>Scope</dt><dd>{value.scope}</dd></div>
   <div><dt>Reporting quarter</dt><dd>{value.period}</dd></div>
   <div><dt>Eligible observations</dt><dd>{value.sample}</dd></div>
   <div><dt>Method</dt><dd>{value.method}</dd></div>
  </dl>
  {visibleLimit&&<p className="evidence-limit"><strong>Limitations</strong> {visibleLimit}</p>}
  <details><summary>How this was calculated</summary><dl>
   <dt>Metric definition</dt><dd><strong>{value.metric}</strong>. {value.definition}</dd>
   <dt>Comparison baseline</dt><dd>{value.baseline}</dd>
   {(association?value.limitations:otherLimits).length>0&&<><dt>Additional limitations</dt><dd>{(association?value.limitations:otherLimits).map(text=><p key={text}>{text}</p>)}</dd></>}
   <dt>Data source</dt><dd>{value.source_type}</dd>
  </dl></details>
 </section>
}
const chartSubjects:Record<string,string>={engagement:'Engagement',association:'Engagement associations',quadrant:'Engagement and productivity changes',
 dimensions:'Survey dimensions',themes:'Feedback themes',learning:'Reviewed lessons',evaluation:'Intervention results',absence_rate:'Absenteeism',
 participation:'Survey participation',turnover_rate:'Voluntary turnover',productivity:'Productivity',quality:'Operational quality',customer_satisfaction:'Customer satisfaction',safety_incidents:'Safety incidents'};

function AnswerPreparation({result,scopeLabel,live}:{result:AgentResponse;scopeLabel:string;live:boolean}){
 const analysis=result.analytical_evidence;
 const chartLabels=Array.from(new Set(result.visualization_plan.charts.map(chart=>chartSubjects[chart.metric]).filter(Boolean)));
 return <details className="answer-preparation">
  <summary>How this answer was prepared</summary>
  <dl className="plain-details">
   <dt>Question and scope</dt><dd>{analysis?.scope??`${scopeLabel} scope`} · {analysis?.period??result.context.period}</dd>
   <dt>What was checked</dt><dd>{result.clarification?'ActionLoop is waiting for your clarification before analyzing this question.'
    :analysis?<>{analysis.method}. {analysis.sample}.</>
    :result.intent==='abstain'?'The question or available data needs more detail. See the answer for what to provide.'
    :result.evidence_ids.length?'The answer has linked evidence snapshots. Open View evidence to inspect the supporting records.'
    :'See the answer for the available evidence and its limits.'}</dd>
   {result.retrieval?.status==='conflict'&&<><dt>Approved guidance</dt><dd>Relevant sources disagree. Review the passages in Why this answer?</dd></>}
   {result.retrieval?.status==='no_match'&&<><dt>Approved guidance</dt><dd>No sufficiently relevant approved guidance was found.</dd></>}
   {result.retrieval?.status==='matched'&&<><dt>Approved guidance</dt><dd>Supporting passages are available in Why this answer?</dd></>}
   {result.dashboard_context?<><dt>Dashboard context</dt><dd>This question refers to the dashboard metric and filters saved with this answer.</dd></>
    :chartLabels.length>0&&<><dt>Related dashboard views</dt><dd>{chartLabels.join(', ')}</dd></>}
   {live&&<><dt>AI explanation</dt><dd>The explanation was checked against the calculated evidence shown with this answer.</dd></>}
  </dl>
 </details>
}

type GuideControls={question:string;disabled:boolean;onAsk:(text:string)=>void;onEdit:(text:string)=>void};
type GuideStep={title:string;detail:string;question?:string;action?:{label:string;run:()=>void}};

function AnswerGuide({result,guide,visit,canSave,canPropose}:{result:AgentResponse;guide:GuideControls;visit?:(selector:string)=>void;canSave?:boolean;canPropose?:boolean}){
 const [index,setIndex]=React.useState(0);
 const heading=React.useRef<HTMLHeadingElement|null>(null);
 const evidence=result.analytical_evidence;
 const steps:GuideStep[]=[];
 const sourceStep=result.data.investigation_step;
 const specificSteps=(result.local_answer??result.answer).recommended_next_steps;
 const suggest=(title:string,detail:string,question:string)=>steps.push({title,detail,question});
 const action=(title:string,detail:string,label:string,selector:string)=>{
  if(visit)steps.push({title,detail,action:{label,run:()=>visit(selector)}});
 };

 if(result.dashboard_context&&result.intent==='dashboard'){
  if(sourceStep==='next'){
   suggest('Check data coverage',specificSteps[0]??'Check which observations were eligible before acting on the result.',
    'Which observations are missing from this comparison?');
  }else if(sourceStep!=='coverage'){
   suggest('Investigate this result','Use the same chart, measure and filters to choose what to check next.',nextInvestigation);
  }
 }else if(result.intent==='trend'&&result.data.change!=null&&result.follow_up_questions?.[0]!==guide.question){
  const comparable=result.follow_up_questions?.[0];
  if(comparable) suggest('Compare with the baseline','Check the same measure against the previous reporting quarter.',comparable);
 }
 if(evidence&&result.intent!=='abstain'){
  if(visit)action('Review the evidence',specificSteps[0]??'Check the scope, eligible observations, comparison baseline and limits before using the finding.',
   'Open calculation details','.analytical-evidence details');
  else steps.push({title:'Review the evidence',detail:'Confirm that the reporting period and available observations match what you need.'});
 }
 if(result.citations.length){
  action('Read the supporting guidance','Check the relevant passage and its applicability before using it in a decision.',
   'Show approved sources','.why-answer');
 }
 if(canSave){
  action('Save what you verified','Record what you checked and any uncertainty so another person can review the finding later.',
   'Open verification form','.verify-insight');
 }
 if(result.proposal){
  action('Decide whether to propose a pilot','Compare the pilot with the alternative. '+(canPropose?'If the pilot is appropriate, open the editable draft and send it for independent approval.':'An authorized editor can prepare a draft for independent approval.'),
   'Compare action options','.proposal-summary');
 }else if(result.intent==='evaluation'&&result.data.intervention_id){
  steps.push({title:'Review the final decision',detail:'Open the intervention to review its timeline and record or inspect its disposition.',
   action:{label:'Open intervention',run:()=>openIntervention(result.data.intervention_id)}});
 }
 if(result.intent==='abstain'){
  steps.push({title:'Refine the question',detail:specificSteps.join(' ')||'Check the scope and choose a supported measure or comparison.',
   action:{label:'Edit original question',run:()=>guide.onEdit(guide.question)}});
 }else if(!steps.length){
  steps.push({title:'Apply the guidance',detail:specificSteps.join(' ')||'Read the result and confirm it covers the scope you need.'});
  const followUp=result.follow_up_questions?.find(text=>text!==guide.question);
  if(followUp)suggest('Continue this task','Ask a focused follow-up about the same task.',followUp);
 }

 const step=steps[index];
 function goTo(value:number){setIndex(value);requestAnimationFrame(()=>heading.current?.focus({preventScroll:true}))}
 return <section className="answer-guide" aria-label="Next steps">
  <div className="guide-heading"><h3 tabIndex={-1} ref={heading}>Next steps</h3>{step&&steps.length>1&&<span>Step {index+1} of {steps.length}</span>}</div>
  {step?<>
   <h4>{step.title}</h4><p>{step.detail}</p>
   {step.question&&<p className="guided-question">{step.question}</p>}
   <div className="guide-actions">
    {step.question&&<><Button disabled={guide.disabled} onClick={()=>guide.onAsk(step.question!)}>Next: {step.title}</Button>
     <button className="link" type="button" disabled={guide.disabled} onClick={()=>guide.onEdit(step.question!)}>Edit question</button></>}
    {step.action&&<Button secondary disabled={guide.disabled} onClick={step.action.run}>{step.action.label}</Button>}
    {index>0&&<button className="link" type="button" disabled={guide.disabled} onClick={()=>goTo(index-1)}>Back</button>}
    {(!step.question||index<steps.length-1)&&<button className="link guide-advance" type="button" disabled={guide.disabled}
     onClick={()=>goTo(index+1)}>{index<steps.length-1?(step.question?'Continue review':'Next step'):'Finish review'}</button>}
   </div>
  </>:<><p role="status">Review complete. {result.intent==='abstain'?'You can reopen the steps to refine the question or check what data is needed.'
   :result.proposal?'If you create a draft, follow its intervention record through approval, evaluation and a final decision.'
   :result.analytical_evidence?'You can use this answer as a finding. A measured outcome is recorded when a linked intervention is evaluated.'
   :'This answer stays in your question history.'}</p>
   <button className="link" type="button" onClick={()=>goTo(0)}>Review steps again</button></>}
 </section>
}

type ResponseOptions={result:AgentResponse;canPropose:boolean;canVerify:boolean;openMatchingChart?:()=>void;guide?:GuideControls};
function ResponseCard({result,canPropose,canVerify,openMatchingChart,guide}:ResponseOptions){
 if(result.intent==='onboarding')return <article className="assistant-answer">
  <h4 tabIndex={-1} data-response-heading>Dataset guidance</h4><AnswerText value={result.answer} showNextSteps={!guide}/>
  {guide&&<AnswerGuide result={result} guide={guide}/>}
 </article>;
 return <AnalyticalResponse result={result} canPropose={canPropose} canVerify={canVerify} openMatchingChart={openMatchingChart} guide={guide}/>;
}
function AnalyticalResponse({result,canPropose,canVerify,openMatchingChart,guide}:ResponseOptions){
 const scopeLabel=result.scope_label??(result.context.team_ids.length?'Team':result.context.department_id?'Department':result.context.unit_id?'Business unit':'Organization');
 const mock=result.provider?.mode==='mock_grounded_narrative';
 const accepted=result.live_status?.state==='success'||(!result.live_status&&result.provider?.mode==='live_grounded_narrative');const issue=result.live_status?.issue;
 const [insightId,setInsightId]=React.useState<string|null>(null);
 const card=React.useRef<HTMLElement|null>(null);
 const canSave=!!(canVerify&&result.turn_id&&result.intent!=='abstain'&&result.analytical_evidence&&result.evidence_ids.length);
 function visit(selector:string){
  const section=card.current?.querySelector<HTMLElement>(selector);
  if(!section)return;
  if(section instanceof HTMLDetailsElement)section.open=true;
  section.scrollIntoView({block:'nearest'});
  (section.querySelector<HTMLElement>('summary,h3,[tabindex="-1"]')??section).focus({preventScroll:true});
 }
 return <article className="assistant-answer" ref={card}>
  <div className="answer-label"><span>✦ ACTIONLOOP</span><Badge tone="violet">{human(result.intent)}</Badge><Badge>{scopeLabel} scope</Badge>{result.data_classification==='synthetic'&&<Badge>Fictional demonstration</Badge>}</div>
  {result.interpreted_question&&<p className="interpreted-question"><b>Interpreted question:</b> {result.interpreted_question}</p>}
  {guide&&<button type="button" className="link jump-to-guide" onClick={()=>visit('.answer-guide')}>Go to next steps</button>}
  {issue&&<div className="hybrid-fallback" role="status"><strong>Local answer retained — live explanation not used</strong><p>Your local answer and calculated evidence are available.</p><LiveIssue issue={issue}/></div>}
  {result.analytical_evidence&&<EvidenceSummary value={result.analytical_evidence} association={result.intent==='association'&&result.data.rows?.length>0}/>}
  <h4 tabIndex={-1} data-response-heading>{accepted?(mock?'Offline model preview':'AI-assisted evidence presentation'):result.intent==='guidance'?'Approved guidance lookup':'What the evidence shows'}</h4>
  <AnswerText value={result.answer} showNextSteps={!guide&&result.intent==='abstain'&&!result.clarification}/>
  {guide&&<AnswerGuide result={result} guide={guide} visit={visit} canSave={canSave} canPropose={canPropose}/>}
  {accepted&&result.local_answer&&<details className="local-analytical-reference" open data-testid="local-reference"><summary>Local analytical reference — same evidence</summary><p className="muted">Calculated before the live request. This is the authoritative numeric reference, not an independent corroborating study.</p><AnswerText value={result.local_answer}/></details>}
  <div className="evidence-pills">{openMatchingChart&&<button type="button" onClick={openMatchingChart}><Icon name="chart"/> Open matching dashboard chart</button>}
   {result.evidence_ids.map((id,i)=><button type="button" key={id} onClick={()=>openEvidence(id,{analysis:result.analytical_evidence,finding:result.local_answer??(accepted?null:result.answer)})}><Icon name="book"/> View evidence{result.evidence_ids.length>1?` ${i+1}`:''}</button>)}</div>
  <details className="why-answer" open={result.intent==='guidance'?true:undefined}>
   <summary><span>Why this answer?</span>{result.citations[0]&&result.intent!=='guidance'&&
    <small className="guidance-preview"><strong>Approved guidance</strong> {result.citations[0].title}{result.citations.length>1?` + ${result.citations.length-1} more`:''}</small>}</summary>
   {result.analytical_evidence&&<p className="muted">The calculation uses released records for the scope and period shown above.</p>}
   {accepted&&<p className="muted">This presentation uses the same calculated findings.</p>}
   <ApprovedGuidance passages={result.citations} retrieval={result.retrieval} openDocument={openApprovedDocument}/>
  </details>
  {result.learning_support&&<LearningSupport support={result.learning_support} openDocument={openApprovedDocument}/>}
  {canSave&&<VerifyInsight turnId={result.turn_id!} saved={insightId} onSaved={setInsightId}/>}
  {result.proposal&&<ProposalSummary result={result} canPropose={canPropose} insightId={insightId}/>}
  <div className="answer-meta"><span>{accepted?(mock?'Offline fixture':'Evidence-checked AI presentation'):result.intent==='guidance'?'Approved knowledge search':'Local analysis'}</span><button className="link" onClick={()=>narrate(result.answer.summary)}>Read aloud</button></div>
  {result.intent!=='guidance'&&<AnswerPreparation result={result} scopeLabel={scopeLabel} live={accepted}/>}
 </article>
}
function VerifyInsight({turnId,saved,onSaved}:{turnId:string;saved:string|null;onSaved:(id:string)=>void}){
 const [note,setNote]=React.useState(''),[busy,setBusy]=React.useState(false),[error,setError]=React.useState('');
 if(saved)return <div className="inline-note verify-insight" tabIndex={-1}><p role="status">Verified insight saved in the intervention workspace.</p>
  <button className="link" type="button" onClick={()=>setState({view:'interventions',selectedInsight:saved})}>Track this finding</button></div>;
 return <details className="verify-insight"><summary>Verify &amp; save insight</summary>
  <form className="form-stack" onSubmit={async(e:any)=>{
   e.preventDefault();setBusy(true);setError('');
   try{const insight=await post<VerifiedInsight>('/insights',{turn_id:turnId,verification_note:note});refresh();onSaved(insight.id)}
   catch(error:any){setError(error.message)}finally{setBusy(false)}
  }}>
   <label>Verification note<textarea required minLength={12} maxLength={2000} value={note} onChange={(e:any)=>setNote(e.target.value)} placeholder="Record what you checked in the evidence and what remains uncertain."/></label>
   {error&&<ErrorBox message={error}/>}
   <Button type="submit" secondary disabled={busy||note.trim().length<12}>Save verified insight</Button>
  </form>
 </details>
}
function ProposalSummary({result,canPropose,insightId}:{result:AgentResponse;canPropose:boolean;insightId?:string|null}){
 const proposal=result.proposal;
 if(!proposal)return null;
 const basis=result.action_basis;
 function open(){
  const {notice,...req}=proposal!;
  setState({proposal:{...req,insight_id:insightId??null} as Proposal});
 }
 return <section className="proposal-summary" aria-label="Compare action options">
  <h3 tabIndex={-1}>Compare action options</h3>
  {basis?<>
   <p className="small muted">{basis.scope} · {basis.period}</p>
   <p><strong>Observed signal</strong> {basis.signal}</p>
   <ol className="action-options">{basis.options.map((option,index)=><li key={option.title}>
    <Badge tone={index===0?'teal':'neutral'}>{index===0?'Recommended pilot':'Alternative'}</Badge>
    <h4>{option.title}</h4><p>{option.description}</p><p><strong>{index===0?'Why this pilot':'Trade-off'}</strong> {option.tradeoff}</p>
   </li>)}</ol>
   <details><summary>Recommendation basis</summary>
    <ApprovedGuidance passages={result.citations} retrieval={result.retrieval} openDocument={openApprovedDocument}/>
    <h4>Earlier evaluations</h4>
    {basis.prior_evaluations.length?<ul>{basis.prior_evaluations.map(item=><li key={item.id}>
     <button className="link" type="button" onClick={()=>setState({view:'impact',selectedEvaluation:item.id})}>{item.title} · {item.period}</button> · {human(item.method)}
    </li>)}</ul>:<p>No authorized earlier evaluation matches this team and outcome.</p>}
    <h4>Uncertainty</h4><ul>{basis.limitations.map(t=><li key={t}>{t}</li>)}</ul>
   </details>
  </>:<><h4>{proposal.title}</h4><p>{proposal.mechanism}</p></>}
  <p><strong>{money(Object.values(proposal.costs as Record<string,number>).reduce((a,b)=>a+b,0))}</strong> planned pilot cost</p>
  {canPropose&&<Button onClick={open}><Icon name="target"/> Review &amp; create draft</Button>}
 </section>
}
function Modal({title,onClose,children,wide=false}:{title:string;onClose:()=>void;children?:ReactNode;wide?:boolean}){
 const ref=React.useRef<HTMLDivElement|null>(null);React.useEffect(()=>{const before=document.activeElement as HTMLElement;const node=ref.current;node?.focus();function key(e:KeyboardEvent){if(e.key==='Escape')onClose();if(e.key==='Tab'&&node){const focusables=Array.from(node.querySelectorAll<HTMLElement>('button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),a[href],summary,[tabindex="0"]'));const first=focusables[0],last=focusables.at(-1);if(e.shiftKey&&document.activeElement===first){e.preventDefault();last?.focus()}else if(!e.shiftKey&&document.activeElement===last){e.preventDefault();first?.focus()}}}document.addEventListener('keydown',key);return()=>{document.removeEventListener('keydown',key);before?.focus()}},[]);
 return <div className="modal-overlay" onMouseDown={(e:any)=>{if(e.target===e.currentTarget)onClose()}}><div className={'modal '+(wide?'wide':'')} role="dialog" aria-modal="true" aria-label={title} ref={ref} tabIndex={-1}><header><h2>{title}</h2><button className="icon-button" aria-label="Close dialog" onClick={onClose}><Icon name="close"/></button></header><div className="modal-body">{children}</div></div></div>
}
function MultiPeriods({label,value,onChange,periods}:{label:string;value:string[];onChange:(v:string[])=>void;periods:Row[]}){return <label>{label}<select multiple size={4} value={value} onChange={(e:any)=>onChange(Array.from(e.target.selectedOptions,(o:any)=>o.value))}>{periods.map(p=><option key={p.id} value={p.id}>{p.id}</option>)}</select><small>Hold Ctrl / Command to select more than one period.</small></label>}
function ProposalForm({initial,b,onSave}:{initial:Proposal;b:Bootstrap;onSave:(p:Proposal)=>Promise<void>}){
 const [p,setP]=React.useState<Proposal>(()=>({...structuredClone(initial),review_date:initial.review_date??'',safeguards:initial.safeguards??''})),[busy,setBusy]=React.useState(false),[err,setErr]=React.useState('');const insights=useQuery<VerifiedInsight[]>(analystRoles.includes(b.user.role)?'/insights':null);
 const update=(patch:Partial<Proposal>)=>setP(old=>({...old,...patch}));const plan=(patch:Row)=>update({evaluation_plan:{...p.evaluation_plan,...patch}});
 async function save(e:any){e.preventDefault();setBusy(true);setErr('');try{await onSave(p)}catch(e:any){setErr(e.message)}finally{setBusy(false)}}
 return <form onSubmit={save} className="form-stack">{b.organization.synthetic&&<div className="inline-note amber">Fictional demonstration. The dates refer to a historical replay with recorded team outcomes.</div>}<label>Target team<input readOnly value={b.teams.find(t=>t.id===p.team_id)?.name??p.team_id}/></label><label>Intervention title<input required minLength={8} maxLength={160} value={p.title} onChange={(e:any)=>update({title:e.target.value})}/></label><label>Evidence-backed problem<textarea required minLength={12} value={p.problem} onChange={(e:any)=>update({problem:e.target.value})}/></label><label>Proposed mechanism<textarea required minLength={12} value={p.mechanism} onChange={(e:any)=>update({mechanism:e.target.value})}/></label><div className="form-grid three"><label>Accountable owner<input required minLength={2} value={p.owner} onChange={(e:any)=>update({owner:e.target.value})}/></label><label>Start date<input type="date" required value={p.start_date} onChange={(e:any)=>update({start_date:e.target.value})}/></label><label>Target end date<input type="date" required min={p.start_date} value={p.end_date} onChange={(e:any)=>update({end_date:e.target.value})}/></label><label>Review date<input type="date" required min={p.end_date} value={p.review_date??''} onChange={(e:any)=>update({review_date:e.target.value})}/></label></div><label>Safeguards<textarea required minLength={12} maxLength={2000} value={p.safeguards??''} onChange={(e:any)=>update({safeguards:e.target.value})}/></label>{insights.data?.some(item=>item.evidence_ids.every(id=>p.evidence_ids.includes(id)))&&<label>Linked verified insight<select value={p.insight_id??''} onChange={(e:any)=>update({insight_id:e.target.value||null})}><option value="">No linked insight</option>{insights.data.filter(item=>item.evidence_ids.every(id=>p.evidence_ids.includes(id))).map(item=><option key={item.id} value={item.id}>{item.finding.question}</option>)}</select></label>}<fieldset><legend>Fully loaded costs in US dollars</legend><div className="form-grid three">{Object.entries(costLabels).map(([key,label])=><label key={key}>{label}<input type="number" min="0" max="100000000" step="any" required value={p.costs[key]??0} onChange={(e:any)=>update({costs:{...p.costs,[key]:Number(e.target.value)}})}/></label>)}</div><strong>Total: {money(Object.values(p.costs).reduce((a,v)=>a+v,0))}</strong></fieldset><fieldset><legend>Evaluation plan</legend><div className="form-grid"><label>Design<select value={p.evaluation_plan.method} onChange={(e:any)=>plan({method:e.target.value})}>{['pre_post','difference_in_differences','matched_comparison','interrupted_time_series'].map(m=><option key={m} value={m}>{human(m)}</option>)}</select></label><GrowthPlanFields b={b} plan={p.evaluation_plan} onChange={plan} onProtocol={protocol=>setP(old=>({...old,start_date:protocol.start_date,end_date:protocol.end_date,review_date:protocol.review_date}))}/></div><label>Comparison teams<select multiple size={4} value={p.evaluation_plan.comparison_team_ids} onChange={(e:any)=>plan({comparison_team_ids:Array.from(e.target.selectedOptions,(o:any)=>o.value)})}>{b.teams.filter(t=>t.id!==p.team_id).map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select><small>Difference-in-differences requires a comparison team. Each baseline quarter must end before launch. Follow-up starts after the pilot ends.</small></label><label>Counterfactual assumptions and confounders<textarea required minLength={12} value={p.evaluation_plan.assumptions} onChange={(e:any)=>plan({assumptions:e.target.value})}/></label></fieldset><label>Risks and constraints<textarea required minLength={10} value={p.risks} onChange={(e:any)=>update({risks:e.target.value})}/></label><div className="evidence-pills">{p.evidence_ids.map((id,i)=><button type="button" key={id} onClick={()=>openEvidence(id)}>Source evidence {i+1}</button>)}</div>{err&&<ErrorBox message={err}/>}<Button type="submit" disabled={busy}>{busy?'Saving…':'Save intervention draft'}</Button></form>
}
function ProposalModal({b}:{b:Bootstrap}){const s=useStore();if(!s.proposal)return null;return <Modal title="Review intervention proposal" wide onClose={()=>setState({proposal:null})}><ProposalForm initial={s.proposal} b={b} onSave={async p=>{const iv=await post('/interventions',p);setState({proposal:null,view:'interventions',selectedIntervention:iv.id});filters({intervention_id:iv.id,team_ids:[iv.team_id]});refresh();toast('Draft created. Submit it for independent approval.')}}/></Modal>}
function SourceDate({value}:{value?:string|null}){
 const date=value?new Date(value):null;
 return value&&date&&Number.isFinite(date.getTime())
  ?<time dateTime={value}>{date.toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric',timeZone:'UTC'})}</time>
  :'Not recorded';
}
function KnowledgeDocument({source}:{source:Row}){
 return <article className="knowledge-document">
  <dl className="document-facts">
   <div><dt>Approval status</dt><dd><Status value={source.state}/></dd></div>
   <div><dt>Version</dt><dd>{source.version}</dd></div>
   <div><dt>Added to knowledge base</dt><dd><SourceDate value={source.created_at}/></dd></div>
   {source.expires_at&&<div><dt>Expires</dt><dd><SourceDate value={source.expires_at}/></dd></div>}
  </dl>
  <div className="document-text">{source.body}</div>
  {source.showAuditDetails&&<details className="document-audit"><summary>Audit details</summary><dl>
   <dt>Document reference</dt><dd>{source.id}</dd>
   {source.parent_id&&<><dt>Previous version reference</dt><dd>{source.parent_id}</dd></>}
   <dt>Owner reference</dt><dd>{source.owner_id}</dd>
   {source.reviewer_id&&<><dt>Reviewer reference</dt><dd>{source.reviewer_id}</dd></>}
   <dt>Role restrictions</dt><dd>{source.roles.length?source.roles.map(human).join(', '):'None'}</dd>
   <dt>Team restrictions</dt><dd>{source.team_ids.length?source.team_ids.join(', '):'None'}</dd>
   <dt>Content fingerprint (SHA-256)</dt><dd>{source.content_hash}</dd>
   <dt>External use of fictional data</dt><dd>{source.synthetic_egress_ok?'Permitted by document setting':'Disabled by document setting'}</dd>
  </dl></details>}
 </article>
}
const snapshotLabels:Record<string,string>={attention:'Team review priority',association:'Engagement and outcome association',dimensions:'Engagement dimensions',themes:'Feedback themes',evaluation:'Intervention outcome',learning:'Reviewed lessons',quadrant:'Engagement and productivity change'};
function CalculatedSource({source,b}:{source:Row;b:Bootstrap}){
 const analysis:AnalyticalEvidence|undefined=source.analysis;
 const finding:EvidenceFinding|undefined=source.finding;
 const count=source.team_ids.length;
 const team=count===1?b.teams.find(team=>team.id===source.team_ids[0])?.name:null;
 const snapshotScope=team??(count?`${count} ${count===1?'team':'teams'}`:'No team records');
 const metric=analysis?.metric??b.metrics[source.metric]?.label??snapshotLabels[source.metric]??human(source.metric);
 const saved=source.value;
 const hasSavedEngagement=typeof saved?.engagement==='number'&&['attention','engagement'].includes(source.metric);
 const savedResponses=typeof saved?.responses==='number'?`${fmt(saved.responses,0)} survey responses`:undefined;
 const limits=analysis?.limitations??finding?.uncertainties??[];
 return <article className="calculated-source">
  <div className="source-tags"><Badge tone="teal">Calculated evidence</Badge>{b.organization.synthetic&&<Badge>Fictional demonstration data</Badge>}</div>
  <h3>{metric}</h3>
  <dl className="document-facts">
   <div><dt>Analysis scope</dt><dd>{analysis?.scope??b.organization.name}</dd></div>
   <div><dt>Reporting period</dt><dd>{analysis?.period??source.period}</dd></div>
   <div><dt>Snapshot coverage</dt><dd>{snapshotScope}</dd></div>
  </dl>
  <section className="calculated-finding" aria-label="What the data showed">
   <h4>What the data showed</h4>
   {finding?<><p>{finding.summary}</p>{finding.observations.length>0&&<ul>{finding.observations.map((text,i)=><li key={i}>{text}</li>)}</ul>}</>
    :hasSavedEngagement?<p>Engagement index was <strong>{fmt(saved.engagement)} out of 100</strong>{savedResponses?` from ${savedResponses}`:''}.</p>
    :<p>This snapshot records the scope and source. The original finding is unavailable here.</p>}
  </section>
  <section aria-label="How the result was calculated">
   <h4>How the result was calculated</h4>
   <dl className="calculation-details">
    {(analysis?.sample??(hasSavedEngagement?savedResponses:null))&&<><dt>Eligible observations</dt><dd>{analysis?.sample??savedResponses}</dd></>}
    {analysis&&<><dt>Method</dt><dd>{analysis.method}</dd><dt>Comparison baseline</dt><dd>{analysis.baseline}</dd></>}
    <dt>Metric definition</dt><dd>{analysis?.definition??source.definition}</dd>
    <dt>Data source</dt><dd>{analysis?.source_type??source.source}</dd>
   </dl>
  </section>
  {limits.length>0&&<details className="calculation-limits"><summary>Data limits</summary><ul>{limits.map((text,i)=><li key={i}>{text}</li>)}</ul></details>}
 </article>
}
function EvidenceDrawer({b}:{b:Bootstrap}){
 const {evidence}=useStore();
 if(!evidence)return null;
 const close=()=>setState({evidence:null});
 if(evidence.kind==='document')return <Modal title={evidence.title} onClose={close}><KnowledgeDocument source={evidence}/></Modal>;
 return <Modal title="Source evidence" onClose={close}><CalculatedSource source={evidence} b={b}/></Modal>;
}
function VerifiedInsightRegister({b,interventions}:{b:Bootstrap;interventions:Row[]}){
 const [open,setOpen]=React.useState(false);
 const {refreshTick,selectedInsight}=useStore();
 const items=useQuery<VerifiedInsight[]>(open?'/insights':null,refreshTick,workflowRefreshInterval);
 const focus=React.useRef<HTMLElement|null>(null);
 const focusedInsight=React.useRef<string|null>(null);
 React.useEffect(()=>{if(selectedInsight)setOpen(true)},[selectedInsight]);
 React.useEffect(()=>{
  if(!open||!selectedInsight){focusedInsight.current=null;return}
  if(focus.current&&focusedInsight.current!==selectedInsight){
   focusedInsight.current=selectedInsight;
   focus.current.focus();
  }
 },[open,selectedInsight,items.data]);
 return <details className="panel verified-insights" open={open} onToggle={(e:any)=>setOpen(e.currentTarget.open)}>
  <summary>Verified insights</summary>
  {items.loading?<Loading/>:items.error?<ErrorBox message={items.error}/>:items.data?.length?items.data.map(item=>{
   const finding=item.finding;
   const linked=interventions.filter(record=>record.insight_id===item.id);
   return <article className="action-section" key={item.id} tabIndex={selectedInsight===item.id?-1:undefined} ref={selectedInsight===item.id?focus:undefined}>
    <div className="detail-meta"><QuestionTime value={item.created_at}/>{b.organization.synthetic&&<Badge>Fictional demonstration</Badge>}</div>
    <h3>{finding.question}</h3><p>{finding.summary}</p>
    <EvidenceSummary value={finding.analysis}/>
    <p><strong>Analyst verification</strong> {item.verification_note}</p>
    {linked.length?<div className="button-row">{linked.map(record=><Button key={record.id} secondary onClick={()=>openIntervention(record.id)}>{record.title} · {human(record.status)}</Button>)}</div>
     :<p className="muted">Saved as a verified finding. An outcome will appear here when a linked intervention is evaluated.</p>}
    <div className="evidence-pills">{item.evidence_ids.map(id=><button className="link" key={id} type="button" onClick={()=>openEvidence(id,{analysis:finding.analysis,finding})}>View evidence</button>)}</div>
    <ApprovedGuidance passages={finding.citations} retrieval={finding.retrieval} openDocument={openApprovedDocument}/>
   </article>
  }):<p>Open a calculated answer in Ask ActionLoop, review the evidence, and save your verification note.</p>}
 </details>
}

const decisionLabels:Record<string,string>={submitted:'Submitted for approval',under_review:'Review started',approved:'Approved',rejected:'Rejected',revision_requested:'Revision requested',draft:'Returned to draft',active:'Launched',completed:'Completed',closed:'Final review'};
const dispositionChoices=['continue','adapt','stop','inconclusive'];

function openIntervention(id:string){
 setState({view:'interventions',selectedIntervention:id});
 filters({intervention_id:id});
}
function openInterventionResult(id:string,learning=false){
 setState({view:'impact',selectedEvaluation:id,learningEvaluation:learning?id:null});
}

const workflowStages=[
 ['Prepare','Proposer','Link the evidence, set the owner and dates, and submit. If a revision is requested, address the feedback, return to draft, and submit again.'],
 ['Review','Independent approver','Begin review, then approve, request a revision, or reject.'],
 ['Deliver','Proposer or coordinator','Launch the approved version, confirm tasks, log progress, and complete delivery.'],
 ['Evaluate','Analyst','Run the planned evaluation. Review baseline, follow-up, coverage and uncertainty.'],
 ['Close','Independent approver','Use the latest evaluation to record Continue, Adapt, Stop, or Inconclusive.'],
 ['Learn','Analyst and separate reviewer','Write a lesson from a calculated evaluation. Independent review makes the lesson available for reuse.'],
];
function InterventionWorkflow({detail,b,onEdit,onEvaluate}:{detail:Row;b:Bootstrap;onEdit:()=>void;onEvaluate:()=>void}){
 const iv=detail.intervention,rights=detail.workflow,evaluation=detail.latest_evaluation;
 const approvedLesson=detail.lessons.find((lesson:Row)=>lesson.state==='approved');
 const pendingLesson=detail.lessons.find((lesson:Row)=>lesson.state==='draft');
 const final=[...detail.decisions].reverse().find((decision:Row)=>decision.to_status==='closed');
 const feedback=[...detail.decisions].reverse().find((decision:Row)=>decision.to_status==='revision_requested'||decision.to_status==='rejected');
 const approvalOwner='Approver or another independent reviewer';
 const observed=evaluation?.result.status==='calculated';
 const proposer=detail.proposer_name?`Proposer (${detail.proposer_name})`:'Proposer';
 const coordinator=`${proposer}, HR partner, or administrator`;
 const editAvailable=rights.can_edit&&['draft','revision_requested'].includes(iv.status);
 const reviewDateReady=b.organization.synthetic||!iv.review_date||rights.today>=iv.review_date;
 const tasksPending=!detail.tasks.length||detail.tasks.some((task:Row)=>!task.done);
 const todayLaunch=b.organization.synthetic||rights.today===iv.start_date;
 const todayComplete=b.organization.synthetic||rights.today>=iv.end_date;
 const jump=(id:string)=>{
  const target=document.getElementById(id);
  target?.focus({preventScroll:true});target?.scrollIntoView({block:'start'});
 };
 const decision=()=>jump('intervention-decision');
 const tasks=()=>jump('intervention-tasks');
 const stageByStatus:Record<string,number>={draft:0,revision_requested:0,submitted:1,under_review:1,approved:2,active:2,completed:3,evaluated:4,closed:approvedLesson||!observed?workflowStages.length:5};
 const stage=stageByStatus[iv.status];
 type Handoff={title:string;owner?:string;instruction:string;canAct?:boolean;action?:()=>void;label?:string};
 const directions:Record<string,Handoff>={
  draft:{title:'Submit the draft for approval',owner:coordinator,instruction:'Check the evidence, add an execution task, and enter your decision reason. Select Submit for approval when ready.',canAct:rights.transitions.includes('submitted'),action:decision,label:'Go to submission'},
  revision_requested:{title:'Address the reviewer’s requested changes',owner:`${proposer} or an administrator edits the draft`,instruction:'Read the review reason below and save the changes. Then enter a decision reason, select Return to draft, and submit the updated version for independent review.',canAct:editAvailable||rights.transitions.includes('draft'),action:editAvailable?onEdit:decision,label:editAvailable?'Start editing the revision':'Go to return decision'},
  submitted:{title:'Begin independent review',owner:approvalOwner,instruction:'Open this record in the approver’s account. Enter a review reason and select Begin review. Approval becomes available once review starts.',canAct:rights.transitions.includes('under_review'),action:decision,label:'Go to review'},
  under_review:{title:'Record an approval decision',owner:approvalOwner,instruction:'Check the evidence, success metric and safeguards. Enter your rationale, then approve, request a revision, or reject.',canAct:rights.transitions.includes('approved'),action:decision,label:'Go to approval decision'},
  approved:rights.current_approval?
   {title:'Launch the approved intervention',owner:coordinator,instruction:todayLaunch?'Enter a launch reason and select Activate intervention. Then confirm delivery tasks and record progress.':`Launch on the approved start date, ${iv.start_date}.`,canAct:todayLaunch&&rights.transitions.includes('active'),action:decision,label:'Go to launch'}:
   {title:'Request a fresh approval',owner:approvalOwner,instruction:'This version has no recorded independent approval for launch. Request a revision so the proposer can return it to draft and resubmit.',canAct:rights.transitions.includes('revision_requested'),action:decision,label:'Go to request revision'},
  active:{title:tasksPending?'Confirm delivery tasks':'Record completion',owner:coordinator,instruction:tasksPending?'Add at least one delivery task and confirm every task. Record a check-in and any change that could affect the evaluation.':todayComplete?'Enter implementation fidelity, completion evidence and a decision reason. Select Confirm completed.':`Confirm completion after the approved implementation window ends on ${iv.end_date}.`,canAct:rights.can_coordinate&&(tasksPending||todayComplete),action:tasksPending?tasks:decision,label:tasksPending?'Go to execution tasks':'Go to completion'},
  completed:{title:'Run the planned evaluation',owner:'Analyst, HR partner, or administrator',instruction:reviewDateReady?'Calculate the planned outcome and review the baseline, follow-up and limitations in Impact & learning.':'The evaluation opens on the approved review date, '+iv.review_date+'.',canAct:rights.can_evaluate&&reviewDateReady,action:onEvaluate,label:'Evaluate this intervention'},
  evaluated:evaluation?
   {title:'Record the final disposition',owner:approvalOwner,instruction:evaluation.result.status==='calculated'?'Review the evaluation, choose Continue, Adapt, Stop, or Inconclusive, and record your rationale.':'The comparison was withheld. Review why, choose Inconclusive, and record your rationale.',canAct:rights.transitions.includes('closed'),action:decision,label:'Go to final decision'}:
   {title:'Make the evaluation available for review',owner:'Analyst, HR partner, or administrator with the full evaluation scope',instruction:rights.evaluation_access_limited?'Ask a reviewer with access to the evaluation teams to open the existing result.':'Run the planned evaluation to record the result before closing.',canAct:!rights.evaluation_access_limited&&rights.can_evaluate&&reviewDateReady,action:onEvaluate,label:'Evaluate this intervention'},
  closed:{title:final?.disposition?`Decision recorded: ${human(final.disposition)}`:'Intervention closed',instruction:final?.disposition?'Read the decision and the observed outcome. Use the learning handoff below to carry the result into future decisions.':'This record is closed. The timeline shows any decision recorded for it.'},
  rejected:{title:'Proposal rejected',instruction:'This proposal ended at review. The reviewer’s reason is recorded below. A new proposal can use that feedback.'},
 };
 const next=directions[iv.status];
 if(!next)return null;
 const url=new URL('/sign-in',window.location.origin==='null'?'http://localhost:8080':window.location.origin);
 url.searchParams.set('intervention',iv.id);
 const lessonOwner=pendingLesson?.own?'A reviewer other than the lesson author':'A separate reviewer';
 const canShare=!!next.owner||iv.status==='closed'&&observed&&!approvedLesson;
 return <section className="intervention-workflow" aria-label="Close the loop">
  <div className="workflow-top"><h3>Close the loop</h3><Badge>{next.canAct?'Your next step':next.owner?'Handoff':'Outcome'}</Badge></div>
  {stage!==undefined&&<ol className="workflow-stages" aria-label="Intervention stages">{workflowStages.map(([label],index)=><li key={label} aria-current={stage===index?'step':undefined} data-complete={index<stage}>{label}</li>)}</ol>}
  <h4>{next.title}</h4>
  {next.owner&&<p><strong>Who acts</strong> {next.owner}</p>}
  <p>{next.instruction}</p>
  {next.owner&&!next.canAct&&rights.is_proposer&&['submitted','under_review','evaluated'].includes(iv.status)&&<p>You proposed this intervention. Use a separate authorized reviewer for the decision.</p>}
  {next.owner&&!next.canAct&&!rights.is_proposer&&!rights.can_review&&['submitted','under_review','evaluated'].includes(iv.status)&&<p>This account can read the record. An independent reviewer records the decision.</p>}
  {['revision_requested','rejected'].includes(iv.status)&&feedback&&<p><strong>{feedback.actor_name?'Review reason from '+feedback.actor_name:'Review reason'}</strong> {feedback.reason}</p>}
  {final&&<p><strong>Final rationale{final.actor_name?' · '+final.actor_name:''}</strong> {final.reason}</p>}
  {evaluation&&<div className="workflow-outcome">
   <strong>{observed?'Observed team outcome':'Comparison withheld'}</strong>
   <p>{observed?<>{evaluationMetric(evaluation.result,b).label} changed {outcomeValue(evaluation.result.observed_change,evaluationMetric(evaluation.result,b).unit,true)} over the planned evaluation window. This is a descriptive result for the target team.</>:(evaluation.result.interpretation??'The available data did not support a comparison.')}</p>
   <Button secondary onClick={()=>openInterventionResult(evaluation.id)}>Open evaluation in Impact &amp; learning</Button>
   {iv.status==='closed'&&observed&&<div className="workflow-learning">
    <p><strong>Learning handoff</strong> {approvedLesson?'The independently approved lesson is ready to reuse.':pendingLesson?.can_review?'You can review the lesson independently.':pendingLesson?`${lessonOwner} can review the submitted lesson.`:'An analyst can write a lesson about delivery, the observed result and what remains uncertain.'}</p>
    <Button secondary onClick={()=>openInterventionResult(evaluation.id,!!(approvedLesson||pendingLesson))}>{approvedLesson?'Open approved learning':pendingLesson?'Open lesson review':rights.can_evaluate?'Open evaluation and capture a lesson':'Open supporting evaluation'}</Button>
   </div>}
   {iv.status==='closed'&&!observed&&<p>Use the recorded Inconclusive decision to explain what remains unknown. A reusable lesson requires a calculated evaluation.</p>}
  </div>}
  <div className="button-row">{next.canAct&&next.action&&<Button onClick={next.action}>{next.label}</Button>}{canShare&&<Button secondary onClick={async()=>{
   try{await navigator.clipboard.writeText(url.href);toast('Handoff link copied. Share it with the person taking the next step.')}
   catch{const input=document.getElementById('intervention-handoff-link');const sharing=input?.closest('details');if(sharing)sharing.open=true;jump('intervention-handoff-link')}
  }}>Copy handoff link</Button>}</div>
  {canShare&&<details><summary>Share the intervention</summary><label>Link to this record<input id="intervention-handoff-link" readOnly value={url.href} onFocus={(event:any)=>event.currentTarget.select()}/></label><p>Open the link in a separate browser profile and sign in with the account taking the next step.</p></details>}
  <details><summary>Who does what at each stage?</summary><ol className="workflow-roles">{workflowStages.map(([label,owner,instruction])=><li key={label}><strong>{label} · {owner}</strong><p>{instruction}</p></li>)}</ol></details>
 </section>;
}

function ActionTimeline({detail}:{detail:Row}){
 const iv=detail.intervention;
 const insight=detail.insight as VerifiedInsight|null;
 const events=[
  ...(insight?[{id:insight.turn_id,created_at:insight.finding.observed_at??insight.created_at,title:'Signal recorded',text:insight.finding.summary},
   {id:insight.id,created_at:insight.created_at,title:'Evidence verified',text:insight.verification_note}]:[]),
  {id:iv.id,created_at:iv.created_at,actor_name:detail.proposer_name,title:'Draft saved',text:iv.problem},
  ...detail.decisions.map((x:Row)=>({...x,title:x.disposition?`Disposition: ${human(x.disposition)}`:decisionLabels[x.to_status],text:x.reason})),
  ...detail.progress.map((x:Row)=>({...x,title:x.event_type==='concurrent_event'?'Concurrent event':'Implementation check-in',text:x.event_type==='concurrent_event'?`${x.event_date} · ${x.note}`:`${x.fidelity}% fidelity · ${x.note}`})),
  ...detail.evaluations.map((x:Row)=>({...x,title:x.status==='inconclusive'?'Comparison withheld':'Evaluation recorded',text:null,evaluation_id:x.id})),
 ].sort((left:Row,right:Row)=>left.created_at.localeCompare(right.created_at));
 return <section className="action-section" aria-labelledby="action-timeline"><h3 id="action-timeline" tabIndex={-1}>Action timeline</h3>
  <ol className="action-timeline">{events.map((event:Row)=><li key={event.id}>
   <div><strong>{event.title}</strong>{event.actor_name&&<span className="muted"> · {event.actor_name}</span>}<QuestionTime value={event.created_at}/></div>
   {event.text&&<p>{event.text}</p>}
   {event.evaluation_id&&detail.evaluations.some((e:Row)=>e.id===event.evaluation_id)&&<button type="button" className="link" onClick={()=>openInterventionResult(event.evaluation_id)}>View evaluation</button>}
  </li>)}</ol>
 </section>
}

function ConcurrentEventForm({intervention}:{intervention:Row}){
 const [date,setDate]=React.useState(intervention.start_date),[note,setNote]=React.useState('');
 return <details className="action-section"><summary>Record a concurrent event</summary><form className="form-stack" onSubmit={(e:any)=>{
  e.preventDefault();act(async()=>{await post(`/interventions/${intervention.id}/progress`,{event_type:'concurrent_event',event_date:date,note,fidelity:intervention.fidelity??0});setNote('')},'Concurrent event recorded.');
 }}><label>Event date<input type="date" required value={date} onChange={(e:any)=>setDate(e.target.value)}/></label>
 <label>What changed during the evaluation window?<textarea required minLength={10} maxLength={2000} value={note} onChange={(e:any)=>setNote(e.target.value)} placeholder="For example, a staffing change or a new system rollout."/></label>
 <Button secondary type="submit">Save concurrent event</Button></form></details>
}

const reviewMethods:Record<string,{label:string;description:string}>={
 pre_post:{label:'Before-and-after comparison',description:'Compare the target team’s outcome across the scheduled baseline and follow-up quarters.'},
 difference_in_differences:{label:'Difference-in-differences',description:'Compare how the outcome changed in the target team with how it changed in the comparison teams.'},
 matched_comparison:{label:'Matched comparison',description:'Compare the target team with eligible peers matched on their baseline characteristics.'},
 interrupted_time_series:{label:'Interrupted time series',description:'Check whether the level or trend changed across repeated measurements before and after implementation.'},
};

function InterventionPlan({intervention,b}:{intervention:Row;b:Bootstrap}){
 const plan=intervention.evaluation_plan;
 const method=reviewMethods[plan.method];
 const costs=Object.entries(costLabels).flatMap(([key,label])=>{
  const amount=intervention.costs[key];
  return typeof amount==='number'?[{label,amount}]:[];
 });
 const budget=(amount:number)=>amount.toLocaleString(undefined,{style:'currency',currency:'USD'});
 const comparisonIds:string[]=['matched_comparison','difference_in_differences'].includes(plan.method)?plan.comparison_team_ids??[]:[];
 const comparisonNames=comparisonIds.flatMap(id=>{
  const name=b.teams.find(team=>team.id===id)?.name;
  return name?[String(name)]:[];
 });
 return <details className="intervention-plan">
  <summary>Costs, risks &amp; evaluation plan</summary>
  <section className="plan-block" aria-label="Budget"><div className="plan-heading"><h3>Budget</h3>{costs.length>0&&<strong>{budget(costs.reduce((sum,cost)=>sum+cost.amount,0))} total</strong>}</div>
   {costs.length?<dl className="budget-breakdown">{costs.map(cost=><div key={cost.label}><dt>{cost.label}</dt><dd>{budget(cost.amount)}</dd></div>)}</dl>:<p>Budget details are unavailable for this record.</p>}
  </section>
  <section className="plan-block" aria-label="Risks and safeguards"><h3>Risks and safeguards</h3><dl className="plain-details">
   <dt>Risks to monitor</dt><dd>{intervention.risks||'Risk details are unavailable for this record.'}</dd>
   <dt>Safeguards</dt><dd>{intervention.safeguards||'Safeguards are unavailable for this record.'}</dd>
  </dl></section>
  <section className="plan-block" aria-label="Evaluation plan"><h3>How the outcome will be reviewed</h3><dl className="plain-details">
   <dt>Success metric</dt><dd>{b.metrics[plan.outcome]?.label??human(plan.outcome)}</dd>
   <dt>Review method</dt><dd>{method?.label??human(plan.method)}{method&&<p>{method.description}</p>}</dd>
   <dt>Baseline quarters</dt><dd>{plan.baseline_periods.join(', ')}</dd>
   <dt>Follow-up quarters</dt><dd>{plan.followup_periods.join(', ')}</dd>
   <dt>Comparison teams</dt><dd>{comparisonIds.length?comparisonNames.join(', ')||'Team names are outside your access.'
    :plan.method==='matched_comparison'?'Eligible peers will be selected using baseline data.':'The plan compares the target team over time.'}
    {comparisonNames.length>0&&comparisonNames.length<comparisonIds.length&&<p>Some comparison teams are outside your access.</p>}</dd>
   <dt>Assumptions to check</dt><dd>{plan.assumptions}</dd>
  </dl></section>
 </details>
}

function Interventions({b}:{b:Bootstrap}){
 const s=useStore(),list=useQuery<Row[]>('/interventions',s.refreshTick,workflowRefreshInterval),[status,setStatus]=React.useState('all'),[search,setSearch]=React.useState('');
 const [removing,setRemoving]=React.useState<string|null>(null),[removed,setRemoved]=React.useState<string[]>([]);
 const detail=useQuery<Row>(s.selectedIntervention?'/interventions/'+s.selectedIntervention:null,s.refreshTick,workflowRefreshInterval);const rows=(list.data??[]).filter(i=>!removed.includes(i.id)&&(status==='all'||i.status===status)&&inSelectedScope(b,s.context,i.team_id)&&i.title.toLowerCase().includes(search.toLowerCase()));
 function select(i:Row){openIntervention(i.id)}
 async function removeDraft(draft:Row){
  if(removing||!window.confirm(`Delete the draft “${draft.title}” and its draft tasks?`))return;
  setRemoving(draft.id);
  try{
   await api(`/interventions/${encodeURIComponent(draft.id)}?version=${draft.version}`,{method:'DELETE'});
   setRemoved(ids=>[...ids,draft.id]);
   if(getState().selectedIntervention===draft.id)setState({selectedIntervention:null});
   if(getState().context.intervention_id===draft.id)filters({intervention_id:null});
   refresh();toast('Draft deleted.');
  }catch(error:any){toast(error.message);list.reload()}
  finally{setRemoving(null)}
 }
 return <><div className="section-intro"><div><h2>Accountability, from proposal to impact.</h2><p>Evidence-linked decisions, independent approvals and recorded execution.</p></div>{editorRoles.includes(b.user.role)&&<Button onClick={()=>askQuestion('What intervention should we prioritize for this team?',true)}><Icon name="spark"/> Suggest a new intervention</Button>}</div>{(analystRoles.includes(b.user.role)||reviewerRoles.includes(b.user.role))&&<VerifiedInsightRegister b={b} interventions={list.data??[]}/>}<div className="intervention-layout"><Panel title="Intervention portfolio" action={<Badge>{rows.length} in scope</Badge>}><div className="form-grid"><label>Status<select value={status} onChange={(e:any)=>setStatus(e.target.value)}><option value="all">All statuses</option>{['draft','submitted','under_review','approved','rejected','revision_requested','active','completed','evaluated','closed'].map(st=><option key={st} value={st}>{human(st)}</option>)}</select></label><label>Find an intervention<input value={search} onChange={(e:any)=>setSearch(e.target.value)} placeholder="Search titles"/></label></div>{list.loading?<Loading/>:list.error?<ErrorBox message={list.error}/>:rows.length?<div className="record-list">{rows.map(i=><div className="portfolio-entry" key={i.id}>
    <button type="button" className={'record '+(s.selectedIntervention===i.id?'selected':'')} onClick={()=>select(i)}>
     <div><strong>{i.title}</strong><small>{b.teams.find(t=>t.id===i.team_id)?.name} · {i.owner}</small><small className="portfolio-time">Created <QuestionTime value={i.created_at}/></small></div>
     <Status value={i.status}/><span>{money(Object.values(i.costs as Record<string,number>).reduce((a,v)=>a+v,0))}</span>
    </button>
    {i.can_delete&&<button className="remove-question remove-draft" type="button" title="Delete draft" aria-label={`Delete draft: ${i.title}`} disabled={removing!==null} onClick={()=>void removeDraft(i)}><Icon name="close"/></button>}
   </div>)}</div>:<Empty title="No interventions in this view">Reset filters or ask for a new evidence-linked suggestion.</Empty>}</Panel><div>{detail.loading?<Loading/>:detail.error?<ErrorBox message={detail.error}/>:detail.data?<InterventionDetail key={detail.data.intervention.id+':'+detail.data.intervention.version} detail={detail.data} b={b}/>:<Panel title="Select an intervention"><Empty title="The complete decision trail lives here.">Review its source evidence, evaluation plan, approval decisions, tasks and progress.</Empty></Panel>}</div></div></>
}
function InterventionDetail({detail,b}:{detail:Row;b:Bootstrap}){
 const iv=detail.intervention,rights=detail.workflow,editor=rights.can_coordinate,[reason,setReason]=React.useState(''),[fidelity,setFidelity]=React.useState(iv.fidelity??0),[completion,setCompletion]=React.useState(''),[edit,setEdit]=React.useState(false),[task,setTask]=React.useState({title:'',owner:iv.owner,due_date:iv.end_date}),[progress,setProgress]=React.useState(''),[disposition,setDisposition]=React.useState('');
 const evaluation=detail.latest_evaluation;
 const approval=[...detail.decisions].reverse().find((decision:Row)=>decision.to_status==='approved');
 const final=detail.decisions.find((decision:Row)=>decision.to_status==='closed');
 const decisionsForStage=['draft','submitted','under_review','approved','active','completed','revision_requested','rejected','closed'];
 const available=decisionsForStage.filter(state=>rights.transitions.includes(state));
 const reviewDateReady=b.organization.synthetic||!iv.review_date||rights.today>=iv.review_date;
 const canRunEvaluation=rights.can_evaluate&&reviewDateReady&&['completed','evaluated'].includes(iv.status);
 function runEvaluation(){
  return act(async()=>{
   const record=await post<Row>(`/interventions/${iv.id}/evaluate`);
   openInterventionResult(record.id);
  },'Evaluation review recorded.');
 }
 function decisionReady(state:string){
  if(reason.trim().length<10)return false;
  if(state==='closed')return !!disposition;
  if(state==='active')return rights.current_approval&&(b.organization.synthetic||rights.today===iv.start_date);
  if(state==='completed')return detail.tasks.length>0&&detail.tasks.every((task:Row)=>task.done)
   &&completion.trim().length>=15&&fidelity>=0&&fidelity<=100&&(b.organization.synthetic||rights.today>=iv.end_date);
  return true;
 }
 async function transition(status:string){await post(`/interventions/${iv.id}/transition`,{status,version:iv.version,reason,fidelity:status==='completed'?fidelity:null,completion_evidence:status==='completed'?completion:null,...(status==='closed'?{disposition,evaluation_id:evaluation.id}:{})})}
 function askEvaluation(){
  const period=[...iv.evaluation_plan.followup_periods].sort().at(-1)??getState().context.period;
  filters({period,team_ids:[iv.team_id],department_id:null,unit_id:null,intervention_id:iv.id});
  askQuestion('What did this intervention evaluation find?',true);
 }
 const fields=['team_id','title','problem','mechanism','owner','start_date','end_date','review_date','safeguards','insight_id','costs','evidence_ids','evaluation_plan','risks'];
 return <Panel title={iv.title} action={<Status value={iv.status}/>}>{b.organization.synthetic&&<Badge>Fictional demonstration</Badge>}
 <InterventionWorkflow detail={detail} b={b} onEdit={()=>setEdit(true)} onEvaluate={runEvaluation}/>
 <dl className="document-facts intervention-facts">
  <div><dt>Target group</dt><dd>{b.teams.find(team=>team.id===iv.team_id)?.name}</dd></div>
  <div><dt>Owner</dt><dd>{iv.owner}</dd></div>
  <div><dt>Start date</dt><dd><SourceDate value={iv.start_date}/></dd></div>
  <div><dt>Implementation ends</dt><dd><SourceDate value={iv.end_date}/></dd></div>
  <div><dt>Review date</dt><dd><SourceDate value={iv.review_date}/></dd></div>
  <div><dt>Success metric</dt><dd>{b.metrics[iv.evaluation_plan.outcome]?.label??human(iv.evaluation_plan.outcome)}</dd></div>
  {approval&&<div><dt>Approver</dt><dd>{approval.actor_name??'Account unavailable'}</dd></div>}
  {iv.status==='closed'&&<div><dt>Final disposition</dt><dd>{final?.disposition?human(final.disposition):'No disposition recorded'}</dd></div>}
 </dl><div className="intervention-jumps"><a href="#action-timeline">Jump to action timeline</a>{evaluation&&<>
  <button type="button" className="link" onClick={()=>openInterventionResult(evaluation.id)}>Open evaluation</button>
  <button type="button" className="link" onClick={askEvaluation}>Ask ActionLoop about this evaluation</button>
 </>}</div><p>{iv.problem}</p>
 {detail.insight&&<p><strong>Linked verified insight</strong> {detail.insight.finding.question} · {detail.insight.verification_note}</p>}<p><strong>Proposed mechanism: </strong>{iv.mechanism}</p><div className="evidence-pills">{iv.evidence_ids.map((id:string,i:number)=><button key={id} onClick={()=>openEvidence(id,detail.insight?{analysis:detail.insight.finding.analysis,finding:detail.insight.finding}:undefined)}>Evidence {i+1}</button>)}</div><InterventionPlan intervention={iv} b={b}/>
 {rights.can_edit&&['draft','revision_requested'].includes(iv.status)&&<Button secondary onClick={()=>setEdit(true)}>Edit current draft</Button>}{edit&&<Modal title="Edit intervention draft" wide onClose={()=>setEdit(false)}><ProposalForm initial={Object.fromEntries(fields.map(k=>[k,iv[k]])) as unknown as Proposal} b={b} onSave={async p=>{await api(`/interventions/${iv.id}?version=${iv.version}`,{method:'PUT',body:JSON.stringify(p)});setEdit(false);refresh();toast('Proposal updated with a new version.')}}/></Modal>}
 {available.length>0&&<div className="action-section"><h3 id="intervention-decision" tabIndex={-1}>Next authorized decision</h3><label>Decision reason<textarea aria-label="Decision reason" value={reason} minLength={10} onChange={(e:any)=>setReason(e.target.value)} placeholder="Record the evidence, rationale and limitations (at least 10 characters)."/></label>{iv.status==='active'&&<><label>Implementation fidelity (%)<input type="number" min="0" max="100" value={fidelity} onChange={(e:any)=>setFidelity(Number(e.target.value))}/></label><label>Completion evidence<textarea value={completion} onChange={(e:any)=>setCompletion(e.target.value)} placeholder="Confirm what was actually completed; distinguish a fictional replay from real execution."/></label></>}{iv.status==='evaluated'&&<label>Final disposition<select aria-label="Final disposition" value={disposition} onChange={(e:any)=>setDisposition(e.target.value)}>
 <option value="">Choose a disposition</option>{(evaluation.result.status==='calculated'?dispositionChoices:['inconclusive']).map(value=><option key={value} value={value}>{human(value)}</option>)}
 </select></label>}<div className="button-row">{available.map(st=><Button key={st} secondary={['rejected','revision_requested'].includes(st)} disabled={!decisionReady(st)} onClick={()=>act(()=>transition(st),'Decision recorded: '+human(st))}>{({submitted:'Submit for approval',under_review:'Begin review',approved:'Approve proposal',rejected:'Reject proposal',revision_requested:'Request revision',draft:'Return to draft',active:'Activate intervention',completed:'Confirm completed',closed:'Record final disposition'} as Record<string,string>)[st]}</Button>)}</div><p className="source-note">The proposer cannot approve their own intervention. Stale versions and invalid transitions are rejected.</p></div>}
 {canRunEvaluation&&<Button onClick={runEvaluation}>Run planned evaluation</Button>}
 <div className="action-section"><h3 id="intervention-tasks" tabIndex={-1}>Execution tasks</h3>{detail.tasks.length?detail.tasks.map((t:Row)=><div className="task-row" key={t.id}><div><strong>{t.done?'✓ ':''}{t.title}</strong><small>{t.owner} · due {t.due_date}</small>{t.completion_note&&<small>{t.completion_note}</small>}</div>{editor&&iv.status==='active'&&<Button secondary onClick={()=>{const note=window.prompt('Record the execution confirmation (or explain reopening).');if(note)act(()=>api('/tasks/'+t.id,{method:'PATCH',body:JSON.stringify({done:!t.done,completion_note:note})}),'Task execution recorded.')}}>{t.done?'Reopen':'Confirm done'}</Button>}</div>):<p className="muted">No execution tasks have been assigned yet.</p>}{editor&&['draft','revision_requested','approved','active'].includes(iv.status)&&<form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();act(async()=>{await post(`/interventions/${iv.id}/tasks`,task);setTask({...task,title:''})},'Task assigned.')}}><label>Task title<input required minLength={4} value={task.title} onChange={(e:any)=>setTask({...task,title:e.target.value})}/></label><div className="form-grid"><label>Task owner<input required minLength={2} value={task.owner} onChange={(e:any)=>setTask({...task,owner:e.target.value})}/></label><label>Task due date<input type="date" required value={task.due_date} onChange={(e:any)=>setTask({...task,due_date:e.target.value})}/></label></div><Button secondary type="submit">Add execution task</Button></form>}</div>
 {editor&&iv.status==='active'&&<form className="action-section form-stack" onSubmit={(e:any)=>{e.preventDefault();act(async()=>{await post(`/interventions/${iv.id}/progress`,{note:progress,fidelity});setProgress('')},'Progress check-in recorded.')}}><h3>Implementation check-in</h3><label>Progress note<textarea required minLength={10} value={progress} onChange={(e:any)=>setProgress(e.target.value)}/></label><label>Fidelity at this check-in (%)<input type="number" min="0" max="100" value={fidelity} onChange={(e:any)=>setFidelity(Number(e.target.value))}/></label><Button secondary type="submit">Record check-in</Button></form>}
 {editor&&['active','completed'].includes(iv.status)&&<ConcurrentEventForm intervention={iv}/>}
 <ActionTimeline detail={detail}/></Panel>
}
function EvaluationCoverage({result}:{result:Row}){
 const coverage=result.coverage;
 const rows=coverage?['baseline','followup'].flatMap(phase=>{
  const label=phase==='baseline'?'Baseline':result.followup_label??'Follow-up';
  return ['treated','comparison'].filter(group=>group==='treated'||coverage[phase][group].planned>0)
   .map(group=>({phase:label,group:group==='treated'?'Target team':'Comparison teams',...coverage[phase][group]}));
 }):[];
 return <section className="action-section" aria-label="Sample coverage and concurrent events">
  <h3>Sample coverage</h3>
  {rows.length?<><p>Counts represent team-quarter observations. Protected cells and missing outcomes are excluded.</p>
   <DataTable rows={rows} expanded summary="Team-quarter counts by window" columns={[{key:'phase',label:'Window'},{key:'group',label:'Group'},{key:'planned',label:'Planned'},{key:'eligible',label:'Eligible'},{key:'missing',label:'Missing'},{key:'protected',label:'Protected'}]}/>
   {result.excluded_incomplete_comparisons?.length>0&&<p>{result.excluded_incomplete_comparisons.length} comparison teams lacked a complete series and were excluded.</p>}
  </>:<p>Detailed coverage is unavailable for this historical record.</p>}
  <h3>Concurrent events</h3>
  {result.concurrent_events?.length?<ul>{result.concurrent_events.map((event:Row,index:number)=><li key={index}><SourceDate value={event.date}/> · {event.note}</li>)}</ul>
   :<p>No concurrent events were recorded in this evaluation.</p>}
 </section>
}
function outcomeValue(value:number|null|undefined,unit:string,change=false){
 if(typeof value!=='number'||!Number.isFinite(value))return 'Unavailable';
 const number=value.toLocaleString(undefined,{maximumFractionDigits:2,signDisplay:change?'exceptZero':'auto'});
 if(unit==='%')return change?`${number} percentage points`:`${number}%`;
 return `${number} ${unit==='index'?'index points':unit}`.trim();
}

function EvaluationComparison({result,b}:{result:Row;b:Bootstrap}){
 const ids:string[]=result.comparison_team_ids??[];
 const names=ids.flatMap(id=>b.teams.find(team=>team.id===id)?.name??[]);
 const unit=evaluationMetric(result,b).unit;
 if(!ids.length&&!result.model)return null;
 return <details className="intervention-plan"><summary>Comparison and model details</summary>
  <dl className="plain-details">
   {ids.length>0&&<>
    <dt>Comparison teams</dt><dd>{names.length?names.join(', '):`${ids.length} included`}</dd>
    <dt>Average at baseline</dt><dd>{outcomeValue(result.comparison_baseline,unit)}</dd>
    <dt>Average at follow-up</dt><dd>{outcomeValue(result.comparison_followup,unit)}</dd>
   </>}
   {result.model&&<>
    <dt>Estimated change in level</dt><dd>{outcomeValue(result.model.level_change,unit,true)}</dd>
    <dt>Estimated change in trend per quarter</dt><dd>{outcomeValue(result.model.slope_change,unit,true)}</dd>
   </>}
  </dl>
 </details>;
}
function Impact({b}:{b:Bootstrap}){
 const s=useStore(),evaluations=useQuery<Row[]>('/evaluations',s.refreshTick,workflowRefreshInterval),lessons=useQuery<Row[]>('/lessons',s.refreshTick,workflowRefreshInterval);
 const [tab,setTab]=React.useState(s.learningEvaluation?'learning':'evaluation'),[lesson,setLesson]=React.useState('');
 const records=evaluations.data??[];
 const requested=records.find(e=>e.id===s.selectedEvaluation);
 const rows=records.filter(e=>e.id===s.selectedEvaluation||inSelectedScope(b,s.context,e.team_id));
 const setSelected=(id:string)=>setState({selectedEvaluation:id,learningEvaluation:null});
 const chosen=s.selectedEvaluation?requested:s.context.intervention_id?rows.find(e=>e.intervention_id===s.context.intervention_id):rows[0];
 const result=chosen?.result;
 const followupLabel=result?.followup_label??(result?.followup_periods?.some((p:string)=>b.periods.some(row=>row.id===p&&row.start_date<=chosen?.intervention_end))?'Observed during implementation or later':'Follow-up');
 const reviewed=(lessons.data??[]).filter(l=>s.learningEvaluation?l.evaluation_id===s.learningEvaluation:rows.some(e=>e.id===l.evaluation_id));
 React.useEffect(()=>{if(s.learningEvaluation)setTab('learning')},[s.learningEvaluation]);

 return <><div className="section-intro"><div><h2>Measure change. Challenge attribution.</h2><p>Observed outcomes, estimated effects and financial scenarios are deliberately kept separate.</p></div>{b.organization.synthetic&&<Badge tone="amber">Fictional demonstration outcomes</Badge>}</div><div className="tabs">{[['evaluation','Evaluation results'],['learning','Reviewed learning'],['roi','Financial scenarios'],['trials','Multi-team trials'],['benefits','Finance reconciliation']].map(([id,label])=><button key={id} className={tab===id?'active':''} onClick={()=>{setState({learningEvaluation:null});setTab(id)}}>{label}</button>)}</div>{tab==='trials'&&<TrialWorkbench b={b}/>} {tab==='benefits'&&<BenefitLedger b={b}/>} {tab==='evaluation'&&<>{evaluations.loading?<Loading/>:evaluations.error?<ErrorBox message={evaluations.error}/>:!chosen?<><Empty title="No evaluation in this scope">{s.selectedEvaluation?'The requested evaluation is unavailable to this account.':'Complete an approved intervention and run its evaluation from the intervention workspace.'}</Empty>{s.selectedEvaluation&&<Button secondary onClick={()=>setState({selectedEvaluation:null,learningEvaluation:null})}>Return to evaluations in scope</Button>}</>:<><Panel title="Evaluation record" headingId="evaluation-evidence"><label>Choose an evaluated intervention<select aria-label="Choose an evaluated intervention" value={chosen.id} onChange={(e:any)=>setSelected(e.target.value)}>{rows.map(e=><option key={e.id} value={e.id}>{e.title} · {e.created_at.slice(0,10)} · {e.id.slice(-6)}</option>)}</select></label><div className="detail-meta">
  <Badge tone="teal">{reviewMethods[result.method??chosen.method]?.label??'Planned evaluation'}</Badge>
  <span>Team: {b.teams.find(team=>team.id===chosen.team_id)?.name??'Selected team'}</span>
  <span>Outcome: {b.metrics[result.outcome]?.label??human(chosen.outcome)}</span>
  {typeof result.fidelity==='number'&&<span>Implementation fidelity: {fmt(result.fidelity)}%</span>}
 </div>{result.status==='calculated'?<div className="metric-grid four">{[['Baseline',result.treated_baseline],[followupLabel,result.treated_followup],['Observed change',result.observed_change],['Descriptive adjusted change',result.estimated_incremental_effect]].map(([label,value])=><div className="metric-box" key={label}><span>{label}</span><strong>{outcomeValue(value as number|null,evaluationMetric(result,b).unit,label==='Observed change'||label==='Descriptive adjusted change')}</strong></div>)}</div>:<div className="inline-note amber"><strong>Comparison withheld</strong><p>{result.interpretation??result.notice??'Review the evidence before drawing a conclusion.'}</p></div>}<SourceNote>These observational comparisons describe change. Causal impact requires a credible design and evidence.</SourceNote><div className="action-section"><h3>Review the decision</h3><p>The intervention record shows the next authorized step, the final disposition when recorded, and the learning handoff.</p><Button secondary onClick={()=>openIntervention(chosen.intervention_id)}>Open decision and handoff</Button></div></Panel><Panel title="Baseline, follow-up & comparison">{result.status==='calculated'&&<LineChart data={result.trend??[]} series={[{key:'treated',label:'Target team',unit:b.metrics[result.outcome]?.unit},{key:'comparison',label:'Comparison teams',unit:b.metrics[result.outcome]?.unit}]} title={`${b.metrics[result.outcome]?.label??human(chosen.outcome)} by reporting quarter`}
 scope={b.teams.find(team=>team.id===chosen.team_id)?.name??'Selected team'}
 sharedScale/>}<GrowthEvaluationDetails result={result}/><EvaluationCoverage result={result}/><div className="form-grid"><div><h3>Design assumptions</h3><p>{result.assumptions}</p><p>Baseline: {result.baseline_periods?.join(', ')}<br/>{followupLabel}: {result.followup_periods?.join(', ')}</p></div><div><h3>Uncertainty & sensitivity</h3><p>Independent-team confidence interval: {result.confidence_interval??'Not defensible with one treated team.'}</p><p>Pre-trend difference per quarter: {fmt(result.pretrend_difference_per_quarter)}</p><p>Pre-period placebo difference: {fmt(result.placebo_preperiod_difference)}</p></div></div><div className="inline-note amber">{result.limitations?.map((t:string,i:number)=><p key={i}>{t}</p>)}</div>{result.status==='calculated'&&<EvaluationComparison result={result} b={b}/>} <Button secondary onClick={()=>{openIntervention(chosen.intervention_id)}}>Open intervention and execution evidence</Button></Panel>{result.status==='calculated'&&analystRoles.includes(b.user.role)&&<Panel title="Capture a lesson for independent review"><form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();act(async()=>{await post('/lessons',{evaluation_id:chosen.id,text:lesson});setLesson('');setTab('learning')},'Lesson submitted for independent review.')}}><label>What was implemented, what changed, and what remains uncertain?<textarea required minLength={30} maxLength={3000} value={lesson} onChange={(e:any)=>setLesson(e.target.value)} placeholder="Include implementation fidelity, limitations and how this should inform future decisions."/></label><Button type="submit">Submit lesson for review</Button></form></Panel>}</>}</>}{tab==='learning'&&<Panel title="Organizational learning registry" action={<Badge>{reviewed.length} visible records</Badge>}>{s.learningEvaluation&&<p>Showing lessons linked to this evaluation. <button type="button" className="link" onClick={()=>setState({learningEvaluation:null})}>Show all learning in scope</button></p>}{lessons.loading?<Loading/>:lessons.error?<ErrorBox message={lessons.error}/>:reviewed.length?reviewed.map(l=><article className="lesson" key={l.id}><div className="panel-heading"><Status value={l.state}/><span className="small muted">{l.created_at}</span></div><p>{l.text}</p><button className="link" onClick={()=>{setSelected(l.evaluation_id);setTab('evaluation')}}>Inspect supporting evaluation →</button>{l.state==='draft'&&reviewerRoles.includes(b.user.role)&&l.author_id!==b.user.id&&<div className="button-row">{[true,false].map(approve=><Button key={String(approve)} secondary={!approve} onClick={()=>{const note=window.prompt('Record your independent review rationale (at least 10 characters).');if(note)act(()=>post(`/lessons/${l.id}/review`,{approve,note}),approve?'Lesson approved for governed knowledge reuse.':'Lesson rejected.')}}>{approve?'Approve lesson':'Reject lesson'}</Button>)}</div>}{l.review_note&&<p className="source-note">Review: {l.review_note}</p>}</article>):<Empty title="No lessons in this scope">Lessons must be tied to a calculated evaluation. Only independently reviewed lessons are available for assistant reuse.</Empty>}</Panel>}{tab==='roi'&&<ROIScenarios/>}</>
}
function ROIScenarios(){const [costs,setCosts]=React.useState<Record<string,number>>({software:500,implementation:500,integration:0,training:300,management_time:600,evaluation:400,delivery:500}),[unit,setUnit]=React.useState('absence_hours'),[units,setUnits]=React.useState(100),[value,setValue]=React.useState(40),[attribution,setAttribution]=React.useState(.5),[assumptions,setAssumptions]=React.useState('Illustrative assumptions only: monetization and attribution must be independently justified.'),[result,setResult]=React.useState<Row|null>(null),[err,setErr]=React.useState('');return <Panel title="What-if financial scenarios"><p className="inline-note amber">These are assumptions, not verified savings. Engagement points cannot be converted directly into monetary benefit.</p><form className="form-stack" onSubmit={async(e:any)=>{e.preventDefault();setErr('');try{setResult(await post('/analytics/roi',{costs,benefit_unit:unit,units,value_per_unit:value,attribution,assumptions}))}catch(e:any){setErr(e.message)}}}><div className="form-grid three"><label>Benefit unit<select value={unit} onChange={(e:any)=>setUnit(e.target.value)}><option value="absence_hours">Avoided absence hours</option><option value="avoided_turnover">Avoided voluntary departures</option><option value="incremental_margin">Incremental margin units</option></select></label><label>Assumed units<input type="number" step="any" required value={units} onChange={(e:any)=>setUnits(Number(e.target.value))}/></label><label>Value per unit (USD)<input type="number" min="0" step="any" required value={value} onChange={(e:any)=>setValue(Number(e.target.value))}/></label><label>Attribution assumption (0–1)<input type="number" min="0" max="1" step=".01" value={attribution} onChange={(e:any)=>setAttribution(Number(e.target.value))}/></label></div><fieldset><legend>Fully loaded intervention costs</legend><div className="form-grid three">{Object.entries(costLabels).map(([k,label])=><label key={k}>{label}<input type="number" min="0" step="any" value={costs[k]} onChange={(e:any)=>setCosts({...costs,[k]:Number(e.target.value)})}/></label>)}</div></fieldset><label>Defensible mechanism and assumptions<textarea required minLength={20} value={assumptions} onChange={(e:any)=>setAssumptions(e.target.value)}/></label><Button type="submit">Calculate financial scenarios</Button></form>{err&&<ErrorBox message={err}/>}<p className="formula">ROI = (attributable monetized benefit − fully loaded cost) ÷ fully loaded cost</p>{result&&<><DataTable rows={result.scenarios}/><p className="inline-note">{result.notice}</p></>}</Panel>}
function Governance({b,d}:{b:Bootstrap;d:Dashboard|null}){
 const s=useStore(),admin=['org_admin','platform_admin'].includes(b.user.role),analyst=analystRoles.includes(b.user.role),reviewer=reviewerRoles.includes(b.user.role),[tab,setTab]=React.useState('knowledge');const tabs=[['knowledge','Knowledge registry'],...(analyst||reviewer?[['onboarding','Dataset onboarding']]:[]),...(analyst?[['data','Data quality & ingestion']]:[]),...(admin?[['settings','Administration'],['sources','Source systems'],['operations','Operations']]:[]),...(['org_admin','platform_admin','auditor'].includes(b.user.role)?[['audit','Audit trail']]:[])];
 return <><div className="section-intro"><div><h2>Make every source and decision inspectable.</h2><p>Controlled ingestion, versioned knowledge and an auditable human-governed workflow.</p></div><Badge tone="teal">Tenant: {b.organization.name}</Badge></div><div className="tabs">{tabs.map(([key,label])=><button key={key} className={tab===key?'active':''} onClick={()=>setTab(key)}>{label}</button>)}</div>{tab==='knowledge'&&<Knowledge b={b}/>} {tab==='onboarding'&&<DatasetOnboarding key={b.user.id} b={b} canUpload={analyst} canReview={reviewer}/>} {tab==='data'&&<DataGovernance b={b} d={d}/>} {tab==='settings'&&<AdminSettings b={b} d={d}/>} {tab==='sources'&&<SourceSystems b={b}/>} {tab==='operations'&&<><DeploymentStatus/><Operations/></>} {tab==='audit'&&<AuditView/>}</>
}
function Knowledge({b}:{b:Bootstrap}){
 const s=useStore(),docs=useQuery<Row[]>('/knowledge',s.refreshTick),[q,setQ]=React.useState(''),[hits,setHits]=React.useState<Row|null>(null),[title,setTitle]=React.useState(''),[body,setBody]=React.useState(''),[parent,setParent]=React.useState(''),[roles,setRoles]=React.useState<string[]>([]),[teams,setTeams]=React.useState<string[]>([]),[error,setError]=React.useState(''),[mode,setMode]=React.useState('browse');const analyst=analystRoles.includes(b.user.role),reviewer=reviewerRoles.includes(b.user.role),admin=['org_admin','platform_admin'].includes(b.user.role);
 async function review(doc:Row,approve:boolean){const note=window.prompt('Independent review rationale (at least 10 characters):');if(note)await act(()=>post(`/knowledge/${doc.id}/review`,{approve,note}),'Knowledge review recorded.')}
 async function revise(doc:Row){try{const r=await api<Row>('/knowledge/'+doc.id);setParent(doc.id);setTitle(r.title);setBody(r.body);setRoles(r.roles??[]);setTeams(r.team_ids??[]);setMode('author')}catch(e:any){toast(e.message)}}
 return <><Panel title="Governed knowledge sources" action={analyst?<Button secondary onClick={()=>setMode(mode==='author'?'browse':'author')}>{mode==='author'?'Back to registry':'Add a reviewed source'}</Button>:undefined}><p>Approved policies, metric definitions, playbooks and reviewed lessons. Drafts never enter assistant retrieval.</p><form className="search-row" onSubmit={async(e:any)=>{e.preventDefault();setError('');try{setHits(await api('/knowledge/search?q='+encodeURIComponent(q)))}catch(e:any){setError(e.message)}}}><label className="grow">Search approved knowledge<input required minLength={3} value={q} onChange={(e:any)=>setQ(e.target.value)} placeholder="Workload, recognition, evaluation…"/></label><Button type="submit">Search evidence</Button></form>{error&&<ErrorBox message={error}/>} {hits&&<ApprovedGuidance passages={hits.results} retrieval={hits.retrieval} openDocument={openApprovedDocument}/>}
 {docs.loading?<Loading/>:docs.error?<ErrorBox message={docs.error}/>:<div className="table-scroll"><table><thead><tr><th>Document</th><th>Version / state</th><th>Scope</th><th>Governance actions</th></tr></thead><tbody>{(docs.data??[]).map(doc=><tr key={doc.id}><td><button className="link" onClick={()=>openDocument(doc.id)}>{doc.title}</button><small>{doc.created_at.slice(0,10)}</small></td><td>v{doc.version} <Status value={doc.state}/></td><td>{doc.roles.length?doc.roles.map(human).join(', '):'All tenant roles'}<small>{doc.team_ids.length?`${doc.team_ids.length} specified teams`:'Tenant-wide'}</small></td><td><div className="button-row small">{reviewer&&doc.state==='draft'&&doc.owner_id!==b.user.id&&<><button className="link" onClick={()=>review(doc,true)}>Approve</button><button className="link danger" onClick={()=>review(doc,false)}>Reject</button></>}{analyst&&doc.state==='approved'&&<button className="link" onClick={()=>revise(doc)}>New version</button>}{admin&&doc.state==='archived'&&<button className="link" onClick={()=>{const note=window.prompt('Reason to restore this reviewed version:');if(note)act(()=>post(`/knowledge/${doc.id}/restore`,{approve:true,note}),'Reviewed version restored.')}}>Restore</button>}{admin&&<button className="link danger" onClick={()=>{if(window.confirm('Permanently remove this document and its retrieval chunks? Cached citations will also be redacted.'))act(()=>api('/knowledge/'+doc.id,{method:'DELETE'}),'Source removed from retrieval.')}}>Delete</button>}</div></td></tr>)}</tbody></table></div>}</Panel>
 {analyst&&mode==='author'&&<Panel title={parent?'Create a new document version':'Stage a knowledge source'}><p className="inline-note">Only upload approved fictional demonstration material in this local package. Uploaded text is not sent to an external model.</p><form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();act(async()=>{await post('/knowledge',{title,body,roles,team_ids:teams,parent_id:parent||null});setTitle('');setBody('');setParent('');setMode('browse')},'Draft staged. A separate reviewer must approve it.')}}><label>Document title<input required minLength={5} maxLength={160} value={title} onChange={(e:any)=>setTitle(e.target.value)}/></label><label>Document text<textarea required minLength={40} maxLength={150000} rows={8} value={body} onChange={(e:any)=>setBody(e.target.value)} placeholder="Paste fictional guidance or an approved synthetic source."/></label><div className="form-grid"><label>Permitted roles (none = all tenant roles)<select multiple size={4} value={roles} onChange={(e:any)=>setRoles(Array.from(e.target.selectedOptions,(o:any)=>o.value))}>{['org_admin','executive','hr_partner','team_manager','people_analyst','approver','auditor'].map(r=><option key={r} value={r}>{human(r)}</option>)}</select></label><label>Team scope (none = tenant-wide)<select multiple size={4} value={teams} onChange={(e:any)=>setTeams(Array.from(e.target.selectedOptions,(o:any)=>o.value))}>{b.teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label></div><Button type="submit">Stage text for independent review</Button></form><div className="action-section"><h3>Or upload a document</h3><label>TXT, Markdown, text-based PDF or DOCX · max 5 MB<input type="file" accept=".txt,.md,.pdf,.docx" onChange={(e:any)=>{const file=e.target.files?.[0];if(!file)return;if(title.length<5){toast('Enter a document title before uploading.');return}const form=new FormData();form.append('file',file);form.append('title',title);act(async()=>{await api('/knowledge/upload',{method:'POST',body:form});setMode('browse')},'Document parsed and staged for review.')}}/></label><p className="source-note">File upload stages a tenant-wide draft. Use the text form for restricted scopes. Scanned PDFs are not OCR-transcribed.</p></div></Panel>}</>
}
function ReleaseCoverage({b,d}:{b:Bootstrap;d:Dashboard}){
 const quality=d.quality;
 const missing=Object.entries(quality.missing_values??{}).map(([key,count])=>({metric:b.metrics[key]?.label??human(key),count}));
 return <details><summary>Release coverage and missing data</summary>
  <dl className="plain-details"><dt>Selected quarter</dt><dd>{d.period} · {quality.current_eligible_teams} released teams · {quality.current_suppressed_teams} protected teams</dd>
   <dt>Observation history under these filters</dt><dd>{quality.total_authorized_rows} authorized rows · {quality.released_rows} released · {quality.suppressed_rows} protected</dd>
   <dt>Privacy rule</dt><dd>{quality.coverage_rule}</dd>
   {quality.mixed_current_instruments&&<><dt>Survey versions</dt><dd>Teams in this quarter use multiple survey versions. Pooled engagement is withheld.</dd></>}
  </dl>
  {missing.length>0&&<DataTable rows={missing} summary="View missing values by metric" columns={[{key:'metric',label:'Metric'},{key:'count',label:'Released observations missing this value across the history'}]}/>}
 </details>;
}

function DataGovernance({b,d}:{b:Bootstrap;d:Dashboard|null}){
 const s=useStore(),coverage=useQuery<Row>('/data/coverage',s.refreshTick),batches=useQuery<Row[]>('/data/batches',s.refreshTick),contract=useQuery<{columns:string[];dimension_columns:Record<string,string>;maximum_rows:number}>('/data/contract'),[report,setReport]=React.useState<Row|null>(null),[period,setPeriod]=React.useState('2026-Q4');const admin=['org_admin','platform_admin'].includes(b.user.role);
 const requirements=contract.data;
 return <><Panel title="Source coverage & quality"><p className="inline-note amber">The original project repository and historical datasets were not supplied. This installation contains a newly generated fixture—not a recovered or validated version of the historical corpus.</p>{coverage.loading?<Loading/>:coverage.error?<ErrorBox message={coverage.error}/>:coverage.data&&<><div className="metric-grid three">{Object.entries(coverage.data.counts).map(([k,v])=><div className="metric-box" key={k}><span>{human(k)}</span><strong>{Number(v).toLocaleString()}</strong></div>)}</div><p>{coverage.data.privacy}</p></>}{d?.quality&&<ReleaseCoverage b={b} d={d}/>}</Panel><Panel title="Stage and publish fictional team aggregates"><p>Every row is accepted or rejected explicitly. A batch is published atomically only after every row validates; existing team-period records cannot be overwritten.</p><label>Upload canonical CSV or Excel<input type="file" accept=".csv,.xlsx" onChange={(e:any)=>{const file=e.target.files?.[0];if(!file)return;const form=new FormData();form.append('file',file);act(async()=>setReport(await api('/data/stage',{method:'POST',body:form})),'Ingestion validation completed; inspect the report before publication.')}}/></label>{requirements&&<details><summary>CSV requirements and survey instruments</summary><p>Upload up to {Number(requirements.maximum_rows).toLocaleString()} fictional team records. Every row must pass validation before publishing.</p>
  <DataTable rows={requirements.columns.map((name:string)=>({name,type:requirements.dimension_columns[name]?`${requirements.dimension_columns[name]} score`:'Team or operational data'}))} summary="View required CSV columns" columns={[{key:'name',label:'CSV header'},{key:'type',label:'What it contains'}]}/>
  <DataTable rows={b.instruments.map((i:Row)=>({name:i.name,version:i.version,scale:i.scale,dimensions:i.dimensions}))} summary="View survey versions and dimensions"/><Button secondary onClick={()=>{const blob=new Blob([requirements.columns.join(',')+'\n'],{type:'text/csv'});const a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download='actionloop-aggregate-template.csv';a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000)}}>Download blank CSV template</Button></details>}{report&&<div className="action-section"><h3>Validation report</h3><p>{report.accepted} accepted / {report.rejected} rejected / {report.total} total</p><DataTable rows={report.report??[]}/></div>}{batches.error?<ErrorBox message={batches.error}/>:<div className="table-scroll"><table><thead><tr><th>Batch</th><th>Rows</th><th>Status</th><th>Action</th></tr></thead><tbody>{(batches.data??[]).map(batch=><tr key={batch.id}><td>{batch.filename}<small>{batch.created_at}</small></td><td>{batch.accepted} accepted<br/>{batch.rejected} rejected</td><td><Status value={batch.status}/></td><td><button className="link" onClick={()=>setReport(batch)}>Inspect report</button>{admin&&batch.status==='staged'&&<Button secondary disabled={batch.rejected>0||batch.accepted===0} onClick={()=>act(()=>post(`/data/batches/${batch.id}/publish`),'All validated rows published.')}>Publish approved batch</Button>}</td></tr>)}</tbody></table></div>}</Panel>{admin&&<Panel title="Reporting period registry"><form className="search-row" onSubmit={(e:any)=>{e.preventDefault();act(()=>post('/admin/periods',{period}),'Reporting period registered. Reload the workspace to refresh available periods.')}}><label className="grow">Quarter (YYYY-Qn)<input pattern="20[0-9]{2}-Q[1-4]" required value={period} onChange={(e:any)=>setPeriod(e.target.value)}/></label><Button type="submit">Register period</Button></form><p className="source-note">A new reporting period has no observations until an approved batch is published.</p></Panel>}</>
}
function AdminSettings({b,d}:{b:Bootstrap;d:Dashboard|null}){
 const s=useStore(),users=useQuery<Row[]>('/admin/users',s.refreshTick),[weights,setWeights]=React.useState<Record<string,number>>(d?.weights??{deterioration:.4,persistence:.15,operational:.25,dimensions:.2}),[instrument,setInstrument]=React.useState({name:'',version:''}),[user,setUser]=React.useState({name:'',email:'',password:'',role:'people_analyst',team_ids:[] as string[]});
 return <><Panel title="Explainable attention priorities"><form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();act(()=>api('/admin/attention-weights',{method:'PUT',body:JSON.stringify(weights)}),'Attention weights updated.')}}><div className="form-grid">{Object.entries(weights).map(([k,v])=><label key={k}>{human(k)}<input type="number" min="0" max="1" step=".01" required value={v} onChange={(e:any)=>setWeights({...weights,[k]:Number(e.target.value)})}/></label>)}</div><p>Weights must sum to 1. Coverage discounting and small-cell suppression are not configurable overrides.</p><Button type="submit">Save attention weights</Button></form></Panel><Panel title="Survey instrument versions"><DataTable rows={b.instruments??[]}/><form className="search-row" onSubmit={(e:any)=>{e.preventDefault();act(()=>post('/admin/instruments',instrument),'Instrument version registered. Reload to refresh mappings.')}}><label>Instrument name<input required minLength={4} value={instrument.name} onChange={(e:any)=>setInstrument({...instrument,name:e.target.value})}/></label><label>Version<input required value={instrument.version} onChange={(e:any)=>setInstrument({...instrument,version:e.target.value})}/></label><Button type="submit">Register instrument</Button></form><p className="source-note">Cross-version engagement comparisons are not treated as measurement-equivalent without a validated harmonization process.</p></Panel><Panel title="Tenant access review">{users.error?<ErrorBox message={users.error}/>:<div className="table-scroll"><table><thead><tr><th>User</th><th>Role</th><th>Scope</th><th>Status</th></tr></thead><tbody>{(users.data??[]).map(u=><tr key={u.id}><td>{u.name}<small>{u.email}</small></td><td>{human(u.role)}</td><td>{u.team_ids.length?`${u.team_ids.length} assigned teams`:'Tenant role scope'}</td><td>{u.active?<>{u.id!==b.user.id?<button className="link danger" onClick={()=>{if(window.confirm('Deactivate this account and revoke its sessions?'))act(()=>post(`/admin/users/${u.id}/deactivate`),'User deactivated and sessions revoked.')}}>Deactivate</button>:<Badge tone="teal">Current account</Badge>}</>:<Status value="deactivated"/>}</td></tr>)}</tbody></table></div>}<details><summary>Create a local account</summary><form className="form-stack" onSubmit={(e:any)=>{e.preventDefault();act(async()=>{await post('/admin/users',user);setUser({...user,name:'',email:'',password:''})},'Local account created.')}}><div className="form-grid"><label>Full name<input required minLength={2} value={user.name} onChange={(e:any)=>setUser({...user,name:e.target.value})}/></label><label>Email<input required type="email" value={user.email} onChange={(e:any)=>setUser({...user,email:e.target.value})}/></label><label>Initial password (14+ characters)<input required minLength={14} type="password" autoComplete="new-password" value={user.password} onChange={(e:any)=>setUser({...user,password:e.target.value})}/></label><label>Role<select value={user.role} onChange={(e:any)=>setUser({...user,role:e.target.value})}>{['org_admin','executive','hr_partner','team_manager','people_analyst','approver','auditor'].map(r=><option key={r} value={r}>{human(r)}</option>)}</select></label></div><label>Explicit team assignments<select multiple size={4} value={user.team_ids} onChange={(e:any)=>setUser({...user,team_ids:Array.from(e.target.selectedOptions,(o:any)=>o.value)})}>{b.teams.map(t=><option key={t.id} value={t.id}>{t.name}</option>)}</select></label><Button type="submit">Create authorized account</Button></form></details></Panel></>
}
function Operations(){const s=useStore(),ops=useQuery<Row>('/operations',s.refreshTick);return <><Panel title="Service and data status">{ops.loading?<Loading/>:ops.error?<ErrorBox message={ops.error}/>:ops.data&&<><div className="definition-grid">{Object.entries(ops.data).filter(([k])=>k!=='jobs').map(([k,v])=><div key={k}><span>{human(k)}</span><ReadableValue value={v}/></div>)}</div><p className="inline-note amber">Run the deployment acceptance suite for this target. Configuration does not establish external-provider success, infrastructure recovery, organizational causality or realized savings.</p><div className="button-row"><Button onClick={()=>act(()=>post('/operations/refresh?period='+s.context.period),'Report job requested. Refresh to inspect its result.')}>Generate authorized aggregate report</Button><Button secondary onClick={ops.reload}>Refresh job status</Button></div>{ops.data.jobs.map((j:Row)=><div className="task-row" key={j.id}><div><strong>{j.kind??'Aggregate report'}</strong><small>{j.created_at} · {j.id}</small>{j.error&&<small>{j.error}</small>}</div><Status value={j.status}/>{j.status==='completed'&&<Button secondary onClick={()=>act(()=>download(`/operations/jobs/${j.id}/report`,'actionloop-report.json'),'Report exported.')}>Export report</Button>}</div>)}</>}</Panel></>}
function AuditView(){const s=useStore(),events=useQuery<Row[]>('/audit?limit=300',s.refreshTick);return <Panel title="Tenant audit events" action={<Button secondary onClick={events.reload}>Refresh audit</Button>}><p>Authentication, evidence access and consequential decisions are recorded. This local database log is not an independently tamper-proof compliance archive.</p>{events.loading?<Loading/>:events.error?<ErrorBox message={events.error}/>:<DataTable rows={events.data??[]} columns={[{key:'created_at',label:'UTC timestamp'},{key:'actor_id',label:'Actor'},{key:'action',label:'Action'},{key:'entity_id',label:'Entity'},{key:'details',label:'Details'}]}/>}</Panel>}
function Profile({onClose,b,onLogout}:{onClose:()=>void;b:Bootstrap;onLogout:()=>void}){const [current,setCurrent]=React.useState(''),[next,setNext]=React.useState(''),[error,setError]=React.useState('');return <Modal title="Your account" onClose={onClose}><h3>{b.user.name}</h3><p>{b.user.email} · {human(b.user.role)}</p><p>{b.organization.name}. To switch accounts, select Sign out, then sign in with the other account’s email and password.</p><form className="form-stack" onSubmit={async(e:any)=>{e.preventDefault();try{await post('/auth/password',{current_password:current,new_password:next});toast('Password changed. Sign in again.');onLogout()}catch(e:any){setError(e.message)}}}><label>Current password<input type="password" required value={current} onChange={(e:any)=>setCurrent(e.target.value)} autoComplete="current-password"/></label><label>New password (14+ characters)<input type="password" minLength={14} required value={next} onChange={(e:any)=>setNext(e.target.value)} autoComplete="new-password"/></label>{error&&<ErrorBox message={error}/>}<Button secondary type="submit">Change password & revoke sessions</Button></form><div className="action-section"><Button secondary onClick={onLogout}>Sign out</Button></div></Modal>}
const defaultAssistantShare=.4;
const minimumAssistantWidth=340;
const minimumDashboardWidth=480;
const dividerWidth=12;
type DividerPointerEvent=PointerEvent&{currentTarget:HTMLDivElement};

function WorkspaceDivider({width,maximum,onResize,onReset}:{width:number;maximum:number;onResize:(width:number)=>void;onReset:()=>void}){
 const drag=React.useRef<{pointerId:number;x:number;width:number}|null>(null);
 const [dragging,setDragging]=React.useState(false);
 return <div className="workspace-divider" role="separator" tabIndex={0} aria-label="Resize Ask ActionLoop"
  aria-orientation="vertical" aria-controls="workspace-assistant" aria-valuemin={minimumAssistantWidth}
  aria-valuemax={maximum} aria-valuenow={width} aria-valuetext={`${width} pixels wide`} data-dragging={dragging}
  title="Drag to resize. Double-click to reset."
  onPointerDown={(event:DividerPointerEvent)=>{
   if(event.button!==0||drag.current)return;
   event.currentTarget.focus({preventScroll:true});
   event.currentTarget.setPointerCapture(event.pointerId);
   drag.current={pointerId:event.pointerId,x:event.clientX,width};
   setDragging(true);
  }}
  onPointerMove={(event:DividerPointerEvent)=>{
   const start=drag.current;
   if(start?.pointerId===event.pointerId)onResize(start.width+start.x-event.clientX);
  }}
  onLostPointerCapture={(event:DividerPointerEvent)=>{
   if(drag.current?.pointerId===event.pointerId){drag.current=null;setDragging(false)}
  }}
  onDoubleClick={onReset}
  onKeyDown={(event:KeyboardEvent)=>{
   const steps:Record<string,number>={ArrowLeft:width+24,ArrowRight:width-24,Home:minimumAssistantWidth,End:maximum};
   if(!Object.hasOwn(steps,event.key))return;
   event.preventDefault();
   onResize(steps[event.key]);
  }}><span aria-hidden="true"/></div>
}

function Workspace({user,onLogout}:{user:User;onLogout:()=>void}){
 const s=useStore(),bootstrap=useQuery<Bootstrap>('/bootstrap',s.refreshTick),d=useQuery<Dashboard>(bootstrap.data?'/dashboard?'+query(s.context):null,s.refreshTick),notifications=useQuery<Row[]>('/notifications',s.refreshTick,workflowRefreshInterval),[profile,setProfile]=React.useState(false),[showNotifications,setShowNotifications]=React.useState(false);const initialized=React.useRef(false);
 React.useEffect(()=>{if(bootstrap.data&&!initialized.current){initialized.current=true;filters({period:bootstrap.data.default_period})}},[bootstrap.data]);
 const [layout,setLayout]=React.useState<WorkspaceLayout>('split'),[assistantShare,setAssistantShare]=React.useState(defaultAssistantShare),[workspaceWidth,setWorkspaceWidth]=React.useState(0);
 const [navigationFocus,setNavigationFocus]=React.useState<{view:View;target:string}|null>(null);
 const workspaceBody=React.useRef<HTMLDivElement|null>(null),showAssistant=React.useRef<HTMLButtonElement|null>(null);
 const ready=!!bootstrap.data&&!bootstrap.error;
 React.useEffect(()=>{
  const body=workspaceBody.current;
  if(!body)return;
  const observer=new ResizeObserver(()=>setWorkspaceWidth(body.clientWidth));
  setWorkspaceWidth(body.clientWidth);
  observer.observe(body);
  return ()=>observer.disconnect();
 },[ready]);
 React.useEffect(()=>{
  const request=s.questionRequest;
  if(!request)return;
  const narrow=window.matchMedia('(max-width: 900px)').matches;
  if(narrow&&('dashboard' in request||'draft' in request&&request.draft)){setLayout('assistant');return}
  setLayout(current=>current==='dashboard'?(narrow?'assistant':'split'):current);
 },[s.questionRequest]);
 const maximum=Math.max(minimumAssistantWidth,workspaceWidth-minimumDashboardWidth-dividerWidth);
 const clampWidth=(width:number)=>Math.round(Math.min(maximum,Math.max(minimumAssistantWidth,width)));
 const assistantWidth=clampWidth(workspaceWidth*assistantShare);
 function changeLayout(next:WorkspaceLayout){
  setLayout(next);
  requestAnimationFrame(()=>{
   const target=next==='dashboard'?showAssistant.current:document.querySelector<HTMLButtonElement>('#workspace-assistant [data-layout-toggle]');
   target?.focus({preventScroll:true});
  });
 }
 React.useEffect(()=>{
  if(!navigationFocus)return;
  if(s.view!==navigationFocus.view){setNavigationFocus(null);return}
  if(layout==='assistant')return;
  const destination=document.getElementById(navigationFocus.target);
  if(!destination&&d.loading)return;
  const heading=destination??document.getElementById('workspace-heading');
  heading?.focus({preventScroll:true});
  heading?.scrollIntoView({block:'start'});
  setNavigationFocus(null);
 },[navigationFocus,s.view,layout,d.data,d.loading]);
 function navigateWorkspace(view:View,target:string){
  setState({view});
  if(layout==='assistant')setLayout('split');
  setNavigationFocus({view,target});
 }
 if(bootstrap.error)return <main className="fatal-error"><Brand dark/><ErrorBox message={bootstrap.error} retry={bootstrap.reload}/><Button onClick={onLogout}>Sign out</Button></main>;
 if(!bootstrap.data)return <div className="app-loading"><Brand dark/><Loading/></div>;
 const b=bootstrap.data;const nav:[View,string,string][]=[['overview','Dashboard','chart'],['teams','Teams','team'],['growth','Growth','target'],['interventions','Interventions','target'],['feedback','Feedback','book'],['analytics','Analytics','chart'],['impact','Impact & learning','spark'],['reporting','Reporting','book'],['governance','Governance','shield']];
 return <div className="workspace" data-layout={layout}><header className="topbar"><Brand compact/><nav aria-label="Main navigation">{nav.map(([id,label,icon])=><button key={id} aria-current={s.view===id?'page':undefined} onClick={()=>{setState({view:id});if(layout==='assistant')setLayout('split')}}><Icon name={icon}/><span>{label}</span></button>)}</nav><div className="topbar-actions">{layout==='dashboard'&&<button ref={showAssistant} className="show-assistant" type="button" aria-controls="workspace-assistant" onClick={()=>changeLayout(window.matchMedia('(max-width: 900px)').matches?'assistant':'split')}><Icon name="spark"/>Show assistant</button>}<button className="icon-button" aria-label="Notifications" onClick={()=>setShowNotifications(true)}><Icon name="bell"/>{(notifications.data?.length??0)>0&&<i/>}</button><button className="avatar" aria-label="Your account" onClick={()=>setProfile(true)}>{user.name.split(' ').map(v=>v[0]).slice(0,2).join('')}</button></div></header>
 <div className="workspace-body" ref={workspaceBody} style={workspaceWidth?{'--sidebar-width':`${assistantWidth}px`}:undefined}><main id="workspace-dashboard" className="main-canvas" hidden={layout==='assistant'}><div className="page-header"><div><span className="eyebrow">{b.organization.name} / {human(b.organization.sector??'fictional organization')}</span><h1 id="workspace-heading" tabIndex={-1}>{s.view==='overview'?`Good morning, ${user.name.split(' ')[0]}`:titles[s.view]}</h1><p>{s.view==='overview'?'See the signals. Understand the context. Make the next decision count.':'One shared analytical context. The assistant stays with your work.'}</p></div><div className="header-controls"><label>Reporting quarter<select aria-label="Reporting quarter" value={s.context.period} onChange={(e:any)=>filters({period:e.target.value})}>{b.periods.map(p=><option key={p.id} value={p.id}>{p.id}</option>)}</select></label><button className="icon-button export-button" aria-label="Export current authorized data" onClick={()=>act(()=>download('/export?'+query(s.context)+'&format=json',`actionloop-${s.context.period}.json`),'Authorized dashboard data exported.')}><Icon name="download"/></button></div></div><div className="synthetic-banner"><span className="status-dot"/><b>SYNTHETIC DEMONSTRATION</b><span>Fictional organizations · Observed simulations, not forecasts · Human approval required</span><button onClick={()=>setState({view:'governance'})}>Inspect sources →</button></div><Filters b={b}/>{s.result&&s.result.visualization_plan.charts.length>0&&<div className="ai-context-note"><Icon name="spark"/><span>Assistant focus: {human(s.result.intent)} · {s.result.visualization_plan.charts.map(c=>human(c.metric)).join(' / ')}</span><button className="link" onClick={restoreFilters}>Restore previous view</button></div>}
 {['overview','teams','feedback','analytics'].includes(s.view)&&d.data?.empty?<Panel title="No eligible analytical data"><Empty title="No released observations in this scope">{d.data.message??'All cells are protected or absent. Select another authorized scope.'}</Empty><Button secondary onClick={resetFilters}>Reset filters</Button></Panel>:['overview','teams','feedback','analytics'].includes(s.view)&&d.loading&&!d.data?<Loading/>:d.error? <ErrorBox message={d.error} retry={d.reload}/>:<>{s.view==='overview'&&d.data&&<Overview d={d.data} b={b}/>} {s.view==='teams'&&d.data&&<Teams d={d.data} b={b}/>} {s.view==='feedback'&&d.data&&<Feedback d={d.data} b={b}/>} {s.view==='analytics'&&d.data&&<Analytics d={d.data} b={b}/>} {s.view==='interventions'&&<Interventions b={b}/>} {s.view==='impact'&&<Impact b={b}/>} {s.view==='growth'&&<GrowthWorkspace b={b}/>} {s.view==='reporting'&&<ReportingWorkspace b={b}/>} {s.view==='governance'&&<Governance b={b} d={d.data}/>}</>}
 <footer className="canvas-footer"><span>ActionLoop AI · Evidence → Action → Learning</span><span>No employee-level surveillance. No autonomous employment decisions.</span></footer></main>
 {layout==='split'&&<WorkspaceDivider width={assistantWidth} maximum={maximum} onResize={width=>{if(workspaceWidth)setAssistantShare(clampWidth(width)/workspaceWidth)}} onReset={()=>setAssistantShare(defaultAssistantShare)}/>}
 <AgentSidebar b={b} d={d.data} layout={layout} onLayoutChange={changeLayout} onNavigate={navigateWorkspace}/></div><ProposalModal b={b}/><EvidenceDrawer b={b}/>{profile&&<Profile b={b} onClose={()=>setProfile(false)} onLogout={onLogout}/>} {showNotifications&&<Modal title="Workspace notifications" onClose={()=>setShowNotifications(false)}>{notifications.data?.length?notifications.data.map(n=><div className="lesson" key={n.id}><h3>{n.title??human(n.kind??'Workflow update')}</h3><p>{n.message??n.text}</p><small>{n.created_at}</small>{n.entity_id&&<Button secondary onClick={()=>{setState({view:'interventions',selectedIntervention:n.entity_id});setShowNotifications(false)}}>Open intervention</Button>}</div>):<Empty title="No notifications in your scope">Approval and execution updates will appear here.</Empty>}</Modal>}</div>
}
function App(){
 const [user,setUser]=React.useState<User|null>(principal());
 const [screen,setScreen]=React.useState(window.location.pathname==='/sign-in'?'login':'landing');
 const [checking,setChecking]=React.useState(true);
 const signingOut=React.useRef(false);
 const s=useStore();
 React.useEffect(()=>{let live=true;renew().then(ok=>{if(live){if(ok)setUser(principal());setChecking(false)}});return()=>{live=false}},[]);
 React.useEffect(()=>{
  const id=new URLSearchParams(window.location.search).get('intervention');
  if(user&&id&&/^[A-Za-z0-9_-]{1,100}$/.test(id))openIntervention(id);
 },[user?.id,user?.org_id]);
 React.useEffect(()=>{if(!s.toast)return;const t=setTimeout(()=>setState({toast:null}),8000);return()=>clearTimeout(t)},[s.toast]);
 function showScreen(next:'login'|'landing'){
  if(['http:','https:'].includes(window.location.protocol)){
   const path=next==='login'?'/sign-in':'/';
   window.history.replaceState(null,'',path+window.location.search);
  }
  setScreen(next);
 }
 async function logout(){
  if(signingOut.current)return;
  signingOut.current=true;
  try{await post('/auth/logout');}
  catch(err){
   if(!(err instanceof APIError&&err.status===401)){toast('Could not sign out. Try again.');return;}
  }finally{signingOut.current=false;}
  rememberLiveMode(null);clearSession();clearStore();setUser(null);showScreen('login');
 }
 return <>{checking?<div className="app-loading"><Brand dark/><Loading label="Opening your workspace…"/></div>:user?<Workspace user={user} onLogout={logout}/>:screen==='login'?<Login onSuccess={u=>{rememberLiveMode(null);clearStore();setUser(u)}} onBack={()=>showScreen('landing')}/>:<Landing onEnter={()=>showScreen('login')}/>} {s.toast&&<div className="toast" role="status"><span>{s.toast}</span><button aria-label="Dismiss notification" onClick={()=>setState({toast:null})}>×</button></div>}</>
}
ReactDOM.createRoot(document.getElementById('root')!).render(<App/>);
