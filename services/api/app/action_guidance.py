"""Evidence-based action options and independently saved analyst insights."""
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from .models import Conversation, Evaluation, Evidence, Intervention, VerifiedInsight
from .rag import citation_is_current, eligible_documents, source_status
from .security import ANALYSTS, REVIEWERS, audit, entity, require_role, scope


def action_basis(db, user, proposal, analysis, signal):
    outcome = proposal['evaluation_plan']['outcome']
    periods = analysis.period
    allowed = set(scope(db, user))
    prior = []
    records = db.execute(select(Evaluation, Intervention).join(
        Intervention, Intervention.id == Evaluation.intervention_id).where(
            Evaluation.org_id == user.org_id, Intervention.org_id == user.org_id,
            Intervention.team_id == proposal['team_id'], Evaluation.outcome == outcome,
        ).order_by(Evaluation.created_at.desc(), Evaluation.id)).all()
    seen = set()
    for evaluation, intervention in records:
        result = evaluation.result
        followup = result.get('followup_periods') or []
        controls = set(intervention.evaluation_plan.get('comparison_team_ids', [])) | set(result.get('comparison_team_ids', []))
        if (intervention.id in seen or result.get('status') != 'calculated' or not followup
                or max(followup) > periods or not controls.issubset(allowed)):
            continue
        prior.append({'id': evaluation.id, 'title': intervention.title,
                      'period': max(followup), 'method': evaluation.method})
        seen.add(intervention.id)
        if len(prior) == 3:
            break
    return {
        'signal': signal, 'scope': analysis.scope, 'period': analysis.period,
        'limitations': analysis.limitations, 'prior_evaluations': prior,
        'options': [
            {'title': proposal['title'], 'description': proposal['mechanism'],
             'tradeoff': 'A small pilot tests feasibility and adoption. It needs an owner, safeguards and independent approval.'},
            {'title': 'Investigate the signal before launching a pilot',
             'description': 'Check survey coverage and measurement changes. Review the work barriers with the team and confirm which change is feasible.',
             'tradeoff': 'This limits burden while the signal is uncertain. It delays any intervention and does not estimate its effect.'},
        ],
    }


def insight_view(insight, approved):
    finding = insight.finding
    citations = [c for c in finding.get('citations', []) if citation_is_current(c, approved)]
    retrieval = finding.get('retrieval')
    if retrieval and retrieval['status'] != 'not_requested':
        retrieval = {**retrieval, 'status': source_status(citations)}
    return {'id': insight.id, 'created_at': insight.created_at, 'turn_id': insight.turn_id,
            'verification_note': insight.verification_note, 'evidence_ids': insight.evidence_ids,
            'finding': {**finding, 'citations': citations, 'retrieval': retrieval}}


def list_insights(db, user):
    require_role(user, ANALYSTS | REVIEWERS)
    allowed = set(scope(db, user))
    approved = {doc.id: doc for doc in eligible_documents(db, user)}
    return [insight_view(item, approved) for item in db.scalars(select(VerifiedInsight).where(
        VerifiedInsight.org_id == user.org_id).order_by(VerifiedInsight.created_at.desc(), VerifiedInsight.id))
        if set(item.team_ids).issubset(allowed)]


def save_insight(db, user, request):
    require_role(user, ANALYSTS)
    approved = {doc.id: doc for doc in eligible_documents(db, user)}
    query = select(VerifiedInsight).where(VerifiedInsight.org_id == user.org_id,
                                       VerifiedInsight.author_id == user.id, VerifiedInsight.turn_id == request.turn_id)
    existing = db.scalar(query)
    if existing:
        scope(db, user, existing.team_ids)
        return insight_view(existing, approved)
    turn = db.get(Conversation, request.turn_id)
    if not turn or (turn.org_id, turn.user_id) != (user.org_id, user.id):
        raise HTTPException(404, 'Assistant turn not found.')
    result = turn.response
    analysis, answer = result.get('analytical_evidence'), result.get('local_answer')
    evidence_ids = result.get('evidence_ids', [])
    if not analysis or not answer or not evidence_ids or result.get('intent') in ('abstain', 'guidance'):
        raise HTTPException(422, 'Save a verified insight from an answer with calculated evidence.')
    team_ids = set(result.get('_assistant_state', {}).get('eligible_team_ids', []))
    for eid in evidence_ids:
        team_ids.update(entity(db, Evidence, eid, user).team_ids)
    scope(db, user, sorted(team_ids))
    item = VerifiedInsight(org_id=user.org_id, author_id=user.id, turn_id=turn.id,
                           team_ids=sorted(team_ids), evidence_ids=evidence_ids,
                           verification_note=request.verification_note, finding={
                               'question': turn.question, 'analysis': analysis, 'observed_at': turn.created_at,
                               'summary': answer['summary'], 'observations': answer['observations'],
                               'classification': result.get('data_classification'),
                               'citations': [c for c in result.get('citations', []) if citation_is_current(c, approved)],
                               'retrieval': result.get('retrieval'),
                           })
    db.add(item)
    try:
        db.flush()
        audit(db, user, 'insight_verified', item.id, {'evidence_count': len(evidence_ids)})
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(query)
        if not existing:
            raise
        scope(db, user, existing.team_ids)
        return insight_view(existing, approved)
    return insight_view(item, approved)
