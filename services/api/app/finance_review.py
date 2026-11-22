"""Auditable benefit ledger; separates cash, avoidance, capacity and scenarios.

No engagement-point currency conversion. Reviewed synthetic arithmetic is never
relabeled as actual corporate savings. All monetary computations use Decimal.
"""
from __future__ import annotations
import hashlib, json
from decimal import Decimal, ROUND_HALF_UP
from datetime import date
from typing import Literal
from pydantic import Field, model_validator
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from .schemas import Strict
from .rag import accessible_document
from .models import FinancialRecord, FinancialLine, Experiment, Document
from .security import entity, require_role, ANALYSTS, REVIEWERS, scope, audit

class LedgerLine(Strict):
    source_line_id: str = Field(min_length=3,max_length=150)
    kind: Literal['cash_saving','cost_avoidance','capacity_value','intervention_cost']
    description: str = Field(min_length=10,max_length=500)
    quantity: Decimal = Field(ge=0,le=Decimal('1000000000'),max_digits=18,decimal_places=6)
    unit_amount_usd: Decimal = Field(ge=0,le=Decimal('1000000000'),max_digits=18,decimal_places=6)
    booked_amount_usd: Decimal = Field(ge=0,le=Decimal('1000000000000'),max_digits=18,decimal_places=2)
    source_reference: str = Field(min_length=10,max_length=500)
    source_document_id: str | None = None
    date: date
    @model_validator(mode='after')
    def reconciled(self):
        expected=(self.quantity*self.unit_amount_usd).quantize(Decimal('.01'),rounding=ROUND_HALF_UP)
        if expected!=self.booked_amount_usd:raise ValueError('Quantity × unit amount must reconcile to the booked amount, rounded to cents.')
        return self

class FinanceIn(Strict):
    title: str = Field(min_length=6,max_length=160)
    experiment_id: str
    lines: list[LedgerLine] = Field(min_length=2,max_length=1000)


def calculate(req,experiment):
    identifiers=[line.source_line_id for line in req.lines]
    if len(identifiers)!=len(set(identifiers)):raise HTTPException(422,'A source ledger line cannot be counted twice.')
    totals={k:Decimal('0') for k in ('cash_saving','cost_avoidance','capacity_value','intervention_cost')}
    for line in req.lines:totals[line.kind]+=line.booked_amount_usd
    cost=totals['intervention_cost']
    if cost<=0:raise HTTPException(422,'Include positive fully loaded intervention costs.')
    cash=totals['cash_saving'];net=cash-cost
    benefit=experiment.result['beneficial_direction']
    supported=benefit and ((experiment.result['confidence_interval_95'][1]<0) if experiment.protocol['lower_is_better'] else (experiment.result['confidence_interval_95'][0]>0))
    return {'currency':'USD','totals':{k:str(v.quantize(Decimal('.01'))) for k,v in totals.items()},
        'reported_net_cash_benefit_usd':str(net.quantize(Decimal('.01'))),
        'reported_cash_roi_percent':str((Decimal(100)*net/cost).quantize(Decimal('.01'))),
        'interpretation':'Reconciled reported cash arithmetic, not proof that the intervention caused these savings.',
        'estimated_effect':experiment.result['effect'],'effect_interval_95':experiment.result['confidence_interval_95'],
        'favorable_effect_interval':bool(supported),'synthetic':experiment.protocol['synthetic'],
        'verified_synthetic_arithmetic':True if experiment.protocol['synthetic'] else False,
        'verified_organizational_savings':False,'review_status':'submitted',
        'limitations':['Capacity value and cost avoidance are not added to cash savings.',
            'Source references, marginal costs, completeness and causal linkage require finance review.',
            'These software checks do not constitute an external financial audit or independent causal certification.']}


def create(db,user,req):
    require_role(user,ANALYSTS);experiment=entity(db,Experiment,req.experiment_id,user)
    scope(db,user,list({r['team_id'] for r in experiment.observations}))
    if experiment.state!='reviewed':raise HTTPException(409,'Obtain independent review of the effect estimate before submitting a benefit ledger.')
    for line in req.lines:
        if not experiment.protocol['synthetic'] and not line.source_document_id:
            raise HTTPException(422,'Real financial lines require an approved tenant-owned source document.')
        if line.source_document_id:
            doc=accessible_document(db,user,line.source_document_id)
            if doc.state!='approved':raise HTTPException(422,'Financial source documents must be approved.')
    result=calculate(req,experiment);payload=req.model_dump(mode='json')
    record=FinancialRecord(org_id=user.org_id,title=req.title,experiment_id=experiment.id,lines=payload['lines'],
        source_hash=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest(),result=result,creator_id=user.id)
    db.add(record);db.flush()
    for line in req.lines:db.add(FinancialLine(org_id=user.org_id,record_id=record.id,source_line_id=line.source_line_id,
        amount=str(line.booked_amount_usd),kind=line.kind))
    try:db.flush()
    except IntegrityError:
        db.rollback();raise HTTPException(409,'A ledger source-line ID is already recorded for this tenant. Correct the source mapping rather than counting it twice.')
    audit(db,user,'benefit_ledger_submitted',record.id,{'sha256':record.source_hash,'line_count':len(req.lines)});db.commit();return record


def review(db,user,record,req):
    require_role(user,REVIEWERS);experiment=entity(db,Experiment,record.experiment_id,user)
    scope(db,user,list({r['team_id'] for r in experiment.observations}))
    if user.id==record.creator_id:raise HTTPException(403,'The submitter cannot independently verify their own financial record.')
    if record.state!='submitted':raise HTTPException(409,'This immutable financial record already has a review.')
    record.state='reviewed' if req.approve else 'rejected';record.reviewer_id=user.id;record.review_note=req.note
    record.result={**record.result,'review_status':record.state,
        'claim_scope':'finance-reviewed synthetic ledger' if record.result['synthetic'] else 'internally reviewed reported savings; external audit and attribution not certified'}
    audit(db,user,'benefit_ledger_reviewed',record.id,{'approved':req.approve});db.commit();return record


def sample_payload(experiment):
    if not experiment.protocol['synthetic']:raise HTTPException(409,'Synthetic ledger fixtures cannot be attached to real-data evaluations.')
    prefix=experiment.id
    lines=[]
    for suffix,kind,description,quantity,price in [
      ('overtime','cash_saving','Fictional payroll reconciliation for reduced overtime hours',1000,24),
      ('software','intervention_cost','Allocated synthetic software and hosting cost',1,600),
      ('training','intervention_cost','Fictional manager training hours including burden',40,45),
      ('integration','intervention_cost','Synthetic integration and setup hours',20,80),
      ('delivery','intervention_cost','Synthetic intervention delivery and evaluation hours',60,45),
      ('capacity','capacity_value','Reclaimed capacity, reported separately from cash savings',200,24)]:
        lines.append({'source_line_id':prefix+'-'+suffix,'kind':kind,'description':description,'quantity':str(quantity),
            'unit_amount_usd':str(price),'booked_amount_usd':str(quantity*price),
            'source_reference':'SIMULATED LEDGER / '+prefix+' / '+suffix,'source_document_id':None,'date':date.today().isoformat()})
    return {'title':'Synthetic payroll and intervention-cost reconciliation','experiment_id':experiment.id,'lines':lines}
