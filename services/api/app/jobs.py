"""One idempotent job service for local execution and Celery workers."""
from __future__ import annotations
import hashlib, json, time
from datetime import datetime, timezone, timedelta
from sqlalchemy import select, update, delete
from sqlalchemy.exc import IntegrityError
from .config import REDIS_URL, DATA
from .db import SessionLocal
from .models import Job, User, Organization, Session, LoginAttempt, Conversation, Notification, Intervention
from .analytics import dashboard
from .schemas import Context
from .security import audit,scope

try:
    from celery import Celery
    celery_app=Celery('actionloop',broker=REDIS_URL or 'redis://redis:6379/0',backend=REDIS_URL or 'redis://redis:6379/0')
    celery_app.conf.update(task_serializer='json',accept_content=['json'],result_serializer='json',timezone='UTC',enable_utc=True,
        task_acks_late=True,worker_prefetch_multiplier=1,broker_connection_retry_on_startup=True,
        beat_schedule={'daily-housekeeping':{'task':'actionloop.housekeeping','schedule':3600.},
            'management-reporting':{'task':'actionloop.management_reporting','schedule':30.}})
except ImportError:celery_app=None


def create_report_job(db,user,period):
    # Each scoped day-period report is an immutable artifact, not a shared result cache.
    key=f'report:{user.org_id}:{user.id}:{period}:{datetime.now(timezone.utc).date()}'
    existing=db.scalar(select(Job).where(Job.idempotency_key==key))
    if existing:
        started=existing.result.get('started_at',0)
        if existing.status=='failed' or 'team_ids' not in existing.result or (existing.status=='running' and time.time()-started>600):
            existing.status='pending';db.commit()
        return existing
    j=Job(org_id=user.org_id,kind='analytical_report',status='pending',result={'user_id':user.id,'period':period},idempotency_key=key)
    db.add(j)
    try:db.commit()
    except IntegrityError:
        db.rollback();return db.scalar(select(Job).where(Job.idempotency_key==key))
    return j

def execute_report(jid):
    with SessionLocal() as db:
        j=db.get(Job,jid)
        if not j or j.status=='completed':return
        acquired=db.execute(update(Job).where(Job.id==jid,Job.status.in_(['pending','failed'])).values(status='running'))
        if acquired.rowcount!=1:db.rollback();return
        db.commit()
        try:
            db.refresh(j);j.result={**j.result,'started_at':time.time()};db.commit();u=db.get(User,j.result['user_id'])
            if not u or not u.active:raise ValueError('Report owner is no longer authorized.')
            report=dashboard(db,u,Context(period=j.result['period']));j.result={**j.result,'team_ids':scope(db,u)}
            directory=DATA/'reports';directory.mkdir(exist_ok=True);content=json.dumps(report,indent=2)
            path=directory/(jid+'.json');temporary=directory/(jid+'.tmp');temporary.write_text(content);temporary.replace(path)
            j.status='completed';j.result={**j.result,'sha256':hashlib.sha256(content.encode()).hexdigest(),'artifact':path.name}
            audit(db,u,'report_job_completed',jid);db.commit()
        except Exception:
            db.rollback();j=db.get(Job,jid);j.status='failed';j.result={**j.result,'error':'Report processing failed; inspect local service logs without sensitive payloads.'};db.commit();raise

def housekeeping():
    cutoff=(datetime.now(timezone.utc)-timedelta(days=30)).isoformat()
    with SessionLocal() as db:
        db.execute(delete(Session).where(Session.expires<time.time()-86400))
        db.execute(delete(LoginAttempt).where(LoginAttempt.timestamp<time.time()-900))
        db.execute(delete(Conversation).where(Conversation.created_at<cutoff))
        # A crashed worker's ten-minute lease is recovered by repeating the authorized report request.
        db.commit()

if celery_app:
    @celery_app.task(name='actionloop.refresh_report',autoretry_for=(Exception,),retry_backoff=True,retry_kwargs={'max_retries':3})
    def report_task(jid):execute_report(jid)
    @celery_app.task(name='actionloop.housekeeping')
    def maintenance_task():housekeeping()
    @celery_app.task(name='actionloop.management_reporting')
    def management_reporting_task():
        from .reporting_jobs import process_reporting_tick
        return process_reporting_tick()
