"""Server-only mail configuration, independent of application/AI credentials.

The file is parsed without interpolation and never copied into os.environ.
Process environment takes precedence. No credentials are exposed by status().
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Mapping
from urllib.parse import urlsplit

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[3]
PROVIDERS = frozenset({'disabled', 'console', 'sendgrid', 'ses', 'smtp'})
LIVE_PROVIDERS = frozenset({'sendgrid', 'ses', 'smtp'})
_DOMAIN = re.compile(r'(?=.{1,253}\Z)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z][a-z0-9-]{1,62}\Z')
_LOCAL = re.compile(r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]{1,64}\Z")


class EmailConfigurationError(ValueError):
    """A safe diagnostic: includes the setting name, never its value."""


def mailbox(value: str, setting: str = 'email address') -> str:
    """Accept one ASCII mailbox, never display names, lists or header injection."""
    if not isinstance(value, str) or value != value.strip() or len(value) > 254:
        raise EmailConfigurationError(f'{setting} must contain one valid mailbox.')
    if value.count('@') != 1 or any(ord(c) < 33 or ord(c) > 126 for c in value):
        raise EmailConfigurationError(f'{setting} must contain one valid mailbox.')
    local, domain = value.rsplit('@', 1)
    if not _LOCAL.fullmatch(local) or local.startswith('.') or local.endswith('.') or '..' in local or not _DOMAIN.fullmatch(domain.lower()):
        raise EmailConfigurationError(f'{setting} must contain one valid mailbox.')
    return local + '@' + domain.lower()


def _header(value: str, name: str, maximum: int = 200) -> str:
    if not isinstance(value, str) or len(value) > maximum or any(ord(c) < 32 or ord(c) == 127 for c in value):
        raise EmailConfigurationError(f'{name} contains invalid header characters or is too long.')
    return value


def _bool(value: str, name: str) -> bool:
    if value.lower() not in ('true', 'false'):
        raise EmailConfigurationError(f'{name} must be true or false.')
    return value.lower() == 'true'


def _int(value: str, name: str, low: int, high: int) -> int:
    try:
        result = int(value)
    except (ValueError, TypeError):
        raise EmailConfigurationError(f'{name} must be an integer.') from None
    if not low <= result <= high:
        raise EmailConfigurationError(f'{name} is outside its allowed range.')
    return result


@dataclass(frozen=True)
class EmailSettings:
    provider: str = 'console'
    live_enabled: bool = False
    from_email: str = 'notifications@example.invalid'
    from_name: str = 'ActionLoop AI'
    reply_to: str = ''
    app_base_url: str = 'http://localhost:8080'
    allowed_recipient_domains: tuple[str, ...] = ()
    timeout_seconds: int = 20
    max_attempts: int = 3
    report_link_hours: int = 168
    worker_enabled: bool = True
    poll_interval_seconds: int = 30
    sendgrid_api_key: str = field(default='', repr=False)
    sendgrid_webhook_public_key: str = field(default='', repr=False)
    webhook_max_age_seconds: int = 300
    aws_region: str = 'us-east-1'
    ses_configuration_set: str = ''
    ses_event_queue_url: str = ''
    ses_event_topic_arn: str = ''
    aws_access_key_id: str = field(default='', repr=False)
    aws_secret_access_key: str = field(default='', repr=False)
    aws_session_token: str = field(default='', repr=False)
    smtp_host: str = ''
    smtp_port: int = 587
    smtp_security: str = 'starttls'
    smtp_username: str = field(default='', repr=False)
    smtp_password: str = field(default='', repr=False)
    smtp_allow_local_plaintext: bool = False
    environment: str = 'local'

    @property
    def link_lifetime_hours(self) -> int:
        return self.report_link_hours

    def validate(self) -> None:
        if self.provider not in PROVIDERS:
            raise EmailConfigurationError('EMAIL_PROVIDER must be disabled, console, sendgrid, ses or smtp.')
        mailbox(self.from_email, 'EMAIL_FROM_ADDRESS')
        _header(self.from_name, 'EMAIL_FROM_NAME')
        if self.reply_to:
            mailbox(self.reply_to, 'EMAIL_REPLY_TO')
        for domain in self.allowed_recipient_domains:
            if not _DOMAIN.fullmatch(domain) or '*' in domain:
                raise EmailConfigurationError('EMAIL_ALLOWED_RECIPIENT_DOMAINS requires exact domain names without wildcards.')
        try:
            url = urlsplit(self.app_base_url)
            if url.port is not None and not 1 <= url.port <= 65535:
                raise ValueError()
        except ValueError:
            raise EmailConfigurationError('EMAIL_APP_BASE_URL has an invalid host or port.') from None
        if (url.scheme not in ('https', 'http') or not url.hostname or url.username or url.password
                or url.query or url.fragment or url.path not in ('', '/') or any(c.isspace() for c in self.app_base_url)
                or not (_DOMAIN.fullmatch(url.hostname.lower()) or url.hostname in ('localhost', '127.0.0.1', '::1'))):
            raise EmailConfigurationError('EMAIL_APP_BASE_URL must be an application origin without credentials, query or path.')
        if url.scheme != 'https' and (self.environment not in ('local', 'test') or url.hostname not in ('localhost', '127.0.0.1', '::1')):
            raise EmailConfigurationError('EMAIL_APP_BASE_URL must use HTTPS except on local loopback.')
        if not 1 <= self.timeout_seconds <= 60 or not 1 <= self.max_attempts <= 5 or not 1 <= self.report_link_hours <= 720 or not 5 <= self.poll_interval_seconds <= 3600:
            raise EmailConfigurationError('Email timeout, attempts or link lifetime is outside its allowed range.')
        if not 60 <= self.webhook_max_age_seconds <= 900:
            raise EmailConfigurationError('EMAIL_WEBHOOK_MAX_AGE_SECONDS must be between 60 and 900.')
        if not 1 <= self.smtp_port <= 65535 or self.smtp_security not in ('starttls', 'ssl', 'none'):
            raise EmailConfigurationError('SMTP port or transport security is invalid.')
        if self.smtp_security == 'none' and not (self.smtp_allow_local_plaintext and self.environment in ('local', 'test') and self.smtp_host in ('localhost', '127.0.0.1', '::1')):
            raise EmailConfigurationError('Plaintext SMTP is restricted to explicitly enabled local-loopback testing.')
        if self.smtp_host and (len(self.smtp_host) > 253 or re.search(r'[\s/:@\\]', self.smtp_host.replace('::1', 'localhost'))):
            raise EmailConfigurationError('EMAIL_SMTP_HOST must be a hostname, not a URL.')
        if bool(self.smtp_username) != bool(self.smtp_password):
            raise EmailConfigurationError('Configure both EMAIL_SMTP_USERNAME and EMAIL_SMTP_PASSWORD, or neither for an authorized relay.')
        if bool(self.aws_access_key_id) != bool(self.aws_secret_access_key):
            raise EmailConfigurationError('Configure both EMAIL_AWS_ACCESS_KEY_ID and EMAIL_AWS_SECRET_ACCESS_KEY, or use the AWS credential chain.')
        for name in ('sendgrid_api_key', 'smtp_username', 'smtp_password', 'aws_access_key_id', 'aws_secret_access_key', 'aws_session_token'):
            _header(getattr(self, name), 'EMAIL_' + name.upper(), 16384)
        if not re.fullmatch(r'[a-z]{2}(?:-[a-z]+)+-\d', self.aws_region):
            raise EmailConfigurationError('EMAIL_AWS_REGION is invalid.')
        if self.ses_configuration_set and not re.fullmatch(r'[A-Za-z0-9_-]{1,64}', self.ses_configuration_set):
            raise EmailConfigurationError('EMAIL_SES_CONFIGURATION_SET is invalid.')
        if self.ses_event_queue_url:
            try:
                queue = urlsplit(self.ses_event_queue_url)
                host = queue.hostname or ''
                invalid = (queue.scheme != 'https' or not re.fullmatch(r'sqs\.[a-z]{2}(?:-[a-z]+)+-\d\.amazonaws\.com(?:\.cn)?', host)
                    or queue.username or queue.password or queue.query or queue.fragment or queue.port
                    or not re.fullmatch(r'/\d{12}/[A-Za-z0-9_-]{1,80}(?:\.fifo)?', queue.path))
            except ValueError:
                invalid = True
            if invalid:
                raise EmailConfigurationError('EMAIL_SES_EVENT_QUEUE_URL must be an AWS SQS queue URL.')
        if self.ses_event_topic_arn and not re.fullmatch(r'arn:aws(?:-cn|-us-gov)?:sns:[a-z]{2}(?:-[a-z]+)+-\d:\d{12}:[A-Za-z0-9_-]{1,256}(?:\.fifo)?', self.ses_event_topic_arn):
            raise EmailConfigurationError('EMAIL_SES_EVENT_TOPIC_ARN must identify the exact trusted SNS topic.')

    def provider_ready(self, provider: str | None = None) -> bool:
        provider = provider or self.provider
        if provider == 'console':
            return True
        if provider == 'disabled' or provider not in LIVE_PROVIDERS or not self.live_enabled or not self.allowed_recipient_domains:
            return False
        if self.from_email.endswith(('.invalid', '.local', '.test', '@example.com', '@example.org', '@example.net')):
            return False
        return bool(self.sendgrid_api_key) if provider == 'sendgrid' else bool(self.smtp_host) if provider == 'smtp' else True

    def permits_recipient(self, address: str) -> bool:
        normalized = mailbox(address, 'recipient')
        return normalized.rsplit('@', 1)[1] in self.allowed_recipient_domains


def load_email_settings(path: str | Path | None = None, environ: Mapping[str, str] | None = None) -> EmailSettings:
    env = dict(os.environ if environ is None else environ)
    location = Path(path or env.get('ACTIONLOOP_EMAIL_CONFIG_FILE', str(ROOT / 'config' / 'email.env'))).expanduser()
    if not location.is_absolute():
        location = ROOT / location
    try:
        values = {k: v for k, v in dotenv_values(location, interpolate=False).items() if v is not None} if location.is_file() else {}
    except (OSError, UnicodeError):
        raise EmailConfigurationError('The email settings file could not be read.') from None
    values.update(env)

    def value(key: str, default: str = '', *, sensitive: bool = False) -> str:
        file_key = key + '_FILE'
        # An explicit process secret overrides a file-configured secret-file pointer.
        if key in env and file_key not in env:
            return env[key]
        secret_path = values.get(file_key, '') if sensitive else ''
        if secret_path:
            secret_location = Path(secret_path).expanduser()
            if not secret_location.is_absolute():
                secret_location = location.parent / secret_location
            try:
                text = secret_location.read_text(encoding='utf-8').strip()
            except (OSError, UnicodeError):
                raise EmailConfigurationError(f'{file_key} could not be read.') from None
            if not text or len(text) > 16384:
                raise EmailConfigurationError(f'{file_key} is empty or too large.')
            return text
        return values.get(key, default)

    settings = EmailSettings(
        provider=value('EMAIL_PROVIDER', 'console').lower(),
        live_enabled=_bool(value('EMAIL_LIVE_ENABLED', 'false'), 'EMAIL_LIVE_ENABLED'),
        from_email=value('EMAIL_FROM_ADDRESS', 'notifications@example.invalid'),
        from_name=value('EMAIL_FROM_NAME', 'ActionLoop AI'),
        reply_to=value('EMAIL_REPLY_TO'),
        app_base_url=value('EMAIL_APP_BASE_URL', 'http://localhost:8080').rstrip('/'),
        allowed_recipient_domains=tuple(sorted({d.strip().lower() for d in value('EMAIL_ALLOWED_RECIPIENT_DOMAINS').split(',') if d.strip()})),
        timeout_seconds=_int(value('EMAIL_TIMEOUT_SECONDS', '20'), 'EMAIL_TIMEOUT_SECONDS', 1, 60),
        max_attempts=_int(value('EMAIL_MAX_ATTEMPTS', '3'), 'EMAIL_MAX_ATTEMPTS', 1, 5),
        report_link_hours=_int(value('EMAIL_REPORT_LINK_HOURS', value('EMAIL_LINK_LIFETIME_HOURS', '168')), 'EMAIL_REPORT_LINK_HOURS', 1, 720),
        worker_enabled=_bool(value('EMAIL_WORKER_ENABLED', 'true'), 'EMAIL_WORKER_ENABLED'),
        poll_interval_seconds=_int(value('EMAIL_POLL_INTERVAL_SECONDS', '30'), 'EMAIL_POLL_INTERVAL_SECONDS', 5, 3600),
        sendgrid_api_key=value('EMAIL_SENDGRID_API_KEY', sensitive=True),
        sendgrid_webhook_public_key=value('EMAIL_SENDGRID_WEBHOOK_PUBLIC_KEY', sensitive=True),
        webhook_max_age_seconds=_int(value('EMAIL_WEBHOOK_MAX_AGE_SECONDS', '300'), 'EMAIL_WEBHOOK_MAX_AGE_SECONDS', 60, 900),
        aws_region=value('EMAIL_AWS_REGION', 'us-east-1'),
        ses_configuration_set=value('EMAIL_SES_CONFIGURATION_SET'),
        ses_event_queue_url=value('EMAIL_SES_EVENT_QUEUE_URL'),
        ses_event_topic_arn=value('EMAIL_SES_EVENT_TOPIC_ARN'),
        aws_access_key_id=value('EMAIL_AWS_ACCESS_KEY_ID', sensitive=True),
        aws_secret_access_key=value('EMAIL_AWS_SECRET_ACCESS_KEY', sensitive=True),
        aws_session_token=value('EMAIL_AWS_SESSION_TOKEN', sensitive=True),
        smtp_host=value('EMAIL_SMTP_HOST'),
        smtp_port=_int(value('EMAIL_SMTP_PORT', '587'), 'EMAIL_SMTP_PORT', 1, 65535),
        smtp_security=value('EMAIL_SMTP_SECURITY', 'starttls').lower(),
        smtp_username=value('EMAIL_SMTP_USERNAME', sensitive=True),
        smtp_password=value('EMAIL_SMTP_PASSWORD', sensitive=True),
        smtp_allow_local_plaintext=_bool(value('EMAIL_SMTP_ALLOW_LOCAL_PLAINTEXT', 'false'), 'EMAIL_SMTP_ALLOW_LOCAL_PLAINTEXT'),
        environment=value('ENVIRONMENT', 'local'),
    )
    settings.validate()
    return settings


def public_email_status(settings: EmailSettings | None = None) -> dict:
    """Safe configuration status for an authenticated administrative endpoint."""
    try:
        settings = settings or load_email_settings()
        settings.validate()
    except EmailConfigurationError as exc:
        return {'configured': False, 'ready': False, 'send_ready': False, 'live_enabled': False, 'provider': 'invalid', 'mode': 'invalid', 'error': str(exc)}
    return {
        'configured': True,
        'provider': settings.provider,
        'live_enabled': settings.live_enabled,
        'ready': settings.provider_ready(),
        'send_ready': settings.provider_ready(),
        'mode': 'preview' if settings.provider == 'console' else 'disabled' if settings.provider == 'disabled' or not settings.live_enabled else 'live',
        'simulation_only': settings.provider == 'console',
        'from_address': settings.from_email,
        'from_email': settings.from_email,
        'from_name': settings.from_name,
        'reply_to': settings.reply_to,
        'app_base_url': settings.app_base_url,
        'allowed_recipient_domains': list(settings.allowed_recipient_domains),
        'providers': {p: {'ready': settings.provider_ready(p)} for p in sorted(PROVIDERS)},
        'delivery_confirmation': 'Signed SendGrid and authenticated SES queue events can confirm delivery. SMTP acceptance alone is not delivery.',
        'automatic_failover': False,
        'config_file': 'config/email.env (or ACTIONLOOP_EMAIL_CONFIG_FILE override)',
        'webhook_verification_configured': bool(settings.sendgrid_webhook_public_key),
        'max_attempts': settings.max_attempts,
        'link_lifetime_hours': settings.link_lifetime_hours,
        'report_link_hours': settings.report_link_hours,
        'worker_enabled': settings.worker_enabled,
        'poll_interval_seconds': settings.poll_interval_seconds,
        'ses_event_queue_configured': bool(settings.ses_event_queue_url),
        'limitations': ['Provider acceptance does not establish delivery, acknowledgment, action completion or impact.',
            'Live provider configuration is checked locally; DNS, credentials, permissions and delivery are not verified by this status.',
            'SMTP final delivery is unverified. Unknown send acceptance requires operator reconciliation before retry or provider change.'],
    }
