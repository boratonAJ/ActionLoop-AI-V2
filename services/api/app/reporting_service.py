"""Authorized report composition, immutable evidence, review and accountability.

No provider sends occur here. Queueing creates durable outbox records; dispatch
rechecks current authority and addresses in reporting_jobs before transmission.
"""
from __future__ import annotations
import hashlib
import json
from datetime import datetime, timezone, timedelta, date
from uuid import uuid4
from urllib.parse import urlencode
from html import escape
import jwt
from fastapi import HTTPException
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from . import config as C
from .analytics import authorized_ids, dashboard, clean
from .schemas import Context
from .models import (User, Organization, Team, Observation, Evidence, Intervention,
                     Evaluation, Task, Progress, Lesson, now)
from .reporting_models import (ManagementReport, ReportDelivery, ReportEvent,
                              ReportAcknowledgment, ReportingSchedule)
from .reporting_schemas import ReportCreate
from .security import scope, require_role, EDITORS, REVIEWERS, ADMINS, audit
from .workflows import serialize, authorized_evaluation, evaluation_teams
from .email_settings import load_email_settings
from .growth_presentations import finite_snapshot

WRITERS = EDITORS | {'executive'}
READERS = WRITERS | REVIEWERS | {'auditor'}
LIVE_PROVIDERS = {'sendgrid','ses','smtp'}
NOTICE = ('Report receipt or acknowledgment is communication evidence only. '
          'Recorded actions and measured outcomes are separate; observed change does not establish attributable impact.')


def utcnow(): return datetime.now(timezone.utc)
def iso(value): return value.astimezone(timezone.utc).isoformat()
def digest(value):
    # Keep historical v1 hashes reproducible; v2 snapshots retain native source precision.
    exact = isinstance(value,dict) and (value.get('schema_version')=='management-report-v2' or (isinstance(value.get('snapshot'),dict) and value['snapshot'].get('schema_version')=='management-report-v2'))
    return hashlib.sha256(json.dumps(finite_snapshot(value) if exact else clean(value),sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()


def emit(db, report, actor, event_type, note='', delivery=None, provider=None, external_id=None):
    db.add(ReportEvent(org_id=report.org_id,report_id=report.id,
        delivery_id=delivery.id if delivery else None,actor_id=actor.id if hasattr(actor,'id') else str(actor),
        type=event_type,note=note[:1200],provider=provider,external_id=external_id))


def permitted(db, user, org_id, teams):
    return bool(user and user.active and user.org_id==org_id and set(teams).issubset(set(scope(db,user))))


def load_report(db,user,rid):
    report=db.get(ManagementReport,rid)
    if not report or report.org_id!=user.org_id: raise HTTPException(404,'Report not found.')
    if not permitted(db,user,report.org_id,report.team_ids): raise HTTPException(403,'The report includes evidence outside your current scope.')
    require_role(user,READERS)
    return report


def can_coordinate(user,report):
    return user.role in ADMINS or (user.role in WRITERS|REVIEWERS and user.id in {report.author_id,report.reviewer_id})


def recipients_for(db,user,team_ids):
    if not team_ids: return []
    return [dict(id=u.id,name=u.name,email=u.email,role=u.role) for u in
        db.scalars(select(User).where(User.org_id==user.org_id,User.active==True).order_by(User.name))
        if u.role in READERS and permitted(db,u,user.org_id,team_ids)]


def validate_recipients(db,user,recipient_ids,teams,addresses=None):
    if not recipient_ids or len(recipient_ids)>20: raise HTTPException(422,'Select one to twenty registered recipients.')
    result=[]
    for rid in recipient_ids:
        u=db.get(User,rid)
        if not u or u.role not in READERS or not permitted(db,u,user.org_id,teams):
            raise HTTPException(403,'A selected recipient is inactive or cannot access all report evidence.')
        if addresses is not None and addresses.get(rid)!=u.email:
            raise HTTPException(409,'Recipient address changed after review. Create and review a new report.')
        result.append(u)
    return result


def evaluation_scope(iv, evaluation):
    result=evaluation.result or {}
    teams={iv.team_id,*evaluation_teams(evaluation,iv)}
    matched=result.get('matched_controls',[])
    if isinstance(matched,dict):
        for value in matched.values():
            if isinstance(value,list): teams.update(x for x in value if isinstance(x,str))
            elif isinstance(value,str): teams.add(value)
    elif isinstance(matched,list):
        for value in matched:
            if isinstance(value,str): teams.add(value)
            elif isinstance(value,dict):
                for key in ('team_id','control_team_id'):
                    if isinstance(value.get(key),str): teams.add(value[key])
    return teams


def snapshot_for(db,user,ctx,kind,intervention_id=None,recipient_ids=None):
    primary=authorized_ids(db,user,ctx)
    if not primary: raise HTTPException(422,'Choose an authorized scope with published data.')
    from .growth_presentations import report_snapshot as growth_snapshot
    growth=growth_snapshot(db,user,primary,ctx.period)
    growth_released=set()
    for measure in growth['measures']:
        window=measure['current']['window_id']
        growth_released.update(r['team_id'] for r in measure['source_rows'] if (r.get('wave_id') or r.get('period'))==window)
    raw=dashboard(db,user,Context(**{**ctx.model_dump(),'team_ids':primary}))
    operational_teams=set(db.scalars(select(Observation.team_id).where(Observation.org_id==user.org_id,
                         Observation.team_id.in_(primary),Observation.period==ctx.period)))
    # Distinct waves cannot override an existing quarterly privacy exclusion
    # for workflow/report eligibility. Measurement-only teams have no such row.
    growth_only=growth_released-operational_teams
    if raw.get('empty') or not raw.get('teams'):
        if not growth_only:raise HTTPException(422,'No eligible evidence for this reporting quarter; suppressed data cannot be emailed.')
        # Growth waves can be published independently of operational observations.
        teams=list(db.scalars(select(Team).where(Team.org_id==user.org_id,Team.id.in_(growth_only))))
        raw={'teams':[{'team_id':t.id,'team':t.name,'weakest_dimensions':[],
                      'warning':'Growth measurement only; operational outcomes were not supplied.'} for t in teams],
             'kpis':[],'dimensions':[],'feedback':[],'quality':{},'previous_period':None}
    org=db.get(Organization,user.org_id)
    released={r['team_id'] for r in raw['teams']}|growth_only
    # Underlying task/evaluation evidence remains private for suppressed target teams.
    ivs=list(db.scalars(select(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(released)).order_by(Intervention.created_at)))
    if intervention_id:
        selected=db.get(Intervention,intervention_id)
        if not selected or selected.org_id!=user.org_id or selected.team_id not in primary:
            raise HTTPException(404,'Intervention is outside the selected report scope.')
        if selected.team_id not in released: raise HTTPException(422,'Intervention target data is suppressed for this quarter.')
        ivs=[selected]
    allowed=set(scope(db,user));required=set(primary);records=[];evaluations=[];lessons=[];omitted=0
    recipients=[db.get(User,r) for r in recipient_ids or []]
    for iv in ivs:
        # Notes are approved workflow evidence, never copied from raw feedback tables.
        tasks=list(db.scalars(select(Task).where(Task.org_id==user.org_id,Task.intervention_id==iv.id).order_by(Task.due_date)))
        progress=list(db.scalars(select(Progress).where(Progress.org_id==user.org_id,Progress.intervention_id==iv.id).order_by(Progress.created_at)))
        records.append({'id':iv.id,'team_id':iv.team_id,'title':iv.title,'status':iv.status,'version':iv.version,
            'owner':iv.owner,'start_date':iv.start_date,'end_date':iv.end_date,'costs':iv.costs,
            'cost_basis':'Planned cost categories; not independently verified actual expenditure.',
            'fidelity':iv.fidelity,'has_completion_evidence':bool(iv.completion_evidence),
            'evidence_ids':iv.evidence_ids,'tasks':[{'id':t.id,'title':t.title,'owner':t.owner,'due_date':t.due_date,'done':t.done,
                'completion_evidence_recorded':bool(t.completion_note)} for t in tasks],
            'progress_count':len(progress),'latest_progress_at':progress[-1].created_at if progress else None})
        for evaluation in db.scalars(select(Evaluation).where(Evaluation.org_id==user.org_id,Evaluation.intervention_id==iv.id).order_by(Evaluation.created_at)):
            try:authorized_evaluation(db,user,evaluation.id)
            except HTTPException as error:
                if error.status_code in (403,404,409):
                    omitted+=1;continue
                raise
            es=evaluation_scope(iv,evaluation)
            eligible=es.issubset(allowed) and all(permitted(db,r,user.org_id,es) for r in recipients)
            if not eligible:
                if kind=='outcome' and intervention_id: raise HTTPException(403,'The evaluation includes comparison teams outside a participant or recipient scope.')
                omitted+=1;continue
            required.update(es)
            evaluations.append({'id':evaluation.id,'intervention_id':iv.id,'title':iv.title,'method':evaluation.method,
                'outcome':evaluation.outcome,'result':finite_snapshot(evaluation.result) if evaluation.outcome in ('custom_growth_development','registered_growth') else clean(evaluation.result),'created_at':evaluation.created_at,
                'evidence_class':'synthetic_method_demonstration' if org.synthetic else 'observational_evaluation',
                'verified_attributable_impact':False})
            for lesson in db.scalars(select(Lesson).where(Lesson.org_id==user.org_id,Lesson.evaluation_id==evaluation.id,Lesson.state=='approved')):
                lessons.append({'id':lesson.id,'evaluation_id':evaluation.id,'text':lesson.text,'version':lesson.version,'state':lesson.state,
                                'category':lesson.category,'source_status':lesson.source_status,'next_action':lesson.next_action})
    if kind=='outcome' and not evaluations: raise HTTPException(422,'An outcome report requires an existing authorized evaluation; delivery is not impact evidence.')
    source_rows=list(db.scalars(select(Observation).where(Observation.org_id==user.org_id,Observation.team_id.in_(released),Observation.period==ctx.period)))
    # Named fields only: no raw comments, individual records, model labels or team context free text.
    fields=['team_id','team','department','engagement','delta','absence_rate','absence_delta','turnover_rate','turnover_delta','productivity','participation','headcount','responses','score','weakest_dimensions','warning']
    team_rows=[{k:r.get(k) for k in fields} for r in raw['teams']]
    kpis=raw['kpis']
    if not org.synthetic:
        kpis=[{**k,'warning':k.get('warning','').replace('Synthetic demonstration;','Published aggregate data;')} for k in kpis]
    snap=finite_snapshot({'schema_version':'management-report-v2','generated_at':now(),'organization':org.name,
        'classification':'SYNTHETIC' if org.synthetic else 'ORGANIZATIONAL','period':ctx.period,
        'previous_period':raw.get('previous_period'),'primary_team_ids':primary,'kpis':kpis,'teams':team_rows,
        'dimensions':raw.get('dimensions',[]),'feedback':raw.get('feedback',[]),
        'feedback_method':'Simulated theme aggregates; not validated NLP.' if org.synthetic else 'Published authorized aggregate themes; verify source model validation.',
        'quality':raw.get('quality',{}),'interventions':records,'evaluations':evaluations,'lessons':lessons,'growth':growth,
        'omitted_evaluations':omitted,'notice':NOTICE,'source_observations':[{'id':o.id,'source':o.source,'recorded_at':o.created_at} for o in source_rows],
        'limitations':['Only released aggregates are included. Small cells are excluded before aggregation.',
            'Period comparisons may reflect population or survey-instrument changes.',
            'Completed tasks are recorded confirmations, not independent verification of execution.',
            'Evaluation results retain their method assumptions and do not certify causal impact.']})
    fingerprint=digest(snap)
    eid='ev_report_'+fingerprint[:28]
    db.add(Evidence(id=eid,org_id=user.org_id,team_ids=sorted(required),period=ctx.period,metric='management_report',value=snap,
        definition='Immutable management report evidence; communication, execution and evaluation recorded separately.',
        source='Canonical analytics and intervention/evaluation records; '+snap['classification'],dataset_fingerprint=fingerprint))
    db.flush()
    snap['evidence_ids']=[eid]+[e['id'] for e in evaluations]
    return snap, sorted(required)


def report_hash(report):
    return digest({'subject':report.subject,'manager_note':report.manager_note,'snapshot':report.snapshot,
        'context':report.context,'team_ids':report.team_ids,'recipients':report.recipient_addresses,'kind':report.kind})


def create_report(db,user,req:ReportCreate,commit=True):
    # The unique key protects the durable record; recover the winner when two
    # clients submit the same creation request at the same time.
    req=req.model_copy(update={'idempotency_key':req.idempotency_key or uuid4()})
    org_id,author_id=user.org_id,user.id
    try:
        return _create_report_once(db,user,req,commit)
    except IntegrityError:
        if not commit:raise  # scheduler owns its complete atomic transaction
        db.rollback()
        previous=db.scalar(select(ManagementReport).where(ManagementReport.org_id==org_id,
            ManagementReport.creator_id==author_id,ManagementReport.idempotency_key==str(req.idempotency_key)))
        if previous and previous.request_hash==digest(req.model_dump(mode='json',exclude={'idempotency_key'})):
            return load_report(db,user,previous.id)
        raise HTTPException(409,'Concurrent report creation changed this request. Refresh before trying again.') from None


def _create_report_once(db,user,req:ReportCreate,commit=True):
    require_role(user,WRITERS)
    if not user.active: raise HTTPException(403,'Inactive account.')
    request_data=req.model_dump(mode='json',exclude={'idempotency_key'})
    key=str(req.idempotency_key or uuid4());request_hash=digest(request_data)
    previous=db.scalar(select(ManagementReport).where(ManagementReport.org_id==user.org_id,ManagementReport.creator_id==user.id,ManagementReport.idempotency_key==key))
    if previous:
        if previous.request_hash!=request_hash: raise HTTPException(409,'Idempotency key already belongs to a different report request.')
        return load_report(db,user,previous.id)
    primary=authorized_ids(db,user,req.context)
    validate_recipients(db,user,req.recipient_ids,primary)
    snap,teams=snapshot_for(db,user,req.context,req.kind,req.intervention_id or req.context.intervention_id,req.recipient_ids)
    recipients=validate_recipients(db,user,req.recipient_ids,teams)
    label={'insight':'Team insights and action review','progress':'Action progress summary','outcome':'Outcome evaluation summary','executive':'Executive performance summary'}[req.kind]
    report=ManagementReport(org_id=user.org_id,kind=req.kind,subject=f'ActionLoop AI | {req.context.period} | {label}',period=req.context.period,
        context={**req.context.model_dump(mode='json'),'team_ids':primary},team_ids=teams,recipient_ids=req.recipient_ids,
        recipient_addresses={u.id:u.email for u in recipients},author_id=user.id,creator_id=user.id,intervention_id=req.intervention_id or req.context.intervention_id,
        status='draft',version=1,manager_note=req.manager_note,snapshot=snap,snapshot_hash='',idempotency_key=key,request_hash=request_hash)
    report.snapshot_hash=report_hash(report)
    db.add(report);db.flush();emit(db,report,user,'draft_created','Evidence snapshot captured; independent review required.')
    audit(db,user,'management_report_created',report.id,{'kind':req.kind,'snapshot_hash':report.snapshot_hash})
    if commit: db.commit()
    return report


def change(db,report,expected_version,values):
    values={**values,'version':expected_version+1,'updated_at':now()}
    changed=db.execute(update(ManagementReport).where(ManagementReport.id==report.id,
        ManagementReport.org_id==report.org_id,ManagementReport.version==expected_version).values(**values))
    if changed.rowcount!=1:
        db.rollback();raise HTTPException(409,'The report changed. Refresh before submitting again.')
    db.flush();db.refresh(report)


def edit_report(db,user,report,req):
    require_role(user,WRITERS)
    if not can_coordinate(user,report): raise HTTPException(403,'Only its author or an authorized report coordinator can edit this report.')
    if report.status not in {'draft','approved'}: raise HTTPException(409,'Queued, processed and cancelled reports are immutable. Create a new report.')
    values={'subject':req.subject or report.subject,'manager_note':req.manager_note,'status':'draft','approved_hash':None,'reviewer_id':None,'approved_at':None}
    payload={'subject':values['subject'],'manager_note':values['manager_note'],'snapshot':report.snapshot,
        'context':report.context,'team_ids':report.team_ids,'recipients':report.recipient_addresses,'kind':report.kind}
    values['snapshot_hash']=digest(payload)
    # The editor is the current author; a prior reviewer who edits must obtain new independent review.
    values['author_id']=user.id
    change(db,report,req.expected_version,values);emit(db,report,user,'draft_revised','Prior approval invalidated; new independent review required.')
    audit(db,user,'management_report_revised',report.id);db.commit();return report


def approve_report(db,user,report,req):
    require_role(user,REVIEWERS)
    if user.id==report.author_id: raise HTTPException(403,'The author cannot approve their own report.')
    if report.status!='draft': raise HTTPException(409,'Only a draft may be approved.')
    validate_recipients(db,user,report.recipient_ids,report.team_ids,report.recipient_addresses)
    if report_hash(report)!=report.snapshot_hash: raise HTTPException(409,'Report integrity check failed; regenerate the draft.')
    change(db,report,req.expected_version,{'status':'approved','reviewer_id':user.id,'approved_hash':report.snapshot_hash,'approved_at':now()})
    emit(db,report,user,'approved',req.reason);audit(db,user,'management_report_approved',report.id,{'hash':report.snapshot_hash})
    db.commit();return report


def queue_report(db,user,report,req):
    if not can_coordinate(user,report): raise HTTPException(403,'Only an authorized report coordinator can queue delivery.')
    if report.status!='approved': raise HTTPException(409,'Independent approval of the current report is required.')
    validate_dispatch(db,report)
    settings=load_email_settings()
    if settings.provider=='disabled': raise HTTPException(409,'Email delivery is disabled in the server configuration.')
    send_at=req.send_at or utcnow()
    if send_at>utcnow()+timedelta(days=366): raise HTTPException(422,'Schedule delivery within the next year.')
    planned=iso(max(send_at,utcnow()))
    change(db,report,req.expected_version,{'status':'queued','scheduled_at':planned})
    for recipient in report.recipient_ids:
        db.add(ReportDelivery(org_id=report.org_id,report_id=report.id,recipient_id=recipient,
            recipient_email=report.recipient_addresses[recipient],provider=settings.provider,status='queued',attempts=0,next_attempt_at=planned))
    emit(db,report,user,'queued',req.reason);audit(db,user,'management_report_queued',report.id,{'provider':settings.provider,'send_at':planned})
    db.commit();return report


def validate_dispatch(db,report):
    if report_hash(report)!=report.snapshot_hash or report.approved_hash!=report.snapshot_hash or not report.reviewer_id:
        raise HTTPException(409,'Report is not approved or its reviewed content changed.')
    author=db.get(User,report.author_id);reviewer=db.get(User,report.reviewer_id)
    if not permitted(db,author,report.org_id,report.team_ids) or author.role not in WRITERS:
        raise HTTPException(403,'Report author no longer has permission.')
    if not permitted(db,reviewer,report.org_id,report.team_ids) or reviewer.role not in REVIEWERS or reviewer.id==author.id:
        raise HTTPException(403,'Independent reviewer no longer has permission.')
    validate_recipients(db,author,report.recipient_ids,report.team_ids,report.recipient_addresses)


def cancel_report(db,user,report,req):
    if not can_coordinate(user,report): raise HTTPException(403,'Only an authorized coordinator may cancel this report.')
    if report.status=='cancelled': raise HTTPException(409,'This report is already cancelled.')
    deliveries=list(db.scalars(select(ReportDelivery).where(ReportDelivery.report_id==report.id)))
    if any(d.status in {'processing','accepted','delivered','unknown','bounced','complained'} for d in deliveries):
        raise HTTPException(409,'Delivery has started or may already be accepted; recall is not available.')
    started=select(ReportDelivery.id).where(ReportDelivery.report_id==report.id,
        ReportDelivery.status.in_(['processing','accepted','delivered','unknown','bounced','complained'])).exists()
    cancelled=db.execute(update(ManagementReport).where(ManagementReport.id==report.id,
        ManagementReport.version==req.expected_version,~started).values(status='cancelled',
        version=req.expected_version+1,updated_at=now()))
    if cancelled.rowcount!=1:
        db.rollback();raise HTTPException(409,'Delivery or report changed; refresh before cancellation.')
    db.refresh(report)
    db.execute(update(ReportDelivery).where(ReportDelivery.report_id==report.id,ReportDelivery.status.in_(['queued','blocked','failed','simulated'])).values(status='cancelled',updated_at=now()))
    emit(db,report,user,'cancelled',req.reason);audit(db,user,'management_report_cancelled',report.id);db.commit();return report


def acknowledge(db,user,report,req):
    if user.id not in report.recipient_ids: raise HTTPException(403,'Only a named recipient can acknowledge this report.')
    if report.status not in {'queued','processed'}: raise HTTPException(409,'This report has not been released to recipients.')
    if req.expected_version!=report.version: raise HTTPException(409,'Refresh the report before acknowledging it.')
    previous=db.scalar(select(ReportAcknowledgment).where(ReportAcknowledgment.report_id==report.id,ReportAcknowledgment.recipient_id==user.id))
    if previous: return previous
    acknowledgment=ReportAcknowledgment(org_id=user.org_id,report_id=report.id,recipient_id=user.id,note=req.note)
    db.add(acknowledgment);emit(db,report,user,'acknowledged','Recipient acknowledged receipt; no action completion or outcome inferred.')
    audit(db,user,'management_report_acknowledged',report.id,{'does_not_prove_implementation':True})
    try:db.commit()
    except IntegrityError:
        db.rollback();return db.scalar(select(ReportAcknowledgment).where(ReportAcknowledgment.report_id==report.id,ReportAcknowledgment.recipient_id==user.id))
    return acknowledgment


def link_for(report,recipient_id,settings=None):
    settings=settings or load_email_settings();expires=utcnow()+timedelta(hours=getattr(settings,'report_link_hours',168))
    token=jwt.encode({'iss':'actionloop-report-links','aud':'actionloop-report-context','sub':recipient_id,
        'rid':report.id,'org':report.org_id,'sha':report.snapshot_hash,'exp':expires,'iat':utcnow()},C.JWT_SECRET,algorithm='HS256')
    return settings.app_base_url.rstrip('/')+'/?'+urlencode({'report_id':report.id,'report_token':token})


def resolve_link(db,user,token):
    try:
        claim=jwt.decode(token,C.JWT_SECRET,algorithms=['HS256'],issuer='actionloop-report-links',audience='actionloop-report-context',
            options={'require':['sub','rid','org','sha','exp','iat']})
    except jwt.PyJWTError: raise HTTPException(410,'This report link is invalid or expired. Open your authorized reports from the dashboard.')
    if claim['sub']!=user.id or claim['org']!=user.org_id: raise HTTPException(403,'Sign in as the named report recipient.')
    report=load_report(db,user,claim['rid'])
    if claim['sha']!=report.snapshot_hash or report.status not in {'queued','processed'}: raise HTTPException(410,'This report link no longer matches a released report.')
    return {'report_id':report.id,'requires_authenticated_acknowledgment':True}


def number(value):
    return 'Not available' if value is None else f'{value:,.2f}' if isinstance(value,(int,float)) else str(value)


def render_report(report,link=None):
    s=report.snapshot;lines=[report.subject,'',f"{s['organization']} | Reporting period: {s['period']}",
        f"Data classification: {s['classification']}",f"Evidence captured: {s['generated_at']}",'',NOTICE,'','KEY METRICS']
    for k in s['kpis']:
        lines.append(f"{k['label']}: {number(k['value'])} {k['unit']} | Previous: {number(k['previous'])} | Change: {number(k['change'])}")
        lines.append(f"  Denominator: {k['denominator']} ({number(k.get('denominator_value'))}); period: {k['period']}.")
    if s.get('growth',{}).get('measures'):
        lines+=['','GROWTH & DEVELOPMENT MEASURES']
        for entry in s['growth']['measures']:
            measure=entry['measure'];current=entry['current']
            lines.append(f"{measure.get('label',measure.get('name',measure.get('id')))}: {number(current['value'])} {current['unit']} | Change: {number(entry.get('change'))}")
            lines.append(f"  Window: {current.get('start_date') or current['period']} to {current.get('end_date') or current['period']}; valid responses: {current['valid_n']}; released teams: {current['released_teams']}.")
            lines.append(f"  Instrument/definition: {measure.get('instrument_label',measure.get('instrument_id',measure.get('definition_id','legacy custom dimension')))}; version: {measure.get('definition_version',measure.get('version','1'))}. Native units are retained.")
            lines.append('  Provenance: '+str(entry.get('provenance_hash')))
        lines.append(s['growth']['notice'])
    if s.get('growth',{}).get('unavailable_measures'):
        lines+=['','GROWTH MEASUREMENTS STILL NEEDED']
        for entry in s['growth']['unavailable_measures']:
            lines.append(f"{entry['label']}: {entry['status']}. {entry['reason']}")
        lines.append('Unavailable values are not zero and do not establish that growth failed or improved.')
    lines+=['','PRIORITIES FOR MANAGEMENT REVIEW']
    for team in s['teams'][:5]:
        lines.append(f"{team['team']}: engagement {number(team['engagement'])}; change {number(team['delta'])} points; absence {number(team['absence_rate'])}%; survey coverage {number(team['participation'])}%.")
        if team.get('weakest_dimensions'):
            lines.append('  Review dimensions: '+', '.join(f"{d['name']} ({number(d['score'])})" for d in team['weakest_dimensions'])+'.')
        if team.get('warning'):lines.append('  '+team['warning'])
    lines+=['','PRACTICAL NEXT STEPS','Review evidence and workload context with the team. Agree an owner, deadline, baseline and follow-up. Proposed interventions require their separate approval workflow.']
    if s.get('feedback'):
        lines+=['','AGGREGATED TEAM VOICE',s['feedback_method']]
        lines += [f"{t['theme']}: {t['mentions']} of {t['denominator']} eligible comments ({number(t['prevalence'])}%)." for t in s['feedback'][:5]]
    if report.manager_note: lines+=['','MANAGER / REPORT AUTHOR NOTE',report.manager_note]
    lines+=['','RECORDED ACTIONS']
    for iv in s['interventions'][:30]:
        done=sum(t['done'] for t in iv['tasks'])
        lines.append(f"{iv['title']} | {iv['status']} | Owner: {iv['owner']} | Due: {iv['end_date']} | Recorded tasks complete: {done}/{len(iv['tasks'])}")
        lines.append(f"  Implementation fidelity: {number(iv['fidelity'])}; completion evidence recorded: {'yes' if iv['has_completion_evidence'] else 'no'}.")
        lines.append(f"  Planned total cost: {number(sum(v for v in iv['costs'].values() if isinstance(v,(int,float))))}. {iv['cost_basis']}")
    if not s['interventions']:lines.append('No intervention records in this released scope. No execution or improvement is claimed.')
    lines+=['','OUTCOME EVIDENCE']
    for evaluation in s['evaluations'][:20]:
        result=evaluation['result']
        lines.append(f"{evaluation['title']} | {evaluation['method']} | {evaluation['outcome']} | Recorded result: {result.get('status','unknown')}")
        for key in ['baseline','followup','observed_change','treated_baseline','treated_followup','treated_change','control_change',
                    'comparison_baseline','comparison_followup','estimated_incremental_effect','confidence_interval','ci_low','ci_high','difference_in_differences','estimate']:
            if key in result:lines.append(f"  {key.replace('_',' ')}: {number(result[key])}")
        if result.get('measure'):
            measure=result['measure']
            lines.append(f"  Selected measure: {measure.get('label',measure.get('id'))}; units: {measure.get('unit',result.get('unit'))}; definition: {measure.get('definition_version',measure.get('version'))}.")
        if result.get('target_assessment'):
            lines.append('  Prespecified target assessment: '+json.dumps(result['target_assessment'],sort_keys=True))
        if result.get('coverage'):lines.append('  Coverage: '+json.dumps(result['coverage'],sort_keys=True))
        lines += ['  '+str(l) for l in result.get('limitations',[])[:4]]
    if not s['evaluations']: lines.append('No authorized evaluation is available. Follow-up data or an evaluation is still required.')
    if s['lessons']:
        lines+=['','REVIEWED LESSONS']
        for lesson in s['lessons'][:8]:
            lines.append(f"{lesson.get('category','outcome')} | Source: {lesson.get('source_status','calculated')} | {lesson['text']}")
            if lesson.get('next_action'):lines.append('Next operational action: '+lesson['next_action'])
    lines+=['','EVIDENCE REFERENCES']+s['evidence_ids']+['','WHAT TO DO NEXT',
        'Open the authenticated dashboard to acknowledge this report, review proposed actions, record progress, and inspect evaluation assumptions. Opening an email or link does not approve or complete anything.']
    if link:lines+=['',link]
    lines+=['','LIMITATIONS']+s['limitations']
    text='\n'.join(lines)
    html='<html><body style="margin:0;background:#f2f6fa;font-family:Arial,sans-serif;color:#183149"><main style="max-width:720px;margin:24px auto;background:white;padding:28px;border:1px solid #dde6ed;border-radius:12px"><h1 style="font-size:22px;color:#087e83">ActionLoop AI</h1><h2 style="font-size:17px">Management Action &amp; Impact Summary</h2>'
    for line in lines:
        if link and line==link:
            html+='<p><a style="display:inline-block;background:#087e83;color:white;padding:12px 18px;text-decoration:none;border-radius:6px" href="'+escape(link,quote=True)+'">Open report securely</a></p>'
        elif not line: html+='<div style="height:10px"></div>'
        elif line.isupper() and len(line)<80:html+='<h3 style="color:#087e83;font-size:14px">'+escape(line)+'</h3>'
        else:html+='<p style="font-size:13px;line-height:1.5;margin:6px 0;white-space:pre-wrap">'+escape(line)+'</p>'
    html+='</main></body></html>'
    return {'subject':report.subject,'text':text,'html':html}


def summary(db,report):
    result={k:v for k,v in serialize(report).items() if k not in {'snapshot','recipient_addresses','request_hash','idempotency_key','approved_hash'}}
    result['acknowledged_count']=db.scalar(select(func.count()).select_from(ReportAcknowledgment).where(ReportAcknowledgment.report_id==report.id))
    return result


def detail(db,user,report):
    deliveries=list(db.scalars(select(ReportDelivery).where(ReportDelivery.org_id==user.org_id,ReportDelivery.report_id==report.id).order_by(ReportDelivery.created_at)))
    events=list(db.scalars(select(ReportEvent).where(ReportEvent.org_id==user.org_id,ReportEvent.report_id==report.id).order_by(ReportEvent.created_at,ReportEvent.id)))
    acks=list(db.scalars(select(ReportAcknowledgment).where(ReportAcknowledgment.org_id==user.org_id,ReportAcknowledgment.report_id==report.id)))
    people={u.id:u for u in db.scalars(select(User).where(User.org_id==user.org_id,User.id.in_(report.recipient_ids)))}
    can=can_coordinate(user,report)
    return {'report':summary(db,report),'snapshot':report.snapshot,'preview':render_report(report),
        'deliveries':[{**serialize(d),'recipient_name':people[d.recipient_id].name if d.recipient_id in people else 'Unavailable'} for d in deliveries],
        'events':[{'id':e.id,'type':e.type,'at':e.created_at,'note':e.note,'actor_id':e.actor_id} for e in events],
        'acknowledgments':[serialize(a) for a in acks],
        'recipients':[{'id':p.id,'name':p.name,'email':report.recipient_addresses.get(p.id),'role':p.role} for p in people.values()],
        'permissions':{'edit':can and user.role in WRITERS and report.status in {'draft','approved'},
            'approve':user.role in REVIEWERS and user.id!=report.author_id and report.status=='draft',
            'queue':can and report.status=='approved','retry':can and report.status!='cancelled',
            'cancel':can and report.status!='cancelled' and not any(d.status in {'processing','accepted','delivered','unknown','bounced','complained'} for d in deliveries),
            'acknowledge':user.id in report.recipient_ids and report.status in {'queued','processed'} and not any(a.recipient_id==user.id for a in acks)},
        'links':{'intervention_id':report.intervention_id},'notice':NOTICE}


def scoped_reports(db,user,ctx=None):
    allowed=set(scope(db,user));selected=set(authorized_ids(db,user,ctx)) if ctx else allowed
    # A report may include comparator evidence outside its displayed target. All
    # source teams must be visible even when a narrower list filter is selected.
    reports=db.scalars(select(ManagementReport).where(ManagementReport.org_id==user.org_id).order_by(ManagementReport.created_at.desc()))
    return [r for r in reports if set(r.team_ids).issubset(allowed) and set(r.context['team_ids']).intersection(selected) and (not ctx or r.period==ctx.period)]


def overview(db,user,ctx):
    ids=authorized_ids(db,user,ctx);reports=scoped_reports(db,user,ctx);rids=[r.id for r in reports]
    deliveries=list(db.scalars(select(ReportDelivery).where(ReportDelivery.org_id==user.org_id,ReportDelivery.report_id.in_(rids))))
    communication={k:sum(d.status==k for d in deliveries) for k in ['queued','accepted','delivered','failed','simulated','unknown','blocked','bounced','complained']}
    communication.update(reports=len(reports),drafts=sum(r.status=='draft' for r in reports),approved=sum(r.status=='approved' for r in reports),
        acknowledged=db.scalar(select(func.count()).select_from(ReportAcknowledgment).where(ReportAcknowledgment.org_id==user.org_id,ReportAcknowledgment.report_id.in_(rids))) or 0)
    ivs=list(db.scalars(select(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(ids))))
    tasks=list(db.scalars(select(Task).where(Task.org_id==user.org_id,Task.intervention_id.in_([i.id for i in ivs]))))
    active_ids={i.id for i in ivs if i.status in {'approved','active'}}
    completed=sum(i.status in {'completed','evaluated','closed'} for i in ivs);den=sum(i.status in {'approved','active','completed','evaluated','closed'} for i in ivs)
    action_data={'total':len(ivs),'active':sum(i.status=='active' for i in ivs),'completed':completed,
        'overdue_tasks':sum(not t.done and t.due_date<date.today().isoformat() and t.intervention_id in active_ids for t in tasks),
        'task_count':len(tasks),'tasks_completed':sum(t.done for t in tasks),'completion_rate':round(100*completed/den,1) if den else None}
    allowed=set(scope(db,user));lookup={i.id:i for i in ivs};count=0;calculated=0;inconclusive=0;growth_count=0
    for evaluation in db.scalars(select(Evaluation).where(Evaluation.org_id==user.org_id,Evaluation.intervention_id.in_(lookup))):
        try:authorized_evaluation(db,user,evaluation.id)
        except HTTPException as error:
            if error.status_code in (403,404,409):continue
            raise
        if evaluation_scope(lookup[evaluation.intervention_id],evaluation).issubset(allowed):
            count+=1
            calculated+=evaluation.result.get('status')=='calculated'
            inconclusive+=evaluation.result.get('status')=='inconclusive'
            growth_count+=evaluation.outcome in ('custom_growth_development','registered_growth')
    return {'communication':communication,'actions':action_data,'outcomes':{'evaluations':count,'calculated':calculated,'inconclusive':inconclusive,'growth_evaluations':growth_count,'causal_claims':0,'notice':'Calculated and inconclusive evaluations remain separate. Communication and completion do not establish impact.'},
        'pending_decisions':sum(r.status=='draft' for r in reports),'report_count':len(reports),'notice':NOTICE,
        'workflow_as_of':now(),'metric_time_basis':'Business KPIs use the reporting quarter; workflow counts are current records.'}
