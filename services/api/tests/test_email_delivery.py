"""Provider boundary tests: all transports are replaced, no emails are sent."""
from dataclasses import replace
import base64
import json
import smtplib
import ssl
import time
import types

import httpx
import pytest

from app import email_delivery as delivery
from app.email_settings import EmailConfigurationError, EmailSettings, load_email_settings, mailbox, public_email_status


@pytest.fixture
def settings():
    return EmailSettings(provider='sendgrid', live_enabled=True, from_email='reports@corp.example.org',
        reply_to='hr@corp.example.org', allowed_recipient_domains=('corp.example.org',),
        sendgrid_api_key='secret-key-not-for-output', environment='test')


@pytest.fixture
def message():
    return delivery.EmailMessage('delivery-opaque-1', 'manager@corp.example.org', 'Team action review',
        'A scoped management report is ready. Sign in to review.', '<p>A scoped management report is ready.</p>', 'report-opaque-1')


def test_separate_file_process_override_and_secret_file(tmp_path):
    secret = tmp_path / 'key.txt'; secret.write_text('actual-private-key\n')
    file = tmp_path / 'email.env'
    file.write_text('EMAIL_PROVIDER=sendgrid\nEMAIL_SENDGRID_API_KEY_FILE=key.txt\nEMAIL_FROM_NAME=${DO_NOT_INTERPOLATE}\n')
    config = load_email_settings(file, environ={})
    assert config.sendgrid_api_key == 'actual-private-key'
    assert config.from_name == '${DO_NOT_INTERPOLATE}'
    assert not config.live_enabled
    assert 'actual-private-key' not in repr(config)
    assert 'actual-private-key' not in json.dumps(public_email_status(config))
    overridden = load_email_settings(file, environ={'EMAIL_PROVIDER': 'console', 'EMAIL_SENDGRID_API_KEY': 'different-key'})
    assert overridden.provider == 'console' and overridden.sendgrid_api_key == 'different-key'


def test_missing_configuration_defaults_to_preview(tmp_path):
    config = load_email_settings(tmp_path / 'absent.env', environ={})
    assert config.provider == 'console' and not config.live_enabled and config.worker_enabled
    status = public_email_status(config)
    assert status['mode'] == 'preview' and status['simulation_only']
    assert status['providers']['sendgrid']['ready'] is False


@pytest.mark.parametrize('bad', ['a@example.org\r\nBcc: attacker@example.org', 'Name <a@example.org>',
    'a@example.org,b@example.org', 'a@evil.com@corp.example.org', 'a@corp.example.org.evil.net\n', '..a@example.org'])
def test_single_mailbox_prevents_header_injection_and_lists(bad):
    with pytest.raises(EmailConfigurationError):
        mailbox(bad)


def test_live_configuration_is_fail_closed(settings):
    with pytest.raises(EmailConfigurationError):
        replace(settings, allowed_recipient_domains=('*.example.org',)).validate()
    with pytest.raises(EmailConfigurationError):
        replace(settings, environment='production', app_base_url='http://localhost:8080').validate()
    with pytest.raises(EmailConfigurationError):
        replace(settings, app_base_url='https://app.example.org/path?token=secret').validate()
    with pytest.raises(EmailConfigurationError):
        replace(settings, smtp_security='none', smtp_host='mail.example.org', smtp_allow_local_plaintext=True).validate()
    with pytest.raises(EmailConfigurationError):
        replace(settings, ses_event_queue_url='http://169.254.169.254/latest/meta-data/').validate()
    with pytest.raises(EmailConfigurationError):
        replace(settings, sendgrid_api_key='secret\r\ninjected').validate()
    replace(settings, smtp_security='none', smtp_host='127.0.0.1', smtp_allow_local_plaintext=True).validate()


def test_console_and_disabled_never_open_transport(monkeypatch, settings, message):
    monkeypatch.setattr(delivery.httpx, 'Client', lambda **kw: pytest.fail('No network is allowed'))
    result = delivery.send_email(message, replace(settings, provider='console', live_enabled=False))
    assert result.status == 'simulated' and not result.retryable
    assert delivery.send_email(message, replace(settings, provider='disabled')).code == 'email_disabled'
    assert delivery.send_email(message, replace(settings, provider='disabled'), provider='sendgrid').code == 'email_disabled'
    assert delivery.send_email(message, replace(settings, live_enabled=False)).code == 'live_email_not_enabled'


def _http(monkeypatch, status=202, exception=None):
    recorded = {}
    class Client:
        def __init__(self, **kwargs):
            assert kwargs['follow_redirects'] is False and kwargs['trust_env'] is False
        def __enter__(self):return self
        def __exit__(self, *args):pass
        def post(self, url, headers, json):
            recorded.update(url=url, headers=headers, payload=json)
            if exception:raise exception
            return httpx.Response(status, headers={'X-Message-Id': 'opaque-provider-id'}, request=httpx.Request('POST', url))
    monkeypatch.setattr(delivery.httpx, 'Client', Client)
    return recorded


def test_sendgrid_contract_minimized_and_acceptance_not_delivery(monkeypatch, settings, message):
    recorded = _http(monkeypatch)
    result = delivery.send_email(message, settings)
    assert result.status == 'accepted' and result.provider_message_id == 'opaque-provider-id'
    assert result.status != 'delivered' and not result.retryable
    payload = recorded['payload']
    assert recorded['url'] == 'https://api.sendgrid.com/v3/mail/send'
    assert payload['personalizations'][0]['custom_args'] == {'actionloop_delivery_id': message.id, 'actionloop_report_id': message.report_id}
    assert payload['tracking_settings']['open_tracking']['enable'] is False
    assert payload['tracking_settings']['click_tracking']['enable'] is False
    assert payload['reply_to']['email'] == settings.reply_to


@pytest.mark.parametrize('status,expected,retryable', [(429, 'failed', True), (400, 'failed', False),
    (401, 'failed', False), (302, 'failed', False), (500, 'unknown', False), (503, 'unknown', False), (408, 'unknown', False)])
def test_sendgrid_retries_only_definitive_safe_failures(monkeypatch, settings, message, status, expected, retryable):
    _http(monkeypatch, status)
    result = delivery.send_email(message, settings)
    assert result.status == expected and result.retryable == retryable


@pytest.mark.parametrize('exception,expected,retryable', [(httpx.ConnectTimeout('before connection'), 'failed', True),
    (httpx.ReadTimeout('possibly accepted'), 'unknown', False), (httpx.WriteError('possibly transmitted'), 'unknown', False)])
def test_ambiguous_sendgrid_timeouts_never_auto_retry(monkeypatch, settings, message, exception, expected, retryable):
    _http(monkeypatch, exception=exception)
    result = delivery.send_email(message, settings)
    assert result.status == expected and result.retryable == retryable


def test_domain_allowlist_and_header_validation_before_provider(monkeypatch, settings, message):
    monkeypatch.setattr(delivery.httpx, 'Client', lambda **kw: pytest.fail('No network is allowed'))
    assert delivery.send_email(replace(message, to='manager@corp.example.org.evil.net'), settings).code == 'recipient_domain_not_allowed'
    assert delivery.send_email(replace(message, subject='Review\r\nBcc: attacker@example.org'), settings).status == 'failed'
    assert delivery.send_email(replace(message, id='id\nattack'), settings).status == 'failed'


def _smtp(monkeypatch, *, send_error=None, connect_error=None, close_error=False):
    recorded = {'calls': []}
    class SMTP:
        def __init__(self, *args, **kwargs):
            if connect_error:raise connect_error
            recorded['calls'].append('connect')
        def ehlo(self):recorded['calls'].append('ehlo')
        def starttls(self, *, context):
            assert isinstance(context, ssl.SSLContext)
            assert context.check_hostname
            recorded['calls'].append('tls')
        def login(self, user, password):recorded['calls'].append('login')
        def send_message(self, envelope, *, from_addr, to_addrs):
            recorded.update(envelope=envelope, from_addr=from_addr, to_addrs=to_addrs)
            recorded['calls'].append('send')
            if send_error:raise send_error
            return {}
        def close(self):
            if close_error:raise OSError('relay quit failure')
    monkeypatch.setattr(delivery.smtplib, 'SMTP', SMTP)
    monkeypatch.setattr(delivery.smtplib, 'SMTP_SSL', SMTP)
    return recorded


def test_company_smtp_requires_tls_and_honest_receipt(monkeypatch, settings, message):
    recorded = _smtp(monkeypatch, close_error=True)
    config = replace(settings, provider='smtp', smtp_host='mail.corp.example.org', smtp_username='relay-user', smtp_password='private-password')
    result = delivery.send_email(message, config)
    assert result.status == 'accepted' and result.code == 'relay_accepted_delivery_unconfirmed'
    assert recorded['calls'] == ['connect', 'ehlo', 'tls', 'ehlo', 'login', 'send']
    assert recorded['to_addrs'] == [message.to]
    assert recorded['envelope'].get_content_type() == 'multipart/alternative'


def test_smtp_timeout_before_and_after_data_differ(monkeypatch, settings, message):
    config = replace(settings, provider='smtp', smtp_host='mail.corp.example.org')
    _smtp(monkeypatch, connect_error=TimeoutError('not connected'))
    assert delivery.send_email(message, config).retryable
    _smtp(monkeypatch, send_error=TimeoutError('DATA may have been accepted'))
    result = delivery.send_email(message, config)
    assert result.status == 'unknown' and not result.retryable


def test_ses_payload_acceptance_and_no_sdk_retry(monkeypatch, settings, message):
    boto3 = pytest.importorskip('boto3')
    recorded = {}
    class Client:
        def send_email(self, **kwargs):
            recorded['params'] = kwargs
            return {'MessageId': 'ses-provider-id'}
        def close(self):pass
    def factory(service, **kwargs):
        assert service == 'sesv2'
        assert kwargs['config'].retries['total_max_attempts'] == 1
        assert 'aws_access_key_id' not in kwargs  # IAM/default chain preferred.
        return Client()
    monkeypatch.setattr(boto3, 'client', factory)
    result = delivery.send_email(message, replace(settings, provider='ses', ses_configuration_set='actionloop-reports'))
    assert result.status == 'accepted' and result.provider_message_id == 'ses-provider-id'
    assert recorded['params']['Destination']['ToAddresses'] == [message.to]
    assert recorded['params']['EmailTags'][0]['Value'] == message.id
    assert recorded['params']['ConfigurationSetName'] == 'actionloop-reports'


@pytest.mark.parametrize('code,http_status,expected,retryable', [('TooManyRequestsException', 429, 'failed', True),
    ('MessageRejected', 400, 'failed', False), ('InternalServiceErrorException', 500, 'unknown', False)])
def test_ses_failures_are_classified_without_leaking_payload(monkeypatch, settings, message, code, http_status, expected, retryable):
    exceptions = pytest.importorskip('botocore.exceptions')
    class Client:
        def send_email(self, **kwargs):
            raise exceptions.ClientError({'Error': {'Code': code, 'Message': 'PRIVATE PROVIDER BODY'},
                'ResponseMetadata': {'HTTPStatusCode': http_status}}, 'SendEmail')
        def close(self):pass
    monkeypatch.setattr(delivery, '_ses_client', lambda _: Client())
    result = delivery.send_email(message, replace(settings, provider='ses'))
    assert result.status == expected and result.retryable == retryable
    assert 'PRIVATE PROVIDER BODY' not in repr(result)


def test_signed_sendgrid_event_checks_original_bytes_and_freshness(settings):
    pytest.importorskip('cryptography')
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.hazmat.primitives import hashes, serialization
    key = ec.generate_private_key(ec.SECP256R1())
    pub = base64.b64encode(key.public_key().public_bytes(serialization.Encoding.DER, serialization.PublicFormat.SubjectPublicKeyInfo)).decode()
    config = replace(settings, sendgrid_webhook_public_key=pub)
    timestamp = str(int(time.time()))
    raw = b'[{"event":"delivered","sg_event_id":"opaque-event"}]'
    signature = base64.b64encode(key.sign(timestamp.encode() + raw, ec.ECDSA(hashes.SHA256()))).decode()
    assert delivery.verify_sendgrid_webhook(raw, signature, timestamp, config)
    assert not delivery.verify_sendgrid_webhook(raw + b' ', signature, timestamp, config)
    assert not delivery.verify_sendgrid_webhook(raw, signature, timestamp, config, now=int(timestamp) + 901)
    assert not delivery.verify_sendgrid_webhook(raw, signature, timestamp, config, now=int(timestamp) - 61)
    assert not delivery.verify_sendgrid_webhook(raw, signature, timestamp, replace(config, sendgrid_webhook_public_key=''))
