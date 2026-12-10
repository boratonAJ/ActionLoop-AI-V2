"""Direct measurement, protocol governance and end-to-end learning regressions.

All observations are fictional. These checks demonstrate computation and access
controls, not valid instruments, delivered organizational change or causal impact.
"""
from copy import deepcopy
import json
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.db import engine, get_db
from app.main import app
from app.models import Dimension, Evidence, Evaluation, Experiment, Intervention, Organization, User
from app.growth_models import GrowthDefinition, GrowthReading, GrowthWave
from app.growth_measurements import seed_demo
from app.schemas import EvaluationPlan
from app.security import access_token
from app.evaluation import calculate

P = '/api/v1'
NOTE = 'Independently reviewed the frozen definitions, dates, sources, assignment and limitations.'
TEAMS = [f'org_demo_t{i:03d}' for i in range(8)]
WAVES = [f'growth_demo_wave_{i}' for i in range(1, 5)]
REF = {'measure_id': 'growth_demo_definition_v1::development_opportunity', 'definition_version': '1.0'}


@pytest.fixture
def growth_workspace(database, tmp_path):
    path = tmp_path / 'growth-evaluation.db'
    with sqlite3.connect(engine.url.database) as source, sqlite3.connect(path) as target:
        source.backup(target)
    isolated = create_engine(f'sqlite:///{path}')
    sessions = sessionmaker(bind=isolated, expire_on_commit=False)
    def session_override():
        with sessions() as session:
            yield session
    app.dependency_overrides[get_db] = session_override
    with sessions() as db:
        seed_demo(db)
        for index, team in enumerate(TEAMS):
            db.add(Evidence(id=f'growth_test_ev_{index}', org_id='org_demo', team_ids=[team], period='2026-Q1',
                metric='registered_growth', value={'fixture': 'Authorized baseline and implementation source', 'team': team},
                definition='Fictional source for governance acceptance.', source='Local synthetic acceptance fixture', dataset_fingerprint=str(index)*64))
        db.commit()
        clients = {name: TestClient(app, headers={'Authorization': 'Bearer ' + access_token(db.get(User, 'usr_' + name)),
            'X-Requested-With': 'ActionLoop', 'Origin': 'http://testserver'}) for name in ('analyst', 'approver', 'admin', 'manager', 'care')}
    try:
        yield clients, sessions
    finally:
        for client in clients.values():
            client.close()
        app.dependency_overrides.pop(get_db)
        isolated.dispose()


def load(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def post(user, path, payload=None, status=200):
    return load(user.post(P + path, json=payload), status)


def growth_plan(**changes):
    value = {'outcome': 'registered_growth', 'method': 'difference_in_differences', 'measure_reference': REF,
        'baseline_periods': [], 'followup_periods': [], 'baseline_wave_ids': WAVES[:2], 'followup_wave_ids': WAVES[2:],
        'comparison_team_ids': [TEAMS[4]], 'assumptions': 'Teams are compared descriptively; no parallel trends or causal attribution are assumed.',
        'target': {'value': .2, 'unit': 'native points (1–5)', 'direction': 'higher', 'basis': 'adjusted_effect',
                   'rationale': 'A contextual pilot target declared before reading the comparison; not a universal cutoff.'}}
    return {**deepcopy(value), **changes}


def protocol_payload(**changes):
    text = 'Record a specific, voluntary team development practice and independently corroborate its evidence.'
    value = {'title': 'Fictional direct growth pilot', 'goal': text, 'mechanism': text, 'skill_definition': text,
        'delivery_plan': text, 'application_opportunity': text, 'application_evidence_rule': text, 'guardrails': text,
        'design': 'difference_in_differences', 'measure_reference': REF, 'target': growth_plan()['target'],
        'treated_team_ids': TEAMS[:4], 'comparison_team_ids': TEAMS[4:],
        'baseline_periods': [], 'followup_periods': [], 'baseline_wave_ids': WAVES[:2], 'followup_wave_ids': WAVES[2:],
        'start_date': '2026-03-01', 'end_date': '2026-03-31', 'review_date': '2026-05-29',
        'assignment_document': 'Existing team allocation is prespecified in this fictional comparison; it is not randomized.',
        'comparator_rationale': 'Choose comparable operational teams before looking at the follow-up measurements.',
        'assumptions': 'Stable measurement, no spillovers and plausible parallel trends require independent review and remain unverified.',
        'power_plan': 'Four teams per arm is only the computational floor; this fictional pilot does not establish sufficient power.',
        'minimum_coverage_percent': 80, 'minimum_teams_per_arm': 4,
        'manager_decision_rubric': {'continue_criteria': text, 'adapt_criteria': text, 'stop_criteria': text, 'uncertainty_criteria': text},
        'intervention_ids': [], 'evidence_ids': ['growth_test_ev_0'], 'registration_timing': 'prospective'}
    return {**deepcopy(value), **changes}


def approved_protocol(users, **changes):
    row = post(users['admin'], '/growth/protocols', protocol_payload(**changes))
    row = post(users['admin'], f'/growth/protocols/{row["id"]}/submit', {'version': row['version']})
    row = post(users['approver'], f'/growth/protocols/{row["id"]}/review', {'version': row['version'], 'approve': True, 'note': NOTE})
    return row


def intervention(plan, **changes):
    return SimpleNamespace(id='not-persisted-computation-fixture', team_id=TEAMS[0], start_date='2026-03-01',
        end_date='2026-03-31', review_date='2026-05-29', fidelity=80, costs={'delivery': 100},
        evaluation_plan=plan, **changes)


def test_legacy_plan_serialization_is_identical_and_mixed_time_contracts_rejected():
    original = {'outcome': 'absence_rate', 'method': 'difference_in_differences',
        'baseline_periods': ['2025-Q1', '2025-Q2'], 'followup_periods': ['2025-Q4', '2026-Q1'],
        'comparison_team_ids': [TEAMS[1]], 'assumptions': 'Preserve the original quarterly evaluation plan unchanged.'}
    assert EvaluationPlan.model_validate(original).model_dump(mode='json') == original
    with pytest.raises(ValueError):
        EvaluationPlan.model_validate({**original, 'baseline_wave_ids': [WAVES[0]]})
    with pytest.raises(ValueError):
        EvaluationPlan.model_validate(growth_plan(baseline_periods=['2025-Q4']))
    with pytest.raises(ValueError):
        EvaluationPlan.model_validate(growth_plan(measure_reference=None))


def test_legacy_growth_uses_own_dimension_and_count_not_engagement(growth_workspace):
    _, sessions = growth_workspace
    from app.models import Observation
    periods = ['2025-Q1', '2025-Q2', '2025-Q4', '2026-Q1']
    plan = {'outcome': 'custom_growth_development', 'method': 'pre_post', 'baseline_periods': periods[:2],
        'followup_periods': periods[2:], 'comparison_team_ids': [], 'assumptions': 'A descriptive growth comparison; other engagement dimensions must not substitute.'}
    with sessions() as db:
        user = db.get(User, 'usr_analyst')
        for period, score in zip(periods, [40, 50, 70, 80]):
            obs = db.scalar(select(Observation).where(Observation.team_id == TEAMS[0], Observation.period == period))
            obs.engagement, obs.responses, obs.headcount = 55, 40, 50
            dimension = db.scalar(select(Dimension).where(Dimension.observation_id == obs.id, Dimension.name == 'Growth and Development'))
            dimension.score, dimension.n = score, 12
        db.commit()
        iv = SimpleNamespace(id='legacy-direct', team_id=TEAMS[0], start_date='2025-07-01', end_date='2025-09-30',
            review_date='2026-04-01', fidelity=75, costs={'delivery': 0}, evaluation_plan=plan)
        result = calculate(db, user, iv)
        assert result['status'] == 'calculated' and result['observed_change'] == 30
        assert result['measure']['id'] == 'custom_growth_development' and result['unit'] == 'points'
        old = calculate(db, user, SimpleNamespace(**{**vars(iv), 'evaluation_plan': {**plan, 'outcome': 'engagement'}}))
        assert old['observed_change'] == 0 and 'measure' not in old
        dimension.n = 9
        db.commit()
        withheld = calculate(db, user, iv, record_inconclusive=True)
        assert withheld['status'] == 'inconclusive' and withheld['observed_change'] is None
        assert withheld['coverage']['followup']['treated']['protected'] == 1
        assert len(withheld['source_provenance']['cells']) == 3


def test_registered_wave_evaluation_native_units_targets_dates_and_frozen_sources(growth_workspace):
    _, sessions = growth_workspace
    with sessions() as db:
        user = db.get(User, 'usr_analyst')
        result = calculate(db, user, intervention(growth_plan()))
        assert result['observed_change'] == pytest.approx(.27)
        assert result['estimated_incremental_effect'] == pytest.approx(.22)
        assert result['unit'] == 'native points (1–5)' and result['confidence_interval'] is None
        assert result['followup_end_date'] == '2026-05-28' and result['followup_periods'] == []
        assert result['target_assessment']['meets_target'] is True and result['validated_attributable_impact'] is False
        assert all(1 <= cell['value_native'] <= 5 and cell['n_valid'] == 18 for cell in result['source_provenance']['cells'])
        assert result['provenance_hash'] and result['measure']['definition_version'] == '1.0'
        for target in ({**growth_plan()['target'], 'unit': 'percent'}, {**growth_plan()['target'], 'direction': 'lower'}):
            with pytest.raises(HTTPException) as error:
                calculate(db, user, intervention(growth_plan(target=target)))
            assert error.value.status_code == 422
        with pytest.raises(HTTPException):
            calculate(db, user, intervention(growth_plan(measure_reference={**REF, 'definition_version': '2.0'})))
        wave = db.get(GrowthWave, WAVES[2])
        wave.start_date = '2026-03-15'
        db.commit()
        withheld = calculate(db, user, intervention(growth_plan()), record_inconclusive=True)
        assert withheld['status'] == 'inconclusive' and withheld['estimated_incremental_effect'] is None


def test_frozen_native_measurements_keep_precision_for_source_reauthorization(growth_workspace):
    _, sessions = growth_workspace
    from app.growth_evaluation import authorize_frozen_evaluation
    with sessions() as db:
        user = db.get(User, 'usr_analyst')
        row = db.scalar(select(GrowthReading).where(GrowthReading.team_id == TEAMS[0], GrowthReading.wave_id == WAVES[0],
            GrowthReading.measure_key == 'development_opportunity'))
        row.native_mean = 3.123456789
        db.commit()
        result = calculate(db, user, intervention(growth_plan()))
        frozen = json.loads(json.dumps(result))
        matching = next(cell for cell in frozen['source_provenance']['cells'] if cell['team_id'] == TEAMS[0] and cell['wave_id'] == WAVES[0])
        assert matching['value_native'] == 3.123456789
        authorize_frozen_evaluation(db, user, SimpleNamespace(result=frozen))


def test_protocol_independent_review_versioning_and_complete_scope(growth_workspace):
    users, sessions = growth_workspace
    draft = post(users['admin'], '/growth/protocols', protocol_payload())
    post(users['admin'], f'/growth/protocols/{draft["id"]}/submit', {'version': 9}, 409)
    post(users['admin'], f'/growth/protocols/{draft["id"]}/submit', {'version': 1})
    post(users['admin'], f'/growth/protocols/{draft["id"]}/review', {'version': 1, 'approve': True, 'note': NOTE}, 403)
    reviewed = post(users['approver'], f'/growth/protocols/{draft["id"]}/review', {'version': 1, 'approve': True, 'note': NOTE})
    assert reviewed['state'] == 'approved' and reviewed['prospective'] is False
    version = post(users['admin'], f'/growth/protocols/{draft["id"]}/versions', protocol_payload(title='Revised future growth pilot'))
    assert version['version'] == 2 and version['parent_id'] == draft['id'] and version['state'] == 'draft'
    assert load(users['admin'].get(P + f'/growth/protocols/{draft["id"]}'))['input_hash'] == draft['input_hash']
    post(users['admin'], f'/growth/protocols/{draft["id"]}/versions', protocol_payload(), 409)
    load(users['care'].get(P + f'/growth/protocols/{draft["id"]}'), 404)
    with sessions() as db:
        db.get(User, 'usr_manager').team_ids = TEAMS[:7]
        db.commit()
    load(users['manager'].get(P + f'/growth/protocols/{draft["id"]}'), 403)
    assert load(users['manager'].get(P + '/growth/protocols')) == []


def test_implementation_counts_corroboration_corrections_and_complementary_privacy(growth_workspace):
    users, _ = growth_workspace
    protocol = approved_protocol(users)
    body = {'team_id': TEAMS[0], 'stage': 'application', 'window_id': WAVES[2], 'eligible_count': 50,
        'assessed_count': 40, 'achieved_count': 30, 'source_refs': ['growth_test_ev_0'],
        'source_description': 'Fictional assessment roster checked against a frozen authorized aggregate source.',
        'interpretation': 'Application was assessed under the documented rubric; this does not imply a growth perception effect.',
        'recorded_on': '2026-04-28', 'minutes_spent': 90}
    path = f'/growth/protocols/{protocol["id"]}/evidence'
    post(users['admin'], path, {**body, 'achieved_count': 41}, 422)
    row = post(users['admin'], path, body)
    assert row['release_status'] == 'released' and row['coverage_percent'] == 80 and row['achievement_percent'] == 75
    post(users['admin'], f'/growth/evidence/{row["id"]}/review', {'version': 1, 'approve': True, 'note': NOTE}, 403)
    verified = post(users['approver'], f'/growth/evidence/{row["id"]}/review', {'version': 1, 'approve': True, 'note': NOTE})
    assert verified['state'] == 'verified'
    post(users['admin'], path, body, 409)
    protected = post(users['admin'], path, {**body, 'achieved_count': 9, 'supersedes_id': row['id']})
    assert protected['version'] == 2 and protected['release_status'] == 'protected'
    assert protected['payload']['achieved_count'] is None and protected['coverage_percent'] is None and protected['input_hash'] is None
    assert protected['payload']['interpretation'] is None
    listed = load(users['admin'].get(P + path))
    assert next(item for item in listed if item['id'] == row['id'])['superseded'] is True


def test_governed_trial_builds_panel_from_native_released_measurements_and_checks_lineage(growth_workspace):
    users, sessions = growth_workspace
    protocol = approved_protocol(users)
    trial = post(users['analyst'], f'/growth/protocols/{protocol["id"]}/evaluate')
    result = trial['result']
    assert result['status'] == 'calculated' and result['effect'] == pytest.approx(.22)
    assert len(trial['observations']) == 32 and result['treated_team_count'] == result['comparison_team_count'] == 4
    assert all(1 <= row['outcome'] <= 5 for row in trial['observations'])
    assert result['source_provenance']['team_ids'] == TEAMS and result['pretrend_time_unit'] == 'calendar day'
    assert result['target_assessment']['meets_target'] and not result['validated_organizational_impact']
    assert result['confidence_interval_95'] is None and result['p_value'] is None
    assert trial['protocol']['registered_source'] and not trial['protocol']['preregistered']
    post(users['analyst'], f'/experiments/{trial["id"]}/review', {'approve': True, 'note': NOTE}, 403)
    reviewed = post(users['approver'], f'/experiments/{trial["id"]}/review', {'approve': True, 'note': NOTE})
    assert reviewed['state'] == 'reviewed' and not reviewed['result']['validated_organizational_impact']
    with sessions() as db:
        reading = db.scalar(select(GrowthReading).where(GrowthReading.wave_id == WAVES[3], GrowthReading.team_id == TEAMS[7],
            GrowthReading.measure_key == 'development_opportunity'))
        reading.valid_n = 9
        db.commit()
    load(users['analyst'].get(P + '/experiments/' + trial['id']), 409)
    assert trial['id'] not in {row['id'] for row in load(users['analyst'].get(P + '/experiments'))}
    updated = post(users['analyst'], f'/growth/protocols/{protocol["id"]}/evaluate')
    assert updated['result']['status'] == 'inconclusive' and updated['result']['effect'] is None
    assert updated['result']['confidence_interval_95'] is None and updated['result']['target_assessment']['meets_target'] is None
    assert updated['result']['coverage']['followup']['comparison']['protected'] == 1
    with sessions() as db:
        # The protected/excluded team must still be authorized for every read.
        db.get(User, 'usr_manager').team_ids = TEAMS[:7]
        db.commit()
    load(users['manager'].get(P + '/experiments/' + updated['id']), 403)
    post(users['approver'], f'/experiments/{updated["id"]}/review', {'approve': True, 'note': NOTE})
    load(users['analyst'].get(P + '/benefits/template/' + updated['id']), 409)


def test_randomized_adapter_counts_teams_not_response_rows_and_keeps_target_uncertainty(growth_workspace):
    users, sessions = growth_workspace
    with sessions() as db:
        for row in db.scalars(select(GrowthReading).where(GrowthReading.team_id == TEAMS[0])):
            row.valid_n = row.responded_n = row.eligible_n = 1000
            row.unscored_n = row.missing_n = 0
        db.commit()
    protocol = approved_protocol(users, design='cluster_randomized',
        assignment_document='Fictional team allocation recorded before this test; this is not evidence of real randomization.')
    result = post(users['analyst'], f'/growth/protocols/{protocol["id"]}/evaluate')['result']
    assert result['effect'] == pytest.approx(.22)
    assert result['treated_team_count'] == result['comparison_team_count'] == 4
    assert result['standard_error'] > .07 and result['confidence_interval_95'][0] < .2 < result['confidence_interval_95'][1]
    assert result['target_assessment']['meets_target'] is True
    assert result['target_assessment']['uncertainty'] == 'interval_crosses_target'
    assert result['validated_organizational_impact'] is False


def test_real_raw_panels_rejected_and_retrospective_protocol_discloses_implementation_gaps(growth_workspace):
    users, sessions = growth_workspace
    payload = load(users['analyst'].get(P + '/experiments/template'))
    with sessions() as db:
        db.get(Organization, 'org_demo').synthetic = False
        db.get(GrowthDefinition, 'growth_demo_definition_v1').synthetic = False
        db.commit()
    payload['protocol']['synthetic'] = False
    raw = post(users['analyst'], '/experiments', payload)
    assert raw['result']['source_status'] == 'unverified_raw_panel' and raw['result']['review_eligible'] is False
    assert raw['review_eligible'] is False
    post(users['approver'], f'/experiments/{raw["id"]}/review', {'approve': True, 'note': NOTE}, 409)
    with sessions() as db:
        # Model a pre-upgrade pending real panel that has no new metadata.
        historical = db.get(Experiment, raw['id'])
        historical.protocol = deepcopy(payload['protocol'])
        old_protocol = deepcopy(historical.protocol)
        db.commit()
    legacy = load(users['analyst'].get(P + '/experiments/' + raw['id']))
    assert legacy['protocol'] == old_protocol and legacy['review_eligible'] is False
    post(users['approver'], f'/experiments/{raw["id"]}/review', {'approve': True, 'note': NOTE}, 409)
    with sessions() as db:
        historical = db.get(Experiment, raw['id'])
        assert historical.protocol == old_protocol and historical.state == 'calculated'
        historical.state = 'reviewed'
        historical.reviewer_id = 'usr_approver'
        db.commit()
    assert load(users['analyst'].get(P + '/experiments/' + raw['id']))['state'] == 'reviewed'
    payload['protocol']['outcome_name'] = 'Direct growth opportunity'
    post(users['analyst'], '/experiments', payload, 422)
    post(users['admin'], '/growth/protocols', protocol_payload(), 422)
    protocol = approved_protocol(users, registration_timing='retrospective')
    trial = post(users['analyst'], f'/growth/protocols/{protocol["id"]}/evaluate')
    assert trial['result']['status'] == 'inconclusive' and trial['result']['effect'] is None
    assert trial['result']['synthetic'] is False and trial['result']['prospective'] is False
    assert len(trial['result']['implementation_gaps']) == 8
    assert any('confirmed completed intervention' in note for note in trial['result']['limitations'])


def test_end_to_end_growth_intervention_inconclusive_learning_and_honest_closure(growth_workspace):
    users, sessions = growth_workspace
    request = {'team_id': TEAMS[0], 'title': 'Practice a development conversation',
        'problem': 'The team needs clearer development opportunities and a chance to apply a selected skill.',
        'mechanism': 'Provide coached practice followed by an independently observed application opportunity.',
        'owner': 'Fictional pilot coordinator', 'start_date': '2026-03-01', 'end_date': '2026-03-31', 'review_date': '2026-05-29',
        'safeguards': 'Keep participation voluntary and publish only authorized aggregate measurements.',
        'costs': {'delivery': 100}, 'evidence_ids': ['growth_test_ev_0'], 'evaluation_plan': growth_plan(),
        'risks': 'Timing, missing measurement and concurrent operational changes limit inference.'}
    iv = post(users['analyst'], '/interventions', request)
    task = post(users['analyst'], f'/interventions/{iv["id"]}/tasks', {'title': 'Record fictional coached practice',
        'owner': request['owner'], 'due_date': request['end_date']})
    for state, actor in [('submitted', 'analyst'), ('under_review', 'approver'), ('approved', 'approver'), ('active', 'analyst')]:
        iv = post(users[actor], f'/interventions/{iv["id"]}/transition', {'status': state, 'version': iv['version'], 'reason': NOTE})
    load(users['analyst'].patch(P + '/tasks/' + task['id'], json={'done': True, 'completion_note': 'Fictional delivery has a documented operational receipt.'}))
    iv = post(users['analyst'], f'/interventions/{iv["id"]}/transition', {'status': 'completed', 'version': iv['version'],
        'reason': NOTE, 'fidelity': 80, 'completion_evidence': 'Fictional implementation completed with documented receipt and application checks.'})
    with sessions() as db:
        row = db.scalar(select(GrowthReading).where(GrowthReading.team_id == TEAMS[0], GrowthReading.wave_id == WAVES[3],
            GrowthReading.measure_key == 'development_opportunity'))
        row.valid_n = 9
        db.commit()
    evaluation = post(users['analyst'], f'/interventions/{iv["id"]}/evaluate')
    assert evaluation['result']['status'] == 'inconclusive'
    lesson = {'evaluation_id': evaluation['id'], 'text': 'The protected follow-up cell prevents a supported direct growth comparison. Measurement coverage needs review.'}
    post(users['analyst'], '/lessons', lesson, 409)
    accepted = post(users['analyst'], '/lessons', {**lesson, 'category': 'measurement_gap',
        'next_action': 'Register a future follow-up wave and address voluntary response coverage before another review.'})
    post(users['analyst'], f'/lessons/{accepted["id"]}/review', {'approve': True, 'note': NOTE}, 403)
    reviewed = post(users['approver'], f'/lessons/{accepted["id"]}/review', {'approve': True, 'note': NOTE})
    assert reviewed['category'] == 'measurement_gap' and reviewed['source_status'] == 'inconclusive'
    with sessions() as db:
        current = db.get(Intervention, iv['id'])
        version = current.version
    final = {'status': 'closed', 'version': version, 'reason': 'The protected follow-up measurements do not support a conclusion; plan another measurement review.',
             'evaluation_id': evaluation['id'], 'disposition': 'continue'}
    post(users['approver'], f'/interventions/{iv["id"]}/transition', final, 422)
    closed = post(users['approver'], f'/interventions/{iv["id"]}/transition', {**final, 'disposition': 'inconclusive'})
    assert closed['status'] == 'closed'
    with sessions() as db:
        frozen = db.get(Evaluation, evaluation['id']).result
        assert frozen['status'] == 'inconclusive' and frozen['estimated_incremental_effect'] is None
