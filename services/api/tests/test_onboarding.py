import csv
import io
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import engine, get_db
from app.ingestion import DIM_COLS
from app.main import app
from app.models import Audit, DatasetOnboarding, Dimension, Observation, Period, User
from app.security import access_token

ROOT = '/api/v1/data/onboarding'
NOTE = 'Verified field mapping, aggregate coverage and the publication scope.'


@pytest.fixture
def workspace(database, tmp_path):
    path = tmp_path / 'onboarding.db'
    with sqlite3.connect(engine.url.database) as source, sqlite3.connect(path) as target:
        source.backup(target)
    isolated = create_engine(f'sqlite:///{path}')
    sessions = sessionmaker(bind=isolated)

    def session_override():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    with sessions() as db:
        index = db.scalar(select(func.max(Period.ordinal)))
        for number in range(1, 4):
            month = number * 3 - 2
            db.add(Period(id=f'2031-Q{number}', ordinal=index + number, start_date=f'2031-{month:02}-01',
                          end_date=f'2031-{month+2:02}-28'))
        db.commit()
        clients = {name: TestClient(app, headers={'Authorization': 'Bearer ' + access_token(db.get(User, 'usr_'+name))})
                   for name in ('analyst', 'approver', 'admin', 'care', 'manager')}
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


def csv_upload(headers, rows, name):
    out = io.StringIO()
    writer = csv.writer(out)
    writer.writerow(headers)
    writer.writerows(rows)
    return ('file', (name+'.csv', out.getvalue().encode(), 'text/csv'))


def stage(client, document):
    return load(client.post(ROOT, files=[document]))


def validate(client, batch, document, config=None, status=200, **overrides):
    payload = {
        'columns': batch['source']['suggestions'], 'profile': batch['source']['suggested_profile'],
        'confirmed': True, 'synthetic_confirmed': True, 'version': batch['version'],
        **(config or {}), **overrides,
    }
    return load(client.post(ROOT+'/'+batch['id']+'/validate', files=[document],
                            data={'mapping': json.dumps(payload)}), status)


def approve(client, batch, status=200):
    return load(client.post(ROOT+'/'+batch['id']+'/approve',
                            json={'version': batch['version'], 'note': NOTE}), status)


def metadata(client):
    return load(client.get('/api/v1/bootstrap'))


def metric_values(client, team_ids, period='2031-Q1'):
    data = load(client.get('/api/v1/dashboard', params={'team_ids': ','.join(team_ids), 'period': period}))
    return {row['key']: row for row in data['kpis']}


def test_aggregate_mapping_review_atomic_publication_and_missing_measures(workspace):
    users, sessions = workspace
    analyst, approver = users['analyst'], users['approver']
    b = metadata(analyst)
    left, right = b['teams'][:2]
    dep = next(item for item in b['departments'] if item['id'] == left['department_id'])
    unit = next(item for item in b['units'] if item['id'] == dep['unit_id'])
    selected_dims = list(DIM_COLS)[:8]
    headers = ['Company', 'Division', 'Dept', 'Squad', 'Quarter', 'Eligible Staff', 'Completed Surveys',
               'Voluntary Exits', 'Days Missed', 'Days Scheduled', 'Output Index', 'Reported Incidents', *selected_dims]
    rows = [
        [b['organization']['name'], unit['name'], dep['name'], 'Service A', '2031-Q1', 20, 15, 2, 8, 200, 105, 0, *([70]*8)],
        [b['organization']['name'], '', '', 'Service B', '2031-Q1', 30, 15, '', '', '', '', '', *([80]*8)],
    ]
    other_dep = next(item for item in b['departments'] if item['id'] == right['department_id'])
    rows[1][1] = next(item['name'] for item in b['units'] if item['id'] == other_dep['unit_id'])
    rows[1][2] = other_dep['name']
    document = csv_upload(headers, rows, 'aggregate-workforce')
    staged = stage(analyst, document)
    assert staged['source']['suggestions']['unit'] == 'Division'
    assert staged['source']['suggestions']['team'] == 'Squad'
    config = {'instrument_id': b['instruments'][0]['id'], 'team_aliases': {'Service A': left['id'], 'Service B': right['id']}}
    assert 'Confirm' in validate(analyst, staged, document, config, status=422, confirmed=False)['detail']
    assert 'fictional' in validate(analyst, staged, document, config, status=422, synthetic_confirmed=False)['detail']
    review = validate(analyst, staged, document, config)
    assert review['status'] == 'validated', review['report']
    samples = review['report']['samples']
    assert {row['engagement'] for row in samples} == {70, 80}
    assert samples[0]['measures']['absence_days'] == 8
    assert 'absence_days' not in samples[1]['measures']
    questions = {row['question']: row for row in review['report']['questions']}
    assert questions['How do teams compare on engagement?']['available']
    assert 'operational quality score' in questions['What was the recorded level of operational quality?']['requirements']
    assert load(users['care'].get(ROOT+'/'+staged['id']), 404)
    assert load(users['manager'].get(ROOT), 403)
    assert approve(analyst, review, 403)
    with sessions() as db:
        assert not db.scalar(select(func.count()).select_from(Observation).where(Observation.period == '2031-Q1'))
    published = approve(approver, review)
    assert published['status'] == 'published' and published['approver'] and published['imported_at']
    assert published['sha256'] == staged['sha256'] and published['review_note'] == NOTE
    assert approve(approver, review, 409)
    with sessions() as db:
        assert db.get(DatasetOnboarding, staged['id']).aggregates == []
        assert set(db.scalars(select(Audit.action).where(Audit.entity_id == staged['id']))) == {
            'dataset_uploaded', 'dataset_validated', 'dataset_published',
        }
    values = metric_values(analyst, [left['id'], right['id']])
    assert values['turnover_rate']['value'] == 10 and values['turnover_rate']['denominator_value'] == 20
    assert values['absence_rate']['value'] == 4 and values['absence_rate']['denominator_value'] == 200
    assert values['safety_incidents']['value'] == 0
    right_values = metric_values(analyst, [right['id']])
    assert right_values['turnover_rate']['value'] is None and right_values['safety_incidents']['value'] is None
    result = load(analyst.post('/api/v1/agent/ask', json={
        'question': 'What was the absence rate in 2031-Q1?',
        'context': {'period': '2031-Q1', 'team_ids': [right['id']]},
    }))
    assert 'absence days and scheduled workdays' in json.dumps(result)
    duplicate = stage(analyst, document)
    duplicate = validate(analyst, duplicate, document, config)
    assert duplicate['status'] == 'needs_changes'
    assert 'append-only' in duplicate['report']['errors'][0]['message']


def test_respondent_wide_scales_and_hides_identifiers_feedback_and_small_cells(workspace):
    users, sessions = workspace
    analyst, approver = users['analyst'], users['approver']
    b = metadata(analyst)
    left, right = b['teams'][:2]
    headers = ['Participant ID', 'Workgroup', 'Survey Date', 'Eligible', 'Survey Form',
               'Recognition', 'Manager Support', 'Email', 'Open Text']
    rows = [[f'person-{i}', left['id'], '2031-04-12', 22, b['instruments'][0]['id'], 4, 3 if i < 9 else '',
             'fictional@sample.example', 'Fictional private feedback'] for i in range(12)]
    rows += [[f'small-{i}', right['id'], '2031-04-12', 12, b['instruments'][0]['id'], 5, '',
              'small@sample.example', 'Fictional small group'] for i in range(4)]
    document = csv_upload(headers, rows, 'survey-export')
    staged = stage(analyst, document)
    assert staged['source']['suggested_profile'] == 'respondent_wide'
    assert staged['source']['private_columns'] == ['Email']
    columns = {**staged['source']['suggestions'], 'instrument': 'Survey Form'}
    wrong = csv_upload(headers, rows[:-1], 'different-survey')
    assert 'original file' in validate(analyst, staged, wrong, status=422)['detail']
    report = validate(analyst, staged, document, columns=columns, period_format='iso_date',
                      score_scale='1–5', identifier_type='anonymous')
    assert report['status'] == 'validated', report['report']
    assert report['report']['protected_groups'] == report['report']['protected_dimensions'] == 1
    assert len(report['report']['samples']) == 1 and report['report']['samples'][0]['engagement'] is None
    private = ('person-0', 'fictional@sample.example', 'Fictional private feedback', 'Fictional small group')
    assert all(value not in json.dumps(report) for value in private)
    with sessions() as db:
        db.get(User, 'usr_approver').team_ids = [left['id']]
        db.commit()
    assert load(approver.get(ROOT+'/'+staged['id']), 403)
    assert load(approver.get(ROOT)) == []
    with sessions() as db:
        db.get(User, 'usr_approver').team_ids = []
        db.commit()
    approve(approver, report)
    with sessions() as db:
        obs = db.scalars(select(Observation).where(Observation.period == '2031-Q2')).one()
        assert obs.team_id == left['id'] and obs.responses == 12
        dimension = db.scalars(select(Dimension).where(Dimension.observation_id == obs.id)).one()
        assert dimension.name == 'Recognition' and dimension.score == 75 and dimension.n == 12
        assert all(value not in str(db.get(DatasetOnboarding, report['id']).report) for value in private)


def test_long_format_question_dimension_aliases_and_row_validation(workspace):
    users, _ = workspace
    analyst = users['analyst']
    b = metadata(analyst)
    team = b['teams'][0]
    headers = ['Worker ID','Team Id','Response Date','Eligible Employees','Item Code','Topic','Response Score','Pilot ID']
    rows = [[f'worker-{i}', team['id'], '2031-08-20', 25, question, 'support in daily work', value, '']
            for i in range(11) for question, value in [('S1', 70), ('S2', 90)]]
    config = {'instrument_id': b['instruments'][0]['id'], 'identifier_type': 'employee', 'period_format': 'iso_date',
              'dimension_aliases': {'support in daily work':'manager_support'}}
    bad_rows = [
        rows[0],
        rows[0],
        ['worker-new', team['id'], '2031-02-30', 25, 'S1', 'support in daily work', 85, ''],
        ['worker-new', team['id'], '2031-08-20', 25, 'S1', 'support in daily work', 150, ''],
        ['worker-new', team['id'], '2031-08-20', 25, 'S1', 'support in daily work', 85, 'unknown-intervention'],
        ['worker-new', 'unknown-team', '2031-08-20', 25, 'S1', 'support in daily work', 85, ''],
        ['someone@sample.example', team['id'], '2031-08-20', 25, 'S1', 'support in daily work', 85, ''],
        ['worker-new', team['id'], '2031-08-20', '', 'S1', 'support in daily work', 85, ''],
    ]
    bad_csv = csv_upload(headers, bad_rows, 'long-format-errors')
    bad = validate(analyst, stage(analyst, bad_csv), bad_csv, config)
    assert bad['status'] == 'needs_changes'
    issues = ' '.join(item['message'] for item in bad['report']['errors'])
    for reason in ('Duplicate respondent', 'valid YYYY-MM-DD', '0 to 100', 'Intervention reference',
                   'one registered value', 'without names', 'Eligible headcount needs a number'):
        assert reason in issues
    good_csv = csv_upload(headers, rows, 'long-format-responses')
    staged = stage(analyst, good_csv)
    assert staged['source']['suggested_profile'] == 'respondent_long'
    good = validate(analyst, staged, good_csv, config)
    assert good['status'] == 'validated', good['report']
    assert good['report']['samples'][0]['responses'] == 11
    assert approve(users['approver'], good)['status'] == 'published'
    assert 'read-only' in validate(analyst, staged, good_csv, config, status=409)['detail']


def test_review_rechecks_version_and_never_overwrites_a_concurrent_release(workspace):
    users, _ = workspace
    analyst, approver = users['analyst'], users['approver']
    b = metadata(analyst)
    team = b['teams'][0]['id']
    headers = ['Team', 'Quarter', 'Headcount', 'Responses']
    config = {'instrument_id': b['instruments'][0]['id']}
    document = csv_upload(headers, [[team, '2031-Q1', 20, 15]], 'first-workforce')
    second_doc = csv_upload(headers, [[team, '2031-Q1', 30, 18]], 'second-workforce')
    admin = users['admin']
    first = validate(admin, stage(admin, document), document, config)
    latest = validate(admin, first, document, config)
    assert 'independent reviewer' in approve(admin, latest, 403)['detail']
    assert approve(approver, first, 409)
    second = validate(analyst, stage(analyst, second_doc), second_doc, config)
    approve(approver, latest)
    assert 'already exists' in approve(approver, second, 409)['detail']
    assert metric_values(analyst, [team])['participation']['value'] == 75


def excel_upload(headers, rows, *, extra_sheet=False):
    from openpyxl import Workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(headers)
    for row in rows:
        sheet.append(row)
    if extra_sheet:
        workbook.create_sheet('Extra rows')
    output = io.BytesIO()
    workbook.save(output)
    workbook.close()
    return ('file', ('workforce.xlsx', output.getvalue(),
                     'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'))


def test_excel_uses_same_review_workflow_and_rejects_formulas(workspace):
    from datetime import date
    users, _ = workspace
    analyst = users['analyst']
    b = metadata(analyst)
    headers = ['Squad', 'Survey Date', 'Instrument', 'Headcount', 'Responses', 'Days Missed', 'Days Scheduled']
    team = b['teams'][0]['id']
    instrument = b['instruments'][0]['id']
    document = excel_upload(headers, [[team, date(2031, 1, 10), instrument, 20, 15, 8, 200]])
    batch = stage(analyst, document)
    review = validate(analyst, batch, document, period_format='iso_date')
    assert review['status'] == 'validated'
    assert review['report']['samples'][0]['measures']['absence_days'] == 8
    assert approve(users['approver'], review)['status'] == 'published'

    formula = excel_upload(headers, [[team, date(2031, 1, 10), instrument, 20, '=12+3', 8, 200]])
    assert 'formulas' in load(analyst.post(ROOT, files=[formula]), 422)['detail']
    sheets = excel_upload(headers, [], extra_sheet=True)
    assert 'one worksheet' in load(analyst.post(ROOT, files=[sheets]), 422)['detail']


def test_sample_file_and_authorized_onboarding_context(workspace):
    from pathlib import Path
    users, sessions = workspace
    analyst, reviewer = users['analyst'], users['approver']
    context = {'period': '2026-Q3', 'team_ids': [], 'revision': 1}
    path = '/api/v1/agent/ask'

    def ask(client, question, batch=None, status=200):
        selection = {'dataset_id': batch['id'], 'version': batch['version']} if batch else {}
        return load(client.post(path, json={'question': question, 'context': context,
                                           'onboarding_context': selection, 'live': True}), status)

    preflight = ask(analyst, 'Can I bring data from Excel?')
    assert preflight['intent'] == 'onboarding' and 'single-sheet Excel' in preflight['answer']['summary']
    assert preflight['live_status']['state'] == 'off'
    with sessions() as db:
        ordinal = db.scalar(select(func.max(Period.ordinal))) + 1
        db.add(Period(id='2034-Q3', ordinal=ordinal, start_date='2034-07-01', end_date='2034-09-30'))
        db.commit()
    sample = Path(__file__).resolve().parents[3] / 'apps/web/public/actionloop-sample.csv'
    document = ('file', (sample.name, sample.read_bytes(), 'text/csv'))
    staged = stage(analyst, document)
    mapping = ask(analyst, 'Which fields should I check first?', staged)
    assert 'required fields have matches' in mapping['answer']['summary']
    ask(reviewer, 'What do I do next?', staged, 404)
    review = validate(analyst, staged, document)
    assert review['status'] == 'validated' and review['report']['released_rows'] == 3
    assert review['report']['samples'][0]['measures']['absence_days'] == 8
    ask(analyst, 'What do I do next?', staged, 409)
    ask(users['care'], 'What do I do next?', review, 404)
    supported = ask(analyst, 'Could I compare engagement across teams with this file?', review)
    assert any('Supported' in line for line in supported['answer']['observations'])
    blocked = ask(analyst, 'What is missing for an absenteeism association with engagement?', review)
    assert '12 matched team-quarters' in ' '.join(blocked['answer']['observations'])
    uploader_help = ask(analyst, 'Can I approve it now?', review)
    reviewer_help = ask(reviewer, 'Can I approve it now?', review)
    assert 'different authorized reviewer' in ' '.join(uploader_help['answer']['recommended_next_steps'])
    assert 'review rationale' in ' '.join(reviewer_help['answer']['recommended_next_steps'])
    assert not reviewer_help['evidence_ids'] and not reviewer_help['citations']
    published = approve(reviewer, review)
    assert 'has been published' in ask(analyst, 'What now?', published)['answer']['summary']
