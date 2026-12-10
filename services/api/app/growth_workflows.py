"""Prospective growth protocols, corroborated implementation, and source trials.

Protocols and recorded evidence are immutable versions. Review is independent;
measurement approval, source release and team authorization are rechecked at
every use. A reviewed estimate never becomes a causal-validity certificate.
"""
from __future__ import annotations
from datetime import date
from typing import Annotated, Literal
from fastapi import APIRouter, Depends, HTTPException
from pydantic import Field, model_validator
from sqlalchemy import select, update, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from . import config as C
from .db import get_db
from .models import User, Organization, Evidence, Intervention, Experiment, uid, now
from .growth_workflow_models import GrowthProtocol, GrowthDeliveryRecord
from .schemas import Strict, MeasureReference, GrowthTarget, EvaluationPlan
from .security import current_user, entity, scope, require_role, EDITORS, ANALYSTS, REVIEWERS, ADMINS, audit
from .growth_evaluation import (digest, reference, resolve, windows, window_ids, schedule, validate_target,
    source_rows, coverage, unit_of, direction_of, target_assessment)


class DecisionRubric(Strict):
    continue_criteria: str = Field(min_length=20, max_length=3000)
    adapt_criteria: str = Field(min_length=20, max_length=3000)
    stop_criteria: str = Field(min_length=20, max_length=3000)
    uncertainty_criteria: str = Field(min_length=20, max_length=3000)


class GrowthProtocolIn(Strict):
    title: str = Field(min_length=8, max_length=160)
    goal: str = Field(min_length=20, max_length=4000)
    mechanism: str = Field(min_length=20, max_length=4000)
    skill_definition: str = Field(min_length=20, max_length=3000)
    delivery_plan: str = Field(min_length=20, max_length=4000)
    application_opportunity: str = Field(min_length=20, max_length=4000)
    application_evidence_rule: str = Field(min_length=20, max_length=4000)
    guardrails: str = Field(min_length=20, max_length=4000)
    design: Literal['pre_post', 'cluster_randomized', 'difference_in_differences']
    measure_reference: MeasureReference
    target: GrowthTarget
    treated_team_ids: list[str] = Field(min_length=1, max_length=100)
    comparison_team_ids: list[str] = Field(default_factory=list, max_length=100)
    baseline_periods: list[str] = Field(default_factory=list, max_length=12)
    followup_periods: list[str] = Field(default_factory=list, max_length=12)
    baseline_wave_ids: list[str] = Field(default_factory=list, max_length=24)
    followup_wave_ids: list[str] = Field(default_factory=list, max_length=24)
    start_date: date
    end_date: date
    review_date: date
    assignment_document: str = Field(min_length=20, max_length=6000)
    comparator_rationale: str = Field(min_length=20, max_length=6000)
    assumptions: str = Field(min_length=30, max_length=2000)
    missing_data_policy: Literal['complete_case_no_imputation'] = 'complete_case_no_imputation'
    power_plan: str = Field(min_length=30, max_length=6000)
    minimum_coverage_percent: float = Field(default=70, gt=0, le=100)
    minimum_teams_per_arm: int = Field(default=4, ge=4, le=100)
    manager_decision_rubric: DecisionRubric
    intervention_ids: list[str] = Field(default_factory=list, max_length=100)
    evidence_ids: list[str] = Field(default_factory=list, max_length=100)
    registration_timing: Literal['prospective', 'retrospective'] = 'prospective'

    @model_validator(mode='after')
    def coherent(self):
        for values in (self.treated_team_ids, self.comparison_team_ids, self.intervention_ids, self.evidence_ids):
            if len(values) != len(set(values)):
                raise ValueError('Protocol identifiers must be unique within each list.')
        if set(self.treated_team_ids) & set(self.comparison_team_ids):
            raise ValueError('A team cannot be assigned to both groups.')
        if self.design != 'pre_post' and not self.comparison_team_ids:
            raise ValueError('A multi-team trial needs a prespecified comparison group.')
        if self.design == 'pre_post' and (len(self.treated_team_ids) != 1 or self.comparison_team_ids):
            raise ValueError('A descriptive pre/post protocol covers one treated team. Use a multi-team design for a trial.')
        if self.end_date < self.start_date or self.review_date < self.end_date:
            raise ValueError('Implementation and review dates must be ordered.')
        protocol_plan(self)
        return self


class VersionIn(Strict):
    version: int = Field(ge=1)


class ProtocolReviewIn(VersionIn):
    approve: bool
    note: str = Field(min_length=20, max_length=4000)


class DeliveryIn(Strict):
    team_id: str = Field(min_length=1, max_length=100)
    stage: Literal['delivery', 'skill', 'application', 'guardrail', 'manager_decision']
    window_id: str = Field(min_length=1, max_length=100)
    eligible_count: int = Field(ge=0, le=10000000)
    assessed_count: int = Field(ge=0, le=10000000)
    achieved_count: int = Field(ge=0, le=10000000)
    source_refs: list[str] = Field(min_length=1, max_length=30)
    source_description: str = Field(min_length=20, max_length=4000)
    interpretation: str = Field(min_length=20, max_length=4000)
    recorded_on: date
    minutes_spent: float | None = Field(default=None, ge=0, le=1e7)
    supersedes_id: str | None = Field(default=None, max_length=100)

    @model_validator(mode='after')
    def denominators(self):
        if not self.achieved_count <= self.assessed_count <= self.eligible_count:
            raise ValueError('Achieved count must not exceed assessed count, and assessed count must not exceed eligible count.')
        if len(self.source_refs) != len(set(self.source_refs)):
            raise ValueError('Each source reference must be unique.')
        return self


def protocol_plan(request):
    raw = request.model_dump(mode='json') if hasattr(request, 'model_dump') else request
    return EvaluationPlan(outcome='custom_growth_development' if raw['measure_reference']['measure_id'] == 'custom_growth_development' else 'registered_growth',
        method='pre_post' if raw['design'] == 'pre_post' else 'difference_in_differences',
        baseline_periods=raw.get('baseline_periods', []), followup_periods=raw.get('followup_periods', []),
        baseline_wave_ids=raw.get('baseline_wave_ids', []), followup_wave_ids=raw.get('followup_wave_ids', []),
        comparison_team_ids=raw.get('comparison_team_ids', []), assumptions=raw['assumptions'],
        measure_reference=raw['measure_reference'], target=raw['target'])


def protocol_teams(row):
    return sorted(set(row.payload['treated_team_ids'] + row.payload['comparison_team_ids']))


def _source_snapshot(db, user, request):
    plan = protocol_plan(request)
    teams = sorted(set(request.treated_team_ids + request.comparison_team_ids))
    scope(db, user, teams)
    by = windows(db, user, plan)
    schedule(db, user, plan, request.start_date.isoformat(), request.end_date.isoformat(), request.review_date.isoformat())
    resolved = resolve(db, user, plan, teams)
    validate_target(plan, resolved['measure'])
    if resolved.get('compatible') is False:
        raise HTTPException(422, 'Use one compatible instrument version before registering the protocol.')
    for iid in request.intervention_ids:
        intervention = entity(db, Intervention, iid, user)
        if intervention.team_id not in request.treated_team_ids:
            raise HTTPException(422, 'Link implementation records only for the assigned treated teams.')
        if intervention.start_date != request.start_date.isoformat() or intervention.end_date != request.end_date.isoformat():
            raise HTTPException(422, 'Linked interventions must use the protocol implementation window.')
    evidence = []
    for eid in request.evidence_ids:
        row = entity(db, Evidence, eid, user)
        evidence.append({'id': row.id, 'dataset_fingerprint': row.dataset_fingerprint, 'value_hash': digest(row.value)})
    return {'measure': resolved['measure'], 'measure_reference': reference(plan),
            'windows': [by[key] for key in sorted(by)], 'evidence': evidence}


def authorize_protocol(db, user, row, check_sources=True):
    if row.org_id != user.org_id:
        raise HTTPException(404, 'Not found.')
    scope(db, user, protocol_teams(row))
    if check_sources:
        current = _source_snapshot(db, user, GrowthProtocolIn.model_validate(row.payload))
        if digest(current) != digest(row.source_snapshot):
            raise HTTPException(409, 'The frozen measurement definition, window or supporting evidence changed. Register and review a new protocol version.')
    return row


def protocol_view(row):
    result = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    result['notice'] = 'Protocol review verifies governance, not measurement validity, randomization execution or causal impact.'
    result['registration_label'] = ('Prospectively approved organizational protocol' if row.prospective else
                                    'Synthetic demonstration or retrospective protocol; not prospectively registered organizational evidence')
    return result


def create_protocol(db, user, request, parent=None):
    require_role(user, EDITORS)
    if parent:
        authorize_protocol(db, user, parent, check_sources=False)
        if user.id != parent.creator_id and user.role not in ADMINS | {'hr_partner'}:
            raise HTTPException(403, 'Only the author or an organization administrator can create the next protocol version.')
        highest = db.scalar(select(func.max(GrowthProtocol.version)).where(GrowthProtocol.org_id == user.org_id,
            GrowthProtocol.lineage_id == parent.lineage_id))
        if parent.version != highest:
            raise HTTPException(409, 'Create a version from the latest protocol in this lineage.')
    synthetic = db.get(Organization, user.org_id).synthetic
    if request.registration_timing == 'prospective' and not synthetic and request.start_date <= date.today():
        raise HTTPException(422, 'A prospective organizational protocol must be registered before implementation starts. Identify a historical protocol as retrospective.')
    snapshot = _source_snapshot(db, user, request)
    payload = request.model_dump(mode='json')
    row = GrowthProtocol(org_id=user.org_id, title=request.title, lineage_id=parent.lineage_id if parent else uid(),
        parent_id=parent.id if parent else None, version=parent.version + 1 if parent else 1,
        payload=payload, input_hash=digest(payload), source_snapshot=snapshot, creator_id=user.id)
    db.add(row)
    try:
        db.flush()
        audit(db, user, 'growth_protocol_created', row.id, {'version': row.version, 'input_hash': row.input_hash, 'parent_id': row.parent_id})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'A new protocol version was created concurrently; refresh before retrying.') from None
    return row


def submit_protocol(db, user, row, request):
    require_role(user, EDITORS)
    authorize_protocol(db, user, row)
    if user.id != row.creator_id and user.role not in ADMINS | {'hr_partner'}:
        raise HTTPException(403, 'Only the author or an organization administrator can submit this protocol.')
    changed = db.execute(update(GrowthProtocol).where(GrowthProtocol.id == row.id, GrowthProtocol.org_id == user.org_id,
        GrowthProtocol.version == request.version, GrowthProtocol.state == 'draft').values(state='submitted'))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Only the current draft version can be submitted.')
    audit(db, user, 'growth_protocol_submitted', row.id, {'version': request.version, 'input_hash': row.input_hash})
    db.commit()
    db.refresh(row)
    return row


def review_protocol(db, user, row, request):
    require_role(user, REVIEWERS)
    authorize_protocol(db, user, row)
    if row.creator_id == user.id:
        raise HTTPException(403, 'A separate reviewer must review the protocol and its assignment, target and missing-data policy.')
    prospective = (not db.get(Organization, user.org_id).synthetic and row.payload['registration_timing'] == 'prospective'
                   and date.today().isoformat() < row.payload['start_date'])
    if request.approve and row.payload['registration_timing'] == 'prospective' and not db.get(Organization, user.org_id).synthetic and not prospective:
        raise HTTPException(422, 'Prospective approval must occur before implementation starts. Create an explicitly retrospective version.')
    changed = db.execute(update(GrowthProtocol).where(GrowthProtocol.id == row.id, GrowthProtocol.org_id == user.org_id,
        GrowthProtocol.version == request.version, GrowthProtocol.state == 'submitted').values(
            state='approved' if request.approve else 'rejected', reviewer_id=user.id,
            review_note=request.note, reviewed_at=now(), prospective=prospective if request.approve else False))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Only a submitted, unreviewed protocol version can receive this review.')
    audit(db, user, 'growth_protocol_reviewed', row.id, {'version': request.version, 'approved': request.approve, 'input_hash': row.input_hash})
    db.commit()
    db.refresh(row)
    return row


def validate_linked_protocol(db, user, protocol_id, plan, team_id):
    row = authorize_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user))
    if row.state != 'approved':
        raise HTTPException(409, 'Link an independently approved growth protocol version.')
    if team_id not in row.payload['treated_team_ids']:
        raise HTTPException(422, 'The intervention team is not a treated team in this protocol.')
    expected = protocol_plan(row.payload)
    keys = ('method', 'measure_reference', 'baseline_periods', 'followup_periods', 'baseline_wave_ids', 'followup_wave_ids', 'target', 'comparison_team_ids')
    actual_data, expected_data = plan.model_dump(mode='json'), expected.model_dump(mode='json')
    for key in keys:
        if actual_data.get(key) != expected_data.get(key):
            raise HTTPException(422, 'The intervention must retain the approved protocol measure, target, windows and comparator assignment.')
    return row


def evidence_snapshot(db, user, refs, team_id):
    result = []
    for ref in refs:
        row = entity(db, Evidence, ref, user)
        if team_id not in row.team_ids:
            raise HTTPException(422, 'Every implementation evidence source must include the recorded team.')
        result.append({'id': row.id, 'dataset_fingerprint': row.dataset_fingerprint, 'value_hash': digest(row.value)})
    return result


def authorize_delivery(db, user, row, protocol=None):
    if row.org_id != user.org_id:
        raise HTTPException(404, 'Not found.')
    scope(db, user, [row.team_id])
    authorize_protocol(db, user, protocol or entity(db, GrowthProtocol, row.protocol_id, user))
    if digest(evidence_snapshot(db, user, row.payload['source_refs'], row.team_id)) != digest(row.source_snapshot):
        raise HTTPException(409, 'Supporting implementation evidence changed. Record and corroborate a replacement version.')
    return row


def delivery_released(row):
    values = row.payload
    eligible, assessed, achieved = (values[key] for key in ('eligible_count', 'assessed_count', 'achieved_count'))
    parts = (eligible, assessed, achieved, assessed - achieved, eligible - assessed)
    return eligible >= C.MIN_CELL and assessed >= C.MIN_CELL and all(part == 0 or part >= C.MIN_CELL for part in parts)


def delivery_view(row):
    result = {column.name: getattr(row, column.name) for column in row.__table__.columns}
    result['payload'] = dict(row.payload)
    released = delivery_released(row)
    result['release_status'] = 'released' if released else 'protected'
    result['coverage_percent'] = 100 * row.payload['assessed_count'] / row.payload['eligible_count'] if released else None
    result['achievement_percent'] = 100 * row.payload['achieved_count'] / row.payload['assessed_count'] if released else None
    result['notice'] = 'Counts describe recorded receipt, assessment or application under the specified rule. They do not establish skill transfer or impact on their own.'
    if not released:
        for key in ('eligible_count', 'assessed_count', 'achieved_count', 'minutes_spent', 'source_description', 'interpretation'):
            result['payload'][key] = None
        result['input_hash'] = None
        result['review_note'] = ''
        result['notice'] = 'Counts, rates and count-bearing narrative are protected by minimum-cell and complementary-count rules.'
    return result


def record_delivery(db, user, protocol, request):
    require_role(user, EDITORS)
    authorize_protocol(db, user, protocol)
    if protocol.state != 'approved':
        raise HTTPException(409, 'Record execution against an independently approved protocol version.')
    if request.team_id not in protocol_teams(protocol):
        raise HTTPException(422, 'Record evidence only for a team assigned in this protocol.')
    all_windows = sum((protocol.payload.get(key, []) for key in ('baseline_periods', 'followup_periods', 'baseline_wave_ids', 'followup_wave_ids')), [])
    if request.window_id != 'implementation' and request.window_id not in all_windows:
        raise HTTPException(422, 'Choose a protocol measurement window or implementation.')
    synthetic = db.get(Organization, user.org_id).synthetic
    if not synthetic and request.recorded_on > date.today():
        raise HTTPException(422, 'Implementation evidence cannot be recorded as observed in the future.')
    if request.stage == 'application' and request.recorded_on.isoformat() < protocol.payload['start_date']:
        raise HTTPException(422, 'Post-learning application evidence cannot precede the approved implementation start.')
    prior = None
    if request.supersedes_id:
        prior = authorize_delivery(db, user, entity(db, GrowthDeliveryRecord, request.supersedes_id, user), protocol)
        if (prior.protocol_id, prior.team_id, prior.stage, prior.window_id) != (protocol.id, request.team_id, request.stage, request.window_id):
            raise HTTPException(422, 'A replacement must preserve protocol, team, stage and observation window.')
        exists = db.scalar(select(GrowthDeliveryRecord.id).where(GrowthDeliveryRecord.org_id == user.org_id,
            GrowthDeliveryRecord.supersedes_id == prior.id))
        if exists:
            raise HTTPException(409, 'This record already has a replacement. Correct its latest version.')
    else:
        exists = db.scalar(select(GrowthDeliveryRecord.id).where(GrowthDeliveryRecord.org_id == user.org_id,
            GrowthDeliveryRecord.protocol_id == protocol.id, GrowthDeliveryRecord.team_id == request.team_id,
            GrowthDeliveryRecord.stage == request.stage, GrowthDeliveryRecord.window_id == request.window_id))
        if exists:
            raise HTTPException(409, 'This stage and window already have a record. Link the prior record to create a correction; do not count the same people twice.')
    snapshot = evidence_snapshot(db, user, request.source_refs, request.team_id)
    payload = request.model_dump(mode='json')
    row = GrowthDeliveryRecord(org_id=user.org_id, protocol_id=protocol.id, team_id=request.team_id,
        stage=request.stage, window_id=request.window_id, payload=payload, input_hash=digest(payload),
        source_snapshot=snapshot, supersedes_id=prior.id if prior else None, version=prior.version + 1 if prior else 1,
        author_id=user.id)
    db.add(row)
    try:
        db.flush()
        audit(db, user, 'growth_implementation_recorded', row.id, {'protocol_id': protocol.id, 'stage': row.stage, 'version': row.version})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'This evidence version was recorded concurrently. Refresh and correct the latest version.') from None
    return row


def review_delivery(db, user, row, request):
    require_role(user, REVIEWERS)
    authorize_delivery(db, user, row)
    if row.author_id == user.id:
        raise HTTPException(403, 'A separate reviewer must corroborate the counts and supporting implementation evidence.')
    if db.scalar(select(GrowthDeliveryRecord.id).where(GrowthDeliveryRecord.org_id == user.org_id,
        GrowthDeliveryRecord.supersedes_id == row.id)):
        raise HTTPException(409, 'Review the latest replacement record.')
    changed = db.execute(update(GrowthDeliveryRecord).where(GrowthDeliveryRecord.id == row.id,
        GrowthDeliveryRecord.org_id == user.org_id, GrowthDeliveryRecord.version == request.version,
        GrowthDeliveryRecord.state == 'pending').values(state='verified' if request.approve else 'rejected',
            reviewer_id=user.id, review_note=request.note, reviewed_at=now()))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'Only the current unreviewed implementation evidence can receive this review.')
    audit(db, user, 'growth_implementation_reviewed', row.id, {'approved': request.approve, 'version': request.version})
    db.commit()
    db.refresh(row)
    return row


def implementation_records(db, user, protocol):
    rows = list(db.scalars(select(GrowthDeliveryRecord).where(GrowthDeliveryRecord.org_id == user.org_id,
        GrowthDeliveryRecord.protocol_id == protocol.id).order_by(GrowthDeliveryRecord.created_at, GrowthDeliveryRecord.id)))
    replaced = {row.supersedes_id for row in rows if row.supersedes_id}
    result = []
    for row in rows:
        authorize_delivery(db, user, row, protocol)
        value = delivery_view(row)
        value['superseded'] = row.id in replaced
        result.append(value)
    return result


def _trial_source(db, user, protocol):
    authorize_protocol(db, user, protocol)
    plan = protocol_plan(protocol.payload)
    teams = protocol_teams(protocol)
    resolution = resolve(db, user, plan, teams)
    records = implementation_records(db, user, protocol)
    # The source digest binds independent corroboration and corrections as well
    # as released measurement cells. Protected implementation counts stay out.
    implementation = [{'id': row['id'], 'team_id': row['team_id'], 'stage': row['stage'], 'window_id': row['window_id'],
                       'state': row['state'], 'version': row['version'], 'superseded': row['superseded'],
                       'release_status': row['release_status'], 'input_hash': row['input_hash'],
                       'reviewer_id': row['reviewer_id'], 'reviewed_at': row['reviewed_at']} for row in records]
    # A prospective protocol is approved before interventions are created. The
    # intervention's frozen evaluation-plan reference links later execution
    # without editing or retrospectively re-registering the approved protocol.
    linked = []
    explicit = set(protocol.payload['intervention_ids'])
    for intervention in db.scalars(select(Intervention).where(Intervention.org_id == user.org_id)):
        if intervention.id not in explicit and intervention.evaluation_plan.get('protocol_id') != protocol.id:
            continue
        scope(db, user, [intervention.team_id, *intervention.evaluation_plan.get('comparison_team_ids', [])])
        if intervention.team_id not in protocol.payload['treated_team_ids']:
            raise HTTPException(422, 'A linked implementation team differs from the approved assignment.')
        if (intervention.start_date, intervention.end_date) != (protocol.payload['start_date'], protocol.payload['end_date']):
            raise HTTPException(422, 'Linked implementation dates differ from the approved protocol.')
        linked.append({'id': intervention.id, 'team_id': intervention.team_id, 'version': intervention.version,
                       'status': intervention.status, 'fidelity': intervention.fidelity,
                       'completion_evidence_hash': digest(intervention.completion_evidence),
                       'evaluation_plan_hash': digest(intervention.evaluation_plan)})
    linked.sort(key=lambda value: value['id'])
    source = {'protocol_id': protocol.id, 'protocol_version': protocol.version, 'protocol_input_hash': protocol.input_hash,
              'measure_reference': reference(plan), 'team_ids': teams,
              'baseline_periods': plan.baseline_periods, 'followup_periods': plan.followup_periods,
              'baseline_wave_ids': plan.baseline_wave_ids, 'followup_wave_ids': plan.followup_wave_ids,
              'measurement_definition': resolution['measure'], 'cells': source_rows(resolution),
              'implementation': implementation, 'interventions': linked,
              'source_snapshot_hash': digest(protocol.source_snapshot)}
    return plan, resolution, records, source


def evaluate_protocol(db, user, protocol):
    require_role(user, ANALYSTS)
    if protocol.state != 'approved':
        raise HTTPException(409, 'Independent approval of the frozen protocol is required before evaluation.')
    if protocol.payload['design'] == 'pre_post':
        raise HTTPException(422, 'Use the linked intervention’s direct-growth evaluation for this one-team protocol.')
    synthetic = db.get(Organization, user.org_id).synthetic
    if not synthetic and date.today().isoformat() < protocol.payload['review_date']:
        raise HTTPException(422, 'Wait until the approved review date before evaluating the follow-up observations.')
    plan, resolved, records, source = _trial_source(db, user, protocol)
    before, after = window_ids(plan)
    by = windows(db, user, plan)
    ordered = sorted(before + after, key=lambda key: (by[key]['start_date'], key))
    before = [key for key in ordered if key in before]
    after = [key for key in ordered if key in after]
    assignment = protocol.payload
    treated = list(assignment['treated_team_ids'])
    controls = list(assignment['comparison_team_ids'])
    cells = {(row['team_id'], row.get('window_id') or row.get('period')): row
             for row in resolved['rows'] if row.get('status') == 'released'}
    complete = {team for team in treated + controls if all((team, window) in cells for window in ordered)}
    kept_t, kept_c = [team for team in treated if team in complete], [team for team in controls if team in complete]
    rows = []
    for team in sorted(complete):
        for index, window in enumerate(ordered):
            cell = cells[(team, window)]
            rows.append({'team_id': team, 'period': index, 'treated': team in treated,
                         'outcome': cell.get('value_native', cell.get('native_mean', cell.get('value')))})
    released_implementation = {(row['team_id'], row['stage']) for row in records if row['state'] == 'verified'
        and not row['superseded'] and row['release_status'] == 'released'}
    implementation_gaps = [{'team_id': team, 'stage': stage} for team in treated for stage in ('delivery', 'application')
        if (team, stage) not in released_implementation]
    failures = []
    if min(len(before), len(after)) < 2:
        failures.append('At least two baseline and two follow-up waves are required by the team-level estimator.')
    if resolved.get('compatible') is False:
        failures.append('The primary measurement definitions or versions are incompatible.')
    if min(len(kept_t), len(kept_c)) < assignment['minimum_teams_per_arm']:
        failures.append('Too few complete independent teams remain for the prespecified minimum in each arm.')
    arm_coverage = {'treated': 100 * len(kept_t) / len(treated), 'comparison': 100 * len(kept_c) / len(controls)}
    if min(arm_coverage.values()) < assignment['minimum_coverage_percent']:
        failures.append('Complete-team coverage falls below the prespecified threshold in at least one arm.')
    linked_teams = {row['team_id'] for row in source['interventions'] if row['status'] in ('completed', 'evaluated', 'closed')}
    if not synthetic and (set(treated) - linked_teams):
        failures.append('Every real treated team needs a linked, confirmed completed intervention.')
    if not synthetic and implementation_gaps:
        failures.append('Independently corroborated, released delivery and application counts are missing for one or more treated teams.')
    from .experiments import ExperimentIn, calculate as calculate_trial
    calculation_protocol = {'design': assignment['design'], 'outcome_name': resolved['measure']['label'],
        'outcome_unit': unit_of(resolved['measure']), 'intervention_start': len(before),
        'lower_is_better': direction_of(resolved['measure']) == 'lower', 'assignment_document': assignment['assignment_document'],
        'assumptions': assignment['assumptions'],
        'implementation_evidence': 'Corroborated implementation record references are frozen in source_provenance; review the reported gaps separately.',
        'intervention_ids': [row['id'] for row in source['interventions']], 'synthetic': synthetic, 'preregistered': protocol.prospective}
    if failures:
        result = {'status': 'inconclusive', 'method': assignment['design'], 'outcome': resolved['measure']['label'],
                  'unit': unit_of(resolved['measure']), 'effect': None, 'confidence_interval_95': None,
                  'observed_change': None, 'beneficial_direction': None, 'p_value': None,
                  'treated_team_count': len(kept_t), 'comparison_team_count': len(kept_c),
                  'synthetic': synthetic, 'review_status': 'unreviewed', 'validated_organizational_impact': False,
                  'limitations': failures, 'trend': [], 'estimator_version': 'governed-growth-trial-v1.0.0'}
    else:
        result = calculate_trial(ExperimentIn(title=protocol.title, protocol=calculation_protocol, observations=rows))
        result = {**result, 'status': 'calculated', 'estimator_version': 'governed-growth-trial-v1.0.0 / ' + result['estimator_version']}
        if result.get('standard_error', 0) <= max(1e-12, abs(result['effect']) * 1e-12):
            # Degenerate fictional or rounded team changes do not justify a
            # perfectly precise confidence interval for organizational impact.
            result.update(confidence_interval_95=None, p_value=None, degrees_of_freedom=None,
                          uncertainty_status='between_team_variance_unresolved')
            result['limitations'].append('Between-team variance is zero or numerically unresolved. The effect is retained descriptively; an artificial point confidence interval and p-value are withheld.')
    limitations = [*result['limitations'],
        'Four teams per arm is a computational floor, not evidence of adequate statistical power. The prospectively documented power and precision plan still needs expert review.',
        'Teams, not respondent rows or repeated waves, are the independent analysis units. Team means have equal weight; respondent-weighted descriptive rollups answer a different question.',
        'Complete-case selection can change the estimand and bias estimates. Incomplete and protected teams are disclosed; missing outcomes are not imputed.',
        'Wave labels are mapped explicitly to ordered observations. Trend diagnostics use elapsed days; the primary team pre/post means do not treat repeated windows as independent teams.',
        'The practical target and coverage thresholds are protocol choices, not universal success standards.',
        'Measurement collection dates do not change the registered recall period. Long recall items and delayed retention outcomes cannot be interpreted as a short-pilot response without a suitable follow-up horizon.',
        'Delivery or assessment counts do not establish a change in growth perceptions or durable transfer. Retention and other delayed outcomes need separate follow-up.']
    if implementation_gaps:
        limitations.append('Some delivery or application corroboration is absent. Synthetic calculations remain test fixtures and cannot establish executed workplace activity.')
    if not protocol.prospective:
        limitations.append('This is not a prospectively approved organizational trial; any synthetic or retrospective status remains explicit.')
    if assignment['design'] == 'cluster_randomized':
        limitations.append('Allocation is the independently reviewed, documented team assignment. Software does not verify that external randomization occurred without interference.')
    # The legacy calculator numbers waves for its complete-panel contract. For
    # its pretrend diagnostic replace that spacing with actual calendar days.
    if result['status'] == 'calculated':
        import numpy as np
        from .experiments import _welch
        times = np.array([(date.fromisoformat(by[key]['start_date']) - date.fromisoformat(by[before[0]]['start_date'])).days for key in before])
        slopes = {}
        for team in kept_t + kept_c:
            values = [cells[(team, key)].get('value_native', cells[(team, key)].get('native_mean', cells[(team, key)].get('value'))) for key in before]
            slopes[team] = float(np.polyfit(times, values, 1)[0])
        trend = _welch(np.array([slopes[team] for team in kept_t]), np.array([slopes[team] for team in kept_c]))
        result['pretrend_slope_difference'] = trend[0]
        result['pretrend_interval_95'] = trend[1]
        result['pretrend_time_unit'] = 'calendar day'
        result['trend'] = [{**point, 'window_id': ordered[point['period']], 'start_date': by[ordered[point['period']]]['start_date']} for point in result['trend']]
    result.update(measure=resolved['measure'], measure_reference=reference(plan), unit=unit_of(resolved['measure']),
        followup_end_date=max(by[key]['end_date'] for key in after),
        baseline_wave_ids=plan.baseline_wave_ids, followup_wave_ids=plan.followup_wave_ids,
        baseline_reporting_periods=plan.baseline_periods, followup_reporting_periods=plan.followup_periods,
        target_assessment=target_assessment(plan.target, result.get('observed_change'), result.get('effect'), result.get('confidence_interval_95')),
        source_provenance=source, provenance_hash=digest(source),
        coverage={phase: {'treated': coverage(resolved, treated, ids), 'comparison': coverage(resolved, controls, ids)}
            for phase, ids in [('baseline', before), ('followup', after)]},
        complete_team_coverage_percent=arm_coverage, planned_treated_team_ids=treated, planned_comparison_team_ids=controls,
        excluded_incomplete_team_ids=sorted(set(treated + controls) - complete), implementation_gaps=implementation_gaps,
        implementation_evidence=records, manager_decision_rubric=assignment['manager_decision_rubric'],
        prospective=protocol.prospective, limitations=limitations, validated_organizational_impact=False)
    calculation_protocol.update(growth_protocol_id=protocol.id, growth_protocol_version=protocol.version,
        measure_reference=reference(plan), target=assignment['target'], registered_source=True,
        source_provenance_hash=digest(source), all_planned_team_ids=protocol_teams(protocol))
    payload = {'protocol': calculation_protocol, 'observations': rows, 'source_provenance': source}
    experiment = Experiment(org_id=user.org_id, title=protocol.title, protocol=calculation_protocol,
        observations=rows, input_hash=digest(payload), result=result, creator_id=user.id)
    db.add(experiment)
    db.flush()
    audit(db, user, 'growth_trial_calculated', experiment.id, {'protocol_id': protocol.id, 'protocol_version': protocol.version,
        'input_hash': experiment.input_hash, 'status': result['status'], 'attributable': False})
    db.commit()
    return experiment


def authorize_trial_source(db, user, experiment):
    source = experiment.result.get('source_provenance')
    protocol_id = experiment.protocol.get('growth_protocol_id')
    if not protocol_id or not source:
        raise HTTPException(409, 'A governed growth evaluation needs its frozen protocol and released measurement provenance.')
    scope(db, user, source.get('team_ids', []))
    protocol = entity(db, GrowthProtocol, protocol_id, user)
    if protocol.state != 'approved' or protocol.input_hash != source.get('protocol_input_hash'):
        raise HTTPException(409, 'The evaluation’s protocol is no longer the approved frozen version.')
    _, _, _, current = _trial_source(db, user, protocol)
    if digest(current) != experiment.result.get('provenance_hash'):
        raise HTTPException(409, 'Released measurements or corroborated implementation evidence changed. Create a new evaluation before using or reviewing this result.')
    return experiment


router = APIRouter(prefix='/api/v1/growth', tags=['growth-protocols'])
U = Annotated[User, Depends(current_user)]
D = Annotated[Session, Depends(get_db)]


@router.get('/protocols')
def protocols(user: U, db: D):
    allowed = set(scope(db, user))
    result = []
    for row in db.scalars(select(GrowthProtocol).where(GrowthProtocol.org_id == user.org_id).order_by(GrowthProtocol.created_at.desc(), GrowthProtocol.version.desc())):
        if not set(protocol_teams(row)).issubset(allowed):
            continue
        try:
            authorize_protocol(db, user, row)
        except HTTPException as exc:
            if exc.status_code in (403, 404, 409):
                continue
            raise
        result.append(protocol_view(row))
    return result


@router.post('/protocols')
def add_protocol(request: GrowthProtocolIn, user: U, db: D):
    return protocol_view(create_protocol(db, user, request))


@router.get('/protocols/{protocol_id}')
def read_protocol(protocol_id: str, user: U, db: D):
    return protocol_view(authorize_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user)))


@router.post('/protocols/{protocol_id}/versions')
def version_protocol(protocol_id: str, request: GrowthProtocolIn, user: U, db: D):
    return protocol_view(create_protocol(db, user, request, entity(db, GrowthProtocol, protocol_id, user)))


@router.post('/protocols/{protocol_id}/submit')
def submit(protocol_id: str, request: VersionIn, user: U, db: D):
    return protocol_view(submit_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user), request))


@router.post('/protocols/{protocol_id}/review')
def review(protocol_id: str, request: ProtocolReviewIn, user: U, db: D):
    return protocol_view(review_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user), request))


@router.get('/protocols/{protocol_id}/evidence')
def read_evidence(protocol_id: str, user: U, db: D):
    protocol = authorize_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user))
    return implementation_records(db, user, protocol)


@router.post('/protocols/{protocol_id}/evidence')
def add_evidence(protocol_id: str, request: DeliveryIn, user: U, db: D):
    return delivery_view(record_delivery(db, user, entity(db, GrowthProtocol, protocol_id, user), request))


@router.post('/evidence/{record_id}/review')
def corroborate(record_id: str, request: ProtocolReviewIn, user: U, db: D):
    return delivery_view(review_delivery(db, user, entity(db, GrowthDeliveryRecord, record_id, user), request))


@router.post('/protocols/{protocol_id}/evaluate')
def run_trial(protocol_id: str, user: U, db: D):
    row = evaluate_protocol(db, user, entity(db, GrowthProtocol, protocol_id, user))
    return {column.name: getattr(row, column.name) for column in row.__table__.columns}
