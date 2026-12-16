from __future__ import annotations
from datetime import date
from sqlalchemy import and_, delete, select, update
from fastapi import HTTPException
from .models import Intervention, Evidence, Task, Decision, Progress, Evaluation, Lesson, Notification, Organization, VerifiedInsight, now
from .security import entity, scope, require_role, EDITORS, REVIEWERS, ANALYSTS, ADMINS, audit
from .schemas import ProposalIn, TransitionIn, EvaluationPlan
from .evaluation import calculate, evaluation_schedule
from .live_claim_policy import ClaimLanguageError, validate_claim_language

TRANSITIONS={'draft':{'submitted'},'submitted':{'under_review'},'under_review':{'approved','rejected','revision_requested'},
             'revision_requested':{'draft'},'approved':{'active','revision_requested'},'active':{'completed'},'completed':set(),'evaluated':{'closed'},'closed':set(),'rejected':set()}
REVIEW_TRANSITIONS = {'under_review', 'approved', 'rejected', 'revision_requested', 'closed'}

def serialize(obj):
    return {c.name:getattr(obj,c.name) for c in obj.__table__.columns}

def valid_evidence(db,user,team_id,ids):
    for eid in ids:
        ev=entity(db,Evidence,eid,user)
        if team_id not in ev.team_ids: raise HTTPException(422,'Evidence must include the proposed target team.')

def proposal_values(db, user, request):
    plan = request.evaluation_plan
    scope(db, user, [request.team_id, *plan.comparison_team_ids])
    if request.team_id in plan.comparison_team_ids:
        raise HTTPException(422, 'A team cannot be its own comparison.')
    valid_evidence(db, user, request.team_id, request.evidence_ids)
    if plan.outcome in ('custom_growth_development', 'registered_growth'):
        from .growth_evaluation import validate_plan
        validate_plan(db, user, plan, request.team_id)
    if request.insight_id:
        insight = entity(db, VerifiedInsight, request.insight_id, user)
        if not set(insight.evidence_ids).issubset(request.evidence_ids):
            raise HTTPException(422, 'Include the evidence from the linked insight in the proposal.')
    values = request.model_dump(mode='json')
    values['review_date'] = evaluation_schedule(db, plan, values['start_date'], values['end_date'], values['review_date'], user=user)
    values['safeguards'] = request.safeguards or 'Use team-level reporting, keep participation voluntary, and document concerns before continuing.'
    return values

def create_proposal(db,user,req:ProposalIn):
    require_role(user,EDITORS)
    iv=Intervention(org_id=user.org_id,proposer_id=user.id,**proposal_values(db,user,req))
    db.add(iv);db.flush();audit(db,user,'proposal_created',iv.id,{'status':'draft','version':1});db.commit()
    return iv

def disposable_draft():
    return and_(Intervention.status == 'draft', *(
        ~select(record.id).where(record.intervention_id == Intervention.id).exists()
        for record in (Decision, Progress, Evaluation)
    ))


def can_manage_draft(user, intervention):
    return user.role in EDITORS and (user.id == intervention.proposer_id or user.role in ADMINS)


def can_coordinate(user, intervention):
    return user.role in EDITORS and (user.id == intervention.proposer_id or user.role in ADMINS | {'hr_partner'})


def can_review_intervention(user, intervention):
    return user.role in REVIEWERS and user.id != intervention.proposer_id


def has_current_approval(intervention, decisions):
    return any(d.to_status == 'approved' and d.from_status == 'under_review'
               and d.proposal_version == intervention.version - 1 and d.actor_id != intervention.proposer_id
               for d in decisions)


def intervention_permissions(user, intervention, allowed_teams, latest, decisions):
    coordinator = can_coordinate(user, intervention)
    reviewer = can_review_intervention(user, intervention)
    plan_visible = set(intervention.evaluation_plan.get('comparison_team_ids', [])).issubset(allowed_teams)
    transitions = [state for state in sorted(TRANSITIONS.get(intervention.status, ()))
                   if (reviewer if state in REVIEW_TRANSITIONS else coordinator)
                   and (state != 'closed' or latest is not None)]
    return {'transitions': transitions, 'can_edit': can_manage_draft(user, intervention),
            'can_coordinate': coordinator, 'can_review': reviewer,
            'can_evaluate': user.role in ANALYSTS and plan_visible,
            'current_approval': intervention.status == 'approved' and has_current_approval(intervention, decisions),
            'is_proposer': user.id == intervention.proposer_id}


def delete_draft(db, user, intervention, version):
    if not can_manage_draft(user, intervention):
        raise HTTPException(403, 'Only the proposer or an organization administrator can delete this draft.')
    iid = intervention.id
    # Claim this draft version before removing its dependent tasks. The transaction keeps both changes together.
    claimed = db.execute(update(Intervention).where(Intervention.id == iid, Intervention.org_id == user.org_id,
        Intervention.version == version, disposable_draft()).values(version=version + 1))
    if claimed.rowcount != 1:
        raise HTTPException(409, 'Only the current version of a draft with no review or execution history can be deleted.')
    tasks = db.execute(delete(Task).where(Task.org_id == user.org_id, Task.intervention_id == iid))
    db.delete(intervention)
    audit(db, user, 'intervention_draft_deleted', iid, {'version': version, 'draft_tasks_removed': tasks.rowcount})
    db.commit()

def transition(db,user,iv,req:TransitionIn):
    if req.version!=iv.version: raise HTTPException(409,'This proposal changed. Refresh before making a decision.')
    if req.status not in TRANSITIONS.get(iv.status,set()): raise HTTPException(409,f'Cannot move from {iv.status} to {req.status}.')
    review=req.status in REVIEW_TRANSITIONS
    require_role(user,REVIEWERS if review else EDITORS)
    if review and not can_review_intervention(user,iv): raise HTTPException(403,'Independent review required: a proposer cannot review or approve their own proposal.')
    if not review and not can_coordinate(user,iv):
        raise HTTPException(403,'Only the proposer, HR partner or organization administrator can advance execution.')
    if req.status in ['submitted','approved']:
        if not iv.evidence_ids: raise HTTPException(422,'Add traceable evidence before submission or approval.')
        valid_evidence(db,user,iv.team_id,iv.evidence_ids)
        if not iv.review_date or not iv.safeguards:
            raise HTTPException(422, 'Record a review date and safeguards before approval. Update the draft.')
        if iv.evaluation_plan.get('outcome') in ('custom_growth_development', 'registered_growth'):
            from .growth_evaluation import validate_plan
            plan = EvaluationPlan.model_validate(iv.evaluation_plan)
            if not plan.target:
                raise HTTPException(422, 'Prespecify a practical growth target in the measure’s native units and explain its rationale before submission or approval.')
            validate_plan(db, user, plan, iv.team_id)
            evaluation_schedule(db, plan, iv.start_date, iv.end_date, iv.review_date, user=user)
    if req.status == 'active':
        approval = db.scalar(select(Decision.id).where(
            Decision.org_id == user.org_id, Decision.intervention_id == iv.id,
            Decision.to_status == 'approved', Decision.from_status == 'under_review',
            Decision.proposal_version == iv.version - 1, Decision.actor_id != iv.proposer_id).limit(1))
        if not approval:
            raise HTTPException(409, 'Launch requires an independent approval decision for this version.')
        if not db.get(Organization, user.org_id).synthetic and date.today().isoformat() != iv.start_date:
            raise HTTPException(422, 'Launch on the approved start date so the evaluation uses the actual intervention window.')
    if req.status == 'closed':
        evaluation = latest_evaluation(db, user, iv)
        if not evaluation or evaluation.id != req.evaluation_id:
            raise HTTPException(409, 'Review the latest authorized evaluation before selecting a disposition.')
        if evaluation.result.get('status') != 'calculated' and req.disposition != 'inconclusive':
            raise HTTPException(422, 'Choose Inconclusive when the evaluation cannot support a comparison.')
        try:
            validate_claim_language(req.reason, field='summary')
        except ClaimLanguageError:
            raise HTTPException(422, 'Describe the observed result and uncertainty without asserting causal impact.')
    values={'status':req.status,'version':iv.version+1,'updated_at':now()}
    if req.status=='completed':
        if not db.get(Organization,user.org_id).synthetic and date.today().isoformat() < iv.end_date:
            raise HTTPException(422, 'Confirm completion after the approved implementation window ends.')
        tasks=list(db.scalars(select(Task).where(Task.org_id==user.org_id,Task.intervention_id==iv.id)))
        if not tasks or not all(t.done for t in tasks): raise HTTPException(422,'All recorded implementation tasks must be completed first.')
        if req.fidelity is None or not req.completion_evidence or len(req.completion_evidence)<15:
            raise HTTPException(422,'Completion requires fidelity and explicit implementation evidence.')
        values.update(fidelity=req.fidelity,completion_evidence=req.completion_evidence)
    old=iv.status;version=iv.version
    result=db.execute(update(Intervention).where(Intervention.id==iv.id,Intervention.org_id==user.org_id,Intervention.version==version).values(**values))
    if result.rowcount!=1:db.rollback();raise HTTPException(409,'Concurrent change; refresh this proposal.')
    db.add(Decision(org_id=user.org_id,intervention_id=iv.id,actor_id=user.id,from_status=old,to_status=req.status,
                    reason=req.reason,proposal_version=version,disposition=req.disposition,evaluation_id=req.evaluation_id))
    db.add(Notification(org_id=user.org_id,team_id=iv.team_id,message=f'{iv.title}: {old.replace("_"," ")} → {req.status.replace("_"," ")}',entity_id=iv.id))
    audit(db,user,'intervention_transition',iv.id,{'from':old,'to':req.status,'version':version,'independent_review':review,
                                                 'disposition':req.disposition,'evaluation_id':req.evaluation_id})
    db.commit();db.refresh(iv);return iv

def evaluate(db,user,iv):
    require_role(user,ANALYSTS)
    if iv.status not in ['completed','evaluated']: raise HTTPException(409,'Only completed or already evaluated interventions can be evaluated.')
    if iv.review_date and not db.get(Organization,user.org_id).synthetic and date.today().isoformat() < iv.review_date:
        raise HTTPException(422, 'Wait until the approved review date before evaluating follow-up results.')
    result=calculate(db,user,iv,record_inconclusive=True)
    er=Evaluation(org_id=user.org_id,intervention_id=iv.id,method=iv.evaluation_plan['method'],outcome=iv.evaluation_plan['outcome'],result=result,assumptions=iv.evaluation_plan['assumptions'],actor_id=user.id)
    saved = db.execute(update(Intervention).where(Intervention.id == iv.id, Intervention.org_id == user.org_id,
        Intervention.version == iv.version).values(status='evaluated', version=iv.version + 1, updated_at=now()))
    if saved.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'The intervention changed during evaluation. Refresh before retrying.')
    db.add(er);db.flush()
    audit(db,user,'evaluation_calculated',er.id,{'intervention_id':iv.id,'attributable':False,'status':result['status']});db.commit();return er

def evaluation_teams(evaluation, intervention):
    return (set(intervention.evaluation_plan.get('comparison_team_ids', [])) | set(evaluation.result.get('comparison_team_ids', []))
            | set(evaluation.result.get('source_provenance', {}).get('team_ids', [])))

def latest_evaluation(db, user, intervention):
    latest = db.scalar(select(Evaluation).where(Evaluation.org_id == user.org_id,
        Evaluation.intervention_id == intervention.id).order_by(Evaluation.created_at.desc(), Evaluation.id.desc()).limit(1))
    if latest:
        scope(db, user, sorted(evaluation_teams(latest, intervention)))
        from .growth_evaluation import authorize_frozen_evaluation
        authorize_frozen_evaluation(db, user, latest)
    return latest

def authorized_evaluation(db,user,eid):
    er=entity(db,Evaluation,eid,user);iv=entity(db,Intervention,er.intervention_id,user)
    scope(db,user,sorted(evaluation_teams(er, iv)))
    from .growth_evaluation import authorize_frozen_evaluation
    authorize_frozen_evaluation(db, user, er)
    return er

def authorized_lesson(db,user,lid):
    lesson=entity(db,Lesson,lid,user);authorized_evaluation(db,user,lesson.evaluation_id)
    return lesson
