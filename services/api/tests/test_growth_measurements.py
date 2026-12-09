"""Native growth measurement acceptance using isolated fictional databases."""
import csv
import io
import json
import hashlib
import os
from pathlib import Path
import sqlite3
import subprocess
import sys

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.db import engine, get_db
from app.main import app
from app.models import Dimension, Evidence, Observation, User
from app.growth_models import GrowthDefinition, GrowthImport, GrowthReading, GrowthWave
from app.growth_measurements import SCORER_VERSION, resolve_outcome, seed_demo
from app.security import access_token


ROOT = '/api/v1/growth'
NOTE = 'Independently checked the definition, native scale, counts and authorized source.'


@pytest.fixture
def workspace(database, tmp_path):
    path = tmp_path / 'growth.db'
    with sqlite3.connect(engine.url.database) as source, sqlite3.connect(path) as target:
        source.backup(target)
    isolated = create_engine(f'sqlite:///{path}')
    sessions = sessionmaker(bind=isolated)

    def session_override():
        with sessions() as session:
            yield session

    app.dependency_overrides[get_db] = session_override
    with sessions() as db:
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


def definition_payload(**overrides):
    return {'instrument_key': 'test_custom_growth', 'label': 'Custom growth opportunity pulse', 'version': '1.0',
        'family': 'custom', 'description': 'A custom development pulse with explicitly defined native scores and recall window.',
        'source_reference': 'Fictional acceptance fixture, no proprietary content.',
        'items': [
            {'key': 'opportunity', 'label': 'Recent development opportunity', 'unit': 'native points', 'minimum': 1,
             'maximum': 5, 'direction': 'higher', 'recall_period': 'The preceding four weeks', 'step': 1},
            {'key': 'application', 'label': 'Recent skill application', 'unit': 'native points', 'minimum': 1,
             'maximum': 5, 'direction': 'higher', 'recall_period': 'The preceding four weeks', 'step': 1}],
        'composites': [], **overrides}


def create_definition(users, **overrides):
    return load(users['analyst'].post(ROOT + '/definitions', json=definition_payload(**overrides)))


def prepared(users, **overrides):
    definition = create_definition(users, **overrides)
    definition = load(users['approver'].post(ROOT + '/definitions/' + definition['id'] + '/review', json={'approve': True, 'note': NOTE}))
    wave = load(users['analyst'].post(ROOT + '/waves', json={'definition_id': definition['id'], 'label': 'Baseline custom pulse',
        'start_date': '2026-01-01', 'end_date': '2026-01-28', 'reporting_period': '2026-Q1'}))
    return definition, wave


def aggregate(team='org_demo_t000', key='opportunity', value=3., valid=10, responded=None, eligible=None, **extra):
    return {'team_id': team, 'item_key': key, 'native_mean': value, 'eligible_n': eligible or max(30, valid),
        'responded_n': responded if responded is not None else valid, 'valid_n': valid, **extra}


def stage(users, definition, wave, rows, **extra):
    return load(users['analyst'].post(ROOT + '/imports', json={'definition_id': definition['id'], 'wave_id': wave['id'],
        'profile': 'aggregate', 'source_name': 'fictional-measurements.json', 'rows': rows, **extra}))


def publish(users, batch, status=200):
    return load(users['approver'].post(ROOT + '/imports/' + batch['id'] + '/review', json={'approve': True, 'note': NOTE}), status)


def measurements(users, definition, wave, key='opportunity', **params):
    return load(users['analyst'].get(ROOT + '/measurements', params={'measure_id': definition['id'] + '::' + key,
        'wave_ids': wave['id'], 'team_ids': 'org_demo_t000', **params}))


def test_definition_approval_versioning_external_attestation_and_roles(workspace):
    users, _ = workspace
    definition = create_definition(users)
    load(users['analyst'].post(ROOT + '/definitions/' + definition['id'] + '/review', json={'approve': True, 'note': NOTE}), 403)
    load(users['manager'].post(ROOT + '/definitions', json=definition_payload()), 403)
    assert all(item['definition_id'] != definition['id'] for item in load(users['analyst'].get(ROOT + '/catalog')))
    approved = load(users['approver'].post(ROOT + '/definitions/' + definition['id'] + '/review', json={'approve': True, 'note': NOTE}))
    assert approved['state'] == 'approved' and approved['definition_hash'] == definition['definition_hash']
    load(users['approver'].post(ROOT + '/definitions/' + definition['id'] + '/review', json={'approve': False, 'note': NOTE}), 409)
    load(users['analyst'].post(ROOT + '/definitions', json=definition_payload(version='2.0')), 422)
    successor = create_definition(users, version='2.0', supersedes_id=definition['id'])
    assert successor['supersedes_id'] == definition['id'] and successor['state'] == 'draft'
    load(users['analyst'].post(ROOT + '/definitions', json=definition_payload(instrument_key='external_test', family='authorized_external')), 422)
    external = create_definition(users, instrument_key='external_test', family='authorized_external',
        authorization_note='Fictional authorization attestation; real use requires an authorized source contract.')
    assert external['family'] == 'authorized_external'
    assert not any(row['id'] == definition['id'] for row in load(users['care'].get(ROOT + '/definitions')))


def test_native_counts_fixed_cell_privacy_weighted_rollup_and_no_observation_changes(workspace):
    users, sessions = workspace
    with sessions() as db:
        original = [(row.id, row.engagement, row.responses) for row in db.scalars(select(Observation))]
    definition, wave = prepared(users)
    batch = stage(users, definition, wave, [aggregate(value=2., valid=10), aggregate(team='org_demo_t001', value=4., valid=20),
        aggregate(team='org_demo_t002', value=5., valid=9, responded=20)])
    preview = next(row for row in batch['report']['preview'] if row['team_id'] == 'org_demo_t002')
    assert preview['status'] == 'protected' and preview['native_mean'] is None and preview['valid_n'] is None
    load(users['analyst'].post(ROOT + '/imports/' + batch['id'] + '/review', json={'approve': True, 'note': NOTE}), 403)
    publish(users, batch)
    data = measurements(users, definition, wave, team_ids='org_demo_t000,org_demo_t001,org_demo_t002')
    assert data['coverage'] == {'planned': 3, 'eligible': 2, 'missing': 0, 'protected': 1}
    assert data['rollup'][0]['value'] == pytest.approx(10 / 3) and data['rollup'][0]['valid_n'] == 30
    protected = next(row for row in data['rows'] if row['status'] == 'protected')
    assert all(protected[key] is None for key in ('value', 'native_mean', 'normalized_mean', 'valid_n', 'n_eligible', 'unscored_n'))
    assert data['released'][0]['normalized_mean'] == 25 and data['measure']['unit'] == 'native points'
    with sessions() as db:
        assert [(row.id, row.engagement, row.responses) for row in db.scalars(select(Observation))] == original


def test_respondent_items_na_missing_and_composite_scoring_without_retention(workspace):
    users, sessions = workspace
    composite = {'key': 'development_composite', 'label': 'Custom complete development composite', 'item_keys': ['opportunity', 'application'],
        'weights': {'opportunity': 1, 'application': 3}, 'minimum_answered': 2, 'missing_policy': 'complete', 'scale': 'native', 'unit': 'native points', 'direction': 'higher'}
    definition, wave = prepared(users, composites=[composite])
    rows = []
    for index in range(12):
        for key, value in [('opportunity', 4), ('application', 2 if index < 9 else 'N/A' if index < 11 else None)]:
            rows.append({'team_id': 'org_demo_t000', 'respondent_id': f'PRIVATE-CODE-{index}', 'item_key': key, 'value': value, 'eligible_n': 20})
    batch = stage(users, definition, wave, rows, profile='respondent')
    assert 'PRIVATE-CODE' not in json.dumps(batch)
    publish(users, batch)
    opportunity = measurements(users, definition, wave)
    assert opportunity['released'][0]['value'] == 4 and opportunity['released'][0]['valid_n'] == 12
    application = measurements(users, definition, wave, 'application')
    assert application['rows'][0]['status'] == 'protected' and application['rows'][0]['value'] is None
    composite_data = measurements(users, definition, wave, 'development_composite')
    assert composite_data['rows'][0]['status'] == 'protected'
    with sessions() as db:
        persisted = db.get(GrowthImport, batch['id'])
        assert persisted.aggregates == [] and 'PRIVATE-CODE' not in json.dumps(persisted.report)
        reading = db.scalar(select(GrowthReading).where(GrowthReading.import_id == batch['id'], GrowthReading.measure_key == 'application'))
        assert (reading.valid_n, reading.unscored_n, reading.missing_n) == (9, 2, 1)


def test_complete_case_composite_native_values_and_aggregate_provenance_requirement(workspace):
    users, _ = workspace
    composite = {'key': 'development_composite', 'label': 'Custom weighted development composite', 'item_keys': ['opportunity', 'application'],
        'weights': {'opportunity': 1, 'application': 3}, 'minimum_answered': 2, 'missing_policy': 'complete', 'scale': 'native', 'unit': 'native points', 'direction': 'higher'}
    definition, wave = prepared(users, composites=[composite])
    rows = [{'team_id': 'org_demo_t000', 'respondent_id': f'r{index}', 'item_key': key, 'value': value, 'eligible_n': 20}
        for index in range(10) for key, value in [('opportunity', 4), ('application', 2)]]
    publish(users, stage(users, definition, wave, rows, profile='respondent'))
    data = measurements(users, definition, wave, 'development_composite')
    assert data['released'][0]['value'] == 2.5 and data['released'][0]['valid_n'] == 10
    payload = {'definition_id': definition['id'], 'wave_id': wave['id'], 'profile': 'aggregate',
        'rows': [aggregate(team='org_demo_t003', key='development_composite', value=3)]}
    load(users['analyst'].post(ROOT + '/imports', json=payload), 422)
    payload['scoring_evidence'] = 'Composite was computed from distinct respondents using the frozen complete-case rule.'
    assert load(users['analyst'].post(ROOT + '/imports', json=payload))['status'] == 'validated'


def test_corrections_preserve_original_sources_and_frozen_evidence(workspace):
    users, sessions = workspace
    definition, wave = prepared(users)
    first = publish(users, stage(users, definition, wave, [aggregate(value=2)]))
    before = measurements(users, definition, wave)
    original = before['released'][0]
    evidence = load(users['analyst'].post(ROOT + '/evidence', json={'measure_id': definition['id'] + '::opportunity',
        'wave_ids': [wave['id']], 'team_ids': ['org_demo_t000']}))
    duplicate = stage(users, definition, wave, [aggregate(value=4)])
    publish(users, duplicate, 409)
    corrected = publish(users, stage(users, definition, wave, [aggregate(value=4)], supersedes_id=first['id']))
    after = measurements(users, definition, wave)
    assert after['released'][0]['value'] == 4 and after['provenance_hash'] != before['provenance_hash']
    assert after['released'][0]['source_refs'][0]['supersedes_id'] == original['source_id']
    historical = load(users['analyst'].get(ROOT + '/readings/' + original['source_id']))
    assert historical['native_mean'] == 2 and historical['current'] is False
    with sessions() as db:
        stored = db.get(Evidence, evidence['id'])
        assert stored.dataset_fingerprint == evidence['fingerprint'] and stored.value['released'][0]['value'] == 2
        assert db.get(GrowthImport, corrected['id']).supersedes_id == first['id']
    stale = stage(users, definition, wave, [aggregate(value=5)], supersedes_id=first['id'])
    publish(users, stale, 409)


@pytest.mark.parametrize('invalid', [
    {'native_mean': 6}, {'valid_n': 11, 'responded_n': 10}, {'missing_n': 1}, {'native_mean': True},
    {'item_key': 'unknown_item'}, {'valid_n': 0, 'responded_n': 0, 'native_mean': 0},
])
def test_aggregate_validation_rejects_invalid_values_without_partial_import(workspace, invalid):
    users, sessions = workspace
    definition, wave = prepared(users)
    with sessions() as db:
        before = db.scalar(select(func.count()).select_from(GrowthImport))
    payload = {'definition_id': definition['id'], 'wave_id': wave['id'], 'profile': 'aggregate',
        'rows': [aggregate(), {**aggregate(team='org_demo_t001'), **invalid}]}
    load(users['analyst'].post(ROOT + '/imports', json=payload), 422)
    with sessions() as db:
        assert db.scalar(select(func.count()).select_from(GrowthImport)) == before


def test_respondent_duplicates_bad_na_steps_and_private_columns_are_rejected(workspace):
    users, _ = workspace
    definition, wave = prepared(users)
    base = {'team_id': 'org_demo_t000', 'respondent_id': 'SECRET-CODE', 'item_key': 'opportunity', 'value': 4, 'eligible_n': 20}
    for rows in ([base, base], [{**base, 'value': 'unregistered-unscored'}], [{**base, 'value': 3.5}],
                 [{**base, 'value': True}], [{**base, 'email': 'private@example.invalid'}]):
        response = users['analyst'].post(ROOT + '/imports', json={'definition_id': definition['id'], 'wave_id': wave['id'],
            'profile': 'respondent', 'rows': rows})
        load(response, 422)
        assert 'SECRET-CODE' not in response.text and 'private@example' not in response.text


def test_wave_dates_as_of_cutoff_and_ambiguous_quarter_are_explicit(workspace):
    users, _ = workspace
    definition, wave = prepared(users)
    publish(users, stage(users, definition, wave, [aggregate(value=2)]))
    second = load(users['analyst'].post(ROOT + '/waves', json={'definition_id': definition['id'], 'label': 'Second pulse same quarter',
        'start_date': '2026-02-01', 'end_date': '2026-02-28', 'reporting_period': '2026-Q1'}))
    publish(users, stage(users, definition, second, [aggregate(value=5)]))
    load(users['analyst'].get(ROOT + '/measurements', params={'measure_id': definition['id'] + '::opportunity',
        'team_ids': 'org_demo_t000', 'periods': '2026-Q1'}), 422)
    truncated = measurements(users, definition, second, as_of_date='2026-01-31')
    assert truncated['rows'] == [] and not truncated['released']
    explicit = measurements(users, definition, second)
    assert explicit['released'][0]['value'] == 5
    load(users['analyst'].post(ROOT + '/waves', json={'definition_id': definition['id'], 'label': 'Invalid quarter',
        'start_date': '2026-03-15', 'end_date': '2026-04-15', 'reporting_period': '2026-Q1'}), 422)


def test_legacy_dimension_uses_its_own_n_never_overall_engagement(workspace):
    users, sessions = workspace
    with sessions() as db:
        observation = db.scalar(select(Observation).where(Observation.team_id == 'org_demo_t000', Observation.period == '2026-Q3'))
        dimension = db.scalar(select(Dimension).where(Dimension.observation_id == observation.id, Dimension.name == 'Growth and Development'))
        observation.headcount, observation.responses, observation.engagement = 30, 20, 91
        dimension.n, dimension.score = 9, 42
        db.commit()
        dimension_id = dimension.id
    params = {'measure_id': 'custom_growth_development', 'team_ids': 'org_demo_t000', 'periods': '2026-Q3'}
    protected = load(users['analyst'].get(ROOT + '/measurements', params=params))
    assert protected['rows'][0]['status'] == 'protected' and protected['rows'][0]['value'] is None
    with sessions() as db:
        db.get(Dimension, dimension_id).n = 10
        db.commit()
    released = load(users['analyst'].get(ROOT + '/measurements', params=params))
    assert released['released'][0]['value'] == 42 and released['released'][0]['valid_n'] == 10
    assert released['measure']['definition_id'] is None


def test_csv_xlsx_staging_native_values_and_formula_rejection(workspace):
    users, _ = workspace
    definition, wave = prepared(users)
    rows = [aggregate()]
    stream = io.StringIO()
    writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)
    data = {'definition_id': definition['id'], 'wave_id': wave['id'], 'profile': 'aggregate'}
    batch = load(users['analyst'].post(ROOT + '/imports/upload', data=data,
        files={'file': ('native.csv', stream.getvalue().encode(), 'text/csv')}))
    assert batch['report']['preview'][0]['native_mean'] == 3
    from openpyxl import Workbook
    workbook = Workbook()
    sheet = workbook.active
    sheet.append(list(rows[0]))
    sheet.append(list(rows[0].values()))
    output = io.BytesIO()
    workbook.save(output)
    excel = load(users['analyst'].post(ROOT + '/imports/upload', data=data,
        files={'file': ('native.xlsx', output.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}))
    assert excel['report']['preview'][0]['native_mean'] == 3
    sheet.cell(row=2, column=3).value = '=1+2'
    output = io.BytesIO()
    workbook.save(output)
    load(users['analyst'].post(ROOT + '/imports/upload', data=data,
        files={'file': ('formula.xlsx', output.getvalue(), 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')}), 422)


def test_tenant_and_team_scope_rechecked_on_publication(workspace):
    users, sessions = workspace
    definition, wave = prepared(users)
    batch = stage(users, definition, wave, [aggregate()])
    load(users['care'].post(ROOT + '/imports/' + batch['id'] + '/review', json={'approve': True, 'note': NOTE}), 404)
    load(users['care'].get(ROOT + '/imports/' + batch['id']), 404)
    with sessions() as db:
        db.get(User, 'usr_analyst').team_ids = ['org_demo_t001']
        db.commit()
    publish(users, batch, 409)


def test_demo_seed_is_idempotent_and_never_rewrites_operational_data(workspace):
    _, sessions = workspace
    with sessions() as db:
        before = [(row.id, row.engagement) for row in db.scalars(select(Observation))]
        seed_demo(db)
        counts = [db.scalar(select(func.count()).select_from(model)) for model in (GrowthDefinition, GrowthWave, GrowthImport, GrowthReading)]
        assert seed_demo(db) == {'created': False}
        assert [db.scalar(select(func.count()).select_from(model)) for model in (GrowthDefinition, GrowthWave, GrowthImport, GrowthReading)] == counts
        assert [(row.id, row.engagement) for row in db.scalars(select(Observation))] == before
        definition = db.get(GrowthDefinition, 'growth_demo_definition_v1')
        assert definition.synthetic and definition.family == 'custom'
        assert len(db.scalars(select(GrowthWave).where(GrowthWave.definition_id == definition.id)).all()) == 4


def test_scoring_version_is_pinned_and_invalid_stored_source_never_releases(workspace):
    users, sessions = workspace
    definition, wave = prepared(users)
    assert definition['scorer_version'] == SCORER_VERSION
    publish(users, stage(users, definition, wave, [aggregate(value=3)]))
    with sessions() as db:
        with pytest.raises(HTTPException) as error:
            resolve_outcome(db, db.get(User, 'usr_analyst'), metric_ref={
                'measure_id': 'custom_growth_development', 'definition_version': 'an-unregistered-version'},
                team_ids=['org_demo_t000'], periods=['2026-Q3'])
        assert error.value.status_code == 422
        reading = db.scalar(select(GrowthReading).where(GrowthReading.wave_id == wave['id']))
        reading.native_mean = 6
        db.commit()
    result = measurements(users, definition, wave)
    assert result['rows'][0]['status'] == 'invalid_source' and result['rows'][0]['value'] is None
    assert result['rows'][0]['valid_n'] is None and result['rollup'][0]['value'] is None


def test_additive_upgrade_from_unified_release_preserves_existing_rows(workspace, tmp_path):
    _, sessions = workspace
    database_path = sessions.kw['bind'].url.database
    with sqlite3.connect(database_path) as connection:
        for name in ('growth_delivery_records', 'growth_protocols', 'growth_readings', 'growth_imports', 'growth_waves', 'growth_definitions'):
            connection.execute('DROP TABLE IF EXISTS ' + name)
        names = {row[1] for row in connection.execute('PRAGMA table_info(lessons)')}
        for name in ('next_action', 'source_status', 'category'):
            if name in names:
                connection.execute('ALTER TABLE lessons DROP COLUMN ' + name)
        tables = sorted(row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='table'")
                        if not row[0].startswith('sqlite_') and row[0] != 'alembic_version')
        original = {table: [row[1] for row in connection.execute('PRAGMA table_info(' + table + ')')] for table in tables}
        def snapshot():
            return {table: hashlib.sha256(json.dumps(connection.execute('SELECT ' + ','.join('"'+name+'"' for name in columns) +
                ' FROM "' + table + '" ORDER BY 1').fetchall(), sort_keys=True, default=str).encode()).hexdigest()
                for table, columns in original.items()}
        before = snapshot()
    project = Path(__file__).resolve().parents[3]
    program = '''
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from app.db import engine
from sqlalchemy import inspect
config=Config('services/api/alembic.ini')
assert ScriptDirectory.from_config(config).get_heads()==['0006_growth_measurement']
command.stamp(config, '0005_unified_release')
command.upgrade(config, 'head')
command.upgrade(config, 'head')
assert {'growth_definitions','growth_waves','growth_imports','growth_readings','growth_protocols','growth_delivery_records'} <= set(inspect(engine).get_table_names())
with engine.connect() as conn:
    assert not conn.exec_driver_sql('PRAGMA foreign_key_check').fetchall()
    assert conn.exec_driver_sql("SELECT COUNT(*) FROM lessons WHERE category!='outcome' OR source_status!='calculated' OR next_action!=''").scalar_one()==0
'''
    environment = {**os.environ, 'DATABASE_URL': 'sqlite:///' + database_path, 'DATABASE_URL_FILE': '',
        'ACTIONLOOP_DATA_DIR': str(tmp_path), 'PYTHONPATH': str(project / 'services/api')}
    result = subprocess.run([sys.executable, '-c', program], cwd=project, env=environment, text=True, capture_output=True)
    assert result.returncode == 0, result.stdout + result.stderr
    with sqlite3.connect(database_path) as connection:
        after = {table: hashlib.sha256(json.dumps(connection.execute('SELECT ' + ','.join('"'+name+'"' for name in columns) +
            ' FROM "' + table + '" ORDER BY 1').fetchall(), sort_keys=True, default=str).encode()).hexdigest()
            for table, columns in original.items()}
    assert after == before
