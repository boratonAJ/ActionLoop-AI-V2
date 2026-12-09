"""Reporting authorization, evidence and accountability regression cases.

All records live in conftest's isolated fictional database. Mail transport stays
in console mode; these tests must never contact a mail provider or a real inbox.
"""
from __future__ import annotations

import copy
import json
import os
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from threading import Barrier, Lock
from urllib.parse import parse_qs, urlsplit
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select

from app.db import SessionLocal
from app.main import app
from app import config as C
from app.models import Evaluation, Intervention, Observation, Task, User
from app.reporting_models import (
    ManagementReport, ReportAcknowledgment, ReportDelivery, ReportEvent,
    ReportingSchedule, ReportingScheduleRun,
)

PREFIX = '/api/v1/reporting'
PERIOD = '2026-Q3'
TEAM = 'org_demo_t000'
CONTEXT = {'period': PERIOD, 'team_ids': [TEAM]}
REASON = 'Independent review of the fictional aggregate evidence and recipients.'


@pytest.fixture(autouse=True)
def isolated_reporting_records(database, monkeypatch):
    """Keep mail inert and leave other acceptance fixtures unchanged."""
    monkeypatch.setenv('EMAIL_PROVIDER', 'console')
    monkeypatch.setenv('EMAIL_LIVE_ENABLED', 'false')
    # Native lifespan tests must not race the explicit worker assertions below.
    monkeypatch.setenv('EMAIL_WORKER_ENABLED', 'false')
    tables = [ReportingScheduleRun, ReportAcknowledgment, ReportEvent,
              ReportDelivery, ReportingSchedule, ManagementReport]
    with SessionLocal() as session:
        original = {model: set(session.scalars(select(model.id))) for model in tables}
    yield
    with SessionLocal() as session:
        for model in tables:
            session.execute(delete(model).where(model.id.not_in(original[model])))
        session.commit()


def successful(response, status=200):
    assert response.status_code == status, response.text
    return response.json()


def summary(payload):
    return payload.get('report', payload)


def create(client, **overrides):
    request = {'kind': 'insight', 'context': CONTEXT, 'recipient_ids': ['usr_manager'],
               'idempotency_key': str(uuid4())}
    request.update(overrides)
    return summary(successful(client.post(PREFIX + '/reports', json=request), status=201))


def detail(client, report_id):
    return successful(client.get(PREFIX + '/reports/' + report_id))


def command(client, report, action, **overrides):
    body = {'expected_version': report['version'], 'reason': REASON}
    body.update(overrides)
    return summary(successful(client.post(PREFIX + '/reports/' + report['id'] + '/' + action, json=body)))


def approved(actors):
    return command(actors['approver'], create(actors['analyst']), 'approve')


def test_reporting_routes_require_current_authentication():
    with TestClient(app) as anonymous:
        for path in ('/status', '/overview', '/recipients', '/reports', '/schedules'):
            assert anonymous.get(PREFIX + path).status_code == 401


def test_provider_status_never_exposes_secrets(actors, monkeypatch):
    secrets = ['fictional_sendgrid_secret_for_test', 'fictional_smtp_secret_for_test',
               'fictional_aws_secret_for_test']
    monkeypatch.setenv('EMAIL_SENDGRID_API_KEY', secrets[0])
    monkeypatch.setenv('EMAIL_SMTP_USERNAME', 'fictional_test_account')
    monkeypatch.setenv('EMAIL_SMTP_PASSWORD', secrets[1])
    monkeypatch.setenv('EMAIL_AWS_ACCESS_KEY_ID', 'fictional_access_id')
    monkeypatch.setenv('EMAIL_AWS_SECRET_ACCESS_KEY', secrets[2])
    result = successful(actors['admin'].get(PREFIX + '/status'))
    serialized = json.dumps(result)
    assert all(value not in serialized for value in secrets)
    assert 'fictional_test_account' not in serialized
    assert 'fictional_access_id' not in serialized
    assert result.get('provider', result.get('email', {}).get('provider')) == 'console'


def test_recipient_directory_is_tenant_and_complete_scope_filtered(actors):
    client = actors['analyst']
    listed = successful(client.get(PREFIX + '/recipients', params={'period': PERIOD, 'team_ids': TEAM}))['items']
    ids = {item['id'] for item in listed}
    assert 'usr_manager' in ids
    assert 'usr_care' not in ids and 'usr_factory' not in ids
    broad = successful(client.get(PREFIX + '/recipients', params={'period': PERIOD, 'team_ids': 'org_demo_t010'}))['items']
    assert 'usr_manager' not in {item['id'] for item in broad}
    assert actors['manager'].get(PREFIX + '/recipients', params={'period': PERIOD, 'team_ids': 'org_demo_t010'}).status_code == 403


def test_report_creation_checks_author_and_recipient_full_scope(actors):
    body = {'kind': 'insight', 'context': {'period': PERIOD, 'team_ids': ['org_demo_t010']},
            'recipient_ids': ['usr_manager']}
    assert actors['manager'].post(PREFIX + '/reports', json=body).status_code == 403
    # Broad author access cannot be delegated to a recipient with narrow access.
    assert actors['analyst'].post(PREFIX + '/reports', json=body).status_code in (403, 422)
    body.update(context=CONTEXT, recipient_ids=['usr_care'])
    assert actors['analyst'].post(PREFIX + '/reports', json=body).status_code in (403, 404, 422)
    body.update(recipient_ids=['unregistered@company.example'])
    assert actors['analyst'].post(PREFIX + '/reports', json=body).status_code in (403, 404, 422)


def test_cross_tenant_and_team_report_reads_are_denied(actors):
    report = create(actors['analyst'], context={'period': PERIOD, 'team_ids': ['org_demo_t010']},
                    recipient_ids=['usr_executive'])
    assert actors['care'].get(PREFIX + '/reports/' + report['id']).status_code == 404
    assert actors['manager'].get(PREFIX + '/reports/' + report['id']).status_code in (403, 404)
    listed = successful(actors['manager'].get(PREFIX + '/reports'))['items']
    assert report['id'] not in {item['id'] for item in listed}


def test_report_input_rejects_arbitrary_mail_and_executable_fields(actors):
    base = {'kind': 'insight', 'context': CONTEXT, 'recipient_ids': ['usr_manager']}
    for extra in ({'to': 'external@company.example'}, {'html': '<script>alert(1)</script>'},
                  {'sql': 'select * from users'}, {'provider': 'smtp'}):
        assert actors['analyst'].post(PREFIX + '/reports', json={**base, **extra}).status_code == 422
    assert actors['analyst'].post(PREFIX + '/reports', json={**base, 'recipient_ids': ['usr_manager', 'usr_manager']}).status_code == 422


def test_report_creation_is_idempotent_and_rejects_conflicting_reuse(actors):
    key = str(uuid4())
    one = create(actors['analyst'], idempotency_key=key)
    two = create(actors['analyst'], idempotency_key=key)
    assert one['id'] == two['id']
    response = actors['analyst'].post(PREFIX + '/reports', json={
        'kind': 'insight', 'context': CONTEXT, 'recipient_ids': ['usr_manager'],
        'idempotency_key': key, 'manager_note': 'Different draft under a reused idempotency key.'})
    assert response.status_code == 409


def test_parallel_identical_creation_requests_resolve_to_one_report(actors):
    request = {'kind': 'insight', 'context': CONTEXT, 'recipient_ids': ['usr_manager'],
               'idempotency_key': str(uuid4())}
    gate = Barrier(3)

    def submit():
        gate.wait(timeout=5)
        return summary(successful(actors['analyst'].post(PREFIX + '/reports', json=request), status=201))

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(submit) for _ in range(3)]
        reports = [future.result(timeout=15) for future in futures]
    assert len({report['id'] for report in reports}) == 1
    captured = detail(actors['analyst'], reports[0]['id'])
    assert sum(event['type'] == 'draft_created' for event in captured['events']) == 1


def test_original_creation_key_survives_an_authorized_editor_change(actors):
    key = str(uuid4())
    original = create(actors['analyst'], idempotency_key=key)
    revised = summary(successful(actors['admin'].patch(PREFIX + '/reports/' + original['id'], json={
        'expected_version': original['version'], 'manager_note': 'Administrator revision requires a different reviewer.'})))
    assert revised['author_id'] == 'usr_admin'
    repeated = create(actors['analyst'], idempotency_key=key)
    assert repeated['id'] == original['id']
    assert repeated['author_id'] == 'usr_admin'


def test_report_review_requires_a_different_author(actors):
    report = create(actors['admin'])
    response = actors['admin'].post(PREFIX + '/reports/' + report['id'] + '/approve',
                                   json={'expected_version': report['version'], 'reason': REASON})
    assert response.status_code == 403
    assert detail(actors['admin'], report['id'])['report']['status'] == 'draft'
    # An intended recipient does not obtain reviewer privileges by receiving it.
    response = actors['manager'].post(PREFIX + '/reports/' + report['id'] + '/approve',
                                     json={'expected_version': report['version'], 'reason': REASON})
    assert response.status_code == 403


def test_report_versions_and_changes_invalidate_review(actors):
    original = create(actors['analyst'])
    edited = summary(successful(actors['analyst'].patch(PREFIX + '/reports/' + original['id'], json={
        'expected_version': original['version'], 'manager_note': 'Please discuss workload coverage at the next team meeting.'})))
    assert edited['version'] > original['version']
    stale = actors['approver'].post(PREFIX + '/reports/' + original['id'] + '/approve', json={
        'expected_version': original['version'], 'reason': REASON})
    assert stale.status_code == 409
    reviewed = command(actors['approver'], edited, 'approve')
    assert reviewed['status'] == 'approved'
    changed = summary(successful(actors['analyst'].patch(PREFIX + '/reports/' + reviewed['id'], json={
        'expected_version': reviewed['version'], 'manager_note': 'Updated management context requires a new independent review.'})))
    assert changed['status'] == 'draft'
    assert changed.get('reviewer_id') is None
    assert actors['analyst'].post(PREFIX + '/reports/' + changed['id'] + '/queue', json={
        'expected_version': changed['version'], 'reason': REASON}).status_code == 409


def test_subject_headers_and_note_html_are_safe(actors):
    report = create(actors['analyst'], manager_note='<script>alert("fictional")</script> & team context')
    rendered = detail(actors['analyst'], report['id'])['preview']
    assert '<script>' not in rendered['html']
    assert '&lt;script&gt;' in rendered['html']
    response = actors['analyst'].patch(PREFIX + '/reports/' + report['id'], json={
        'expected_version': report['version'], 'manager_note': '', 'subject': 'Report\r\nBcc: stolen@invalid.example'})
    assert response.status_code == 422


def test_draft_report_cannot_be_acknowledged_and_get_is_read_only(actors):
    report = create(actors['analyst'])
    first = detail(actors['analyst'], report['id'])
    second = detail(actors['analyst'], report['id'])
    assert first['acknowledgments'] == second['acknowledgments'] == []
    response = actors['manager'].post(PREFIX + '/reports/' + report['id'] + '/acknowledge',
                                     json={'expected_version': report['version'], 'note': 'Receipt of a draft is not publication.'})
    assert response.status_code in (403, 409)


def test_overview_cannot_escape_manager_or_tenant_scope(actors):
    for path in ('/overview', '/reports'):
        response = actors['manager'].get(PREFIX + path, params={'period': PERIOD, 'team_ids': 'org_demo_t010'})
        assert response.status_code == 403
    assert actors['analyst'].get(PREFIX + '/overview', params={'period': PERIOD, 'team_ids': 'org_care_t000'}).status_code == 403


def test_snapshot_matches_dashboard_and_does_not_change_with_source_updates(actors):
    client = actors['analyst']
    dashboard = successful(client.get('/api/v1/dashboard', params={'period': PERIOD, 'team_ids': TEAM}))
    report = create(client)
    captured = detail(client, report['id'])
    assert captured['snapshot']['kpis'] == dashboard['kpis']
    assert captured['snapshot']['classification'] == 'SYNTHETIC'
    assert captured['snapshot']['primary_team_ids'] == [TEAM]
    assert captured['snapshot']['evidence_ids']
    for source in captured['snapshot']['source_observations']:
        with SessionLocal() as session:
            record = session.get(Observation, source['id'])
            assert record.org_id == 'org_demo' and record.team_id == TEAM and record.period == PERIOD
    serialized = json.dumps(captured['snapshot'])
    assert 'password_hash' not in serialized and 'raw_comments' not in serialized
    with SessionLocal() as session:
        observation = session.scalar(select(Observation).where(Observation.team_id == TEAM, Observation.period == PERIOD))
        before = observation.engagement
        observation.engagement = before + 0.25
        session.commit()
        try:
            refreshed = detail(client, report['id'])
            assert refreshed['snapshot'] == captured['snapshot']
            assert refreshed['report']['snapshot_hash'] == captured['report']['snapshot_hash']
            changed = successful(client.get('/api/v1/dashboard', params={'period': PERIOD, 'team_ids': TEAM}))
            assert changed['kpis'][0]['value'] != dashboard['kpis'][0]['value']
        finally:
            observation.engagement = before
            session.commit()


def test_only_suppressed_team_cannot_generate_email_evidence(actors):
    request = {'kind': 'insight', 'context': {'period': PERIOD, 'team_ids': ['org_demo_t005']},
               'recipient_ids': ['usr_executive']}
    response = actors['analyst'].post(PREFIX + '/reports', json=request)
    assert response.status_code == 422


@pytest.mark.parametrize('comparison', [
    {'comparison_team_ids': ['org_demo_t010']},
    {'matched_controls': [{'team_id': 'org_demo_t010', 'baseline_distance': 0.2}]},
    {'matched_controls': {'selected': ['org_demo_t010']}},
])
def test_actual_evaluation_comparator_scope_is_enforced(actors, comparison):
    """A narrow approved plan cannot hide broader data-selected controls."""
    evaluation_id = 'reporting-test-eval-' + str(uuid4())
    with SessionLocal() as session:
        intervention = session.get(Intervention, 'int_org_demo_000')
        original = copy.deepcopy(intervention.evaluation_plan)
        intervention.evaluation_plan = {**original, 'comparison_team_ids': []}
        session.add(Evaluation(id=evaluation_id, org_id='org_demo', intervention_id=intervention.id,
            method='matched_comparison', outcome='absence_rate',
            result={'status': 'calculated', 'observed_change': -0.2,
                    'validated_attributable_impact': False, **comparison},
            assumptions='Explicitly fictional scope-regression fixture.', actor_id='usr_analyst'))
        session.commit()
        try:
            body = {'kind': 'outcome', 'context': CONTEXT, 'recipient_ids': ['usr_manager'],
                    'intervention_id': intervention.id}
            assert actors['analyst'].post(PREFIX + '/reports', json=body).status_code == 403
            # A broad author may still provide a safe report while omitting an
            # evaluation its intended recipient is not allowed to inspect.
            safe_report = create(actors['analyst'])
            safe = detail(actors['analyst'], safe_report['id'])
            assert evaluation_id not in {row['id'] for row in safe['snapshot']['evaluations']}
            assert safe['snapshot']['omitted_evaluations'] >= 1
            assert safe_report['team_ids'] == [TEAM]
        finally:
            session.execute(delete(Evaluation).where(Evaluation.id == evaluation_id))
            intervention.evaluation_plan = original
            session.commit()


def test_approved_snapshot_integrity_is_checked_before_queue(actors):
    report = approved(actors)
    with SessionLocal() as session:
        row = session.get(ManagementReport, report['id'])
        row.snapshot = {**row.snapshot, 'unreviewed_change': 'Never send this changed snapshot.'}
        session.commit()
    response = actors['analyst'].post(PREFIX + '/reports/' + report['id'] + '/queue',
                                     json={'expected_version': report['version'], 'reason': REASON})
    assert response.status_code == 409
    assert detail(actors['analyst'], report['id'])['deliveries'] == []


def business_state():
    with SessionLocal() as session:
        return {
            'interventions': list(session.execute(select(Intervention.id, Intervention.status,
                Intervention.version, Intervention.fidelity, Intervention.completion_evidence).order_by(Intervention.id))),
            'tasks': list(session.execute(select(Task.id, Task.done, Task.completion_note).order_by(Task.id))),
            'evaluations': list(session.execute(select(Evaluation.id, Evaluation.result).order_by(Evaluation.id))),
        }


def test_console_delivery_is_idempotent_and_acknowledgment_is_not_impact(actors, monkeypatch):
    from app import reporting_jobs as jobs

    before = business_state()
    original_send = jobs.email_delivery.send_email
    calls = []

    def console_only(message, settings, provider=None):
        assert provider == 'console' and settings.live_enabled is False
        calls.append(message.id)
        return original_send(message, settings, provider)

    monkeypatch.setattr(jobs.email_delivery, 'send_email', console_only)
    queued = command(actors['analyst'], approved(actors), 'queue')
    deliveries = detail(actors['analyst'], queued['id'])['deliveries']
    assert len(deliveries) == 1
    delivery_id = deliveries[0]['id']
    assert jobs.process_delivery(delivery_id) == 'simulated'
    assert jobs.process_delivery(delivery_id) == 'skipped'
    assert calls == [delivery_id]
    completed = detail(actors['manager'], queued['id'])
    assert completed['report']['status'] == 'processed'
    assert completed['deliveries'][0]['status'] == 'simulated'
    assert completed['deliveries'][0]['attempts'] == 1
    assert completed['deliveries'][0]['delivered_at'] is None
    assert completed['acknowledgments'] == []
    body = {'expected_version': completed['report']['version'],
            'note': 'Reviewed this fictional management briefing; execution is recorded separately.'}
    assert actors['analyst'].post(PREFIX + '/reports/' + queued['id'] + '/acknowledge', json=body).status_code == 403
    one = successful(actors['manager'].post(PREFIX + '/reports/' + queued['id'] + '/acknowledge', json=body))
    two = successful(actors['manager'].post(PREFIX + '/reports/' + queued['id'] + '/acknowledge', json=body))
    assert one == two
    after = detail(actors['manager'], queued['id'])
    assert len(after['acknowledgments']) == 1
    assert sum(event['type'] == 'acknowledged' for event in after['events']) == 1
    assert business_state() == before
    overview = successful(actors['manager'].get(PREFIX + '/overview', params={'period': PERIOD, 'team_ids': TEAM}))
    assert overview['communication']['simulated'] == 1
    assert overview['communication']['delivered'] == 0
    assert overview['communication']['acknowledged'] == 1
    assert overview['outcomes']['causal_claims'] == 0


def test_cancelled_queue_never_calls_transport(actors, monkeypatch):
    from app import reporting_jobs as jobs

    calls = []
    monkeypatch.setattr(jobs.email_delivery, 'send_email', lambda *args, **kwargs: calls.append(args))
    queued = command(actors['analyst'], approved(actors), 'queue')
    delivery_id = detail(actors['analyst'], queued['id'])['deliveries'][0]['id']
    cancelled = command(actors['analyst'], queued, 'cancel')
    assert cancelled['status'] == 'cancelled'
    assert jobs.process_delivery(delivery_id) == 'skipped'
    assert calls == []
    assert detail(actors['analyst'], queued['id'])['deliveries'][0]['status'] == 'cancelled'


@pytest.mark.parametrize('user_id, field, changed_value', [
    ('usr_manager', 'active', False),
    ('usr_manager', 'team_ids', ['org_demo_t003']),
    ('usr_manager', 'email', 'changed-recipient@actionloop.local'),
    ('usr_manager', 'role', 'unrecognized_role'),
    ('usr_analyst', 'active', False),
    ('usr_approver', 'role', 'auditor'),
])
def test_worker_rechecks_current_authority_and_exact_reviewed_address(actors, monkeypatch, user_id, field, changed_value):
    from app import reporting_jobs as jobs

    calls = []
    monkeypatch.setattr(jobs.email_delivery, 'send_email', lambda *args, **kwargs: calls.append(args))
    queued = command(actors['analyst'], approved(actors), 'queue')
    delivery_id = detail(actors['analyst'], queued['id'])['deliveries'][0]['id']
    with SessionLocal() as session:
        user = session.get(User, user_id)
        original = copy.deepcopy(getattr(user, field))
        setattr(user, field, changed_value)
        session.commit()
        try:
            assert jobs.process_delivery(delivery_id) == 'blocked'
            assert calls == []
        finally:
            setattr(user, field, original)
            session.commit()
    delivery = detail(actors['analyst'], queued['id'])['deliveries'][0]
    assert delivery['last_error_code'] == 'authorization_or_review_changed'
    assert delivery['accepted_at'] is None and delivery['delivered_at'] is None


def test_unknown_provider_acceptance_is_not_retried(actors, monkeypatch):
    from app import reporting_jobs as jobs

    calls = []

    def uncertain(*args, **kwargs):
        calls.append(1)
        return jobs.email_delivery.DeliveryResult('unknown', 'console', code='provider_acceptance_unknown')

    monkeypatch.setattr(jobs.email_delivery, 'send_email', uncertain)
    queued = command(actors['analyst'], approved(actors), 'queue')
    delivery_id = detail(actors['analyst'], queued['id'])['deliveries'][0]['id']
    assert jobs.process_delivery(delivery_id) == 'unknown'
    assert jobs.process_delivery(delivery_id) == 'skipped'
    assert calls == [1]
    row = detail(actors['analyst'], queued['id'])['deliveries'][0]
    assert row['status'] == 'unknown' and row['attempts'] == 1


def test_authenticated_report_link_expires_and_cannot_acknowledge_by_get(actors):
    from app.reporting_service import link_for

    queued = command(actors['analyst'], approved(actors), 'queue')
    with SessionLocal() as session:
        report = session.get(ManagementReport, queued['id'])
        token = parse_qs(urlsplit(link_for(report, 'usr_manager')).query)['report_token'][0]
    # The signed context token is not a replacement for the normal user session.
    with TestClient(app) as anonymous:
        assert anonymous.get(PREFIX + '/link', params={'token': token}).status_code == 401
    assert actors['analyst'].get(PREFIX + '/link', params={'token': token}).status_code == 403
    response = successful(actors['manager'].get(PREFIX + '/link', params={'token': token}))
    assert response['report_id'] == queued['id']
    assert detail(actors['manager'], queued['id'])['acknowledgments'] == []
    claims = jwt.decode(token, C.JWT_SECRET, algorithms=['HS256'], audience='actionloop-report-context',
                        issuer='actionloop-report-links')
    claims['exp'] = datetime.now(timezone.utc) - timedelta(seconds=1)
    expired = jwt.encode(claims, C.JWT_SECRET, algorithm='HS256')
    assert actors['manager'].get(PREFIX + '/link', params={'token': expired}).status_code == 410


def test_due_schedule_creates_one_unapproved_draft_without_delivery(actors, monkeypatch):
    from app import reporting_jobs as jobs

    monkeypatch.setenv('EMAIL_WORKER_ENABLED', 'true')
    calls = []
    monkeypatch.setattr(jobs.email_delivery, 'send_email', lambda *args, **kwargs: calls.append(args))
    request = {'name': 'Fictional weekly management briefing', 'kind': 'insight', 'context': CONTEXT,
        'recipient_ids': ['usr_manager'], 'cadence': 'weekly', 'timezone': 'America/New_York',
        'next_run_at': (datetime.now(timezone.utc) - timedelta(minutes=2)).isoformat()}
    schedule = successful(actors['analyst'].post(PREFIX + '/schedules', json=request), status=201)
    schedule = schedule.get('schedule', schedule)
    first = jobs.process_reporting_tick()
    second = jobs.process_reporting_tick()
    assert first['drafts'] == 1 and first['deliveries'] == 0
    assert second['drafts'] == 0 and second['deliveries'] == 0
    assert calls == []
    with SessionLocal() as session:
        runs = list(session.scalars(select(ReportingScheduleRun).where(ReportingScheduleRun.schedule_id == schedule['id'])))
        assert len(runs) == 1
        row = session.get(ManagementReport, runs[0].report_id)
        assert row.status == 'draft' and row.reviewer_id is None and row.approved_hash is None
        assert not list(session.scalars(select(ReportDelivery).where(ReportDelivery.report_id == row.id)))


def test_schedule_rules_are_scoped_strict_and_versioned(actors):
    request = {'name': 'Fictional scope regression schedule', 'kind': 'insight', 'context': CONTEXT,
        'recipient_ids': ['usr_manager'], 'cadence': 'weekly', 'timezone': 'UTC',
        'next_run_at': (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()}
    assert actors['analyst'].post(PREFIX + '/schedules', json={**request, 'timezone': 'Unknown/Zone'}).status_code == 422
    assert actors['analyst'].post(PREFIX + '/schedules', json={**request, 'cadence': 'event'}).status_code == 422
    assert actors['analyst'].post(PREFIX + '/schedules', json={**request, 'trigger': 'attention'}).status_code == 422
    assert actors['manager'].post(PREFIX + '/schedules', json={**request,
        'context': {'period': PERIOD, 'team_ids': ['org_demo_t010']}}).status_code == 403
    created = successful(actors['analyst'].post(PREFIX + '/schedules', json=request), status=201)
    schedule = created.get('schedule', created)
    patch = {'expected_version': schedule['version'], 'active': False}
    assert actors['care'].patch(PREFIX + '/schedules/' + schedule['id'], json=patch).status_code == 404
    changed = successful(actors['analyst'].patch(PREFIX + '/schedules/' + schedule['id'], json=patch))
    changed = changed.get('schedule', changed)
    assert changed['active'] is False and changed['version'] > schedule['version']
    assert actors['analyst'].patch(PREFIX + '/schedules/' + schedule['id'], json=patch).status_code == 409


def test_attention_event_deduplicates_unchanged_evidence(actors, monkeypatch):
    from app import reporting_jobs as jobs

    monkeypatch.setenv('EMAIL_WORKER_ENABLED', 'true')
    calls = []
    monkeypatch.setattr(jobs.email_delivery, 'send_email', lambda *args, **kwargs: calls.append(args))
    due = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    request = {'name': 'Fictional attention evidence event', 'kind': 'insight', 'context': CONTEXT,
        'recipient_ids': ['usr_manager'], 'cadence': 'event', 'trigger': 'attention',
        'timezone': 'UTC', 'next_run_at': due}
    schedule = successful(actors['analyst'].post(PREFIX + '/schedules', json=request), status=201)
    assert jobs.process_reporting_tick()['drafts'] == 1
    with SessionLocal() as session:
        saved = session.get(ReportingSchedule, schedule['id'])
        saved.next_run_at = due
        session.commit()
    assert jobs.process_reporting_tick()['drafts'] == 0
    with SessionLocal() as session:
        runs = list(session.scalars(select(ReportingScheduleRun).where(ReportingScheduleRun.schedule_id == schedule['id'])))
        assert len(runs) == 1
        assert session.get(ManagementReport, runs[0].report_id).status == 'draft'
    assert calls == []


@pytest.mark.parametrize('strategy, expected_period', [('latest', '2026-Q3'), ('selected', '2026-Q2')])
def test_schedule_period_policy_is_explicit(actors, strategy, expected_period):
    from app.reporting_jobs import process_schedule

    request = {'name': 'Fictional reporting period policy', 'kind': 'insight',
        'context': {'period': '2026-Q2', 'team_ids': [TEAM]}, 'recipient_ids': ['usr_manager'],
        'cadence': 'weekly', 'timezone': 'UTC', 'period_strategy': strategy,
        'next_run_at': (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()}
    schedule = successful(actors['analyst'].post(PREFIX + '/schedules', json=request), status=201)
    assert process_schedule(schedule['id']) == 1
    with SessionLocal() as session:
        run = session.scalar(select(ReportingScheduleRun).where(ReportingScheduleRun.schedule_id == schedule['id']))
        report = session.get(ManagementReport, run.report_id)
        assert report.period == expected_period
        assert report.snapshot['period'] == expected_period


def test_overdue_event_batches_eventually_include_tasks_beyond_first_ten(actors):
    from app.reporting_jobs import process_schedule

    task_ids = ['reporting-task-' + str(uuid4()) for _ in range(12)]
    due = (datetime.now(timezone.utc) - timedelta(minutes=1)).isoformat()
    with SessionLocal() as session:
        intervention = session.get(Intervention, 'int_org_demo_003')
        assert intervention.status == 'approved'
        for index, task_id in enumerate(task_ids):
            session.add(Task(id=task_id, org_id='org_demo', intervention_id=intervention.id,
                title=f'Fictional overdue batch fixture {index}', owner='Fictional team owner',
                due_date='2020-01-01', done=False, completion_note=''))
        session.commit()
        try:
            request = {'name': 'Fictional overdue batching', 'kind': 'progress',
                'context': {'period': PERIOD, 'team_ids': ['org_demo_t003']},
                'recipient_ids': ['usr_manager'], 'cadence': 'event', 'trigger': 'overdue',
                'timezone': 'UTC', 'next_run_at': due}
            schedule = successful(actors['analyst'].post(PREFIX + '/schedules', json=request), status=201)
            assert process_schedule(schedule['id']) == 10
            saved = session.get(ReportingSchedule, schedule['id'])
            saved.next_run_at = due
            session.commit()
            assert process_schedule(schedule['id']) >= 2
            occurrences = set(session.scalars(select(ReportingScheduleRun.occurrence_key).where(
                ReportingScheduleRun.schedule_id == schedule['id'])))
            assert all(any(value.endswith(':' + task_id) for value in occurrences) for task_id in task_ids)
            assert len(occurrences) == len(set(occurrences))
        finally:
            session.execute(delete(Task).where(Task.id.in_(task_ids)))
            session.commit()


def test_parallel_worker_claims_contact_transport_once(actors, monkeypatch):
    from app import reporting_jobs as jobs

    calls = []
    lock = Lock()
    gate = Barrier(3)

    def console_result(message, settings, provider=None):
        with lock:
            calls.append(message.id)
        return jobs.email_delivery.DeliveryResult('simulated', 'console')

    monkeypatch.setattr(jobs.email_delivery, 'send_email', console_result)
    queued = command(actors['analyst'], approved(actors), 'queue')
    delivery_id = detail(actors['analyst'], queued['id'])['deliveries'][0]['id']

    def claim():
        gate.wait(timeout=5)
        return jobs.process_delivery(delivery_id)

    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(claim) for _ in range(3)]
        results = [future.result(timeout=10) for future in futures]
    assert sorted(results) == ['simulated', 'skipped', 'skipped']
    assert calls == [delivery_id]
    assert detail(actors['analyst'], queued['id'])['deliveries'][0]['attempts'] == 1


@pytest.mark.parametrize('final_result', ['simulated', 'failed'])
def test_definite_retryable_failure_obeys_backoff_and_attempt_limit(actors, monkeypatch, final_result):
    from app import reporting_jobs as jobs
    from app.email_settings import load_email_settings

    calls = []
    settings = replace(load_email_settings(), max_attempts=2)

    def result_for_attempt(*args, **kwargs):
        calls.append(1)
        if len(calls) == 1 or final_result == 'failed':
            return jobs.email_delivery.DeliveryResult('failed', 'console', retryable=True, code='definite_transient_failure')
        return jobs.email_delivery.DeliveryResult('simulated', 'console')

    monkeypatch.setattr(jobs.email_delivery, 'send_email', result_for_attempt)
    queued = command(actors['analyst'], approved(actors), 'queue')
    delivery_id = detail(actors['analyst'], queued['id'])['deliveries'][0]['id']
    assert jobs.process_delivery(delivery_id, settings) == 'queued'
    row = detail(actors['analyst'], queued['id'])['deliveries'][0]
    assert datetime.fromisoformat(row['next_attempt_at']) > datetime.now(timezone.utc)
    assert jobs.process_delivery(delivery_id, settings) == 'skipped'
    with SessionLocal() as session:
        delivery = session.get(ReportDelivery, delivery_id)
        delivery.next_attempt_at = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()
        session.commit()
    assert jobs.process_delivery(delivery_id, settings) == final_result
    assert jobs.process_delivery(delivery_id, settings) == 'skipped'
    final = detail(actors['analyst'], queued['id'])
    assert final['deliveries'][0]['attempts'] == 2
    assert final['report']['status'] == 'processed'
    assert len(calls) == 2


def test_additive_upgrade_preserves_every_existing_domain_row(tmp_path):
    """Upgrade a populated v2 schema, not a fresh current-metadata baseline."""
    project = Path(__file__).resolve().parents[3]
    directory = tmp_path / 'isolated-v2-upgrade'
    environment = dict(os.environ)
    environment.update(PYTHONPATH=str(project / 'services/api'),
        ACTIONLOOP_DATA_DIR=str(directory), DATABASE_URL=f'sqlite:///{directory / "upgrade.db"}',
        ENVIRONMENT='test', REDIS_URL='', SEED_CREDENTIALS_FILE=str(directory / 'credentials.json'))
    environment.pop('SEED_CREDENTIALS_JSON', None)
    program = r'''
import hashlib, json, secrets
from pathlib import Path
from alembic import command
from alembic.config import Config
from sqlalchemy import inspect
from app import models
from app.db import Base, engine
from app.config import DATA, ROOT
from app.reporting_models import REPORTING_TABLES
from app.seed import seed, ACCOUNTS

reporting_names = {model.__tablename__ for model in REPORTING_TABLES}
original_tables = [table for table in Base.metadata.sorted_tables if table.name not in reporting_names]
Base.metadata.create_all(engine, tables=original_tables)
(DATA / 'credentials.json').write_text(json.dumps({account[0]: secrets.token_urlsafe(24) for account in ACCOUNTS}))
seed(export=False)

def snapshot():
    result = {}
    with engine.connect() as connection:
        for table in original_tables:
            rows = [list(row) for row in connection.exec_driver_sql('SELECT * FROM "' + table.name + '" ORDER BY 1')]
            result[table.name] = (len(rows), hashlib.sha256(json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest())
    return result

before = snapshot()
assert before['interventions'][0] == 44 and before['observations'][0] == 1344
assert not reporting_names.intersection(inspect(engine).get_table_names())
configuration = Config(str(ROOT / 'services/api/alembic.ini'))
command.stamp(configuration, '0002_live_platform')
command.upgrade(configuration, 'head')
assert reporting_names.issubset(inspect(engine).get_table_names())
assert snapshot() == before, 'An existing domain row changed during the additive upgrade.'
command.upgrade(configuration, 'head')
assert snapshot() == before, 'Repeating the upgrade changed domain data.'
with engine.connect() as connection:
    assert connection.exec_driver_sql('PRAGMA foreign_key_check').fetchall() == []
    revision = connection.exec_driver_sql('SELECT version_num FROM alembic_version').scalar_one()
from alembic.script import ScriptDirectory
assert revision == ScriptDirectory.from_config(configuration).get_current_head()
print(json.dumps({'migration': revision, 'preserved_tables': len(before), 'reporting_tables': len(reporting_names), 'observations': before['observations'][0], 'interventions': before['interventions'][0]}))
'''
    result = subprocess.run([sys.executable, '-c', program], cwd=project, env=environment,
                            capture_output=True, text=True, timeout=60)
    assert result.returncode == 0, result.stdout + result.stderr
    evidence = json.loads(result.stdout.strip().splitlines()[-1])
    assert evidence['reporting_tables'] == 6
    assert evidence['preserved_tables'] > 25
    assert evidence['observations'] == 1344 and evidence['interventions'] == 44
