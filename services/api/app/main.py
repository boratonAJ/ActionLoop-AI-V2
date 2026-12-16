from __future__ import annotations
import asyncio, calendar, csv, hashlib, io, json, re, time, logging
from contextlib import asynccontextmanager, suppress
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Annotated
from fastapi import FastAPI, Depends, HTTPException, Request, Response, UploadFile, File, Form, BackgroundTasks, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from sqlalchemy import select, func, delete, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DB
from . import config as C
from .db import get_db, engine
from .models import *
from .schemas import *
from .security import *
from .registry import METRICS, DIMENSIONS, THEMES, CHART_REGISTRY
from .analytics import dashboard, association, authorized_ids, clean, evidence as make_evidence
from .rag import (accessible_document, citation_is_current, eligible_documents, guidance_summary,
                  index_document, retrieve_guidance, source_status)
from .workflows import (serialize, create_proposal, transition, evaluate, authorized_evaluation, authorized_lesson,
                        evaluation_teams, proposal_values, disposable_draft, can_manage_draft, can_coordinate,
                        intervention_permissions, delete_draft)
from .action_guidance import insight_view, list_insights, save_insight
from .evaluation import roi_scenarios
from .agent import answer
from . import ingestion, annotations, provider

@asynccontextmanager
async def lifespan(app):
    C.validate()
    with engine.connect() as conn:conn.execute(text('SELECT 1'))
    async def local_reporting_loop():
        from .email_settings import load_email_settings
        from .reporting_jobs import process_reporting_tick
        while True:
            delay=30
            try:
                settings=load_email_settings();delay=settings.poll_interval_seconds
                if settings.worker_enabled:await asyncio.to_thread(process_reporting_tick)
            except asyncio.CancelledError:raise
            except Exception:
                logging.getLogger(__name__).warning('Management reporting worker unavailable; other application functions remain active.')
            await asyncio.sleep(delay)
    # Hosted deployments use the existing Celery beat/worker stack. Test suites
    # run the worker explicitly against an isolated database.
    report_worker=asyncio.create_task(local_reporting_loop()) if not C.REDIS_URL and C.ENVIRONMENT!='test' else None
    try:yield
    finally:
        if report_worker:
            report_worker.cancel()
            with suppress(asyncio.CancelledError):await report_worker

app=FastAPI(title='ActionLoop AI',version=C.APP_VERSION,description='Governed engagement, growth measurement and intervention decision support. No automated employment decisions.',docs_url='/api/docs',openapi_url='/api/openapi.json',lifespan=lifespan)
app.add_middleware(CORSMiddleware,allow_origins=C.ORIGINS,allow_credentials=True,allow_methods=['GET','POST','PUT','PATCH','DELETE'],allow_headers=['Authorization','Content-Type','X-Requested-With'])

@app.middleware('http')
async def security_headers(request,call_next):
    try: length=int(request.headers.get('content-length','0'))
    except ValueError:return JSONResponse({'detail':'Invalid Content-Length'},400)
    if length>6_000_000:return JSONResponse({'detail':'Request body exceeds 6 MB.'},413)
    start=time.perf_counter()
    response=await call_next(request)
    response.headers.update({'X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','Permissions-Policy':'camera=(), microphone=(), geolocation=()',
        'Cache-Control':'no-store' if request.url.path.startswith('/api/') else 'no-cache','X-Request-Duration-Ms':str(round((time.perf_counter()-start)*1000,2))})
    if not request.url.path.startswith('/api/docs'):
        response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; font-src 'self'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'; form-action 'self'"
    if C.COOKIE_SECURE: response.headers['Strict-Transport-Security']='max-age=31536000'
    return response

U=Annotated[User,Depends(current_user)]
D=Annotated[DB,Depends(get_db)]
PREFIX='/api/v1'

def cookie(response,token):
    response.set_cookie('actionloop_session',token,httponly=True,secure=C.COOKIE_SECURE,samesite='strict',max_age=C.SESSION_HOURS*3600,path='/api/v1/auth')

def ctx(period,team_ids='',department_id=None,unit_id=None):
    return Context(period=period,team_ids=[t for t in team_ids.split(',') if t],department_id=department_id,unit_id=unit_id)

@app.get('/api/health')
def health(db:D):
    db.execute(text('SELECT 1'))
    return {'status':'ok','application':'ActionLoop AI','database':engine.dialect.name,'external_model_enabled':provider.enabled() and C.AI_PROVIDER_MODE in C.EXTERNAL_AI_MODES,'synthetic_only':C.DATA_MODE=='synthetic','environment':C.ENVIRONMENT,'version': app.version}

@app.post(PREFIX+'/auth/login')
def signin(req:LoginIn,request:Request,response:Response,db:D):
    check_browser(request);u=login(db,req.email,req.password,request.client.host if request.client else 'local')
    cookie(response,new_session(db,u));return {'access_token':access_token(u),'expires_in':900,'user':public_user(u)}

@app.post(PREFIX+'/auth/refresh')
def refresh(request:Request,response:Response,db:D):
    check_browser(request);u,t=rotate_session(db,request.cookies.get('actionloop_session'));cookie(response,t)
    return {'access_token':access_token(u),'expires_in':900,'user':public_user(u)}

@app.post(PREFIX+'/auth/logout')
def logout(request:Request,response:Response,user:U,db:D):
    check_browser(request)
    for s in db.scalars(select(Session).where(Session.user_id==user.id)):s.revoked=True
    user.token_version+=1;audit(db,user,'logout');db.commit();response.delete_cookie('actionloop_session',path='/api/v1/auth');return {'status':'signed_out'}

@app.post(PREFIX+'/auth/password')
def change_password(req:PasswordIn,user:U,db:D):
    try:hasher.verify(user.password_hash,req.current_password)
    except Exception:raise HTTPException(403,'Current password is incorrect.')
    user.password_hash=hasher.hash(req.new_password);user.token_version+=1
    for s in db.scalars(select(Session).where(Session.user_id==user.id)):s.revoked=True
    audit(db,user,'password_changed');db.commit();return {'status':'changed; sign in again'}

@app.get(PREFIX+'/bootstrap')
def bootstrap(user:U,db:D):
    from .growth_presentations import measure_catalog
    ids=scope(db,user);teams=list(db.scalars(select(Team).where(Team.id.in_(ids))))
    deps=list(db.scalars(select(Department).where(Department.org_id==user.org_id,Department.id.in_({t.department_id for t in teams}))))
    units=list(db.scalars(select(Unit).where(Unit.org_id==user.org_id,Unit.id.in_({d.unit_id for d in deps}))))
    org=db.get(Organization,user.org_id)
    return {'user':public_user(user),'organization':serialize(org),'teams':[serialize(t) for t in teams],
        'departments':[serialize(d) for d in deps],'units':[serialize(u) for u in units],
        'periods':[serialize(p) for p in db.scalars(select(Period).order_by(Period.ordinal))],
        'default_period':db.scalar(select(func.max(Observation.period)).where(Observation.org_id==user.org_id,Observation.team_id.in_(ids))),
        'dimensions':DIMENSIONS,'themes':THEMES,'metrics':METRICS,'chart_registry':CHART_REGISTRY,
        'growth_measures':measure_catalog(db,user),
        'instruments':[serialize(i) for i in db.scalars(select(Instrument).where(Instrument.org_id==user.org_id))],
        'live_ai_enabled':provider.organization_enabled(org),'model_mode':C.AI_PROVIDER_MODE,'minimum_cell_size':C.MIN_CELL}

@app.get(PREFIX+'/dashboard')
def overview(user:U,db:D,period:str='2026-Q3',team_ids:str='',department_id:str|None=None,unit_id:str|None=None):
    return dashboard(db,user,ctx(period,team_ids,department_id,unit_id))

@app.get(PREFIX+'/analytics/association')
def associations(user:U,db:D,period:str='2026-Q3',team_ids:str='',department_id:str|None=None,unit_id:str|None=None,outcome:str='turnover_rate',lag:int=Query(0,ge=0,le=4),method:Literal['correlation','fixed_effects']='correlation'):
    return association(db,user,ctx(period,team_ids,department_id,unit_id),outcome,lag,method)

@app.post(PREFIX+'/analytics/roi')
def financial_scenario(req:ROIIn,user:U,db:D):
    result=roi_scenarios(req);audit(db,user,'roi_scenario',details={'assumptions_only':True});db.commit();return result

@app.post(PREFIX+'/agent/ask',response_model=AgentResponse)
def ask(req:AskIn,user:U,db:D):
    # Count completed requests even when the user removes their conversation history.
    since=datetime.fromtimestamp(time.time()-60,timezone.utc).isoformat()
    count=db.scalar(select(func.count()).select_from(Audit).where(
        Audit.org_id==user.org_id, Audit.actor_id==user.id, Audit.action=='agent_answer', Audit.created_at>since))
    if count>=C.AGENT_REQUESTS_PER_MINUTE:raise HTTPException(429,'Configured analytical request rate reached. Retry shortly.')
    return answer(db,user,req)

@app.get(PREFIX+'/agent/live-status')
def agent_live_status(user:U,db:D):
    from .live_state import read_status
    return read_status(db,user)

@app.get(PREFIX+'/agent/learning-guide')
def agent_learning_guide(user:U):
    from .learning_support import guide_markdown
    return Response(guide_markdown(), media_type='text/markdown; charset=utf-8',
        headers={'Content-Disposition':'attachment; filename="ActionLoop_Analytics_Reading_Companion.md"'})

@app.get(PREFIX+'/agent/history')
def history(user:U,db:D):
    allowed=set(scope(db,user));approved={doc.id:doc for doc in eligible_documents(db,user)};result=[]
    classification = 'synthetic' if db.get(Organization, user.org_id).synthetic else 'organizational'
    for c in db.scalars(select(Conversation).where(Conversation.org_id==user.org_id,Conversation.user_id==user.id).order_by(Conversation.created_at.desc()).limit(30)):
        data=json.loads(json.dumps(c.response));requested=set(data['context'].get('team_ids',[]))
        state = data.pop('_assistant_state', None)
        if state and not set(state.get('eligible_team_ids', ())).issubset(allowed):
            continue
        if state and data.get('clarification'):
            data['clarification']['choices'] = []
        # Validate original evidence scopes, not just a potentially empty org-wide filter.
        visible=requested.issubset(allowed)
        for eid in data.get('evidence_ids',[]):
            ev=db.get(Evidence,eid)
            if not ev or not set(ev.team_ids).issubset(allowed):visible=False
        if not visible:continue
        recorded = data.get('citations', [])
        current = [citation for citation in recorded if citation_is_current(citation, approved)]
        # Live explanations may have read guidance while it was approved.
        if (data.get('live_status') or {}).get('state')=='success' and current != recorded:
            continue
        refresh_guidance_metadata(data, current)
        data['data_classification'] = data.get('data_classification') or classification
        result.append({'id':c.id,'question':c.question,'response':data,'created_at':c.created_at})
    return list(reversed(result))

@app.delete(PREFIX+'/agent/history')
def clear_history(user:U,db:D):
    db.execute(delete(Conversation).where(Conversation.org_id==user.org_id,Conversation.user_id==user.id));audit(db,user,'conversation_history_deleted');db.commit();return {'status':'deleted'}

@app.delete(PREFIX+'/agent/history/{turn_id}', status_code=204)
def delete_history_turn(turn_id:str,user:U,db:D):
    removed=db.execute(delete(Conversation).where(
        Conversation.id==turn_id, Conversation.org_id==user.org_id, Conversation.user_id==user.id))
    if not removed.rowcount:
        raise HTTPException(404, 'Assistant turn not found.')
    audit(db,user,'conversation_turn_deleted',turn_id)
    db.commit()

@app.get(PREFIX+'/evidence/{eid}')
def get_evidence(eid:str,user:U,db:D):
    return serialize(entity(db,Evidence,eid,user))

@app.post(PREFIX+'/evidence/team/{team_id}')
def snapshot_team(team_id:str,user:U,db:D,period:str='2026-Q3'):
    snap=dashboard(db,user,Context(period=period,team_ids=[team_id]))
    if snap.get('empty') or not snap['teams']:raise HTTPException(422,'No released team evidence.')
    eid=make_evidence(db,user,[team_id],period,'attention',snap['teams'][0]);db.commit();return {'id':eid}

@app.get(PREFIX+'/knowledge')
def knowledge(user:U,db:D):
    allowed=set(scope(db,user))
    docs=list(db.scalars(select(Document).where(Document.org_id==user.org_id))) if user.role in ANALYSTS|REVIEWERS else eligible_documents(db,user)
    docs=[d for d in docs if (not d.roles or user.role in d.roles) and (not d.team_ids or set(d.team_ids).issubset(allowed))]
    return [{k:v for k,v in serialize(d).items() if k!='body'} for d in docs]

@app.get(PREFIX+'/knowledge/search')
def search_knowledge(user:U,db:D,q:str=Query(min_length=3,max_length=500)):
    found = retrieve_guidance(db, user, q)
    return {'results':found.citations,'embedding_model':found.embedding_model,
            'storage_path':engine.dialect.name,'mode':found.details.method,
            'retrieval':found.details.model_dump()}

@app.get(PREFIX+'/knowledge/{doc_id}')
def read_document(doc_id:str,user:U,db:D,approved_only:bool=False):
    d=accessible_document(db,user,doc_id)
    if approved_only and not any(doc.id == d.id for doc in eligible_documents(db, user)):
        raise HTTPException(404, 'Approved document not found.')
    audit(db,user,'document_read',d.id);db.commit();return serialize(d)


def refresh_guidance_metadata(payload, citations):
    payload['citations'] = citations
    visible = {citation['chunk_id'] for citation in citations}
    if payload.get('learning_support'):
        payload['learning_support']['supporting_documents'] = [
            source for source in payload['learning_support'].get('supporting_documents', ())
            if source['chunk_id'] in visible]
    retrieval = payload.get('retrieval')
    if not retrieval or retrieval.get('status') == 'not_requested':
        return
    retrieval['status'] = source_status(citations)
    if payload.get('intent') == 'guidance':
        for field in ('answer', 'local_answer'):
            if payload.get(field):
                payload[field]['summary'] = guidance_summary(retrieval['status'])


def save_document(db,user,req):
    require_role(user,ANALYSTS);scope(db,user,req.team_ids)
    if not set(req.roles).issubset(ROLES):raise HTTPException(422,'Unknown document role.')
    version=1
    if req.parent_id:
        parent=accessible_document(db,user,req.parent_id);version=parent.version+1
    d=Document(org_id=user.org_id,title=req.title,body=req.body,version=version,parent_id=req.parent_id,state='draft',roles=req.roles,team_ids=req.team_ids,
        content_hash=hashlib.sha256(req.body.encode()).hexdigest(),synthetic_egress_ok=False,owner_id=user.id)
    db.add(d);db.flush();index_document(db,d);audit(db,user,'document_staged',d.id,{'state':'draft','external_egress':False});db.commit();return serialize(d)

@app.post(PREFIX+'/knowledge')
def create_document(req:DocumentIn,user:U,db:D):return save_document(db,user,req)

@app.post(PREFIX+'/knowledge/upload')
async def upload_document(user:U,db:D,file:UploadFile=File(...),title:str=Form(...)):
    require_role(user,ANALYSTS);data=await file.read(5_000_001)
    body=ingestion.document_text(file.filename or '',data)
    return save_document(db,user,DocumentIn(title=title,body=body))

@app.post(PREFIX+'/knowledge/{doc_id}/review')
def review_document(doc_id:str,req:ReviewIn,user:U,db:D):
    require_role(user,REVIEWERS);d=accessible_document(db,user,doc_id)
    if d.owner_id==user.id:raise HTTPException(403,'A separate authorized reviewer must approve this document.')
    if d.state!='draft':raise HTTPException(409,'Only a draft can be reviewed.')
    d.state='approved' if req.approve else 'rejected';d.reviewer_id=user.id
    if req.approve and d.parent_id:
        parent=accessible_document(db,user,d.parent_id);parent.state='archived'
    audit(db,user,'document_reviewed',d.id,{'approved':req.approve,'note':req.note});db.commit();return serialize(d)

@app.post(PREFIX+'/knowledge/{doc_id}/restore')
def restore_document(doc_id:str,req:ReviewIn,user:U,db:D):
    require_role(user,ADMINS);d=accessible_document(db,user,doc_id)
    if d.state!='archived' or not d.reviewer_id:raise HTTPException(409,'Only a previously reviewed archived version can be restored.')
    def root(doc):
        while doc.parent_id:
            parent=db.get(Document,doc.parent_id)
            if not parent or parent.org_id!=user.org_id:break
            doc=parent
        return doc.id
    rid=root(d)
    for other in db.scalars(select(Document).where(Document.org_id==user.org_id,Document.state=='approved')):
        if root(other)==rid:other.state='archived'
    d.state='approved';audit(db,user,'document_version_restored',d.id,{'reason':req.note});db.commit();return serialize(d)

@app.delete(PREFIX+'/knowledge/{doc_id}')
def delete_document(doc_id:str,user:U,db:D):
    require_role(user,ADMINS);d=accessible_document(db,user,doc_id)
    if db.scalar(select(Document.id).where(Document.parent_id==doc_id,Document.org_id==user.org_id)):
        raise HTTPException(409,'Delete descendant draft/version records first; a parent cannot leave an orphaned version history.')
    # Redact cached citation excerpts so deletion applies to stored conversations as well.
    for c in db.scalars(select(Conversation).where(Conversation.org_id==user.org_id)):
        payload = json.loads(json.dumps(c.response))
        recorded = payload.get('citations', [])
        remaining = [source for source in recorded if source.get('source_id') != doc_id]
        if remaining == recorded:
            continue
        if (payload.get('live_status') or {}).get('state') == 'success':
            payload['answer'] = payload.get('local_answer') or {
                'summary': 'The saved explanation used guidance that was removed.',
                'observations': [], 'possible_explanations': [], 'uncertainties': [], 'recommended_next_steps': [],
            }
            payload['live_status'] = {'state': 'off', 'no_action_executed': True}
            payload['provider'] = None
            payload['mode'] = 'Local answer retained after guidance removal'
        refresh_guidance_metadata(payload, remaining)
        c.response = payload
    db.execute(delete(Chunk).where(Chunk.org_id==user.org_id,Chunk.document_id==doc_id));db.delete(d)
    audit(db,user,'document_deleted',doc_id);db.commit();return {'status':'deleted'}

@app.get(PREFIX+'/interventions')
def interventions(user:U,db:D):
    ids=scope(db,user)
    rows=db.execute(select(Intervention,disposable_draft()).where(Intervention.org_id==user.org_id,
        Intervention.team_id.in_(ids)).order_by(Intervention.created_at.desc(),Intervention.id.desc()))
    return [{**serialize(intervention),'can_delete':eligible and can_manage_draft(user,intervention)} for intervention,eligible in rows]

@app.get(PREFIX+'/insights')
def insights(user:U,db:D):return list_insights(db,user)

@app.post(PREFIX+'/insights')
def verify_insight(req:InsightIn,user:U,db:D):return save_insight(db,user,req)

@app.post(PREFIX+'/interventions')
def propose(req:ProposalIn,user:U,db:D):return serialize(create_proposal(db,user,req))

@app.get(PREFIX+'/interventions/{iid}')
def intervention_detail(iid:str,user:U,db:D):
    iv=entity(db,Intervention,iid,user)
    allowed=set(scope(db,user))
    decisions=list(db.scalars(select(Decision).where(Decision.org_id==user.org_id,Decision.intervention_id==iid).order_by(Decision.created_at)))
    progress=list(db.scalars(select(Progress).where(Progress.org_id==user.org_id,Progress.intervention_id==iid).order_by(Progress.created_at)))
    results=list(db.scalars(select(Evaluation).where(Evaluation.org_id==user.org_id,Evaluation.intervention_id==iid)
        .order_by(Evaluation.created_at.desc(),Evaluation.id.desc())))
    newest=results[0] if results else None
    visible_results=[]
    for item in results:
        try:authorized_evaluation(db,user,item.id)
        except HTTPException as error:
            if error.status_code in (403,404,409):continue
            raise
        visible_results.append(item)
    results=visible_results
    latest=newest if newest in results else None
    lessons_for_latest = list(db.scalars(select(Lesson).where(
        Lesson.org_id==user.org_id, Lesson.evaluation_id==latest.id).order_by(Lesson.created_at.desc(), Lesson.id))) if latest else []
    visible_lessons = [{'id': l.id, 'state': l.state, 'own': l.author_id == user.id,
                        'can_review': l.state == 'draft' and user.role in REVIEWERS and l.author_id != user.id}
                       for l in lessons_for_latest if l.state == 'approved' or l.author_id == user.id or user.role in REVIEWERS]
    actor_ids={iv.proposer_id, *(x.actor_id for x in [*decisions,*progress,*results])}
    names={u.id:u.name for u in db.scalars(select(User).where(User.org_id==user.org_id,User.id.in_(actor_ids)))}
    def with_actor(row):return {**serialize(row),'actor_name':names.get(row.actor_id)}
    insight=db.get(VerifiedInsight,iv.insight_id) if iv.insight_id else None
    visible_insight=(insight_view(insight,{d.id:d for d in eligible_documents(db,user)})
        if insight and insight.org_id==user.org_id and user.role in ANALYSTS|REVIEWERS and set(insight.team_ids).issubset(allowed) else None)
    return {'intervention':serialize(iv),'proposer_name':names.get(iv.proposer_id),'insight':visible_insight,
        'tasks':[serialize(x) for x in db.scalars(select(Task).where(Task.org_id==user.org_id,Task.intervention_id==iid))],
        'decisions':[with_actor(x) for x in decisions],'progress':[with_actor(x) for x in progress],
        'evaluations':[{'id':x.id,'created_at':x.created_at,'status':x.result.get('status'),'actor_name':names.get(x.actor_id)} for x in results],
        'latest_evaluation':with_actor(latest) if latest else None, 'lessons':visible_lessons,
        'workflow':{**intervention_permissions(user,iv,allowed,latest,decisions), 'today':date.today().isoformat(),
                    'evaluation_access_limited':newest is not None and latest is None}}

@app.put(PREFIX+'/interventions/{iid}')
def edit_proposal(iid:str,req:ProposalIn,user:U,db:D,version:int):
    require_role(user,EDITORS);iv=entity(db,Intervention,iid,user)
    if iv.status not in ['draft','revision_requested'] or iv.version!=version:raise HTTPException(409,'Only the current draft or revision may be edited.')
    if user.id!=iv.proposer_id and user.role not in ADMINS:raise HTTPException(403,'Only the proposer or administrator may edit this draft.')
    if req.team_id!=iv.team_id:raise HTTPException(422,'Create a new proposal to change the target team.')
    values=proposal_values(db,user,req);values.update(version=version+1,updated_at=now())
    result=db.execute(update(Intervention).where(Intervention.id==iid,Intervention.org_id==user.org_id,Intervention.version==version).values(**values))
    if result.rowcount!=1:db.rollback();raise HTTPException(409,'Concurrent proposal change; refresh before editing.')
    audit(db,user,'proposal_edited',iid,{'version':version+1});db.commit();db.refresh(iv);return serialize(iv)

@app.delete(PREFIX+'/interventions/{iid}',status_code=204)
def remove_intervention_draft(iid:str,user:U,db:D,version:int=Query(ge=1)):
    delete_draft(db,user,entity(db,Intervention,iid,user),version)

@app.post(PREFIX+'/interventions/{iid}/transition')
def transition_intervention(iid:str,req:TransitionIn,user:U,db:D):return serialize(transition(db,user,entity(db,Intervention,iid,user),req))

@app.post(PREFIX+'/interventions/{iid}/tasks')
def add_task(iid:str,req:TaskIn,user:U,db:D):
    require_role(user,EDITORS);iv=entity(db,Intervention,iid,user)
    if iv.status not in ['draft','revision_requested','approved','active']:raise HTTPException(409,'Tasks cannot change in this state.')
    if not can_coordinate(user,iv):raise HTTPException(403,'Only the proposer or authorized coordinator can add tasks.')
    t=Task(org_id=user.org_id,intervention_id=iid,**req.model_dump(mode='json'));db.add(t)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if db.get(Intervention,iid) is None:
            raise HTTPException(409,'The draft was deleted before the task could be saved.')
        raise
    audit(db,user,'task_created',t.id);db.commit();return serialize(t)

@app.patch(PREFIX+'/tasks/{tid}')
def complete_task(tid:str,req:TaskUpdate,user:U,db:D):
    require_role(user,EDITORS);t=entity(db,Task,tid,user);iv=entity(db,Intervention,t.intervention_id,user)
    if iv.status!='active':raise HTTPException(409,'Record task execution after the approved intervention has launched.')
    if not can_coordinate(user,iv):raise HTTPException(403,'Only the proposer or authorized coordinator can confirm execution.')
    t.done=req.done;t.completion_note=req.completion_note;audit(db,user,'task_execution_confirmed',tid,{'done':req.done});db.commit();return serialize(t)

@app.post(PREFIX+'/interventions/{iid}/progress')
def add_progress(iid:str,req:ProgressIn,user:U,db:D):
    require_role(user,EDITORS);iv=entity(db,Intervention,iid,user)
    if iv.status!='active' and not (iv.status=='completed' and req.event_type=='concurrent_event'):
        raise HTTPException(409,'Record check-ins while active and concurrent events before evaluation.')
    if not can_coordinate(user,iv):raise HTTPException(403,'Only the proposer or coordinator may record progress.')
    if req.event_date and not db.get(Organization,user.org_id).synthetic and req.event_date > date.today():
        raise HTTPException(422,'An observed event date cannot be in the future.')
    p=Progress(org_id=user.org_id,intervention_id=iid,actor_id=user.id,**req.model_dump(mode='json'));db.add(p)
    if req.event_type=='check_in':iv.fidelity=req.fidelity
    audit(db,user,'intervention_progress',iid,{'event_type':req.event_type});db.commit();return serialize(p)

@app.post(PREFIX+'/interventions/{iid}/evaluate')
def run_evaluation(iid:str,user:U,db:D):return serialize(evaluate(db,user,entity(db,Intervention,iid,user)))

@app.get(PREFIX+'/evaluations')
def evaluations(user:U,db:D):
    allowed=set(scope(db,user));rows=db.execute(select(Evaluation,Intervention).join(Intervention,Evaluation.intervention_id==Intervention.id).where(Evaluation.org_id==user.org_id,Intervention.team_id.in_(allowed))).all()
    visible=[]
    for e,i in rows:
        try:authorized_evaluation(db,user,e.id)
        except HTTPException as error:
            if error.status_code in (403,404,409):continue
            raise
        visible.append(dict(**serialize(e),title=i.title,team_id=i.team_id,intervention_start=i.start_date,intervention_end=i.end_date))
    return visible

@app.get(PREFIX+'/evaluations/{eid}')
def get_evaluation(eid:str,user:U,db:D):return serialize(authorized_evaluation(db,user,eid))

@app.get(PREFIX+'/lessons')
def lessons(user:U,db:D):
    allowed=set(scope(db,user));rows=db.execute(select(Lesson,Evaluation,Intervention).join(Evaluation,Lesson.evaluation_id==Evaluation.id).join(Intervention,Evaluation.intervention_id==Intervention.id).where(Lesson.org_id==user.org_id,Intervention.team_id.in_(allowed))).all()
    visible=[]
    for l,e,i in rows:
        if not (l.state=='approved' or l.author_id==user.id or user.role in REVIEWERS):continue
        try:authorized_evaluation(db,user,e.id)
        except HTTPException as error:
            if error.status_code in (403,404,409):continue
            raise
        visible.append(serialize(l))
    return visible

@app.post(PREFIX+'/lessons')
def propose_lesson(req:LessonIn,user:U,db:D):
    require_role(user,ANALYSTS);er=authorized_evaluation(db,user,req.evaluation_id)
    source_status=er.result.get('status','inconclusive')
    if source_status!='calculated' and req.category=='outcome':
        raise HTTPException(409,'An inconclusive evaluation can support an implementation or measurement-gap lesson, not an outcome lesson.')
    if source_status not in ('calculated','inconclusive'):
        raise HTTPException(409,'This evaluation is not available for reviewed learning.')
    from .live_claim_policy import validate_claim_language, ClaimLanguageError
    try:
        validate_claim_language(req.text,field='summary')
        validate_claim_language(req.next_action,field='recommended_next_steps')
    except ClaimLanguageError:raise HTTPException(422,'Describe findings and uncertainty without claiming validated causal impact.')
    l=Lesson(org_id=user.org_id,evaluation_id=req.evaluation_id,text=req.text,author_id=user.id,
             category=req.category,source_status=source_status,next_action=req.next_action)
    db.add(l);db.flush();audit(db,user,'lesson_proposed',l.id,{'category':req.category,'source_status':source_status});db.commit();return serialize(l)

@app.post(PREFIX+'/lessons/{lid}/review')
def review_lesson(lid:str,req:ReviewIn,user:U,db:D):
    require_role(user,REVIEWERS);l=authorized_lesson(db,user,lid)
    if l.author_id==user.id:raise HTTPException(403,'A separate reviewer is required.')
    if l.state!='draft':raise HTTPException(409,'This lesson is already reviewed.')
    l.state='approved' if req.approve else 'rejected';l.reviewer_id=user.id;l.review_note=req.note
    if req.approve:
        er=authorized_evaluation(db,user,l.evaluation_id);iv=entity(db,Intervention,er.intervention_id,user)
        body=(f'Lesson category: {l.category}. Source evaluation: {l.source_status}.\n\n'+l.text+
              ('\n\nNext operational action: '+l.next_action if l.next_action else '')+
              ('\n\nNo supported effect was estimated. This lesson concerns implementation or measurement only.' if l.source_status!='calculated' else '')+
              '\n\nLimitations: '+ '; '.join(er.result.get('limitations',[])))
        d=Document(id='lesson_source_'+l.id,org_id=user.org_id,title=f'Reviewed lesson: {iv.title}'[:160],body=body,version=1,state='approved',roles=[],team_ids=sorted({iv.team_id,*evaluation_teams(er,iv)}),
            content_hash=hashlib.sha256(l.text.encode()).hexdigest(),synthetic_egress_ok=False,owner_id=l.author_id,reviewer_id=user.id)
        d.content_hash=hashlib.sha256(d.body.encode()).hexdigest();db.add(d);db.flush();index_document(db,d)
    audit(db,user,'lesson_reviewed',lid,{'approved':req.approve});db.commit();return serialize(l)

@app.get(PREFIX+'/feedback/annotation-status')
def annotation_status(user:U,db:D):return annotations.summary(db,user)

@app.get(PREFIX+'/feedback/comments')
def annotation_comments(user:U,db:D,offset:int=Query(0,ge=0),limit:int=Query(20,ge=1,le=100)):
    require_role(user,ANALYSTS);ids=scope(db,user)
    comments=db.scalars(select(Comment).where(Comment.org_id==user.org_id,Comment.team_id.in_(ids)).order_by(Comment.id).offset(offset).limit(limit)).all()
    own={a.comment_id:serialize(a) for a in db.scalars(select(Annotation).where(Annotation.org_id==user.org_id,Annotation.reviewer_id==user.id,Annotation.comment_id.in_([c.id for c in comments])))}
    return [{'id':c.id,'team_id':c.team_id,'period':c.period,'text':c.text,'your_annotation':own.get(c.id),'synthetic':True} for c in comments]

@app.post(PREFIX+'/feedback/annotations')
def save_annotation(req:AnnotationIn,user:U,db:D):return annotations.label(db,user,req)

@app.get(PREFIX+'/feedback/adjudication-queue')
def adjudication_queue(user:U,db:D):
    require_role(user,ADMINS);done=set(db.scalars(select(Adjudication.comment_id).where(Adjudication.org_id==user.org_id)));groups={}
    for a in db.scalars(select(Annotation).where(Annotation.org_id==user.org_id,Annotation.submitted==True)):
        if a.comment_id not in done:groups.setdefault(a.comment_id,[]).append(a)
    result=[]
    for cid,labels in groups.items():
        if len(labels)>=2 and user.id not in {a.reviewer_id for a in labels}:
            c=entity(db,Comment,cid,user);result.append({'comment':serialize(c),'labels':[serialize(a) for a in labels],'agreement':len({a.theme for a in labels})==1})
    return result[:100]

@app.post(PREFIX+'/feedback/adjudications')
def save_adjudication(req:AdjudicationIn,user:U,db:D):return annotations.adjudicate(db,user,req)

@app.post(PREFIX+'/feedback/model/evaluate')
def evaluate_feedback_model(user:U,db:D):return annotations.train_evaluate(db,user)

@app.post(PREFIX+'/feedback/models/{mid}/review')
def review_model(mid:str,req:ReviewIn,user:U,db:D):
    require_role(user,REVIEWERS);m=entity(db,ModelVersion,mid,user)
    if m.creator_id==user.id:raise HTTPException(403,'Independent model review required.')
    if m.state!='review_required' or not m.metrics.get('release_gate_passed'):raise HTTPException(409,'This model has not passed the evaluation gate.')
    m.state='released_synthetic_only' if req.approve else 'rejected';m.reviewer_id=user.id;audit(db,user,'model_reviewed',mid,{'state':m.state});db.commit();return {'id':m.id,'state':m.state}

@app.post(PREFIX+'/data/stage')
async def stage_data(user:U,db:D,file:UploadFile=File(...)):
    data=await file.read(5_000_001);b=ingestion.stage(db,user,file.filename or '',data)
    return {k:v for k,v in serialize(b).items() if k!='rows'}

@app.get(PREFIX+'/data/batches')
def batches(user:U,db:D):
    require_role(user,ANALYSTS)
    return [{k:v for k,v in serialize(b).items() if k not in ['rows']} for b in db.scalars(select(Ingestion).where(Ingestion.org_id==user.org_id).order_by(Ingestion.created_at.desc()))]

@app.post(PREFIX+'/data/batches/{bid}/publish')
def publish_batch(bid:str,user:U,db:D):return ingestion.publish(db,user,entity(db,Ingestion,bid,user))

@app.get(PREFIX+'/data/contract')
def data_contract(user:U):return {'columns':ingestion.REQUIRED,'dimension_columns':ingestion.DIM_COLS,'maximum_rows':20000,'publication':'atomic; zero rejected rows required','overwrite':'forbidden','scope':'fictional team aggregates only'}

@app.get(PREFIX+'/data/coverage')
def coverage(user:U,db:D):
    require_role(user,ANALYSTS);ids=scope(db,user)
    obsids=select(Observation.id).where(Observation.org_id==user.org_id,Observation.team_id.in_(ids))
    counts={'teams':len(ids),'observations':db.scalar(select(func.count()).select_from(Observation).where(Observation.id.in_(obsids))),
        'dimensions':db.scalar(select(func.count()).select_from(Dimension).where(Dimension.org_id==user.org_id,Dimension.observation_id.in_(obsids))),
        'themes':db.scalar(select(func.count()).select_from(Theme).where(Theme.org_id==user.org_id,Theme.observation_id.in_(obsids))),
        'comments':db.scalar(select(func.count()).select_from(Comment).where(Comment.org_id==user.org_id,Comment.team_id.in_(ids))),
        'interventions':db.scalar(select(func.count()).select_from(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(ids)))}
    return {'counts':counts,'historical_project_data_available':False,'generated_fixture_ingested_in_full':True,
        'privacy':'All source rows remain stored. Analytical release deliberately excludes protected small cells.','missing_originals':['original source repository','original 4,689-comment corpus','prior synthetic data files','previous test and deployment evidence']}

class PeriodIn(Strict):
    period: str=Field(pattern=r'^20\d{2}-Q[1-4]$')

@app.post(PREFIX+'/admin/periods')
def add_period(req:PeriodIn,user:U,db:D):
    require_role(user,ADMINS)
    if db.get(Period,req.period):raise HTTPException(409,'Period already registered.')
    year=int(req.period[:4]);q=int(req.period[-1]);m=q*3
    first=db.scalar(select(Period).order_by(Period.ordinal));base=int(first.id[:4])*4+int(first.id[-1])-1
    p=Period(id=req.period,ordinal=year*4+q-1-base,start_date=f'{year}-{m-2:02d}-01',end_date=f'{year}-{m:02d}-{calendar.monthrange(year,m)[1]}')
    db.add(p);audit(db,user,'period_registered',p.id);db.commit();return serialize(p)

class InstrumentIn(Strict):
    name:str=Field(min_length=4,max_length=120)
    version:str=Field(min_length=1,max_length=30)

@app.post(PREFIX+'/admin/instruments')
def add_instrument(req:InstrumentIn,user:U,db:D):
    require_role(user,ADMINS);i=Instrument(org_id=user.org_id,name=req.name,version=req.version,scale='0–100',dimensions=DIMENSIONS)
    db.add(i);db.flush();audit(db,user,'instrument_version_created',i.id);db.commit();return serialize(i)

@app.put(PREFIX+'/admin/attention-weights')
def configure_weights(req:SettingsIn,user:U,db:D):
    require_role(user,ADMINS);org=db.get(Organization,user.org_id);s=dict(org.settings);s['attention_weights']=req.model_dump();org.settings=s
    audit(db,user,'attention_weights_changed',org.id,req.model_dump());db.commit();return s

class UserIn(Strict):
    email:str=Field(pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$',max_length=150)
    name:str=Field(min_length=2,max_length=100)
    role:Literal['org_admin','executive','hr_partner','team_manager','people_analyst','approver','auditor']
    password:str=Field(min_length=14,max_length=200)
    team_ids:list[str]=Field(default_factory=list,max_length=100)

@app.get(PREFIX+'/admin/users')
def user_list(user:U,db:D):
    require_role(user,ADMINS);return [dict(**public_user(u),active=u.active) for u in db.scalars(select(User).where(User.org_id==user.org_id))]

@app.post(PREFIX+'/admin/users')
def add_user(req:UserIn,user:U,db:D):
    require_role(user,ADMINS);scope(db,user,req.team_ids)
    if req.role=='team_manager' and not req.team_ids:raise HTTPException(422,'A manager needs explicit team assignments.')
    if db.scalar(select(User.id).where(User.email==req.email.lower())):raise HTTPException(409,'Email unavailable.')
    u=User(org_id=user.org_id,email=req.email.lower(),name=req.name,role=req.role,team_ids=req.team_ids,password_hash=hasher.hash(req.password));db.add(u);db.flush();audit(db,user,'user_created',u.id,{'role':u.role});db.commit();return public_user(u)

@app.post(PREFIX+'/admin/users/{uid}/deactivate')
def deactivate(uid:str,user:U,db:D):
    require_role(user,ADMINS);u=entity(db,User,uid,user)
    if u.id==user.id:raise HTTPException(409,'Do not deactivate your own administrator session.')
    u.active=False;u.token_version+=1
    for s in db.scalars(select(Session).where(Session.user_id==uid)):s.revoked=True
    audit(db,user,'user_deactivated',uid);db.commit();return {'status':'deactivated'}

@app.get(PREFIX+'/audit')
def audit_events(user:U,db:D,limit:int=Query(100,ge=1,le=1000)):
    require_role(user,ADMINS|{'auditor'});return [serialize(a) for a in db.scalars(select(Audit).where(Audit.org_id==user.org_id).order_by(Audit.created_at.desc()).limit(limit))]

@app.get(PREFIX+'/notifications')
def notifications(user:U,db:D):
    allowed=set(scope(db,user));return [serialize(n) for n in db.scalars(select(Notification).where(Notification.org_id==user.org_id).order_by(Notification.created_at.desc()).limit(100)) if not n.team_id or n.team_id in allowed]

@app.get(PREFIX+'/export')
def export_dashboard(user:U,db:D,period:str='2026-Q3',team_ids:str='',department_id:str|None=None,unit_id:str|None=None,format:Literal['json','csv']='json'):
    snap=dashboard(db,user,ctx(period,team_ids,department_id,unit_id));audit(db,user,'aggregate_export',details={'period':period,'format':format});db.commit()
    if format=='json':return JSONResponse(snap,headers={'Content-Disposition':f'attachment; filename="actionloop-{period}.json"'})
    stream=io.StringIO();keys=['team','department','engagement','delta','absence_rate','turnover_rate','productivity','quality','participation','score'];w=csv.DictWriter(stream,fieldnames=keys);w.writeheader()
    for row in snap.get('teams',[]):
        record={k:row.get(k) for k in keys}
        for k,v in record.items():
            if isinstance(v,str) and v[:1] in '=+-@':record[k]="'"+v
        w.writerow(record)
    return Response(stream.getvalue(),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="actionloop-{period}.csv"'})

@app.get(PREFIX+'/operations')
def operations(user:U,db:D):
    require_role(user,ADMINS)
    budget=db.get(ProviderBudget,date.today().isoformat())
    return {'database':engine.dialect.name,'vector_storage':'native pgvector' if engine.dialect.name=='postgresql' else 'SQLite JSON vectors (local compatibility mode)',
      'embedding_mode':__import__('app.rag',fromlist=['embedding_name']).embedding_name(),'external_model_enabled':provider.enabled() and C.AI_PROVIDER_MODE in C.EXTERNAL_AI_MODES,
      'provider_budget':serialize(budget) if budget else None,'daily_request_cap':C.AI_DAILY_REQUESTS,'daily_estimated_usd_cap':C.AI_DAILY_USD,
      'background_mode':'Celery + Redis' if C.REDIS_URL else 'in-process local jobs','production_accepted':False,
      'jobs':[serialize(j) for j in db.scalars(select(Job).where(Job.org_id==user.org_id).order_by(Job.created_at.desc()).limit(50))]}

@app.post(PREFIX+'/operations/refresh')
def refresh_report(background:BackgroundTasks,user:U,db:D,period:str='2026-Q3'):
    require_role(user,ADMINS)
    from .jobs import create_report_job, execute_report
    j=create_report_job(db,user,period)
    if j.status=='pending':
        if C.REDIS_URL:
            from .jobs import celery_app
            if celery_app is None:raise HTTPException(503,'Celery dependency unavailable.')
            celery_app.send_task('actionloop.refresh_report',args=[j.id])
        else:background.add_task(execute_report,j.id)
    return serialize(j)

@app.get(PREFIX+'/operations/jobs/{jid}/report')
def job_report(jid:str,user:U,db:D):
    require_role(user,ADMINS);j=entity(db,Job,jid,user)
    if j.status!='completed':raise HTTPException(409,'Report not complete.')
    if 'team_ids' not in j.result:raise HTTPException(409,'Regenerate this legacy report to record its access scope.')
    scope(db,user,j.result['team_ids'])
    path=C.DATA/'reports'/(j.id+'.json')
    if not path.exists():raise HTTPException(404,'Report artifact unavailable.')
    return FileResponse(path,media_type='application/json',filename='actionloop-reviewed-scope-report.json')

from .onboarding import router as onboarding_router
from .platform_api import router as platform_router
app.include_router(platform_router)
app.include_router(onboarding_router)
from .reporting_api import router as reporting_router
app.include_router(reporting_router)
from .growth_api import router as growth_measurement_router
from .growth_workflows import router as growth_workflow_router
app.include_router(growth_measurement_router)
app.include_router(growth_workflow_router)

# Native and Docker modes serve the EXACT same compiled React application.
WEB=C.ROOT/'apps'/'web'/'dist'
if WEB.exists():
    app.mount('/assets',StaticFiles(directory=WEB/'assets'),name='assets')
    @app.get('/{path:path}',include_in_schema=False)
    def spa(path:str):
        if path.startswith('api/'):raise HTTPException(404,'API route not found.')
        return FileResponse(WEB/'index.html')
