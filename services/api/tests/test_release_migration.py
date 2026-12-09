"""Additive merge acceptance from each previously shipped Alembic branch.

Every test uses a new SQLite database and generated fictional credentials. The
portable fixtures reconstruct the relevant earlier schema by removing only the
known later additions before stamping that earlier revision. Existing columns,
rows, approvals, frozen snapshots and outbox attempts are compared byte-for-byte
through the upgrade. These are migration tests, not live-provider acceptance.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest


_UPGRADE_PROGRAM = r'''
import hashlib, json, secrets, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import inspect, select
from app import models
from app.db import Base, engine, SessionLocal
from app.config import DATA, ROOT
from app.seed import seed, ACCOUNTS
from app.models import DatasetOnboarding, VerifiedInsight, Intervention, Decision, Progress, User
from app.reporting_models import REPORTING_TABLES, ManagementReport, ReportDelivery, ReportingSchedule, ReportingScheduleRun

branch = sys.argv[1]
config = Config(str(ROOT / 'services/api/alembic.ini'))
script = ScriptDirectory.from_config(config)
assert len(script.get_heads()) == 1, 'The release must have one Alembic head.'
head = script.get_current_head()
assert {'0003_management_reporting', '0003_insight_to_action', '0004_dataset_onboarding'}.issubset(
    {revision.revision for revision in script.walk_revisions()})

if branch == 'fresh':
    command.upgrade(config, 'head')
    command.upgrade(config, 'head')
    tables = set(inspect(engine).get_table_names())
    assert {'management_reports', 'report_deliveries', 'verified_insights', 'dataset_onboarding'} <= tables
    for table, additions in {
        'interventions': {'review_date', 'safeguards', 'insight_id'},
        'decisions': {'disposition', 'evaluation_id'},
        'progress': {'event_type', 'event_date'},
    }.items():
        assert additions <= {column['name'] for column in inspect(engine).get_columns(table)}
    with engine.connect() as connection:
        assert connection.exec_driver_sql('PRAGMA foreign_key_check').fetchall() == []
        assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == head
    print(json.dumps({'branch': branch, 'head': head, 'tables': len(tables)}))
    sys.exit(0)

Base.metadata.create_all(engine)
(DATA / 'credentials.json').write_text(json.dumps({account[0]: secrets.token_urlsafe(24) for account in ACCOUNTS}))
seed(export=False)

# Keep nonempty human decision/progress histories in both branches.
with SessionLocal() as session:
    session.add(Decision(id='upgrade_decision', org_id='org_demo', intervention_id='int_org_demo_006',
        actor_id='usr_approver', from_status='pending', to_status='approved',
        reason='Retained independent fictional approval.', proposal_version=1,
        disposition=None, evaluation_id=None))
    session.add(Progress(id='upgrade_progress', org_id='org_demo', intervention_id='int_org_demo_006',
        actor_id='usr_analyst', note='Retained fictional execution evidence.', fidelity=0.75,
        event_type=None, event_date=None))
    session.commit()

reporting_names = {model.__tablename__ for model in REPORTING_TABLES}
report_ids = []
if branch == 'management_reporting':
    from app.reporting_schemas import ReportCreate, ReportCommand, QueueReport, AcknowledgeReport
    from app.schemas import Context
    from app.reporting_service import create_report, approve_report, queue_report, acknowledge
    from app.reporting_jobs import process_delivery
    with SessionLocal() as session:
        analyst = session.get(User, 'usr_analyst')
        approver = session.get(User, 'usr_approver')
        for index in range(2):
            report = create_report(session, analyst, ReportCreate(
                context=Context(period='2026-Q3', team_ids=['org_demo_t000']), recipient_ids=['usr_manager']))
            report = approve_report(session, approver, report, ReportCommand(
                expected_version=report.version, reason='Independent review before release migration.'))
            report = queue_report(session, analyst, report, QueueReport(
                expected_version=report.version, reason='Queue fictional console transport for migration verification.'))
            report_ids.append(report.id)
        delivered = session.scalar(select(ReportDelivery).where(ReportDelivery.report_id == report_ids[1]))
        delivery_id = delivered.id
    assert process_delivery(delivery_id) == 'simulated'
    with SessionLocal() as session:
        manager = session.get(User, 'usr_manager')
        report = session.get(ManagementReport, report_ids[1])
        acknowledge(session, manager, report, AcknowledgeReport(
            expected_version=report.version, note='Fictional acknowledgment remains separate from execution.'))
        schedule = ReportingSchedule(id='upgrade_schedule', org_id='org_demo', name='Retained draft schedule',
            owner_id='usr_analyst', context={'period':'2026-Q3','team_ids':['org_demo_t000']},
            team_ids=['org_demo_t000'], recipient_ids=['usr_manager'], kind='insight',
            period_strategy='selected', cadence='weekly', timezone='America/New_York',
            next_run_at=(datetime.now(timezone.utc)+timedelta(days=7)).isoformat(), active=True)
        session.add(schedule)
        session.flush()
        session.add(ReportingScheduleRun(id='upgrade_occurrence', org_id='org_demo',
            schedule_id=schedule.id, occurrence_key='retained-migration-occurrence', report_id=report_ids[0]))
        session.commit()
    # Remove only changes absent from the shipped reporting branch. No old
    # table, row, approval or frozen snapshot is generated by the migration.
    with engine.begin() as connection:
        connection.exec_driver_sql('DROP TABLE dataset_onboarding')
        connection.exec_driver_sql('DROP TABLE verified_insights')
        for table, columns in {
            'interventions': ['review_date', 'safeguards', 'insight_id'],
            'decisions': ['disposition', 'evaluation_id'],
            'progress': ['event_type', 'event_date'],
        }.items():
            for column in columns:
                connection.exec_driver_sql('ALTER TABLE "' + table + '" DROP COLUMN "' + column + '"')
    revision = '0003_management_reporting'
else:
    assert branch == 'competition'
    with SessionLocal() as session:
        session.add(VerifiedInsight(id='upgrade_insight', org_id='org_demo', author_id='usr_analyst',
            turn_id='retained_turn', team_ids=['org_demo_t000'], evidence_ids=[],
            finding={'summary':'Retained fictional verified finding','classification':'association'},
            verification_note='Reviewed original calculated evidence.'))
        session.add(DatasetOnboarding(id='upgrade_onboarding', org_id='org_demo', filename='fictional.csv',
            sha256='a'*64, actor_id='usr_analyst', status='reviewed', version=2,
            source={'kind':'aggregate','rows':1}, mapping={'team_id':'team_id','period':'period'},
            report={'accepted':1,'rejected':0}, aggregates=[{'team_id':'org_demo_t000','period':'2026-Q3'}],
            approver_id='usr_approver', review_note='Independent staging review, not imported.'))
        intervention = session.get(Intervention, 'int_org_demo_006')
        intervention.review_date = '2026-10-15'
        intervention.safeguards = 'Preserve privacy and the approved scope.'
        intervention.insight_id = 'upgrade_insight'
        progress = session.get(Progress, 'upgrade_progress')
        progress.event_type = 'check_in'
        progress.event_date = '2026-09-01'
        session.commit()
    with engine.begin() as connection:
        for model in reversed(REPORTING_TABLES):
            connection.exec_driver_sql('DROP TABLE "' + model.__tablename__ + '"')
    revision = '0004_dataset_onboarding'

command.stamp(config, revision)
original_columns = {table: [column['name'] for column in inspect(engine).get_columns(table)]
    for table in inspect(engine).get_table_names() if table != 'alembic_version'}

def snapshot(columns):
    result = {}
    with engine.connect() as connection:
        for table, fields in sorted(columns.items()):
            projection = ','.join('"' + column + '"' for column in fields)
            rows = [list(row) for row in connection.exec_driver_sql(
                'SELECT '+projection+' FROM "'+table+'" ORDER BY 1')]
            result[table] = {'count':len(rows), 'sha256':hashlib.sha256(
                json.dumps(rows,sort_keys=True,default=str,separators=(',',':')).encode()).hexdigest()}
    return result

before = snapshot(original_columns)
assert before['observations']['count'] == 1344 and before['interventions']['count'] == 44
assert before['decisions']['count'] >= 1 and before['progress']['count'] >= 1
if branch == 'management_reporting':
    assert all(before[table]['count'] >= 1 for table in reporting_names)
    assert not {'verified_insights','dataset_onboarding'} & original_columns.keys()
    assert 'review_date' not in original_columns['interventions']
else:
    assert before['verified_insights']['count'] == 1 and before['dataset_onboarding']['count'] == 1
    assert not reporting_names & original_columns.keys()

command.upgrade(config, 'head')
assert snapshot(original_columns) == before, 'The merge migration changed existing source rows or columns.'
all_columns = {table: [column['name'] for column in inspect(engine).get_columns(table)]
    for table in inspect(engine).get_table_names() if table != 'alembic_version'}
assert reporting_names | {'verified_insights','dataset_onboarding'} <= all_columns.keys()
first_upgrade = snapshot(all_columns)
command.upgrade(config, 'head')
assert snapshot(all_columns) == first_upgrade, 'Repeating upgrade head changed the database.'
with engine.connect() as connection:
    assert connection.exec_driver_sql('PRAGMA foreign_key_check').fetchall() == []
    assert connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one() == head

if branch == 'management_reporting':
    from app.reporting_service import validate_dispatch
    with SessionLocal() as session:
        report = session.get(ManagementReport, report_ids[0])
        validate_dispatch(session, report)
        assert report.status == 'queued' and report.approved_hash == report.snapshot_hash
        delivery = session.scalar(select(ReportDelivery).where(ReportDelivery.report_id == report.id))
        assert delivery.status == 'queued' and delivery.attempts == 0
        assert session.get(ManagementReport, report_ids[1]).status == 'processed'
        assert session.get(Intervention, 'int_org_demo_006').review_date is None
else:
    with SessionLocal() as session:
        assert session.get(VerifiedInsight, 'upgrade_insight').verification_note == 'Reviewed original calculated evidence.'
        assert session.get(DatasetOnboarding, 'upgrade_onboarding').status == 'reviewed'
        assert session.get(Intervention, 'int_org_demo_006').insight_id == 'upgrade_insight'
print(json.dumps({'branch': branch, 'from_revision': revision, 'head': head,
    'preserved_tables': len(before), 'observations': before['observations']['count'],
    'interventions': before['interventions']['count'], 'reporting_records':
    sum(before.get(table,{}).get('count',0) for table in reporting_names),
    'idempotent': True, 'foreign_keys_valid': True}))
'''


@pytest.mark.parametrize('branch', ['management_reporting', 'competition', 'fresh'])
def test_upgrade_both_release_branches_without_changing_existing_evidence(tmp_path, branch):
    project = Path(__file__).resolve().parents[3]
    directory = tmp_path / branch
    directory.mkdir()
    environment = dict(os.environ)
    environment.update(
        PYTHONPATH=str(project / 'services/api'),
        ACTIONLOOP_DATA_DIR=str(directory),
        DATABASE_URL=f'sqlite:///{directory / "upgrade.db"}',
        ENVIRONMENT='test', REDIS_URL='', ENABLE_LIVE_AI='false', APPROVE_SYNTHETIC_EGRESS='false',
        EMAIL_PROVIDER='console', EMAIL_LIVE_ENABLED='false', EMAIL_WORKER_ENABLED='false',
        SEED_CREDENTIALS_FILE=str(directory / 'credentials.json'),
    )
    environment.pop('SEED_CREDENTIALS_JSON', None)
    result = subprocess.run([sys.executable, '-c', _UPGRADE_PROGRAM, branch],
        cwd=project, env=environment, capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, result.stdout + result.stderr
    evidence = json.loads(result.stdout.strip().splitlines()[-1])
    assert evidence['head'] and evidence['branch'] == branch
    if branch != 'fresh':
        assert evidence['preserved_tables'] >= 40
        assert evidence['observations'] == 1344 and evidence['interventions'] == 44
        assert evidence['idempotent'] and evidence['foreign_keys_valid']
    if branch == 'management_reporting':
        assert evidence['reporting_records'] >= 10
