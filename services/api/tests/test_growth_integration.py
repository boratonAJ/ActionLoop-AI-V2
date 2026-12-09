"""Cross-workspace growth outcomes, historical snapshots and learning lineage."""
from copy import deepcopy
from types import SimpleNamespace

import pytest
from sqlalchemy import select

from app.models import Department, Dimension, Observation, Team, User
from app.reporting_service import render_report
from test_growth_measurements import (workspace, load, prepared, definition_payload,
    aggregate, stage, publish, NOTE)


TEAM = 'org_demo_t000'
CONTEXT = {'period': '2026-Q3', 'team_ids': [TEAM]}


def ask(user, question, context=None, **extra):
    return load(user.post('/api/v1/agent/ask', json={'question': question,
                 'context': context or CONTEXT, **extra}))


def report(user, context=None):
    created = load(user.post('/api/v1/reporting/reports', json={'kind': 'insight',
                  'context': context or CONTEXT, 'recipient_ids': ['usr_executive']}), 201)
    rid = created.get('report', created)['id']
    return load(user.get('/api/v1/reporting/reports/' + rid))


def test_assistant_uses_actual_growth_dimension_not_engagement(workspace):
    users, sessions = workspace
    with sessions() as db:
        observation = db.scalar(select(Observation).where(Observation.team_id == TEAM, Observation.period == '2026-Q3'))
        dimension = db.scalar(select(Dimension).where(Dimension.observation_id == observation.id,
                                                    Dimension.name == 'Growth and Development'))
        observation.engagement, observation.responses, observation.headcount = 82, 40, 50
        dimension.score, dimension.n = 37.5, 12
        db.commit()
    answer = ask(users['analyst'], 'Show employee growth and development results.', live=True)
    growth = answer['data']['growth']
    assert answer['intent'] == 'growth' and answer['clarification'] is None
    assert growth['current']['value'] == 37.5 and growth['current']['valid_n'] == 12
    assert growth['measure']['id'] == 'custom_growth_development'
    assert answer['evidence_ids'] and answer['analytical_evidence']['metric'] == 'Custom Growth and Development'
    assert answer['live_status']['state'] == 'skipped'
    assert '37.50' in answer['answer']['summary'] and '82.00' not in answer['answer']['summary']


def test_pulse_and_application_answers_use_native_units_and_cutoff(workspace):
    users, _ = workspace
    first = ask(users['analyst'], 'Show recent development opportunity pulse results.',
                {'period': '2026-Q1', 'team_ids': [TEAM]})
    later = ask(users['analyst'], 'Show recent development opportunity pulse results.')
    application = ask(users['analyst'], 'Show workplace skill application results.')
    assert first['intent'] == later['intent'] == application['intent'] == 'growth'
    assert first['data']['growth']['current']['end_date'] == '2026-02-28'
    assert later['data']['growth']['current']['end_date'] == '2026-05-28'
    assert later['data']['growth']['current']['value'] == pytest.approx(3.295)
    assert application['data']['growth']['current']['unit'] == 'rubric points (0–4)'
    assert all(row['end_date'] <= '2026-03-31' for row in first['data']['growth']['rows'])


def test_q12_is_never_silently_replaced_by_custom_growth(workspace):
    users, _ = workspace
    answer = ask(users['analyst'], 'Show Q12 growth results.')
    assert answer['intent'] == 'abstain' and answer['clarification'] is None
    assert not answer['evidence_ids'] and not answer['data']
    assert 'authorized' in answer['answer']['summary']
    definition, wave = prepared(users, instrument_key='authorized_fixture', family='authorized_external',
        label='Authorized external item fixture', authorization_note='Simulated authorization for a fictional acceptance test.',
        items=[{'key': 'q12', 'label': 'Q12 growth item (authorized fixture)', 'unit': 'native points',
                'minimum': 1, 'maximum': 5, 'direction': 'higher', 'recall_period': 'Registered source recall window'}])
    native = 4.23456789123
    publish(users, stage(users, definition, wave, [aggregate(key='q12', value=native, valid=20)]))
    answer = ask(users['analyst'], 'Show Q12 growth results.')
    assert answer['intent'] == 'growth' and answer['clarification'] is None
    assert answer['data']['growth']['measure']['family'] == 'authorized_external'
    assert answer['data']['growth']['current']['value'] == native
    assert answer['data']['growth']['measure']['id'] == definition['id'] + '::q12'
    frozen = load(users['analyst'].get('/api/v1/evidence/'+answer['evidence_ids'][0]))
    assert frozen['value']['current']['value'] == native
    captured = report(users['analyst'])
    assert next(entry for entry in captured['snapshot']['growth']['measures'] if entry['measure']['id'] == definition['id']+'::q12')['current']['value'] == native


def test_employee_learning_needs_its_own_measure_and_growth_scope_names_do_not_change_outcome(workspace):
    users, sessions = workspace
    learning = ask(users['analyst'],'Has employee learning improved?')
    assert learning['intent'] == 'abstain' and not learning['data'].get('lessons')
    assert not learning['evidence_ids'] and 'measure' in learning['answer']['summary']
    feedback = ask(users['analyst'],'Show feedback about career development.')
    assert feedback['intent'] == 'feedback'
    with sessions() as db:
        team = db.get(Team, TEAM)
        db.get(Department, team.department_id).name = 'Learning and Development'
        db.commit()
    productivity = ask(users['analyst'],'How has productivity changed in Learning and Development?')
    assert productivity['intent'] == 'trend' and productivity['data']['metric'] == 'productivity'


def test_growth_recommendation_prespecifies_direct_outcome(workspace):
    users, _ = workspace
    answer = ask(users['analyst'], 'Recommend an intervention for employee growth and development.')
    assert answer['intent'] == 'recommendation' and answer['proposal']
    plan = answer['proposal']['evaluation_plan']
    assert plan['outcome'] == plan['measure_reference']['measure_id'] == 'custom_growth_development'
    assert plan['target']['unit'] == 'points' and plan['target']['basis'] == 'observed_change'
    assert 'Provisional' in plan['target']['rationale']
    assert answer['requires_human_approval'] is True


def test_registered_recommendation_never_substitutes_custom_perception_measure(workspace):
    users, _ = workspace
    external = ask(users['analyst'],'Recommend a Q12 growth intervention.')
    assert external['intent']=='abstain' and external['proposal'] is None
    application = ask(users['analyst'],'Recommend a skill application intervention.')
    assert application['intent']=='growth' and application['proposal'] is None
    assert application['data']['growth']['measure']['id'].endswith('::skill_application')
    assert any('exact registered measure' in step for step in application['answer']['recommended_next_steps'])


def test_structured_growth_context_keeps_exact_measure_wave_filters_and_scope(workspace):
    users, _ = workspace
    context={'period':'2026-Q3','team_ids':[TEAM],'revision':3}
    anchor={'measure_id':'growth_demo_definition_v1::skill_application','wave_ids':['growth_demo_wave_2'],
            'filters':context}
    answer=ask(users['analyst'],'What do these measurements show?',context,growth_context=anchor)
    assert answer['intent']=='growth' and answer['data']['growth']['measure']['id']==anchor['measure_id']
    assert answer['data']['growth']['selected_wave_ids']==anchor['wave_ids']
    assert answer['data']['growth']['current']['window_id']=='growth_demo_wave_2'
    assert len(answer['data']['growth']['series'])==1 and answer['data']['growth']['change'] is None
    assert answer['growth_context']['filters']['team_ids']==[TEAM]
    request={'question':'What do these measurements show?','context':context,'growth_context':anchor}
    load(users['analyst'].post('/api/v1/agent/ask',json={**request,'context':{**context,'revision':4}}),409)
    load(users['care'].post('/api/v1/agent/ask',json=request),403)
    bad={**anchor,'wave_ids':['not-an-authorized-wave']}
    load(users['analyst'].post('/api/v1/agent/ask',json={**request,'growth_context':bad}),404)
    unsafe=ask(users['analyst'],'Rank individual employees by risk of quitting.',context,growth_context=anchor)
    assert unsafe['intent']=='abstain' and not unsafe['evidence_ids']


def test_management_report_freezes_native_measure_and_correction_does_not_rewrite_history(workspace):
    users, _ = workspace
    definition, wave = prepared(users)
    initial = publish(users, stage(users, definition, wave, [aggregate(value=2, valid=20)]))
    old = report(users['analyst'])
    measure_id = definition['id'] + '::opportunity'
    entry = next(item for item in old['snapshot']['growth']['measures'] if item['measure']['id'] == measure_id)
    assert old['snapshot']['schema_version'] == 'management-report-v2'
    assert entry['current']['value'] == 2 and entry['current']['unit'] == 'native points'
    assert entry['provenance_hash'] and entry['source_rows'][0]['source_hash']
    publish(users, stage(users, definition, wave, [aggregate(value=4, valid=20)], supersedes_id=initial['id']))
    refreshed = load(users['analyst'].get('/api/v1/reporting/reports/' + old['report']['id']))
    assert refreshed['snapshot'] == old['snapshot']
    assert refreshed['report']['snapshot_hash'] == old['report']['snapshot_hash']
    new = report(users['analyst'])
    assert next(item for item in new['snapshot']['growth']['measures'] if item['measure']['id'] == measure_id)['current']['value'] == 4


def test_measurement_only_team_can_generate_growth_report_without_inventing_operational_kpis(workspace):
    users, sessions = workspace
    with sessions() as db:
        source = db.get(Team, TEAM)
        db.add(Team(id='growth_only_team',org_id='org_demo',name='Fictional measurement-only team',
                    department_id=source.department_id,work_arrangement=source.work_arrangement))
        db.commit()
    definition, wave = prepared(users)
    publish(users, stage(users, definition, wave, [aggregate(team='growth_only_team', value=3.8, valid=20)]))
    value = report(users['analyst'], {'period': '2026-Q3','team_ids':['growth_only_team']})
    assert value['snapshot']['kpis'] == []
    assert value['snapshot']['teams'][0]['engagement'] is None
    assert value['snapshot']['growth']['measures'][0]['current']['value'] == 3.8
    assert 'operational outcomes were not supplied' in value['snapshot']['teams'][0]['warning']


def test_existing_v1_report_snapshot_still_renders_without_growth_fields(workspace):
    users, _ = workspace
    captured = report(users['analyst'])
    legacy = deepcopy(captured['snapshot'])
    legacy.pop('growth')
    legacy['schema_version'] = 'management-report-v1'
    for lesson in legacy.get('lessons', []):
        for key in ('category','source_status','next_action'):
            lesson.pop(key, None)
    value = render_report(SimpleNamespace(subject='Original approved briefing', snapshot=legacy, manager_note=''))
    assert 'Original approved briefing' in value['text'] and 'KEY METRICS' in value['text']
    assert 'GROWTH & DEVELOPMENT MEASURES' not in value['text']


def test_growth_evidence_is_scoped_and_protected_values_do_not_enter_reports(workspace):
    users, _ = workspace
    definition, wave = prepared(users)
    publish(users, stage(users, definition, wave, [aggregate(value=4.9, valid=9, responded=20)]))
    captured = report(users['analyst'])
    assert definition['id'] + '::opportunity' not in {row['measure']['id'] for row in captured['snapshot']['growth']['measures']}
    load(users['care'].get('/api/v1/growth/measurements', params={
        'measure_id':definition['id']+'::opportunity','team_ids':TEAM}),403)
    answer = ask(users['analyst'],'Show employee growth and development results.')
    load(users['care'].get('/api/v1/evidence/'+answer['evidence_ids'][0]),404)


def test_changed_growth_source_cannot_reenter_lessons_retrieval_or_new_reports(workspace):
    from app.models import Intervention
    from app.growth_models import GrowthReading
    from app.rag import eligible_documents
    from test_growth_evaluation import growth_plan
    users, sessions = workspace
    with sessions() as db:
        # This fixture prepares an existing completed record; the full author,
        # reviewer and execution sequence is covered by the workflow suite.
        iv = db.scalar(select(Intervention).where(Intervention.org_id=='org_demo'))
        iv.team_id, iv.status = TEAM, 'completed'
        iv.start_date, iv.end_date, iv.review_date = '2026-03-01','2026-03-31','2026-05-29'
        iv.evaluation_plan = growth_plan()
        iid = iv.id
        db.commit()
    evaluation = load(users['analyst'].post('/api/v1/interventions/'+iid+'/evaluate'))
    assert evaluation['result']['status'] == 'calculated'
    lesson = load(users['analyst'].post('/api/v1/lessons',json={'evaluation_id':evaluation['id'],
        'text':'A descriptive native growth change is recorded for the fictional pilot; the comparison does not establish a causal effect.',
        'category':'outcome','next_action':'Review response coverage and independent implementation evidence before planning a future pilot.'}))
    load(users['approver'].post('/api/v1/lessons/'+lesson['id']+'/review',json={'approve':True,'note':NOTE}))
    with sessions() as db:
        assert 'lesson_source_'+lesson['id'] in {d.id for d in eligible_documents(db,db.get(User,'usr_analyst'))}
        cell = db.scalar(select(GrowthReading).where(GrowthReading.team_id==TEAM,
                         GrowthReading.wave_id=='growth_demo_wave_4',GrowthReading.measure_key=='development_opportunity'))
        cell.native_mean = 4.123456789
        db.commit()
    load(users['analyst'].get('/api/v1/evaluations/'+evaluation['id']),409)
    assert evaluation['id'] not in {e['id'] for e in load(users['analyst'].get('/api/v1/evaluations'))}
    assert lesson['id'] not in {l['id'] for l in load(users['analyst'].get('/api/v1/lessons'))}
    with sessions() as db:
        assert 'lesson_source_'+lesson['id'] not in {d.id for d in eligible_documents(db,db.get(User,'usr_analyst'))}
    answer = ask(users['analyst'],'What lessons have we learned from interventions?')
    assert lesson['id'] not in {l['id'] for l in answer['data']['lessons']}
    captured = report(users['analyst'])
    assert evaluation['id'] not in {e['id'] for e in captured['snapshot']['evaluations']}
    assert captured['snapshot']['omitted_evaluations'] >= 1

