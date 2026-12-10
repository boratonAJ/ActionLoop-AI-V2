"""Authentic receipt processing, no remote provider or email transmission.

Fixtures are isolated fictional application records. Signed requests use a
locally generated ECDSA key, and SQS is replaced by an in-process fake client.
"""
from __future__ import annotations

import base64
from dataclasses import replace
import json
import time
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select

from app.db import SessionLocal
from app.main import app
from app import email_delivery
from app.email_settings import EmailSettings
from app.models import User, now
from app.reporting_models import ManagementReport, ReportAcknowledgment, ReportDelivery, ReportEvent
from app.reporting_jobs import consume_ses_events, record_receipt

WEBHOOK = '/api/v1/reporting/webhooks/sendgrid'
TOPIC = 'arn:aws:sns:us-east-1:123456789012:actionloop-events'
QUEUE = 'https://sqs.us-east-1.amazonaws.com/123456789012/actionloop-events'


@pytest.fixture(autouse=True)
def receipt_isolation(database, monkeypatch):
    monkeypatch.setenv('EMAIL_PROVIDER', 'console')
    monkeypatch.setenv('EMAIL_LIVE_ENABLED', 'false')
    monkeypatch.setenv('EMAIL_WORKER_ENABLED', 'false')
    with SessionLocal() as db:
        original = set(db.scalars(select(ManagementReport.id)))
    yield
    with SessionLocal() as db:
        new_ids = list(db.scalars(select(ManagementReport.id).where(ManagementReport.id.not_in(original))))
        for cls in (ReportAcknowledgment, ReportEvent, ReportDelivery):
            db.execute(delete(cls).where(cls.report_id.in_(new_ids)))
        db.execute(delete(ManagementReport).where(ManagementReport.id.in_(new_ids)))
        db.commit()


def delivery_fixture(provider='sendgrid', status='accepted', *, attempts=1, provider_message_id='provider-opaque-1'):
    with SessionLocal() as db:
        recipient = db.get(User, 'usr_manager')
        report = ManagementReport(org_id='org_demo', kind='insight', subject='Receipt test only', period='2026-Q3',
            context={'period': '2026-Q3', 'team_ids': ['org_demo_t000']}, team_ids=['org_demo_t000'],
            recipient_ids=[recipient.id], recipient_addresses={recipient.id: recipient.email},
            author_id='usr_analyst', reviewer_id='usr_approver', status='queued', version=1,
            snapshot={}, snapshot_hash='0' * 64, approved_hash='0' * 64, idempotency_key=str(uuid4()), request_hash='0' * 64)
        db.add(report);db.flush()
        delivery = ReportDelivery(org_id='org_demo', report_id=report.id, recipient_id=recipient.id,
            recipient_email=recipient.email, provider=provider, status=status, attempts=attempts,
            provider_message_id=provider_message_id, next_attempt_at=now())
        db.add(delivery);db.commit()
        return {'id': delivery.id, 'report_id': report.id, 'email': recipient.email, 'provider_message_id': provider_message_id}


def state(item):
    with SessionLocal() as db:
        delivery = db.get(ReportDelivery, item['id'])
        return {'status': delivery.status, 'delivered_at': delivery.delivered_at,
            'events': db.scalar(select(func.count()).select_from(ReportEvent).where(ReportEvent.delivery_id == item['id'])),
            'acknowledgments': db.scalar(select(func.count()).select_from(ReportAcknowledgment).where(ReportAcknowledgment.report_id == item['report_id']))}


def test_receipt_deduplicates_and_does_not_acknowledge():
    item = delivery_fixture()
    eid = 'local-event-' + str(uuid4())
    assert record_receipt('sendgrid', item['id'], 'delivered', eid, 'provider-opaque-1.recvd-1', item['email'])
    assert record_receipt('sendgrid', item['id'], 'delivered', eid, 'provider-opaque-1.recvd-1', item['email'])
    value = state(item)
    assert value['status'] == 'delivered' and value['delivered_at']
    assert value['events'] == 1 and value['acknowledgments'] == 0


def test_unknown_delivery_wrong_provider_and_wrong_recipient_are_ignored():
    item = delivery_fixture()
    assert not record_receipt('sendgrid', 'missing-delivery', 'delivered', str(uuid4()), recipient=item['email'])
    assert not record_receipt('ses', item['id'], 'delivered', str(uuid4()), recipient=item['email'])
    assert not record_receipt('sendgrid', item['id'], 'delivered', str(uuid4()), recipient='other@company.example')
    assert state(item)['status'] == 'accepted' and state(item)['events'] == 0


@pytest.mark.parametrize('status,attempts', [('simulated', 1), ('cancelled', 1), ('queued', 0)])
def test_non_sent_delivery_cannot_be_promoted(status, attempts):
    item = delivery_fixture(status=status, attempts=attempts)
    assert not record_receipt('sendgrid', item['id'], 'delivered', str(uuid4()), recipient=item['email'])
    assert state(item)['status'] == status and state(item)['events'] == 0


@pytest.mark.parametrize('event', ['open', 'opened', 'click', 'clicked'])
def test_email_engagement_events_cannot_record_manager_acknowledgment(event):
    item = delivery_fixture()
    assert not record_receipt('sendgrid', item['id'], event, str(uuid4()), recipient=item['email'])
    assert state(item)['status'] == 'accepted' and state(item)['acknowledgments'] == 0


def test_out_of_order_delivery_does_not_erase_bounce_or_complaint():
    item = delivery_fixture()
    assert record_receipt('sendgrid', item['id'], 'bounced', str(uuid4()), item['provider_message_id'], item['email'])
    assert record_receipt('sendgrid', item['id'], 'delivered', str(uuid4()), item['provider_message_id'], item['email'])
    assert state(item)['status'] == 'bounced'
    assert record_receipt('sendgrid', item['id'], 'complained', str(uuid4()), item['provider_message_id'], item['email'])
    assert record_receipt('sendgrid', item['id'], 'dropped', str(uuid4()), item['provider_message_id'], item['email'])
    assert record_receipt('sendgrid', item['id'], 'delivered', str(uuid4()), item['provider_message_id'], item['email'])
    assert state(item)['status'] == 'complained'


def test_ses_mismatched_provider_message_id_is_rejected():
    item = delivery_fixture('ses')
    assert not record_receipt('ses', item['id'], 'delivered', str(uuid4()), 'wrong-provider-id', item['email'])
    assert state(item)['status'] == 'accepted'


def test_sendgrid_wrong_message_cannot_reuse_an_existing_delivery_tag():
    item = delivery_fixture('sendgrid')
    assert not record_receipt('sendgrid', item['id'], 'delivered', str(uuid4()), 'other-message.recvd-1', item['email'])
    assert state(item)['status'] == 'accepted' and state(item)['events'] == 0


@pytest.fixture
def signer(monkeypatch):
    pytest.importorskip('cryptography')
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import hashes, serialization
    key = ec.generate_private_key(ec.SECP256R1())
    public = base64.b64encode(key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    monkeypatch.setenv('EMAIL_SENDGRID_WEBHOOK_PUBLIC_KEY', public)
    def sign(payload, timestamp=None):
        timestamp = timestamp or str(int(time.time()))
        raw = json.dumps(payload, separators=(',', ':')).encode()
        signature = base64.b64encode(key.sign(timestamp.encode() + raw, ec.ECDSA(hashes.SHA256()))).decode()
        return raw, {'Content-Type': 'application/json', 'X-Twilio-Email-Event-Webhook-Signature': signature,
            'X-Twilio-Email-Event-Webhook-Timestamp': timestamp}
    return sign


def sendgrid_event(item, event='delivered', **overrides):
    result = {'event': event, 'sg_event_id': str(uuid4()), 'sg_message_id': item['provider_message_id'] + '.recvd-1',
        'email': item['email'], 'actionloop_delivery_id': item['id'], 'actionloop_report_id': item['report_id'],
        'timestamp': int(time.time())}
    result.update(overrides)
    return result


def test_signed_sendgrid_endpoint_accepts_exact_bytes_and_replay_is_idempotent(signer):
    item = delivery_fixture()
    raw, headers = signer([sendgrid_event(item)])
    with TestClient(app) as client:
        first = client.post(WEBHOOK, content=raw, headers=headers)
        assert first.status_code == 200, first.text
        replay = client.post(WEBHOOK, content=raw, headers=headers)
        assert replay.status_code == 200, replay.text
    assert state(item)['status'] == 'delivered'
    assert state(item)['events'] == 1 and state(item)['acknowledgments'] == 0


def test_sendgrid_rejects_unsigned_tampered_and_stale_payload(signer):
    item = delivery_fixture()
    payload = [sendgrid_event(item)]
    raw, headers = signer(payload)
    old, old_headers = signer(payload, str(int(time.time()) - 1000))
    with TestClient(app) as client:
        assert client.post(WEBHOOK, json=payload).status_code in (400, 401, 403)
        assert client.post(WEBHOOK, content=raw + b' ', headers=headers).status_code in (400, 401, 403)
        assert client.post(WEBHOOK, content=old, headers=old_headers).status_code in (400, 401, 403)
    assert state(item)['status'] == 'accepted' and state(item)['events'] == 0


def test_validly_signed_unrelated_or_engagement_events_do_not_change_records(signer):
    item = delivery_fixture()
    payload = [sendgrid_event(item, actionloop_delivery_id='unknown'),
        sendgrid_event(item, email='wrong@company.example'), sendgrid_event(item, event='open'), sendgrid_event(item, event='click')]
    raw, headers = signer(payload)
    with TestClient(app) as client:
        response = client.post(WEBHOOK, content=raw, headers=headers)
        assert response.status_code == 200, response.text
    assert state(item)['status'] == 'accepted' and state(item)['events'] == 0
    assert state(item)['acknowledgments'] == 0


def test_signed_malformed_event_is_skipped_without_blocking_valid_entry(signer):
    item = delivery_fixture()
    raw, headers = signer([sendgrid_event(item, event=['invalid-shape']), sendgrid_event(item)])
    with TestClient(app) as client:
        response = client.post(WEBHOOK, content=raw, headers=headers)
        assert response.status_code == 200, response.text
    assert state(item)['status'] == 'delivered' and state(item)['events'] == 1


def ses_event(item, **overrides):
    payload = {'eventType': 'Delivery', 'mail': {'messageId': item['provider_message_id'], 'destination': [item['email']],
        'tags': {'actionloop_delivery_id': [item['id']], 'actionloop_report_id': [item['report_id']]}}}
    payload.update(overrides)
    return payload


def fake_queue(monkeypatch, payloads):
    deleted = []
    class QueueClient:
        def receive_message(self, **kwargs):
            assert kwargs['QueueUrl'] == QUEUE and kwargs['MaxNumberOfMessages'] <= 10
            return {'Messages': [{'Body': json.dumps(payload), 'ReceiptHandle': f'handle-{index}'} for index, payload in enumerate(payloads)]}
        def delete_message(self, **kwargs):deleted.append(kwargs['ReceiptHandle'])
        def close(self):pass
    monkeypatch.setattr(email_delivery, 'build_aws_client', lambda service, settings: QueueClient())
    return deleted


def queue_settings():
    return EmailSettings(provider='ses', live_enabled=True, ses_event_queue_url=QUEUE, ses_event_topic_arn=TOPIC,
        from_email='reports@corp.example.org', allowed_recipient_domains=('actionloop.local',), environment='test', worker_enabled=False)


def test_ses_sqs_trusted_envelope_records_then_deletes(monkeypatch):
    item = delivery_fixture('ses')
    wrapper = {'Type': 'Notification', 'TopicArn': TOPIC, 'Message': json.dumps(ses_event(item))}
    deleted = fake_queue(monkeypatch, [wrapper])
    assert consume_ses_events(queue_settings()) == 1
    assert deleted == ['handle-0'] and state(item)['status'] == 'delivered'
    assert state(item)['acknowledgments'] == 0


def test_ses_wrong_topic_unknown_id_wrong_message_and_wrong_recipient_remain_in_queue(monkeypatch):
    item = delivery_fixture('ses')
    wrong_topic = {'Type': 'Notification', 'TopicArn': TOPIC + '-other', 'Message': json.dumps(ses_event(item))}
    wrong_id = ses_event(item);wrong_id['mail']['tags']['actionloop_delivery_id'] = ['unknown']
    wrong_message = ses_event(item);wrong_message['mail']['messageId'] = 'incorrect'
    wrong_recipient = ses_event(item);wrong_recipient['mail']['destination'] = ['wrong@company.example']
    deleted = fake_queue(monkeypatch, [wrong_topic, wrong_id, wrong_message, wrong_recipient])
    assert consume_ses_events(queue_settings()) == 0
    assert deleted == [] and state(item)['status'] == 'accepted'


def test_ses_malformed_item_does_not_abort_later_valid_receipt(monkeypatch):
    item = delivery_fixture('ses')
    deleted = fake_queue(monkeypatch, [['wrong-top-level-shape'], {'mail': []}, ses_event(item)])
    assert consume_ses_events(queue_settings()) == 1
    assert deleted == ['handle-2'] and state(item)['status'] == 'delivered'


def test_ses_event_requires_provider_message_id(monkeypatch):
    item = delivery_fixture('ses')
    payload = ses_event(item);del payload['mail']['messageId']
    deleted = fake_queue(monkeypatch, [payload])
    assert consume_ses_events(queue_settings()) == 0
    assert deleted == [] and state(item)['status'] == 'accepted'


def test_disabled_live_mode_never_polls_external_queue(monkeypatch):
    monkeypatch.setattr(email_delivery, 'build_aws_client', lambda *args, **kwargs: pytest.fail('No remote queue access permitted'))
    assert consume_ses_events(replace(queue_settings(), live_enabled=False)) == 0
