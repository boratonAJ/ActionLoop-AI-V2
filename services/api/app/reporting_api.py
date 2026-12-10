"""Authenticated reporting API; provider callbacks never grant user access."""
from __future__ import annotations
import json
from datetime import timedelta
from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from .db import get_db
from .schemas import Context
from .security import current_user, require_role, scope, audit, ADMINS
from .models import User, now
from .reporting_models import ManagementReport, ReportDelivery, ReportingSchedule
from .reporting_schemas import (ReportCreate, ReportEdit, ReportCommand, QueueReport,
    AcknowledgeReport, ScheduleCreate, ScheduleUpdate, RetryDelivery)
from . import reporting_service as service
from . import email_delivery
from .email_settings import public_email_status, load_email_settings, EmailConfigurationError
from .analytics import authorized_ids
from .workflows import serialize

router=APIRouter(prefix='/api/v1/reporting',tags=['Management reporting and accountability'])
U=Annotated[User,Depends(current_user)]
D=Annotated[Session,Depends(get_db)]


def context_query(period:str='2026-Q3',team_ids:str='',department_id:str|None=None,unit_id:str|None=None):
    try:return Context(period=period,team_ids=[t for t in team_ids.split(',') if t],department_id=department_id,unit_id=unit_id)
    except ValueError:raise HTTPException(422,'Invalid report scope.') from None


@router.get('/status')
def status(user:U):
    require_role(user,service.READERS)
    return public_email_status()


@router.get('/recipients')
def recipients(user:U,db:D,context:Context=Depends(context_query)):
    require_role(user,service.READERS);teams=authorized_ids(db,user,context)
    return {'items':service.recipients_for(db,user,teams),'scope':{'team_ids':teams,'period':context.period}}


@router.get('/overview')
def overview(user:U,db:D,context:Context=Depends(context_query)):
    require_role(user,service.READERS);return service.overview(db,user,context)


@router.get('/reports')
def reports(user:U,db:D,context:Context=Depends(context_query),limit:int=Query(100,ge=1,le=250)):
    require_role(user,service.READERS)
    records=service.scoped_reports(db,user,context)
    return {'items':[service.summary(db,r) for r in records[:limit]],'count':len(records)}


@router.post('/reports',status_code=201)
def create(req:ReportCreate,user:U,db:D):
    report=service.create_report(db,user,req)
    return service.detail(db,user,report)


@router.get('/reports/{rid}')
def read(rid:str,user:U,db:D):
    return service.detail(db,user,service.load_report(db,user,rid))


@router.patch('/reports/{rid}')
def edit(rid:str,req:ReportEdit,user:U,db:D):
    report=service.edit_report(db,user,service.load_report(db,user,rid),req)
    return service.detail(db,user,report)


@router.post('/reports/{rid}/approve')
def approve(rid:str,req:ReportCommand,user:U,db:D):
    report=service.approve_report(db,user,service.load_report(db,user,rid),req)
    return service.detail(db,user,report)


@router.post('/reports/{rid}/queue')
def queue(rid:str,req:QueueReport,user:U,db:D):
    try:report=service.queue_report(db,user,service.load_report(db,user,rid),req)
    except EmailConfigurationError as error:raise HTTPException(503,str(error)) from None
    return service.detail(db,user,report)


@router.post('/reports/{rid}/cancel')
def cancel(rid:str,req:ReportCommand,user:U,db:D):
    return service.detail(db,user,service.cancel_report(db,user,service.load_report(db,user,rid),req))


@router.post('/reports/{rid}/acknowledge')
def acknowledge(rid:str,req:AcknowledgeReport,user:U,db:D):
    report=service.load_report(db,user,rid);service.acknowledge(db,user,report,req)
    return service.detail(db,user,report)


@router.post('/deliveries/{did}/retry')
def retry(did:str,req:RetryDelivery,user:U,db:D):
    delivery=db.get(ReportDelivery,did)
    if not delivery or delivery.org_id!=user.org_id:raise HTTPException(404,'Delivery not found.')
    report=service.load_report(db,user,delivery.report_id)
    if not service.can_coordinate(user,report):raise HTTPException(403,'An authorized report coordinator must select the retry.')
    if report.status=='cancelled' or delivery.status not in {'failed','blocked'}:
        raise HTTPException(409,'Only definitely failed or blocked attempts can be retried. Unknown acceptance requires provider investigation.')
    service.validate_dispatch(db,report)
    settings=load_email_settings();provider=req.provider or delivery.provider
    if provider!='console' and not settings.provider_ready(provider):
        raise HTTPException(409,'The chosen provider is not enabled and configured for live delivery.')
    service.change(db,report,req.expected_version,{'status':'queued'})
    result=db.execute(update(ReportDelivery).where(ReportDelivery.id==did,ReportDelivery.status.in_(['failed','blocked'])).values(
        status='queued',provider=provider,attempts=0,next_attempt_at=now(),last_error_code=None,claimed_at=None,updated_at=now()))
    if result.rowcount!=1:db.rollback();raise HTTPException(409,'Delivery status changed; refresh before retrying.')
    service.emit(db,report,user,'delivery_retry_authorized',req.reason,delivery)
    audit(db,user,'management_delivery_retry_authorized',did,{'provider':provider});db.commit()
    return service.detail(db,user,report)


@router.get('/link')
def link(user:U,db:D,token:str=Query(min_length=10,max_length=2500)):
    # Link token carries context only; current_user still requires a separate bearer/session.
    return service.resolve_link(db,user,token)


@router.get('/reports/{rid}/export')
def export(rid:str,user:U,db:D):
    report=service.load_report(db,user,rid)
    content={'report':service.summary(db,report),'snapshot':report.snapshot,'notice':service.NOTICE}
    audit(db,user,'management_report_exported',rid);db.commit()
    return Response(json.dumps(content,ensure_ascii=False,indent=2),media_type='application/json',
        headers={'Content-Disposition':f'attachment; filename="actionloop-report-{report.id}.json"'})


@router.get('/schedules')
def schedules(user:U,db:D):
    require_role(user,service.READERS);allowed=set(scope(db,user))
    rows=db.scalars(select(ReportingSchedule).where(ReportingSchedule.org_id==user.org_id).order_by(ReportingSchedule.created_at.desc()))
    return {'items':[serialize(s) for s in rows if set(s.team_ids).issubset(allowed) and (s.owner_id==user.id or user.role in ADMINS)]}


@router.post('/schedules',status_code=201)
def create_schedule(req:ScheduleCreate,user:U,db:D):
    require_role(user,service.WRITERS)
    if not service.utcnow()-timedelta(days=31)<=req.next_run_at<=service.utcnow()+timedelta(days=366):
        raise HTTPException(422,'Choose a first run no more than 31 days ago or one year ahead.')
    teams=authorized_ids(db,user,req.context)
    if not teams:raise HTTPException(422,'Select at least one authorized team.')
    service.validate_recipients(db,user,req.recipient_ids,teams)
    if req.intervention_id:
        from .models import Intervention
        iv=db.get(Intervention,req.intervention_id)
        if not iv or iv.org_id!=user.org_id or iv.team_id not in teams:raise HTTPException(404,'Intervention not found in the selected scope.')
    schedule=ReportingSchedule(org_id=user.org_id,name=req.name,owner_id=user.id,
        context={**req.context.model_dump(mode='json'),'team_ids':teams},team_ids=teams,recipient_ids=req.recipient_ids,
        kind=req.kind,period_strategy=req.period_strategy,intervention_id=req.intervention_id,cadence=req.cadence,timezone=req.timezone,
        trigger=req.trigger,next_run_at=service.iso(req.next_run_at),active=True,version=1)
    db.add(schedule);db.flush();audit(db,user,'reporting_schedule_created',schedule.id,{'cadence':req.cadence,'auto_send':False})
    db.commit();return serialize(schedule)


@router.patch('/schedules/{sid}')
def update_schedule(sid:str,req:ScheduleUpdate,user:U,db:D):
    require_role(user,service.WRITERS);schedule=db.get(ReportingSchedule,sid)
    if not schedule or schedule.org_id!=user.org_id:raise HTTPException(404,'Schedule not found.')
    if not service.permitted(db,user,schedule.org_id,schedule.team_ids) or (schedule.owner_id!=user.id and user.role not in ADMINS):
        raise HTTPException(403,'Only the authorized schedule owner or administrator may change it.')
    changed=db.execute(update(ReportingSchedule).where(ReportingSchedule.id==sid,ReportingSchedule.version==req.expected_version).values(active=req.active,version=req.expected_version+1))
    if changed.rowcount!=1:db.rollback();raise HTTPException(409,'Schedule changed; refresh and retry.')
    audit(db,user,'reporting_schedule_updated',sid,{'active':req.active});db.commit();db.refresh(schedule);return serialize(schedule)


@router.post('/webhooks/sendgrid',include_in_schema=True)
async def sendgrid_events(request:Request):
    body=bytearray()
    async for part in request.stream():
        body.extend(part)
        if len(body)>262144:raise HTTPException(413,'Webhook exceeds the permitted size.')
    raw=bytes(body)
    try:settings=load_email_settings()
    except EmailConfigurationError:raise HTTPException(503,'Webhook configuration unavailable.') from None
    if not settings.sendgrid_webhook_public_key:raise HTTPException(503,'Signed SendGrid events are not configured.')
    if not email_delivery.verify_sendgrid_webhook(raw,request.headers.get('X-Twilio-Email-Event-Webhook-Signature',''),
        request.headers.get('X-Twilio-Email-Event-Webhook-Timestamp',''),settings):
        raise HTTPException(401,'Webhook signature or timestamp invalid.')
    try:payload=json.loads(raw)
    except (ValueError,UnicodeError):raise HTTPException(422,'Invalid event payload.') from None
    if not isinstance(payload,list) or len(payload)>500:raise HTTPException(422,'Expected a bounded event list.')
    from .reporting_jobs import record_receipt
    recorded=0
    for event in payload:
        if not isinstance(event,dict):continue
        # Raw comments, bounce reasons and arbitrary provider metadata are not persisted.
        event_name=event.get('event')
        if not isinstance(event_name,str):continue
        kind={'delivered':'delivered','bounce':'bounced','dropped':'dropped','spamreport':'complained','processed':'processed','deferred':'deferred'}.get(event_name)
        did=event.get('actionloop_delivery_id');eid=event.get('sg_event_id');recipient=event.get('email');message_id=event.get('sg_message_id')
        if not kind or not isinstance(did,str) or len(did)>100 or not isinstance(eid,str) or not isinstance(recipient,str) or len(recipient)>254:continue
        if not isinstance(message_id,str) or not message_id or len(message_id)>512:continue
        if record_receipt('sendgrid',did,kind,eid,message_id,recipient):recorded+=1
    return {'recorded':recorded,'status':'verified'}
