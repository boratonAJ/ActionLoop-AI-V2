from __future__ import annotations
from sqlalchemy import select, update
from fastapi import HTTPException
from .models import Intervention, Evidence, Task, Decision, Progress, Evaluation, Lesson, Document, Notification, now
from .security import entity, scope, require_role, EDITORS, REVIEWERS, ADMINS, audit
from .schemas import ProposalIn, TransitionIn
from .evaluation import calculate

TRANSITIONS={'draft':{'submitted'},'submitted':{'under_review'},'under_review':{'approved','rejected','revision_requested'},
             'revision_requested':{'draft'},'approved':{'active'},'active':{'completed'},'completed':set(),'evaluated':{'closed'},'closed':set(),'rejected':set()}

def serialize(obj):
    return {c.name:getattr(obj,c.name) for c in obj.__table__.columns}

def valid_evidence(db,user,team_id,ids):
    for eid in ids:
        ev=entity(db,Evidence,eid,user)
        if team_id not in ev.team_ids: raise HTTPException(422,'Evidence must include the proposed target team.')

def create_proposal(db,user,req:ProposalIn):
    require_role(user,EDITORS);scope(db,user,[req.team_id]+req.evaluation_plan.comparison_team_ids)
    valid_evidence(db,user,req.team_id,req.evidence_ids)
    if req.team_id in req.evaluation_plan.comparison_team_ids: raise HTTPException(422,'A team cannot be its own comparison.')
    iv=Intervention(org_id=user.org_id,proposer_id=user.id,**req.model_dump(mode='json'))
    db.add(iv);db.flush();audit(db,user,'proposal_created',iv.id,{'status':'draft','version':1});db.commit()
    return iv

def transition(db,user,iv,req:TransitionIn):
    if req.version!=iv.version: raise HTTPException(409,'This proposal changed. Refresh before making a decision.')
    if req.status not in TRANSITIONS.get(iv.status,set()): raise HTTPException(409,f'Cannot move from {iv.status} to {req.status}.')
    review=req.status in {'under_review','approved','rejected','revision_requested','closed'}
    require_role(user,REVIEWERS if review else EDITORS)
    if review and user.id==iv.proposer_id: raise HTTPException(403,'Independent review required: a proposer cannot review or approve their own proposal.')
    if not review and user.id!=iv.proposer_id and user.role not in ADMINS|{'hr_partner'}:
        raise HTTPException(403,'Only the proposer, HR partner or organization administrator can advance execution.')
    if req.status in ['submitted','approved']:
        if not iv.evidence_ids: raise HTTPException(422,'Add traceable evidence before submission or approval.')
        valid_evidence(db,user,iv.team_id,iv.evidence_ids)
    values={'status':req.status,'version':iv.version+1,'updated_at':now()}
    if req.status=='completed':
        tasks=list(db.scalars(select(Task).where(Task.org_id==user.org_id,Task.intervention_id==iv.id)))
        if not tasks or not all(t.done for t in tasks): raise HTTPException(422,'All recorded implementation tasks must be completed first.')
        if req.fidelity is None or not req.completion_evidence or len(req.completion_evidence)<15:
            raise HTTPException(422,'Completion requires fidelity and explicit implementation evidence.')
        values.update(fidelity=req.fidelity,completion_evidence=req.completion_evidence)
    old=iv.status;version=iv.version
    result=db.execute(update(Intervention).where(Intervention.id==iv.id,Intervention.org_id==user.org_id,Intervention.version==version).values(**values))
    if result.rowcount!=1:db.rollback();raise HTTPException(409,'Concurrent change; refresh this proposal.')
    db.add(Decision(org_id=user.org_id,intervention_id=iv.id,actor_id=user.id,from_status=old,to_status=req.status,reason=req.reason,proposal_version=version))
    db.add(Notification(org_id=user.org_id,team_id=iv.team_id,message=f'{iv.title}: {old.replace("_"," ")} → {req.status.replace("_"," ")}',entity_id=iv.id))
    audit(db,user,'intervention_transition',iv.id,{'from':old,'to':req.status,'version':version,'independent_review':review})
    db.commit();db.refresh(iv);return iv

def evaluate(db,user,iv):
    require_role(user,{'platform_admin','org_admin','hr_partner','people_analyst'})
    if iv.status not in ['completed','evaluated']: raise HTTPException(409,'Only completed or already evaluated interventions can be evaluated.')
    result=calculate(db,user,iv)
    er=Evaluation(org_id=user.org_id,intervention_id=iv.id,method=iv.evaluation_plan['method'],outcome=iv.evaluation_plan['outcome'],result=result,assumptions=iv.evaluation_plan['assumptions'],actor_id=user.id)
    db.add(er);iv.status='evaluated';iv.version+=1;iv.updated_at=now();db.flush()
    audit(db,user,'evaluation_calculated',er.id,{'intervention_id':iv.id,'attributable':False});db.commit();return er

def authorized_evaluation(db,user,eid):
    er=entity(db,Evaluation,eid,user);iv=entity(db,Intervention,er.intervention_id,user)
    scope(db,user,iv.evaluation_plan.get('comparison_team_ids',[]))
    return er

def authorized_lesson(db,user,lid):
    lesson=entity(db,Lesson,lid,user);authorized_evaluation(db,user,lesson.evaluation_id)
    return lesson
