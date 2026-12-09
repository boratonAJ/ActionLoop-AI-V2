import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import engine, get_db
from app.main import app
from app.models import Audit, Intervention, Task, User
from app.security import access_token


PREFIX = '/api/v1'
CONTEXT = {'period': '2026-Q3', 'revision': 1, 'team_ids': []}
REASON = 'Review the measured pattern and operational trade-offs before changing the team practice.'


@pytest.fixture(scope='module')
def phase_database(database, tmp_path_factory):
    """Keep new interventions and reporting quarters out of the shared seed fixture."""
    path = tmp_path_factory.mktemp('action-workflow') / 'snapshot.db'
    with sqlite3.connect(engine.url.database) as source, sqlite3.connect(path) as target:
        source.backup(target)
    isolated = create_engine(f'sqlite:///{path}')
    sessions = sessionmaker(bind=isolated)

    def test_session():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = test_session
    try:
        yield sessions
    finally:
        app.dependency_overrides.pop(get_db)
        isolated.dispose()


@pytest.fixture
def db(phase_database):
    with phase_database() as session:
        yield session


@pytest.fixture
def actors(db):
    clients = {name: TestClient(app, headers={'Authorization': 'Bearer ' + access_token(db.get(User, 'usr_'+name))})
               for name in ('analyst', 'approver', 'admin', 'care')}
    try:
        yield clients
    finally:
        for client in clients.values():
            client.close()


def post(client, path, body=None, status=200):
    response = client.post(PREFIX + path, json=body)
    assert response.status_code == status, response.text
    return response.json()


def recommendation(client):
    return post(client, '/agent/ask', {
        'question': 'Which team needs attention this quarter, and why?', 'context': CONTEXT,
    })


def draft(result):
    return {**{key: value for key, value in result['proposal'].items() if key != 'notice'}, 'owner': 'Pilot coordinator'}


def transition(client, intervention, status, code=200, **kwargs):
    return post(client, f"/interventions/{intervention['id']}/transition", {
        'status': status, 'version': intervention['version'], 'reason': REASON, **kwargs,
    }, code)


def execute(analyst, approver, plan, record_event=False):
    intervention = post(analyst, '/interventions', plan)
    iid = intervention['id']
    task = post(analyst, f'/interventions/{iid}/tasks', {
        'title': 'Confirm pilot check-in completion', 'owner': plan['owner'], 'due_date': plan['end_date'],
    })
    intervention = transition(analyst, intervention, 'submitted')
    intervention = transition(approver, intervention, 'under_review')
    intervention = transition(approver, intervention, 'approved')
    intervention = transition(analyst, intervention, 'active')
    if record_event:
        post(analyst, f'/interventions/{iid}/progress', {
            'note': 'Fictional scheduling change in adjacent teams during the pilot.',
            'event_type': 'concurrent_event', 'event_date': plan['start_date'], 'fidelity': 0,
        })
    assert analyst.patch(PREFIX + f"/tasks/{task['id']}", json={
        'done': True, 'completion_note': 'Simulated pilot delivery checked.',
    }).status_code == 200
    return transition(analyst, intervention, 'completed', fidelity=85,
                      completion_evidence='Implementation completed as a fictional historical replay.')


def detail(client, iid):
    response = client.get(PREFIX + f'/interventions/{iid}')
    assert response.status_code == 200
    return response.json()


def test_typed_manager_case_reaches_an_evidence_linked_decision(actors):
    analyst, approver = actors['analyst'], actors['approver']

    def ask(question, previous=None):
        request = {'question': question, 'context': CONTEXT}
        if previous:
            context = previous['visualization_plan']['filters']
            request.update(conversation_id=previous['conversation_id'], reply_to=previous['turn_id'],
                           context={**context, 'revision': context['revision'] + (not previous['clarification'])})
        return post(analyst, '/agent/ask', request)

    pending = ask('Do engagement and performance move together?')
    assert pending['clarification']['type'] == 'association_outcome' and not pending['evidence_ids']
    attendance = ask('Missing work is what I care about', pending)
    assert attendance['clarification'] is None and attendance['data']['outcome'] == 'absence_rate'
    assert attendance['analytical_evidence']['period'] == '2026-Q3' and attendance['evidence_ids']
    previous_quarter = ask('What about the previous quarter?', attendance)
    assert previous_quarter['intent'] == 'association' and previous_quarter['data']['outcome'] == 'absence_rate'
    assert previous_quarter['context']['period'] == '2026-Q2'

    priority = ask('If we can help just one team in 2026-Q3, where should we start?', previous_quarter)
    assert priority['intent'] == 'attention' and priority['context']['period'] == '2026-Q3'
    team = priority['visualization_plan']['highlighted_team_ids'][0]
    proposal = ask('What could we try first?', priority)
    assert proposal['intent'] == 'recommendation' and proposal['context']['team_ids'] == [team]
    assert proposal['proposal']['team_id'] == team and len(proposal['action_basis']['options']) >= 2
    assert proposal['citations'] and proposal['evidence_ids']
    insight = post(analyst, '/insights', {'turn_id': proposal['turn_id'], 'verification_note': REASON})
    plan = {**draft(proposal), 'insight_id': insight['id'], 'title': 'Shift review pilot case'}

    intervention = execute(analyst, approver, plan, record_event=True)
    iid = intervention['id']
    assert detail(analyst, iid)['workflow']['can_evaluate'] is True
    assert detail(approver, iid)['workflow']['can_evaluate'] is False
    evaluation = post(analyst, f'/interventions/{iid}/evaluate')
    assert evaluation['result']['status'] == 'calculated'
    assert evaluation['result']['concurrent_events'] and not evaluation['result']['validated_attributable_impact']
    summary = ask('Did the Shift review pilot case make a difference?', proposal)
    assert summary['intent'] == 'evaluation' and summary['data']['intervention_id'] == iid and summary['evidence_ids']
    reviewed = detail(approver, iid)
    assert reviewed['workflow']['transitions'] == ['closed']
    assert detail(analyst, iid)['workflow']['transitions'] == []
    transition(approver, reviewed['intervention'], 'closed', disposition='adapt', evaluation_id=evaluation['id'])
    recorded = detail(analyst, iid)
    assert recorded['insight']['id'] == insight['id'] and recorded['decisions'][-1]['disposition'] == 'adapt'
    assert recorded['decisions'][-1]['evaluation_id'] == evaluation['id']
    assert recorded['workflow']['transitions'] == []
    lesson = post(analyst, '/lessons', {'evaluation_id': evaluation['id'],
                  'text': 'The fictional scheduling change and delivery check informed the decision to adapt.'})
    assert detail(analyst, iid)['lessons'] == [{'id': lesson['id'], 'state': 'draft', 'own': True, 'can_review': False}]
    assert detail(approver, iid)['lessons'][0]['can_review'] is True
    post(approver, f"/lessons/{lesson['id']}/review", {'approve': True, 'note': REASON})
    assert detail(analyst, iid)['lessons'][0]['state'] == 'approved'


def test_revision_handoff_and_independent_reviewer_permissions(actors):
    admin, approver, analyst = actors['admin'], actors['approver'], actors['analyst']
    plan = draft(recommendation(admin))
    intervention = post(admin, '/interventions', plan)
    iid = intervention['id']
    assert detail(admin, iid)['workflow']['transitions'] == ['submitted']
    assert not detail(analyst, iid)['workflow']['can_edit']
    intervention = transition(admin, intervention, 'submitted')
    assert detail(admin, iid)['workflow']['is_proposer']
    assert detail(admin, iid)['workflow']['transitions'] == []
    transition(admin, intervention, 'under_review', 403)
    assert detail(approver, iid)['workflow']['transitions'] == ['under_review']
    intervention = transition(approver, intervention, 'under_review')
    returned = transition(approver, intervention, 'revision_requested')
    handoff = detail(admin, iid)
    assert handoff['workflow']['transitions'] == ['draft'] and handoff['workflow']['can_edit']
    assert handoff['decisions'][-1]['reason'] == REASON
    revised = transition(admin, returned, 'draft')
    resubmitted = transition(admin, revised, 'submitted')
    assert resubmitted['status'] == 'submitted' and not detail(approver, iid)['workflow']['current_approval']


def test_verified_insight_is_independent_and_recommendation_has_two_options(actors, db):
    analyst, approver = actors['analyst'], actors['approver']
    result = recommendation(analyst)
    basis = result['action_basis']
    assert len(basis['options']) >= 2
    assert basis['signal'] == result['local_answer']['summary']
    assert basis['period'] == '2026-Q3' and basis['scope'] and basis['limitations']
    assert result['citations'] and result['retrieval']['status'] == 'matched'
    assert all(source['version'] and source['excerpt'] for source in result['citations'])
    request = {'turn_id': result['turn_id'], 'verification_note': 'Checked coverage, the prior quarter and the source limits.'}
    before = db.scalar(select(func.count()).select_from(Intervention))
    post(approver, '/insights', request, 403)
    post(actors['care'], '/insights', request, 404)
    saved = post(analyst, '/insights', request)
    assert post(analyst, '/insights', request)['id'] == saved['id']
    assert saved['evidence_ids'] == result['evidence_ids']
    assert saved['finding']['classification'] == 'synthetic'
    assert db.scalar(select(func.count()).select_from(Intervention)) == before
    assert analyst.delete(PREFIX + '/agent/history/' + result['turn_id']).status_code == 204
    assert any(row['id'] == saved['id'] for row in approver.get(PREFIX + '/insights').json())
    assert all(row['id'] != saved['id'] for row in actors['care'].get(PREFIX + '/insights').json())
    intervention = post(analyst, '/interventions', {**draft(result), 'insight_id': saved['id']})
    assert detail(approver, intervention['id'])['insight']['id'] == saved['id']


def test_launch_requires_approval_record_and_draft_dates_are_checked(actors, db):
    analyst = actors['analyst']
    plan = draft(recommendation(analyst))
    post(analyst, '/interventions', {**plan, 'review_date': '2020-01-01'}, 422)
    post(analyst, '/interventions', {**plan, 'end_date': '2026-09-30', 'review_date': '2026-10-01'}, 422)
    post(analyst, '/interventions', {**plan, 'start_date': '2025-10-01'}, 422)
    intervention = post(analyst, '/interventions', plan)
    transition(analyst, intervention, 'active', 409)
    stored = db.get(Intervention, intervention['id'])
    stored.status = 'approved'  # Represent a historical fixture with an approval label only.
    db.commit()
    transition(analyst, intervention, 'active', 409)


def test_delete_disposable_draft_keeps_evidence_and_review_history(actors, db):
    analyst, approver = actors['analyst'], actors['approver']
    proposal = draft(recommendation(analyst))
    item = post(analyst, '/interventions', proposal)
    iid = item['id']
    task = post(analyst, f'/interventions/{iid}/tasks', {
        'title': 'Check the draft design', 'owner': item['owner'], 'due_date': item['end_date'],
    })

    def portfolio(client):
        return {row['id']: row for row in client.get(PREFIX+'/interventions').json()}

    def remove(client, record, version=None):
        return client.delete(PREFIX+f"/interventions/{record['id']}", params={'version':version or record['version']})

    assert portfolio(analyst)[iid]['can_delete'] is True
    assert portfolio(analyst)[iid]['created_at'] == item['created_at']
    assert portfolio(approver)[iid]['can_delete'] is False
    assert remove(approver, item).status_code == 403
    assert remove(actors['care'], item).status_code == 404
    assert remove(analyst, item, item['version']+1).status_code == 409
    assert remove(analyst, item).status_code == 204
    assert iid not in portfolio(analyst)
    assert db.get(Task, task['id']) is None
    assert analyst.get(PREFIX+'/evidence/'+item['evidence_ids'][0]).status_code == 200
    assert db.scalar(select(Audit).where(Audit.entity_id==iid, Audit.action=='intervention_draft_deleted'))

    reviewed = post(analyst, '/interventions', proposal)
    reviewed = transition(analyst, reviewed, 'submitted')
    assert remove(analyst, reviewed).status_code == 409
    reviewed = transition(approver, reviewed, 'under_review')
    reviewed = transition(approver, reviewed, 'revision_requested')
    reviewed = transition(analyst, reviewed, 'draft')
    assert portfolio(analyst)[reviewed['id']]['can_delete'] is False
    assert remove(analyst, reviewed).status_code == 409


@pytest.mark.parametrize('disposition', ['continue', 'adapt', 'stop', 'inconclusive'])
def test_final_dispositions_attach_the_authorized_evaluation(actors, disposition):
    analyst, approver = actors['analyst'], actors['approver']
    recommendation_result = recommendation(analyst)
    intervention = execute(analyst, approver, draft(recommendation_result), record_event=True)
    iid = intervention['id']
    record = post(analyst, f'/interventions/{iid}/evaluate')
    result = record['result']
    assert result['status'] == 'calculated' and result['validated_attributable_impact'] is False
    assert result['coverage']['baseline']['treated']['eligible'] == 3
    assert result['coverage']['followup']['treated']['eligible'] == 2
    assert result['concurrent_events'][0]['date'] == intervention['start_date']
    intervention = detail(approver, iid)['intervention']
    if disposition == 'continue':
        transition(approver, intervention, 'closed', 422)
        transition(approver, intervention, 'closed', 409, disposition=disposition, evaluation_id='wrong')
        transition(approver, intervention, 'closed', 422, disposition=disposition, evaluation_id=record['id'],
                   reason='The pilot caused improved outcomes across the organization.')
    closed = transition(approver, intervention, 'closed', disposition=disposition, evaluation_id=record['id'])
    assert closed['status'] == 'closed'
    transition(approver, closed, 'closed', 409, disposition='stop', evaluation_id=record['id'])
    events = detail(analyst, iid)
    assert events['decisions'][-1]['disposition'] == disposition
    assert events['decisions'][-1]['evaluation_id'] == record['id']
    assert next(event['actor_name'] for event in events['decisions'] if event['to_status'] == 'approved')
    if disposition == 'continue':
        earlier = recommendation(analyst)['action_basis']['prior_evaluations']
        assert record['id'] in {item['id'] for item in earlier}


def test_missing_followup_is_recorded_without_an_estimate(actors):
    analyst, approver, admin = actors['analyst'], actors['approver'], actors['admin']
    plan = draft(recommendation(analyst))
    for quarter in ('2029-Q1', '2029-Q2'):
        post(admin, '/admin/periods', {'period': quarter})
    plan['evaluation_plan'].update(method='pre_post', followup_periods=['2029-Q1', '2029-Q2'], comparison_team_ids=[])
    plan['review_date'] = '2029-06-30'
    intervention = execute(analyst, approver, plan)
    iid = intervention['id']
    evaluation = post(analyst, f'/interventions/{iid}/evaluate')
    result = evaluation['result']
    assert result['status'] == 'inconclusive' and result['trend'] == []
    assert 'observed_change' not in result and 'estimated_incremental_effect' not in result
    assert result['coverage']['followup']['treated'] == {'planned': 2, 'eligible': 0, 'missing': 2, 'protected': 0}
    assert 'missing' in result['limitations'][0].lower()
    current = detail(approver, iid)['intervention']
    transition(approver, current, 'closed', 422, disposition='continue', evaluation_id=evaluation['id'])
    transition(approver, current, 'closed', disposition='inconclusive', evaluation_id=evaluation['id'])
