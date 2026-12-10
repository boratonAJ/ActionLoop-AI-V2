"""Private IPC companion for reporting_dom_verify.cjs; never a network service.

Every invocation creates a new temporary SQLite database and fictional accounts.
It does not load installation configuration, touch user data, or send real mail.
Do not invoke this companion manually: its stdout is the runner's private JSON
protocol and includes generated test credentials for the UI login controls.
"""
from __future__ import annotations

from contextlib import redirect_stdout
import base64
import json
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[2]
ORIGIN = 'http://127.0.0.1:8096'  # TestClient origin only; no listening socket.


def main():
    with TemporaryDirectory(prefix='actionloop-reporting-dom-api-') as directory:
        data = Path(directory)
        # The application supports *_FILE secret overrides. Remove those as well
        # as provider settings before imports so the test cannot inherit them.
        prefixes = ('EMAIL_', 'ACTIONLOOP_', 'SEED_', 'DATABASE_URL',
                    'JWT_SECRET_KEY', 'REDIS_URL', 'OPENAI_', 'AI_', 'AGENT_')
        for key in tuple(os.environ):
            if key.startswith(prefixes):
                del os.environ[key]
        os.environ.update({
            'PYTHON_DOTENV_DISABLED': '1',
            'ACTIONLOOP_DATA_DIR': str(data),
            'DATABASE_URL': 'sqlite:///' + str(data / 'test.db'),
            'JWT_SECRET_KEY': secrets.token_urlsafe(64),
            'ENVIRONMENT': 'test',
            'DATA_MODE': 'synthetic',
            'ALLOWED_ORIGINS': ORIGIN,
            'COOKIE_SECURE': 'false',
            'MIN_CELL_SIZE': '10',
            'ENABLE_LIVE_AI': 'false',
            'APPROVE_SYNTHETIC_EGRESS': 'false',
            'OPENAI_API_KEY': '',
            'REDIS_URL': '',
            'CONNECTOR_ALLOWED_HOSTS': '',
            'ACTIONLOOP_EMAIL_CONFIG_FILE': str(data / 'email.env'),
            'EMAIL_PROVIDER': 'console',
            'EMAIL_LIVE_ENABLED': 'false',
            'EMAIL_WORKER_ENABLED': 'true',
            'EMAIL_APP_BASE_URL': ORIGIN,
            'EMAIL_FROM_ADDRESS': 'notifications@example.invalid',
            'EMAIL_ALLOWED_RECIPIENT_DOMAINS': '',
        })
        (data / 'email.env').write_text('EMAIL_PROVIDER=console\nEMAIL_LIVE_ENABLED=false\n', encoding='utf-8')
        sys.path.insert(0, str(ROOT / 'services/api'))
        from fastapi.testclient import TestClient
        from alembic import command
        from alembic.config import Config
        from app.seed import ACCOUNTS, seed
        from app.db import SessionLocal, engine
        from app import config as application_config
        from app.main import app
        from app.email_settings import load_email_settings
        from app.reporting_models import ManagementReport
        from app.reporting_jobs import process_reporting_tick
        from app.reporting_service import link_for

        assert application_config.DATABASE_URL == 'sqlite:///' + str(data / 'test.db')
        assert application_config.DATA == data
        assert not application_config.LIVE_AI and application_config.ENVIRONMENT == 'test'
        credentials = {account[0]: secrets.token_urlsafe(24) for account in ACCOUNTS}
        os.environ['SEED_CREDENTIALS_JSON'] = json.dumps(credentials)
        migration = Config(str(ROOT / 'services/api/alembic.ini'))
        migration.set_main_option('script_location', str(ROOT / 'services/api/migrations'))
        with redirect_stdout(sys.stderr):
            command.upgrade(migration, 'head')
            seed(export=False)

        def console_only():
            settings = load_email_settings()
            assert settings.provider == 'console' and not settings.live_enabled
            assert not settings.sendgrid_api_key and not settings.smtp_password
            assert not settings.aws_access_key_id and not settings.ses_event_queue_url
            return settings

        console_only()
        try:
            with TestClient(app, base_url=ORIGIN, headers={'Origin': ORIGIN}) as client:
                for line in sys.stdin:
                    item = json.loads(line)
                    try:
                        if item.get('command') == 'credentials':
                            body = credentials  # Private pipe; never logged or written to artifacts.
                        elif item.get('command') == 'tick':
                            console_only()
                            body = process_reporting_tick()
                        elif item.get('command') == 'link':
                            with SessionLocal() as db:
                                body = {'url': link_for(db.get(ManagementReport, item['report_id']), 'usr_manager')}
                        else:
                            payload = item['request']
                            url = urlsplit(payload['url'])
                            if url.scheme or url.netloc or not url.path.startswith('/api/'):
                                raise ValueError('Only relative application API requests are allowed in this test.')
                            options = {'headers': payload.get('headers', {})}
                            if 'multipart' in payload:
                                # Transport real browser-style multipart inputs through
                                # the private test pipe without temporary source files.
                                options['data'] = dict(payload['multipart'].get('fields', []))
                                options['files'] = [(item['name'], (item['filename'],
                                    base64.b64decode(item['base64'], validate=True), item['type']))
                                    for item in payload['multipart'].get('files', [])]
                            else:
                                options['content'] = payload.get('body')
                            response = client.request(payload.get('method', 'GET'), payload['url'], **options)
                            body = {'status': response.status_code, 'body': response.text,
                                    'headers': dict(response.headers)}
                        reply = {'id': item['id'], 'result': body}
                    except Exception as exc:
                        # No response body, SQL parameters or account material in failure logs.
                        reply = {'id': item['id'], 'error': type(exc).__name__ + ': isolated API bridge operation failed.'}
                    sys.stdout.write(json.dumps(reply) + '\n')
                    sys.stdout.flush()
        finally:
            engine.dispose()


if __name__ == '__main__':
    main()
