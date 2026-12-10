"""Additive routes for sources, multi-team effects and finance reconciliation."""
from __future__ import annotations
from typing import Annotated
from datetime import date
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, func, text
from sqlalchemy.orm import Session
from . import config as C, connectors, experiments, finance_review
from .db import get_db,engine
from .models import User, Organization, Connector, ConnectorRun, Experiment, FinancialRecord, TenantProviderBudget, Observation, Chunk
from .schemas import ReviewIn
from .security import current_user,entity,scope,require_role,ADMINS,ANALYSTS,REVIEWERS
from .workflows import serialize
from .rag import embedding_metadata
from .provider import enabled, organization_enabled

router=APIRouter(prefix='/api/v1')
U=Annotated[User,Depends(current_user)]
D=Annotated[Session,Depends(get_db)]

def experiment_scope(db,user,obj):
    return experiments.authorized_source(db,user,obj)

def experiment_view(row):
    return {**serialize(row), **experiments.review_eligibility(row)}

def reviewed_calculated_experiment(db, user, experiment_id):
    row = experiment_scope(db, user, entity(db, Experiment, experiment_id, user))
    if row.result.get('status') == 'inconclusive':
        raise HTTPException(409, 'An inconclusive evaluation cannot support a benefit ledger or positive financial interpretation.')
    if row.protocol.get('growth_protocol_id') and not row.result.get('confidence_interval_95'):
        raise HTTPException(409, 'A growth comparison without an estimable team-level uncertainty interval cannot support a benefit ledger.')
    return row

@router.get('/deployment/status')
def status(user:U,db:D):
    require_role(user,ADMINS)
    org=db.get(Organization,user.org_id)
    configured=enabled()
    budget=db.scalar(select(TenantProviderBudget).where(TenantProviderBudget.org_id==user.org_id,TenantProviderBudget.day==date.today().isoformat()))
    try: meta=embedding_metadata();error=None
    except HTTPException as exc: meta={'provider':'unavailable'};error=exc.detail
    return {'release':C.APP_VERSION,'environment':C.ENVIRONMENT,'data_mode':C.DATA_MODE,
        'organization_synthetic':org.synthetic,
        'database':engine.dialect.name,'secure_cookie':C.COOKIE_SECURE,
        'live_model_configured':configured,'live_model_workspace_enabled':configured and organization_enabled(org),
        'live_model_provider':C.AI_PROVIDER_MODE if configured else None,
        'live_model':C.model_id() if configured and C.AI_PROVIDER_MODE in C.EXTERNAL_AI_MODES else None,'embedding':meta,'embedding_error':error,
        'job_backend':'celery' if C.REDIS_URL else 'native',
        'observations':db.scalar(select(func.count()).select_from(Observation).where(Observation.org_id==user.org_id)),
        'provider_budget':serialize(budget) if budget else None,
        'acceptance':'Configuration is not acceptance evidence. Run scripts/acceptance.py on each deployment target.',
        'organizational_impact_certified':False,'corporate_savings_certified':False}

@router.get('/connectors')
def sources(user:U,db:D):
    require_role(user,ANALYSTS|REVIEWERS)
    return [serialize(c) for c in db.scalars(select(Connector).where(Connector.org_id==user.org_id).order_by(Connector.created_at.desc()))]

@router.get('/connectors/registry')
def sources_registry(user:U,db:D):
    require_role(user,ADMINS)
    return {'sources':list(connectors.registry()),'simulator_available':db.get(Organization,user.org_id).synthetic}

@router.post('/connectors')
def add_source(req:connectors.ConnectorIn,user:U,db:D):return serialize(connectors.create(db,user,req))

@router.post('/connectors/{cid}/pull')
def pull_source(cid:str,req:connectors.PullIn,user:U,db:D):
    return serialize(connectors.stage_pull(db,user,entity(db,Connector,cid,user),req.idempotency_key))

@router.get('/connectors/{cid}/runs')
def source_runs(cid:str,user:U,db:D):
    require_role(user,ANALYSTS|REVIEWERS);entity(db,Connector,cid,user)
    allowed=set(scope(db,user))
    return [serialize(r) for r in db.scalars(select(ConnectorRun).where(ConnectorRun.org_id==user.org_id,ConnectorRun.connector_id==cid).order_by(ConnectorRun.created_at.desc()).limit(100)) if {row['team_id'] for row in r.rows}.issubset(allowed)]

@router.post('/connectors/runs/{rid}/publish')
def publish_source(rid:str,user:U,db:D):return serialize(connectors.publish(db,user,entity(db,ConnectorRun,rid,user)))

@router.get('/experiments')
def trials(user:U,db:D):
    allowed=set(scope(db,user));rows=[]
    for row in db.scalars(select(Experiment).where(Experiment.org_id==user.org_id).order_by(Experiment.created_at.desc())):
        planned = {r['team_id'] for r in row.observations} | set(row.protocol.get('all_planned_team_ids', []))
        if not planned.issubset(allowed):
            continue
        try: experiment_scope(db,user,row)
        except HTTPException as exc:
            if exc.status_code in (403,404,409): continue
            raise
        value=experiment_view(row);value.pop('observations');rows.append(value)
    return rows

@router.get('/experiments/template')
def trial_template(user:U,db:D,scenario:str='beneficial'):
    require_role(user,ANALYSTS);return experiments.demo_payload(db,user,scenario)

@router.post('/experiments')
def create_trial(req:experiments.ExperimentIn,user:U,db:D):return experiment_view(experiments.create(db,user,req))

@router.get('/experiments/{eid}')
def read_trial(eid:str,user:U,db:D):return experiment_view(experiment_scope(db,user,entity(db,Experiment,eid,user)))

@router.post('/experiments/{eid}/review')
def review_trial(eid:str,req:ReviewIn,user:U,db:D):return experiment_view(experiments.review(db,user,entity(db,Experiment,eid,user),req))

@router.get('/benefits')
def benefits(user:U,db:D):
    allowed=set(scope(db,user));rows=[]
    for row in db.scalars(select(FinancialRecord).where(FinancialRecord.org_id==user.org_id).order_by(FinancialRecord.created_at.desc())):
        exp=db.get(Experiment,row.experiment_id)
        if not exp: continue
        planned = {r['team_id'] for r in exp.observations} | set(exp.protocol.get('all_planned_team_ids', []))
        if not planned.issubset(allowed): continue
        try: reviewed_calculated_experiment(db,user,exp.id)
        except HTTPException as exc:
            if exc.status_code in (403,404,409): continue
            raise
        rows.append(serialize(row))
    return rows

@router.get('/benefits/template/{eid}')
def benefit_template(eid:str,user:U,db:D):
    require_role(user,ANALYSTS);exp=reviewed_calculated_experiment(db,user,eid)
    if exp.state!='reviewed':raise HTTPException(409,'Review the synthetic trial before preparing a ledger.')
    return finance_review.sample_payload(exp)

@router.post('/benefits')
def add_benefit(req:finance_review.FinanceIn,user:U,db:D):
    reviewed_calculated_experiment(db,user,req.experiment_id)
    return serialize(finance_review.create(db,user,req))

@router.post('/benefits/{bid}/review')
def review_benefit(bid:str,req:ReviewIn,user:U,db:D):
    row = entity(db,FinancialRecord,bid,user)
    reviewed_calculated_experiment(db,user,row.experiment_id)
    return serialize(finance_review.review(db,user,row,req))
