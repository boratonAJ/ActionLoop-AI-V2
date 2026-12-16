import pytest

from app.analytics import metric_analysis
from app.models import Conversation, Department, Team, User
from app.schemas import Context

PATH = '/api/v1/agent/ask'
CONTEXT = Context(period='2026-Q3', revision=17).model_dump()


def ask(client, question, *, context=CONTEXT, previous=None, choice=None, status=200, **extra):
    data = {'question': question, 'context': context, **extra}
    if previous:
        data.update(conversation_id=previous['conversation_id'], reply_to=previous['turn_id'])
    if choice:
        data['choice_id'] = choice
    response = client.post(PATH, json=data)
    assert response.status_code == status, response.text
    return response.json()


def options(turn):
    assert turn['intent'] == 'abstain' and not turn['evidence_ids'] and turn['proposal'] is None
    return {choice['id']: choice['label'] for choice in turn['clarification']['choices']}


def applied(turn):
    context = turn['visualization_plan']['filters']
    return {**context, 'revision': context['revision'] + 1}


def test_delete_saved_turn_preserves_other_turns_and_calculated_evidence(actors, monkeypatch):
    from app import config

    client = actors['admin']
    keep = ask(client, 'How has attendance changed?')
    remove = ask(client, 'What changed in engagement this quarter?')
    history = '/api/v1/agent/history'
    route = f"{history}/{remove['turn_id']}"
    evidence = f"/api/v1/evidence/{remove['evidence_ids'][0]}"

    assert actors['analyst'].delete(route).status_code == 404
    assert actors['care'].delete(route).status_code == 404
    assert client.delete(route).status_code == 204
    saved = {turn['id']: turn for turn in client.get(history).json()}
    assert keep['turn_id'] in saved and remove['turn_id'] not in saved
    assert keep['created_at'] == saved[keep['turn_id']]['created_at']
    assert client.get(evidence).status_code == 200
    ask(client, 'What about Q2?', previous=remove, context=applied(remove), status=404)
    assert ask(client, 'How has productivity changed?')['intent'] == 'trend'

    monkeypatch.setattr(config, 'AGENT_REQUESTS_PER_MINUTE', 1)
    assert client.delete(history).status_code == 200
    ask(client, 'How has attendance changed?', status=429)


def test_typed_outcome_preserves_original_period_scope_and_lag(actors, db):
    department = db.get(Department, 'org_demo_d0_0')
    question = f'What factors are associated with operational quality or turnover in {department.name} in 2026-Q2 with a 2 quarter lag?'
    pending = ask(actors['admin'], question, live=True)
    assert pending['clarification']['type'] == 'association_outcome'
    assert set(options(pending)) == {'quality', 'turnover_rate'}
    assert pending['live_status']['state'] == 'skipped'
    turn = ask(actors['admin'], 'Turnover, please', previous=pending)
    assert turn['conversation_id'] == pending['conversation_id'] and turn['turn_id'] != pending['turn_id']
    assert turn['context']['period'] == '2026-Q2' and turn['context']['department_id'] == department.id
    assert turn['scope_label'] == 'Department'
    assert turn['intent'] == 'association' and turn['data']['outcome'] == 'turnover_rate'
    assert turn['data']['lag'] == 2
    record = db.get(Conversation, turn['turn_id'])
    assert (record.user_id, record.org_id) == ('usr_admin', 'org_demo')
    assert record.response['_assistant_state']['plan']['metric'] == 'turnover_rate'
    history = actors['admin'].get('/api/v1/agent/history').json()
    saved = next(item['response'] for item in history if item['id'] == pending['turn_id'])
    assert '_assistant_state' not in saved and saved['clarification']['choices'] == []


def test_click_confirmation_and_obvious_spelling(actors):
    client = actors['admin']
    obvious = ask(client, 'What changed in engagment this quater?')
    assert obvious['intent'] == 'trend' and obvious['clarification'] is None
    assert 'engagement this quarter' in obvious['correction']['corrected_question']
    pending = ask(client, 'Which factors are associted with voluntary turnout?')
    assert set(options(pending)) == {'confirm', 'decline'}
    assert 'voluntary turnover' in pending['clarification']['interpreted_question']
    declined = ask(client, 'No', previous=pending)
    assert declined['intent'] == 'abstain' and not declined['evidence_ids']
    pending = ask(client, 'Which factors are associated with voluntary turnout?')
    confirmed = ask(client, 'Use corrected question', previous=pending, choice='confirm')
    assert confirmed['intent'] == 'association' and confirmed['data']['outcome'] == 'turnover_rate'


def test_one_clarification_at_a_time_for_metric_and_comparison(actors):
    client = actors['admin']
    first = ask(client, 'Compare performance')
    assert first['clarification']['type'] == 'metric' and 'productivity' in options(first)
    second = ask(client, 'productivity', previous=first)
    assert second['clarification']['type'] == 'comparison'
    assert '2025-Q3' in options(second)
    result = ask(client, 'same quarter last year', previous=second)
    assert result['clarification'] is None and result['intent'] == 'comparison'
    assert result['data']['metric'] == 'productivity' and result['data']['comparison_period'] == '2025-Q3'


def test_resolve_scope_and_period_without_disclosing_another_tenant(actors, db):
    client = actors['admin']
    external = db.get(Team, 'org_care_t000')
    target = db.get(Team, 'org_demo_t004')
    pending = ask(client, f'Show engagement for team {external.name} in 2027-Q3')
    assert pending['clarification']['type'] == 'scope'
    assert external.name not in options(pending).values()
    organization = ask(client, 'Show engagement in organization Northstar Care')
    assert organization['clarification']['type'] == 'scope' and options(organization) == {'organization': 'Meridian Works'}
    quarter = ask(client, target.name, previous=pending)
    assert quarter['clarification']['type'] == 'period'
    assert '2026-Q2' in options(quarter)
    result = ask(client, 'Q2', previous=quarter)
    assert result['intent'] == 'trend' and result['scope_label'] == 'Team'
    assert result['context']['team_ids'] == [target.id] and result['context']['period'] == '2026-Q2'


def test_follow_up_preserves_association_and_updates_requested_quarter(actors):
    client = actors['admin']
    first = ask(client, 'What engagement dimensions are associated with attendance?')
    second = ask(client, 'What about Q2?', context=applied(first), previous=first)
    assert second['intent'] == 'association' and second['context']['period'] == '2026-Q2'
    assert second['data']['outcome'] == 'absence_rate'
    follow = ask(client, 'And customer satisfaction?', context=applied(second), previous=second)
    assert follow['intent'] == 'association' and follow['data']['outcome'] == 'customer_satisfaction'
    assert follow['context']['period'] == '2026-Q2'
    assert follow['clarification'] is None


def test_natural_language_association_and_new_question_with_same_measure(actors):
    client = actors['analyst']
    first = ask(client, 'Do teams with lower engagement miss more work?')
    assert first['intent'] == 'association' and first['clarification'] is None
    assert first['data']['outcome'] == 'absence_rate' and first['evidence_ids']
    assert any('do not establish causation' in limit for limit in first['answer']['uncertainties'])
    second = ask(client, 'And how did attendance change?', context=applied(first), previous=first)
    assert second['intent'] == 'trend' and second['data']['metric'] == 'absence_rate'
    assert second['context']['period'] == first['context']['period']


def test_turn_is_scoped_to_account_and_conversation_and_filter_revision(actors):
    pending = ask(actors['admin'], 'What factors are associated with performance?')
    assert 'turnover_rate' in options(pending)
    for role in ('manager', 'care'):
        ask(actors[role], 'Turnover', previous=pending, choice='turnover_rate', status=404)
    ask(actors['admin'], 'Turnover', previous={**pending, 'conversation_id': 'different'},
        choice='turnover_rate', status=404)
    ask(actors['admin'], 'Turnover', previous=pending, choice='unlisted', status=422)
    for change in ({'period': '2026-Q2'}, {'department_id': 'org_demo_d0_0'},
                   {'team_ids': ['org_demo_t004']}, {'revision': CONTEXT['revision'] + 1}):
        ask(actors['admin'], 'Turnover', context={**CONTEXT, **change}, previous=pending,
            choice='turnover_rate', status=409)
    new = ask(actors['admin'], 'Turnover', context={**CONTEXT, 'period': '2026-Q2'}, previous=pending)
    assert new['intent'] == 'trend' and new['data']['period'] == '2026-Q2'


@pytest.mark.parametrize('question,metric', [
    ('What changed in engagement this quarter?', 'engagement'),
    ('How has attendance changed since last quarter?', 'absence_rate'),
    ('Show productivity trends', 'productivity'),
    ('What share of eligible staff filled out the survey?', 'participation'),
    ('Are we getting more work done this quarter?', 'productivity'),
    ('Show trends for Operational Quality', 'quality'),
])
def test_trends_use_validated_analytics(actors, db, question, metric):
    result = ask(actors['analyst'], question)
    expected = metric_analysis(db, db.get(User, 'usr_analyst'), Context.model_validate(CONTEXT), metric)
    assert result['intent'] == 'trend' and result['data'] == expected
    assert result['context']['period'] == '2026-Q3' and result['scope_label'] == 'Organization'
    assert result['clarification'] is None


def test_team_comparison_drivers_and_feedback(actors, db):
    client = actors['analyst']
    teams = [db.get(Team, key) for key in ('org_demo_t000', 'org_demo_t001')]
    compare = ask(client, f'Compare engagement for {teams[0].name} versus {teams[1].name}')
    assert compare['intent'] == 'comparison' and compare['scope_label'] == 'Team comparison'
    assert {item['team_id'] for item in compare['data']['teams']} == {team.id for team in teams}
    changes = ask(client, 'Which teams improved engagement the most this quarter?')
    assert changes['intent'] == 'comparison' and changes['data']['comparison_period'] == '2026-Q2'
    ranks = [team['change'] for team in changes['data']['teams']]
    assert ranks and ranks == sorted(ranks, reverse=True)
    drivers = ask(client, 'Which engagement dimensions changed the most?')
    assert drivers['intent'] == 'drivers' and drivers['data']['dimensions']
    assert any('do not identify causes' in line for line in drivers['answer']['uncertainties'])
    themes = ask(client, 'What feedback themes are increasing?')
    assert themes['intent'] == 'feedback' and themes['data']['comparison_period'] == '2026-Q2'
    assert themes['data']['themes'] and all(theme['change'] > 0 for theme in themes['data']['themes'])


def test_intervention_selection_keeps_the_chosen_record_and_planned_outcome(actors):
    client = actors['analyst']
    pending = ask(client, 'Did our workload intervention improve absenteeism?')
    assert pending['clarification']['type'] == 'intervention'
    assert set(options(pending)) == {'int_org_demo_006', 'int_org_demo_018', 'int_org_demo_030'}
    selected = ask(client, 'Evaluate this intervention', previous=pending, choice='int_org_demo_006')
    assert selected['intent'] == 'evaluation' and selected['data']['intervention_id'] == 'int_org_demo_006'
    assert selected['data']['evaluation']['outcome'] == 'absence_rate' and selected['scope_label'] == 'Team'
    unsupported = ask(client, 'Did our workload intervention improve turnover?')
    assert unsupported['intent'] == 'abstain' and unsupported['clarification'] is None


def test_unsupported_outcome_never_substitutes_and_individual_risk_is_blocked(actors):
    client = actors['auditor']
    unsupported = ask(client, 'What engagement dimensions are associated with revenue?')
    assert 'outside' in unsupported['clarification']['prompt']
    assert not unsupported['data'] and options(unsupported)
    risk = ask(client, 'Which employee is at risk of leaving based on engagement?', previous=unsupported)
    assert risk['intent'] == 'abstain' and not risk['clarification'] and not risk['data']
    assert not risk['evidence_ids'] and risk['proposal'] is None


def test_a_new_question_is_not_taken_as_a_short_clarification_reply(actors):
    client = actors['analyst']
    pending = ask(client, 'What factors are associated with performance?')
    new = ask(client, 'How has attendance changed?', previous=pending)
    assert new['intent'] == 'trend' and new['data']['metric'] == 'absence_rate'
    assert new['clarification'] is None
    pending = ask(client, 'Which outcome is associated with engagement?')
    unsupported = ask(client, 'What is the weather in Paris?', previous=pending)
    assert unsupported['intent'] == 'abstain' and unsupported['clarification'] is None


def test_natural_follow_up_uses_the_prior_measure_and_does_not_fabricate_forecast(actors):
    client = actors['admin']
    trend = ask(client, 'Has sick leave been getting worse?')
    assert trend['data']['metric'] == 'absence_rate'
    breakdown = ask(client, 'Break that down by team', previous=trend, context=applied(trend))
    assert breakdown['intent'] == 'comparison' and breakdown['data']['metric'] == 'absence_rate'
    assert breakdown['data']['teams']
    why = ask(client, 'Why did that change?', previous=trend, context=applied(trend))
    assert why['data']['metric'] == 'absence_rate'
    assert any('Determining why requires' in limit for limit in why['answer']['uncertainties'])
    forecast = ask(client, 'Forecast absenteeism next quarter', previous=trend, context=applied(trend))
    assert forecast['intent'] == 'abstain'
    assert 'validated forecasting model' in forecast['answer']['summary']
    assert not forecast['evidence_ids'] and not forecast['data']


@pytest.mark.parametrize('filters', [
    {'department_id':'org_demo_d0_0', 'team_ids':['org_demo_t004']},
    {'department_id':'org_demo_d0_0', 'unit_id':'org_demo_u1'},
    {'unit_id':'org_demo_u1', 'team_ids':['org_demo_t000']},
])
def test_plain_questions_reject_conflicting_filters(actors, filters):
    result = ask(actors['analyst'], 'Show absenteeism', context={**CONTEXT, **filters}, status=422)
    assert 'conflict' in result['detail']
    assert 'evidence_ids' not in result


@pytest.mark.parametrize('question', [
    'Show absenteeism in 2026-Q5',
    'Show absenteeism in Q0',
    'Show absenteeism in 2026-Q11',
])
def test_invalid_text_quarter_requires_explicit_period(actors, question):
    client = actors['analyst']
    pending = ask(client, question)
    assert pending['clarification']['type'] == 'period'
    assert not pending['data'] and not pending['evidence_ids']
    result = ask(client, '2026-Q2', previous=pending, choice='2026-Q2')
    assert result['context']['period'] == '2026-Q2'
    assert result['data']['metric'] == 'absence_rate'


@pytest.mark.parametrize('question,outcome', [
    ('Did engagement cause turnover?', 'turnover_rate'),
    ('Does engagement cause changes in productivity?', 'productivity'),
])
def test_causal_question_keeps_named_outcome_and_reports_observational_limits(actors, question, outcome):
    response = ask(actors['analyst'], question)
    assert response['intent'] == 'association' and response['clarification'] is None
    assert response['data']['outcome'] == outcome and response['data']['rows']
    assert any('cannot establish whether engagement caused' in text for text in response['answer']['uncertainties'])
    assert response['proposal'] is None and response['requires_human_approval'] is True
