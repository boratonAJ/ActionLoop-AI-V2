"""Dashboard reporting questions use scoped records and never trigger actions."""
from __future__ import annotations

import json
from uuid import uuid4

import pytest
from sqlalchemy import delete, select

from app import agent, config as C, live_ai
from app.db import SessionLocal
from app.models import Evidence, Intervention, Task, User
from app.reporting_models import ManagementReport, ReportAcknowledgment, ReportDelivery, ReportEvent

PERIOD = '2026-Q3'
TEAM = 'org_demo_t000'
QUESTION = 'Which reports are awaiting acknowledgment, and what actions or outcomes are recorded?'


@pytest.fixture(autouse=True)
def local_only(database, monkeypatch):
    monkeypatch.setenv('EMAIL_PROVIDER', 'console')
    monkeypatch.setenv('EMAIL_LIVE_ENABLED', 'false')
    monkeypatch.setenv('EMAIL_WORKER_ENABLED', 'false')
    monkeypatch.setattr(C, 'AGENT_REQUESTS_PER_MINUTE', 10000)
    monkeypatch.setattr(live_ai, 'explain', lambda *a, **kw: pytest.fail('Accountability must stay local'))
    monkeypatch.setattr(agent, 'retrieve', lambda *a, **kw: pytest.fail('Unrelated document retrieval is not needed'))
    with SessionLocal() as db:
        before = set(db.scalars(select(ManagementReport.id)))
    yield
    with SessionLocal() as db:
        created = list(db.scalars(select(ManagementReport.id).where(ManagementReport.id.not_in(before))))
        for cls in (ReportAcknowledgment, ReportEvent, ReportDelivery):
            db.execute(delete(cls).where(cls.report_id.in_(created)))
        db.execute(delete(ManagementReport).where(ManagementReport.id.in_(created)))
        db.commit()


def report(*, team=TEAM, period=PERIOD, status='queued', acknowledged=False, org='org_demo'):
    """Deliberately private free text must never enter aggregate assistant evidence."""
    recipient = 'usr_care' if org == 'org_care' else 'usr_manager'
    with SessionLocal() as db:
        r = ManagementReport(org_id=org, kind='insight', subject='PRIVATE-SUBJECT Alice Example',
            period=period, context={'period': period, 'team_ids': [team]}, team_ids=[team],
            recipient_ids=[recipient], recipient_addresses={recipient: 'private@company.example'},
            author_id=recipient, status=status, manager_note='PRIVATE-MANAGER-NOTE',
            snapshot={'private': 'PRIVATE-SNAPSHOT', 'person': 'Alice Example'},
            snapshot_hash='0' * 64, idempotency_key=str(uuid4()), request_hash='0' * 64)
        db.add(r);db.flush()
        if acknowledged:
            db.add(ReportAcknowledgment(org_id=org, report_id=r.id, recipient_id=recipient, note='PRIVATE-ACK-NOTE'))
        rid = r.id;db.commit()
        return rid


def ask(client, *, teams=None, period=PERIOD, live=False):
    return client.post('/api/v1/agent/ask', json={'question': QUESTION,
        'context': {'period': period, 'team_ids': [TEAM] if teams is None else teams}, 'live': live})


def workflow_state():
    with SessionLocal() as db:
        return {
            'reports': list(db.execute(select(ManagementReport.id, ManagementReport.status, ManagementReport.version).order_by(ManagementReport.id))),
            'deliveries': list(db.execute(select(ReportDelivery.id, ReportDelivery.status, ReportDelivery.attempts).order_by(ReportDelivery.id))),
            'acknowledgments': list(db.scalars(select(ReportAcknowledgment.id).order_by(ReportAcknowledgment.id))),
            'events': list(db.scalars(select(ReportEvent.id).order_by(ReportEvent.id))),
            'interventions': list(db.execute(select(Intervention.id, Intervention.status, Intervention.version).order_by(Intervention.id))),
            'tasks': list(db.execute(select(Task.id, Task.done, Task.completion_note).order_by(Task.id))),
        }


def test_accountability_uses_local_evidence_without_actions_or_private_content(actors):
    pending = report()
    confirmed = report(status='processed', acknowledged=True)
    draft = report(status='draft')
    before = workflow_state()
    response = ask(actors['manager'], live=True)
    assert response.status_code == 200, response.text
    body = response.json();data = body['data']
    assert body['intent'] == 'accountability' and body['requires_human_approval'] is True
    assert body['visualization_plan']['charts'] == [{'type': 'table', 'metric': 'accountability'}]
    assert data['awaiting_acknowledgment_reports'] == [{'report_id': pending, 'pending_acknowledgments': 1}]
    assert data['awaiting_acknowledgment_count'] == data['pending_acknowledgment_count'] == 1
    assert data['communication']['acknowledged'] == 1 and data['communication']['drafts'] == 1
    assert confirmed not in json.dumps(data) and draft not in json.dumps(data)
    assert data['actions']['tasks_completed'] <= data['actions']['task_count']
    assert data['outcomes']['causal_claims'] == 0 and 'current records' in data['metric_time_basis']
    assert body['answer'] == body['local_answer'] and body['live_status']['state'] == 'skipped'
    assert body['citations'] == [] and body['proposal'] is None
    assert body['learning_support']['calculation_evidence_ids'] == body['evidence_ids']
    assert workflow_state() == before
    with SessionLocal() as db:
        saved = db.get(Evidence, body['evidence_ids'][0])
        assert saved.metric == 'accountability' and saved.value == data
        serialized = json.dumps(saved.value)
        for private in ('PRIVATE-', 'Alice Example', 'private@company.example', 'usr_manager'):
            assert private not in serialized


def test_accountability_enforces_tenant_period_and_current_manager_scope(actors):
    visible = report()
    hidden_team = report(team='org_demo_t010')
    hidden_period = report(period='2026-Q2')
    hidden_tenant = report(team='org_care_t000', org='org_care')
    response = ask(actors['manager'], teams=[])
    assert response.status_code == 200, response.text
    body = response.json()
    assert [r['report_id'] for r in body['data']['awaiting_acknowledgment_reports']] == [visible]
    for hidden in (hidden_team, hidden_period, hidden_tenant):
        assert hidden not in json.dumps(body)
    assert ask(actors['manager'], teams=['org_demo_t010']).status_code == 403
    # Current database scope is authoritative even with a previously issued JWT.
    with SessionLocal() as db:
        manager = db.get(User, 'usr_manager');original = manager.team_ids
        manager.team_ids = ['org_demo_t001'];db.commit()
    try:
        narrowed = ask(actors['manager'], teams=[])
        assert narrowed.status_code == 200, narrowed.text
        assert narrowed.json()['data']['awaiting_acknowledgment_reports'] == []
        assert actors['manager'].get('/api/v1/evidence/' + body['evidence_ids'][0]).status_code == 403
    finally:
        with SessionLocal() as db:
            db.get(User, 'usr_manager').team_ids = original;db.commit()


def test_suppressed_current_team_cannot_leak_workflow_evidence(actors):
    visible = report()
    suppressed = report(team='org_demo_t005')
    # This team has historical data but is suppressed in the selected quarter.
    withheld = ask(actors['auditor'], teams=['org_demo_t005'])
    assert withheld.status_code == 200, withheld.text
    assert withheld.json()['intent'] == 'abstain' and withheld.json()['evidence_ids'] == []
    response = ask(actors['auditor'], teams=[TEAM, 'org_demo_t005'])
    assert response.status_code == 200, response.text
    body = response.json()
    assert body['data']['released_team_count'] == 1
    assert body['visualization_plan']['filters']['team_ids'] == [TEAM]
    assert [r['report_id'] for r in body['data']['awaiting_acknowledgment_reports']] == [visible]
    assert suppressed not in json.dumps(body['data'])
