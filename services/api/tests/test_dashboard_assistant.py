import pytest
from sqlalchemy import or_, select

from app.analytics import dashboard
from app.models import Observation, Team, User
from app.schemas import Context

PATH = '/api/v1/agent/ask'
BASE = Context(period='2026-Q3', revision=9).model_dump()
ORG = 'org_demo'


def ask(client, question='Why did this metric change?', *, context=BASE, source='kpi:engagement',
        metric='engagement', snapshot=None, org=ORG, status=200, **controls):
    response = client.post(PATH, json={
        'question': question,
        'context': context,
        'dashboard_context': {
            'org_id': org, 'source_id': source, 'metric': metric,
            'filters': context if snapshot is None else snapshot, **controls,
        },
    })
    assert response.status_code == status, response.text
    return response.json()


def assert_evidence(result):
    evidence = result['analytical_evidence']
    assert all(evidence[key] for key in (
        'scope', 'period', 'metric', 'definition', 'sample', 'method', 'baseline', 'limitations', 'source_type'))
    return evidence


def test_recalculates_kpi_and_describes_aggregate_contributions(actors, db):
    filters = {**BASE, 'department_id': 'org_demo_d0_0', 'unit_id': 'org_demo_u0'}
    reply = ask(actors['analyst'], 'Which team contributed most to this result?', context=filters)
    expected = dashboard(db, db.get(User, 'usr_analyst'), Context.model_validate(filters))
    kpi = next(kpi for kpi in expected['kpis'] if kpi['key'] == 'engagement')
    data = reply['data']
    assert (data['value'], data['comparison'], data['change']) == (kpi['value'], kpi['previous'], kpi['change'])
    assert sum(row['contribution'] for row in data['contributions']) == pytest.approx(data['change'], abs=.01)
    department_teams = set(db.scalars(select(Team.id).where(Team.department_id == filters['department_id'])))
    assert {row['team_id'] for row in data['contributions']}.issubset(department_teams)
    assert reply['intent'] == 'dashboard'
    assert reply['context'] == reply['visualization_plan']['filters'] == filters
    assert reply['dashboard_context']['source_id'] == 'kpi:engagement'
    assert data['contributions'][0]['team'] in reply['answer']['summary']
    evidence = assert_evidence(reply)
    assert 'Department' in evidence['scope'] and evidence['period'] == '2026-Q3'
    assert evidence['baseline'] == '2026-Q2'
    assert 'fictional demonstration data' in evidence['source_type']
    assert any('arithmetic' in item for item in evidence['limitations'])
    assert 'What should I investigate next?' in reply['follow_up_questions']
    assert reply['local_answer'] == reply['answer']


@pytest.mark.parametrize('changed', [
    {'period': '2026-Q2'}, {'revision': 10}, {'team_ids': ['org_demo_t004']}, {'department_id': 'org_demo_d0_1'},
])
def test_stale_chart_snapshot_is_rejected(actors, changed):
    result = ask(actors['analyst'], context={**BASE, **changed}, snapshot=BASE,
                 source='chart:engagement_trend', status=409)
    assert 'filters changed' in result['detail']


def test_rejects_conflicting_filters_and_cross_organization_items(actors):
    client = actors['analyst']
    ask(client, context={**BASE, 'department_id': 'org_demo_d0_0', 'unit_id': 'org_demo_u1'}, status=422)
    ask(client, context={**BASE, 'department_id': 'org_demo_d0_0', 'team_ids': ['org_demo_t004']}, status=422)
    ask(client, org='org_care', status=404)
    ask(client, metric='turnover_rate', source='chart:engagement_trend', status=422)
    ask(client, lag=1, status=422)
    ask(actors['manager'], context={**BASE, 'team_ids': ['org_demo_t029']}, status=403)


def test_missing_and_protected_observations_are_explained(actors, db):
    protected = db.scalar(select(Observation).where(
        Observation.org_id == ORG,
        or_(Observation.headcount < 10, Observation.responses < 10)))
    assert protected
    result = ask(actors['analyst'], context={**BASE, 'team_ids': [protected.team_id], 'period': protected.period})
    assert result['data']['value'] is None
    assert result['data']['coverage'] == {'eligible': 0, 'missing': 0, 'protected': 1}
    assert result['data']['change'] is None and not result['evidence_ids']
    assert 'unavailable' in result['answer']['summary'].lower()
    assert 'denominator' in result['answer']['recommended_next_steps'][0]
    assert assert_evidence(result)['sample'] == '0 released observations with metric data'


def test_missing_comparison_baseline_does_not_fabricate_a_change(actors):
    reply = ask(actors['analyst'], context={**BASE, 'period': '2022-Q4'})
    assert reply['data']['value'] is not None and reply['data']['change'] is None
    assert assert_evidence(reply)['baseline'] == 'No earlier registered quarter'
    assert 'earlier quarter' in reply['answer']['recommended_next_steps'][0]


def test_unsupported_dashboard_question_cannot_trigger_another_analysis(actors, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('An unsupported question must not calculate evidence.')
    monkeypatch.setattr('app.assistant_evidence.metric_analysis', unexpected)
    for question in ('What is the weather?', 'Which employee is at risk?', 'Why did payroll change?',
                     'Why did turnover change?', 'Why did stock price change?', 'Why did this change in 2026-Q2?', 'Why did this metric change in 2026-Q5?',
                     'Why did this change in Corporate Services?', 'Why did this metric change for team Unknown?'):
        reply = ask(actors['analyst'], question)
        assert reply['intent'] == 'abstain' and not reply['data'] and not reply['evidence_ids']
        assert assert_evidence(reply)['sample'] == 'No analysis ran for this question'
        assert reply['answer']['recommended_next_steps']


def test_association_chart_carries_controls_and_avoids_team_attribution(actors):
    reply = ask(actors['analyst'], 'Which team contributed most to this result?',
                source='chart:dimension_association', metric='turnover_rate', lag=1, method='fixed_effects')
    assert reply['data']['lag'] == 1 and reply['data']['method'] == 'fixed_effects'
    assert 'does not allocate' in reply['answer']['summary']
    evidence = assert_evidence(reply)
    assert 'fixed effects' in evidence['method']
    assert '1 quarter' in evidence['baseline'] and 'team-quarter pairs' in evidence['sample']


@pytest.mark.parametrize('question', [
    'Which team needs attention this quarter, and why?',
    'What changed in engagement this quarter?',
    'Compare teams by engagement',
    'Which engagement dimensions changed the most?',
    'Which engagement dimensions are associated with attendance?',
    'What feedback themes are increasing?',
    'Which teams improved engagement but did not improve productivity?',
    'What have we learned from previous interventions?',
])
def test_standalone_analytical_answers_have_evidence(actors, question):
    response = actors['analyst'].post(PATH, json={'question': question, 'context': BASE})
    assert response.status_code == 200
    assert_evidence(response.json())


def test_investigate_next_leads_to_a_coverage_answer_for_the_same_item(actors):
    client = actors['analyst']
    filters = {**BASE, 'department_id': 'org_demo_d0_0'}
    first = ask(client, 'What should I investigate next?', context=filters)
    assert first['data']['investigation_step'] == 'next'
    follow_up = 'Which observations are missing from this comparison?'
    assert follow_up in first['follow_up_questions']

    coverage = ask(client, follow_up, context=filters)
    assert coverage['intent'] == 'dashboard' and coverage['data']['investigation_step'] == 'coverage'
    assert coverage['dashboard_context'] == first['dashboard_context']
    assert coverage['data']['coverage'] == first['data']['coverage']
    assert coverage['data']['baseline_coverage'] == first['data']['baseline_coverage']
    assert 'missing data' in coverage['answer']['summary']
    assert any('2026-Q2' in item and 'protected' in item for item in coverage['answer']['observations'])
