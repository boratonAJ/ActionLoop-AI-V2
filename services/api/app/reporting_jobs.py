"""Durable, duplicate-conscious email outbox and report-draft scheduler.

Native mode and Celery use the same functions. No in-memory success flag or
provider timeout is interpreted as proof of delivery, action or impact.
"""
from __future__ import annotations
import calendar
import hashlib
import json
import logging
from datetime import datetime, timezone, timedelta, date
from uuid import uuid5, NAMESPACE_URL
from zoneinfo import ZoneInfo
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from fastapi import HTTPException
from .db import SessionLocal
from .models import User, Audit, Intervention, Task, Evaluation, Observation, now
from .reporting_models import (ManagementReport, ReportDelivery, ReportEvent,
                              ReportingSchedule, ReportingScheduleRun)
from .reporting_schemas import ReportCreate
from .schemas import Context
from . import reporting_service as service
from .email_settings import load_email_settings
from . import email_delivery
from .analytics import dashboard

logger=logging.getLogger(__name__)
TERMINAL_RECEIPTS={'delivered','bounced','complained'}


def refresh_report_status(db,rid):
    report=db.get(ManagementReport,rid)
    if not report or report.status!='queued':return
    pending=db.scalar(select(func.count()).select_from(ReportDelivery).where(ReportDelivery.report_id==rid,ReportDelivery.status.in_(['queued','processing'])))
    if not pending:report.status='processed';report.updated_at=now()


def process_delivery(delivery_id,settings=None):
    settings=settings or load_email_settings()
    with SessionLocal() as db:
        delivery=db.get(ReportDelivery,delivery_id)
        if not delivery:return 'missing'
        # One atomic claim across threads, processes, native workers and Celery.
        live_report=select(ManagementReport.id).where(ManagementReport.id==ReportDelivery.report_id,ManagementReport.status=='queued').exists()
        claimed=db.execute(update(ReportDelivery).where(ReportDelivery.id==delivery_id,ReportDelivery.status=='queued',
            ReportDelivery.next_attempt_at<=now(),live_report).values(status='processing',claimed_at=now(),attempts=ReportDelivery.attempts+1,updated_at=now()))
        if claimed.rowcount!=1:db.rollback();return 'skipped'
        db.commit();db.refresh(delivery);report=db.get(ManagementReport,delivery.report_id)
        try:
            if not report or report.status!='queued':raise HTTPException(409,'Report is no longer queued.')
            service.validate_dispatch(db,report)
            recipient=db.get(User,delivery.recipient_id)
            if recipient.email!=delivery.recipient_email:raise HTTPException(409,'Reviewed recipient changed.')
            link=service.link_for(report,recipient.id,settings)
            content=service.render_report(report,link)
        except HTTPException:
            delivery.status='blocked';delivery.last_error_code='authorization_or_review_changed';delivery.updated_at=now()
            service.emit(db,report,'report-worker','delivery_blocked','Current authorization, recipient or reviewed-content checks failed.',delivery)
            refresh_report_status(db,report.id);db.commit();return 'blocked'
        # The claim is committed BEFORE network I/O. Any crash is conservatively unknown.
        service.emit(db,report,'report-worker','delivery_attempt','Provider attempt started; this does not indicate receipt.',delivery)
        db.commit()
        try:
            result=email_delivery.send_email(email_delivery.EmailMessage(id=delivery.id,to=delivery.recipient_email,
                subject=content['subject'],text=content['text'],html=content['html'],report_id=report.id),settings,provider=delivery.provider)
        except Exception:
            logger.error('Unexpected email adapter failure; delivery id=%s',delivery.id)
            result=email_delivery.DeliveryResult('unknown',delivery.provider,code='provider_acceptance_unknown')
        # Signed webhook receipts may arrive before the send request returns.
        db.refresh(delivery)
        if result.status=='accepted':delivery.accepted_at=now()
        if result.provider_message_id and not delivery.provider_message_id:delivery.provider_message_id=result.provider_message_id
        if delivery.status not in TERMINAL_RECEIPTS:
            delivery.status=result.status
            delivery.provider_message_id=result.provider_message_id or delivery.provider_message_id
            delivery.last_error_code=result.code or None
            if result.status=='failed' and result.retryable and delivery.attempts<settings.max_attempts:
                delivery.status='queued';delivery.next_attempt_at=service.iso(service.utcnow()+timedelta(seconds=min(3600,30*2**(delivery.attempts-1))))
            delivery.updated_at=now()
        service.emit(db,report,'report-worker','delivery_'+result.status,result.code,delivery)
        refresh_report_status(db,report.id);db.commit();return delivery.status


def recover_abandoned_claims():
    cutoff=service.iso(service.utcnow()-timedelta(minutes=5))
    with SessionLocal() as db:
        for delivery in db.scalars(select(ReportDelivery).where(ReportDelivery.status=='processing',ReportDelivery.claimed_at<cutoff)):
            report=db.get(ManagementReport,delivery.report_id)
            delivery.status='unknown';delivery.last_error_code='worker_interrupted_acceptance_unknown';delivery.updated_at=now()
            service.emit(db,report,'report-worker','delivery_unknown','Worker interrupted; no automatic resend or failover.',delivery)
            refresh_report_status(db,report.id)
        db.commit()


def record_receipt(provider,delivery_id,event_type,event_id,message_id=None,recipient=None):
    """Caller must have authenticated the provider payload before this function."""
    if event_type not in {'delivered','bounced','complained','processed','deferred','dropped'}:return False
    if not isinstance(event_id,str) or not event_id or len(event_id)>200:return False
    if not isinstance(message_id,str) or not message_id or len(message_id)>512:return False
    with SessionLocal() as db:
        if db.scalar(select(ReportEvent.id).where(ReportEvent.provider==provider,ReportEvent.external_id==event_id)):return True
        delivery=db.get(ReportDelivery,delivery_id)
        if not delivery or delivery.provider!=provider or delivery.attempts<1 or delivery.status in {'cancelled','simulated'}:return False
        if recipient and recipient.lower()!=delivery.recipient_email.lower():return False
        # The opaque delivery tag is corroborated by the provider's message ID.
        # SendGrid appends a delivery-specific suffix to its Mail Send response ID.
        if delivery.provider_message_id:
            if not isinstance(message_id,str) or not message_id:return False
            if provider=='ses' and delivery.provider_message_id!=message_id:return False
            if provider=='sendgrid' and not (message_id==delivery.provider_message_id or message_id.startswith(delivery.provider_message_id+'.')):return False
        report=db.get(ManagementReport,delivery.report_id)
        if not delivery.provider_message_id:delivery.provider_message_id=message_id
        if event_type in {'bounced','complained','dropped'} and delivery.status!='complained':
            delivery.status='bounced' if event_type in {'bounced','dropped'} else 'complained'
        elif event_type=='delivered' and delivery.status not in {'bounced','complained'}:
            delivery.status='delivered';delivery.delivered_at=now()
        # An open, click, deferred or processed event never acknowledges a report.
        delivery.updated_at=now()
        service.emit(db,report,'verified-provider','provider_'+event_type,
            'Authenticated provider event; not evidence of human action or attributable impact.',delivery,provider,event_id)
        refresh_report_status(db,report.id)
        try:db.commit()
        except IntegrityError:db.rollback()  # duplicate retry raced another worker
        return True


def consume_ses_events(settings):
    if not settings.live_enabled or not settings.ses_event_queue_url:return 0
    client=None;count=0
    try:
        client=email_delivery.build_aws_client('sqs',settings)
        received=client.receive_message(QueueUrl=settings.ses_event_queue_url,MaxNumberOfMessages=10,WaitTimeSeconds=0,VisibilityTimeout=60)
        for message in received.get('Messages',[]):
            raw=message.get('Body','')
            if len(raw)>262144:continue
            try:
                payload=json.loads(raw)
                if not isinstance(payload,dict):continue
                if 'Message' in payload:
                    if not settings.ses_event_topic_arn or payload.get('TopicArn')!=settings.ses_event_topic_arn or payload.get('Type')!='Notification':continue
                    if not isinstance(payload['Message'],str):continue
                    payload=json.loads(payload['Message'])
                if not isinstance(payload,dict):continue
                mail=payload.get('mail',{})
                if not isinstance(mail,dict):continue
                tags=mail.get('tags',{})
                if not isinstance(tags,dict):continue
                destinations=mail.get('destination')
                if not isinstance(destinations,list) or len(destinations)!=1 or not isinstance(destinations[0],str):continue
                if not isinstance(mail.get('messageId'),str) or not mail['messageId']:continue
                value=tags.get('actionloop_delivery_id',[])
                did=value[0] if isinstance(value,list) and value else None
                if not isinstance(did,str):continue
                kind={'Delivery':'delivered','Bounce':'bounced','Complaint':'complained','Reject':'dropped','Rendering Failure':'dropped','Send':'processed','DeliveryDelay':'deferred'}.get(payload.get('eventType') or payload.get('notificationType'))
                if not kind:continue
                external=hashlib.sha256(raw.encode()).hexdigest()
                # Queue is authenticated using IAM; restrict its publisher policy to the configured SES/SNS path.
                if record_receipt('ses',did,kind,external,mail.get('messageId'),destinations[0]):
                    client.delete_message(QueueUrl=settings.ses_event_queue_url,ReceiptHandle=message['ReceiptHandle']);count+=1
            except (ValueError,TypeError,KeyError):
                continue  # unknown messages remain for the operator/dead-letter queue
    except Exception:
        logger.warning('SES event queue unavailable; no delivery claims changed.')
    finally:
        if client is not None:
            try:client.close()
            except Exception:pass
    return count


def next_calendar_run(previous,cadence,tz):
    local=datetime.fromisoformat(previous).astimezone(ZoneInfo(tz))
    if cadence=='weekly':target=local+timedelta(days=7)
    else:
        month=local.month+(1 if cadence=='monthly' else 3);year=local.year+(month-1)//12;month=(month-1)%12+1
        target=local.replace(year=year,month=month,day=min(local.day,calendar.monthrange(year,month)[1]))
    # Roundtrip normalizes a wall time that falls in a spring DST gap.
    return target.astimezone(timezone.utc).isoformat()


def schedule_occurrences(db,schedule,user):
    if schedule.cadence!='event':return [(schedule.next_run_at,None)]
    ids=schedule.team_ids
    already=set(db.scalars(select(ReportingScheduleRun.occurrence_key).where(ReportingScheduleRun.schedule_id==schedule.id)))
    if schedule.trigger=='attention':
        context=Context(**schedule.context);raw=dashboard(db,user,context)
        matches=[t for t in raw.get('teams',[]) if (t.get('score') or 0)>=35 and (t.get('delta') or 0)<=-5]
        if not matches:return []
        signature=service.digest([(t['team_id'],t['engagement'],t['delta']) for t in matches])[:20]
        return [(f'attention:{context.period}:{signature}',None)]
    if schedule.trigger=='overdue':
        today=service.utcnow().astimezone(ZoneInfo(schedule.timezone)).date().isoformat()
        overdue=db.scalars(select(Task).join(Intervention,Task.intervention_id==Intervention.id).where(Task.org_id==schedule.org_id,
            Intervention.team_id.in_(ids),Intervention.status.in_(['approved','active']),Task.done==False,Task.due_date<today).order_by(Task.due_date,Task.id))
        return [(f'overdue:{today}:{task.id}',task.intervention_id) for task in overdue if f'overdue:{today}:{task.id}' not in already][:10]
    action='intervention_transition' if schedule.trigger=='intervention_approved' else 'evaluation_calculated'
    handled=select(ReportingScheduleRun.id).where(ReportingScheduleRun.schedule_id==schedule.id,ReportingScheduleRun.occurrence_key==Audit.id).exists()
    events=db.scalars(select(Audit).where(Audit.org_id==schedule.org_id,Audit.action==action,Audit.created_at>=schedule.created_at,~handled).order_by(Audit.created_at.desc()).limit(100))
    result=[]
    for event in events:
        if action=='intervention_transition' and event.details.get('to')!='approved':continue
        iid=event.entity_id if action=='intervention_transition' else event.details.get('intervention_id')
        iv=db.get(Intervention,iid) if iid else None
        if iv and iv.team_id in ids and (not schedule.intervention_id or iv.id==schedule.intervention_id):result.append((event.id,iv.id))
    return result[:10]


def process_schedule(sid):
    with SessionLocal() as db:
        schedule=db.get(ReportingSchedule,sid)
        if not schedule or not schedule.active or schedule.next_run_at>now():return 0
        expected=schedule.next_run_at
        next_at=service.iso(service.utcnow()+timedelta(minutes=1)) if schedule.cadence=='event' else next_calendar_run(expected,schedule.cadence,schedule.timezone)
        # Skip missed historical intervals rather than emitting a catch-up email burst.
        while next_at<=now(): next_at=next_calendar_run(next_at,schedule.cadence,schedule.timezone)
        claimed=db.execute(update(ReportingSchedule).where(ReportingSchedule.id==sid,ReportingSchedule.active==True,
            ReportingSchedule.next_run_at==expected,ReportingSchedule.version==schedule.version).values(next_run_at=next_at))
        if claimed.rowcount!=1:db.rollback();return 0
        user=db.get(User,schedule.owner_id)
        if not service.permitted(db,user,schedule.org_id,schedule.team_ids) or user.role not in service.WRITERS:
            schedule.active=False;schedule.last_error_code='owner_authorization_changed';db.commit();return 0
        count=0
        try:
            service.validate_recipients(db,user,schedule.recipient_ids,schedule.team_ids)
            if schedule.period_strategy=='latest':
                latest=db.scalar(select(func.max(Observation.period)).where(Observation.org_id==schedule.org_id,
                    Observation.team_id.in_(schedule.team_ids)))
                if latest:schedule.context={**schedule.context,'period':latest}
            # Date was advanced with the atomic claim. The original occurrence stays the dedupe key.
            occurrences=[(expected,None)] if schedule.cadence!='event' else schedule_occurrences(db,schedule,user)
            for occurrence,iid in occurrences:
                if db.scalar(select(ReportingScheduleRun.id).where(ReportingScheduleRun.schedule_id==sid,ReportingScheduleRun.occurrence_key==occurrence)):continue
                req=ReportCreate(kind='outcome' if schedule.trigger=='evaluation_completed' else schedule.kind,
                    context=Context(**{**schedule.context,'team_ids':schedule.team_ids}),recipient_ids=schedule.recipient_ids,
                    intervention_id=iid or schedule.intervention_id,
                    manager_note=f'Automatically prepared draft: {schedule.name}. Review before any email release.',
                    idempotency_key=uuid5(NAMESPACE_URL,'actionloop-report:'+sid+':'+occurrence))
                report=service.create_report(db,user,req,commit=False)
                db.add(ReportingScheduleRun(org_id=schedule.org_id,schedule_id=sid,occurrence_key=occurrence,report_id=report.id))
                service.emit(db,report,'report-scheduler','scheduled_draft_created','Fresh independent review is required; no automatic approval or delivery.')
                count+=1
            schedule.last_error_code=None;db.commit();return count
        except HTTPException:
            db.rollback();schedule=db.get(ReportingSchedule,sid)
            schedule.last_error_code='scope_recipient_or_evidence_unavailable';schedule.next_run_at=next_at;db.commit();return 0
        except IntegrityError:
            db.rollback();return 0


def process_reporting_tick():
    settings=load_email_settings()
    if not settings.worker_enabled:return {'drafts':0,'deliveries':0,'receipts':0,'disabled':True}
    recover_abandoned_claims()
    with SessionLocal() as db:
        sids=list(db.scalars(select(ReportingSchedule.id).where(ReportingSchedule.active==True,ReportingSchedule.next_run_at<=now()).limit(30)))
    draft_count=sum(process_schedule(sid) for sid in sids)
    with SessionLocal() as db:
        dids=list(db.scalars(select(ReportDelivery.id).where(ReportDelivery.status=='queued',ReportDelivery.next_attempt_at<=now()).order_by(ReportDelivery.next_attempt_at).limit(20)))
    results=[process_delivery(did,settings) for did in dids]
    receipts=consume_ses_events(settings)
    return {'drafts':draft_count,'deliveries':sum(r!='skipped' for r in results),'receipts':receipts}
