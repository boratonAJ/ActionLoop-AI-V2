"""Minimized one-recipient email adapters with honest, duplicate-safe receipts.

No adapter logs body, destination, credentials or provider error payloads.
Accepted means provider/relay acceptance only, never delivery or human action.
After ambiguous timeouts, status is unknown: do not retry or fail over blindly.
"""
from __future__ import annotations

import base64
import hashlib
import re
import smtplib
import ssl
import time
from dataclasses import dataclass
from email.message import EmailMessage as MIMEMessage
from email.utils import formataddr, formatdate

import httpx

from .email_settings import EmailConfigurationError, EmailSettings, LIVE_PROVIDERS, _header, load_email_settings, mailbox


@dataclass(frozen=True)
class EmailMessage:
    id: str
    to: str
    subject: str
    text: str
    html: str
    report_id: str = ''


@dataclass(frozen=True)
class DeliveryResult:
    status: str
    provider: str
    provider_message_id: str = ''
    retryable: bool = False
    code: str = ''


def _receipt(status: str, provider: str, code: str, *, retryable: bool = False, message_id: str = '') -> DeliveryResult:
    # Provider IDs are bounded and never interpreted as URLs or instructions.
    safe_id = message_id if re.fullmatch(r'[A-Za-z0-9_.:@+\-/=]{1,250}', message_id or '') else ''
    return DeliveryResult(status, provider, safe_id, retryable, code)


def _validate_message(message: EmailMessage) -> None:
    mailbox(message.to, 'recipient')
    _header(message.subject, 'subject', 300)
    if not message.subject.strip():
        raise EmailConfigurationError('Email subject must not be empty.')
    for name, identifier in [('delivery id', message.id), ('report id', message.report_id)]:
        if (name == 'delivery id' or identifier) and not re.fullmatch(r'[A-Za-z0-9_-]{1,100}', identifier):
            raise EmailConfigurationError(f'Invalid {name}.')
    if not isinstance(message.text, str) or not isinstance(message.html, str) or not message.text.strip():
        raise EmailConfigurationError('Email must contain a plain-text body.')
    if len(message.text.encode('utf-8')) + len(message.html.encode('utf-8')) > 1_000_000:
        raise EmailConfigurationError('Email content exceeds the maximum size.')


def send_email(message: EmailMessage, settings: EmailSettings | None = None, provider: str | None = None) -> DeliveryResult:
    """One attempt only. Root workflow owns permissions, approval and durable queue.

An explicit provider argument is a human-selected alternative, not automatic
fallback. The caller must not use it after unknown acceptance without review.
"""
    selected = provider or (settings.provider if settings else 'unconfigured')
    try:
        settings = settings or load_email_settings()
        settings.validate()
        selected = provider or settings.provider
        _validate_message(message)
        if settings.provider == 'disabled':
            # Global kill switch also covers queued deliveries with a stored
            # provider and explicitly selected alternatives.
            return _receipt('failed', 'disabled', 'email_disabled')
        if selected == 'console':
            # Persist the receipt and preview in the application, never stdout.
            return _receipt('simulated', 'console', 'preview_only_no_email_sent')
        if selected == 'disabled':
            return _receipt('failed', 'disabled', 'email_disabled')
        if selected not in LIVE_PROVIDERS:
            return _receipt('failed', 'invalid', 'invalid_provider')
        if not settings.live_enabled:
            return _receipt('failed', selected, 'live_email_not_enabled')
        if not settings.provider_ready(selected):
            return _receipt('failed', selected, 'provider_not_configured')
        if not settings.permits_recipient(message.to):
            return _receipt('failed', selected, 'recipient_domain_not_allowed')
    except EmailConfigurationError:
        return _receipt('failed', selected if selected in LIVE_PROVIDERS else 'unconfigured', 'invalid_email_configuration_or_message')
    return {'sendgrid': _sendgrid, 'ses': _ses, 'smtp': _smtp}[selected](message, settings)


def _sendgrid(message: EmailMessage, settings: EmailSettings) -> DeliveryResult:
    metadata = {'actionloop_delivery_id': message.id}
    if message.report_id:
        metadata['actionloop_report_id'] = message.report_id
    payload = {
        'personalizations': [{'to': [{'email': message.to}], 'custom_args': metadata}],
        'from': {'email': settings.from_email, 'name': settings.from_name},
        'subject': message.subject,
        'content': [{'type': 'text/plain', 'value': message.text}, {'type': 'text/html', 'value': message.html}],
        'tracking_settings': {'click_tracking': {'enable': False, 'enable_text': False}, 'open_tracking': {'enable': False}},
    }
    if settings.reply_to:
        payload['reply_to'] = {'email': settings.reply_to}
    try:
        with httpx.Client(timeout=settings.timeout_seconds, follow_redirects=False, trust_env=False) as client:
            response = client.post('https://api.sendgrid.com/v3/mail/send',
                headers={'Authorization': 'Bearer ' + settings.sendgrid_api_key, 'Content-Type': 'application/json'}, json=payload)
        if response.status_code == 202:
            return _receipt('accepted', 'sendgrid', 'provider_accepted', message_id=response.headers.get('X-Message-Id', ''))
        if response.status_code == 429:
            return _receipt('failed', 'sendgrid', 'rate_limited', retryable=True)
        if response.status_code == 408 or response.status_code >= 500:
            return _receipt('unknown', 'sendgrid', 'provider_acceptance_unknown')
        if 400 <= response.status_code < 500:
            return _receipt('failed', 'sendgrid', 'provider_rejected')
        if 300 <= response.status_code < 400:
            return _receipt('failed', 'sendgrid', 'provider_redirect_rejected')
        return _receipt('unknown', 'sendgrid', 'unexpected_provider_response')
    except (httpx.ConnectTimeout, httpx.ConnectError, httpx.PoolTimeout):
        return _receipt('failed', 'sendgrid', 'connection_not_established', retryable=True)
    except httpx.HTTPError:
        return _receipt('unknown', 'sendgrid', 'provider_acceptance_unknown')


def build_aws_client(service: str, settings: EmailSettings):
    """IAM/default SDK credentials are preferred; API retries explicitly off."""
    import boto3
    from botocore.config import Config
    if service not in {'sesv2', 'sqs'}:
        raise EmailConfigurationError('Only SES and SQS clients are available through the email adapter.')
    kwargs = {'region_name': settings.aws_region, 'config': Config(
        connect_timeout=settings.timeout_seconds, read_timeout=settings.timeout_seconds,
        retries={'total_max_attempts': 1, 'mode': 'standard'})}
    if settings.aws_access_key_id:
        kwargs.update(aws_access_key_id=settings.aws_access_key_id, aws_secret_access_key=settings.aws_secret_access_key)
        if settings.aws_session_token:
            kwargs['aws_session_token'] = settings.aws_session_token
    return boto3.client(service, **kwargs)


def _ses_client(settings: EmailSettings):
    return build_aws_client('sesv2', settings)


def _ses(message: EmailMessage, settings: EmailSettings) -> DeliveryResult:
    # Dependency imports are lazy: console, SendGrid and SMTP need no AWS SDK.
    try:
        from botocore.exceptions import (BotoCoreError, ClientError, ConnectTimeoutError,
            EndpointConnectionError, NoCredentialsError, PartialCredentialsError, ParamValidationError)
    except ImportError:
        return _receipt('failed', 'ses', 'ses_sdk_not_installed')
    params = {
        'FromEmailAddress': formataddr((settings.from_name, settings.from_email)),
        'Destination': {'ToAddresses': [message.to]},
        'Content': {'Simple': {'Subject': {'Data': message.subject, 'Charset': 'UTF-8'},
            'Body': {'Text': {'Data': message.text, 'Charset': 'UTF-8'}, 'Html': {'Data': message.html, 'Charset': 'UTF-8'}}}},
        'EmailTags': [{'Name': 'actionloop_delivery_id', 'Value': message.id}],
    }
    if message.report_id:
        params['EmailTags'].append({'Name': 'actionloop_report_id', 'Value': message.report_id})
    if settings.reply_to:
        params['ReplyToAddresses'] = [settings.reply_to]
    if settings.ses_configuration_set:
        params['ConfigurationSetName'] = settings.ses_configuration_set
    client = None
    try:
        client = _ses_client(settings)
        result = client.send_email(**params)
        if not result.get('MessageId'):
            return _receipt('unknown', 'ses', 'missing_acceptance_receipt')
        return _receipt('accepted', 'ses', 'provider_accepted', message_id=result['MessageId'])
    except (NoCredentialsError, PartialCredentialsError, ParamValidationError):
        return _receipt('failed', 'ses', 'ses_credentials_or_parameters_invalid')
    except (ConnectTimeoutError, EndpointConnectionError):
        return _receipt('failed', 'ses', 'connection_not_established', retryable=True)
    except ClientError as exc:
        code = exc.response.get('Error', {}).get('Code', '')
        if code in {'TooManyRequestsException', 'ThrottlingException', 'Throttling', 'LimitExceededException'}:
            return _receipt('failed', 'ses', 'rate_limited', retryable=True)
        status = exc.response.get('ResponseMetadata', {}).get('HTTPStatusCode', 0)
        if status >= 500 or code in {'InternalServiceErrorException', 'InternalFailure', 'ServiceUnavailable'}:
            return _receipt('unknown', 'ses', 'provider_acceptance_unknown')
        return _receipt('failed', 'ses', 'provider_rejected')
    except BotoCoreError:
        return _receipt('unknown', 'ses', 'provider_acceptance_unknown')
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass  # A close failure after acceptance must not trigger a resend.


def _smtp(message: EmailMessage, settings: EmailSettings) -> DeliveryResult:
    envelope = MIMEMessage()
    envelope['From'] = formataddr((settings.from_name, settings.from_email))
    envelope['To'] = message.to
    envelope['Subject'] = message.subject
    envelope['Date'] = formatdate(localtime=False, usegmt=True)
    # A stable correlation header is useful, but SMTP does not guarantee dedup.
    message_id = hashlib.sha256(message.id.encode()).hexdigest() + '@' + settings.from_email.rsplit('@', 1)[1]
    envelope['Message-ID'] = '<' + message_id + '>'
    if settings.reply_to:
        envelope['Reply-To'] = settings.reply_to
    envelope.set_content(message.text)
    envelope.add_alternative(message.html, subtype='html')
    client = None
    transmission_started = False
    try:
        context = ssl.create_default_context()
        if settings.smtp_security == 'ssl':
            client = smtplib.SMTP_SSL(settings.smtp_host, settings.smtp_port, timeout=settings.timeout_seconds, context=context)
        else:
            client = smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=settings.timeout_seconds)
            client.ehlo()
            if settings.smtp_security == 'starttls':
                client.starttls(context=context)
                client.ehlo()
        if settings.smtp_username:
            client.login(settings.smtp_username, settings.smtp_password)
        transmission_started = True
        refused = client.send_message(envelope, from_addr=settings.from_email, to_addrs=[message.to])
        if refused:
            code = next(iter(refused.values()))[0]
            return _receipt('failed', 'smtp', 'recipient_rejected', retryable=400 <= int(code) < 500)
        return _receipt('accepted', 'smtp', 'relay_accepted_delivery_unconfirmed', message_id=message_id)
    except smtplib.SMTPRecipientsRefused as exc:
        codes = [int(v[0]) for v in exc.recipients.values()]
        return _receipt('failed', 'smtp', 'recipient_rejected', retryable=bool(codes) and all(400 <= c < 500 for c in codes))
    except (smtplib.SMTPAuthenticationError, smtplib.SMTPNotSupportedError, ssl.SSLError):
        return _receipt('failed', 'smtp', 'smtp_authentication_or_tls_failed')
    except smtplib.SMTPResponseException as exc:
        return _receipt('failed', 'smtp', 'smtp_rejected', retryable=400 <= exc.smtp_code < 500)
    except (smtplib.SMTPException, OSError):
        if transmission_started:
            return _receipt('unknown', 'smtp', 'relay_acceptance_unknown')
        return _receipt('failed', 'smtp', 'connection_not_established', retryable=True)
    finally:
        if client is not None:
            try:
                client.close()
            except Exception:
                pass


def verify_sendgrid_webhook(raw: bytes, signature: str, timestamp: str,
        settings: EmailSettings | None = None, *, now: float | None = None) -> bool:
    """Verify signed raw bytes and freshness; caller persists event-ID dedup.

No key retrieval, URL dereferencing or network call is performed. A signed
webhook proves a provider event, not that a person read or acted on a report.
"""
    try:
        settings = settings or load_email_settings()
        if not settings.sendgrid_webhook_public_key or not isinstance(raw, bytes) or len(raw) > 1_000_000:
            return False
        if not re.fullmatch(r'\d{10,12}', timestamp) or len(signature) > 512:
            return False
        age = (time.time() if now is None else now) - int(timestamp)
        if age > settings.webhook_max_age_seconds or age < -60:
            return False
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import ec
        key_bytes = settings.sendgrid_webhook_public_key.encode('ascii')
        public_key = serialization.load_pem_public_key(key_bytes) if b'BEGIN PUBLIC KEY' in key_bytes else serialization.load_der_public_key(base64.b64decode(key_bytes, validate=True))
        if not isinstance(public_key, ec.EllipticCurvePublicKey) or not isinstance(public_key.curve, ec.SECP256R1):
            return False
        public_key.verify(base64.b64decode(signature, validate=True), timestamp.encode('ascii') + raw, ec.ECDSA(hashes.SHA256()))
        return True
    except (ValueError, TypeError, UnicodeError, ImportError, EmailConfigurationError):
        return False
    except Exception:
        # cryptography InvalidSignature is intentionally imported lazily.
        return False
