"""Native-launcher acceptance from an isolated, freshly extracted source ZIP.

This Linux/POSIX check reuses an explicitly selected installed virtual
environment through a symlink inside the disposable extraction. It does not
claim network dependency installation, Windows, Docker or browser acceptance.
Only temporary fictional data and loopback HTTP are used. No original runtime
configuration, credentials or database are copied into the test installation.
"""
from __future__ import annotations

import argparse
from contextlib import ExitStack
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import socket
import sqlite3
import subprocess
import sys
from tempfile import TemporaryDirectory
import time
import zipfile

import httpx


ROOT = Path(__file__).resolve().parents[2]
EXCLUDED_DIRS = {'.venv', 'venv', 'node_modules', '.local', '.git', '__pycache__',
                 '.pytest_cache', '.mypy_cache', '.ruff_cache', '.cache', 'backups',
                 'models', 'secrets', '.secrets', 'playwright-report', 'test-results'}
EXCLUDED_SUFFIXES = {'.pyc', '.pyo', '.db', '.sqlite', '.sqlite3', '.log', '.pid', '.pem', '.key'}
PRIVATE_CONFIG = ('.env', '.env.connectors', 'credentials.local.txt', 'config/email.env',
                  '.local/credentials.json', '.local/source-systems.json')


def sha(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def private_snapshot(root):
    # Hash privately; neither content nor credential digests enter the result.
    return {name: sha((root / name).read_bytes()) if (root / name).is_file() else None for name in PRIVATE_CONFIG}


def excluded(relative, output):
    if relative.as_posix() == output:
        return True
    if any(part in EXCLUDED_DIRS for part in relative.parts):
        return True
    name = relative.name.lower()
    if name == '.env' or name.startswith('.env.') and name != '.env.example':
        return True
    if relative.as_posix() == 'config/email.env' or name in ('credentials.local.txt', 'credentials.json'):
        return True
    return relative.suffix.lower() in EXCLUDED_SUFFIXES or name.endswith(('.db-wal', '.db-shm', '.sqlite-wal', '.sqlite-shm'))


def archive_source(root, destination, output):
    try:
        output_relative = output.relative_to(root).as_posix()
    except ValueError:
        output_relative = ''
    manifest = []
    with zipfile.ZipFile(destination, 'w', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for parent, directories, files in os.walk(root, followlinks=False):
            directories[:] = sorted(name for name in directories if name not in EXCLUDED_DIRS
                                     and not (Path(parent) / name).is_symlink())
            for name in sorted(files):
                path = Path(parent) / name
                relative = path.relative_to(root)
                if path.is_symlink() or excluded(relative, output_relative):
                    continue
                content = path.read_bytes()
                archive.writestr('ActionLoop_AI_Growth_Release/' + relative.as_posix(), content)
                manifest.append({'path': relative.as_posix(), 'sha256': sha(content), 'bytes': len(content)})
    require(manifest, 'The isolated source archive is empty.')
    return {'file_count': len(manifest), 'uncompressed_bytes': sum(item['bytes'] for item in manifest),
            'source_tree_sha256': sha(json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()),
            'archive_sha256': sha(destination.read_bytes()), 'manifest': manifest}


def free_port():
    with socket.socket() as server:
        server.bind(('127.0.0.1', 0))
        return server.getsockname()[1]


def port_open(port):
    with socket.socket() as connection:
        connection.settimeout(.2)
        return connection.connect_ex(('127.0.0.1', port)) == 0


def await_health(base, process, timeout=55):
    end = time.monotonic() + timeout
    with httpx.Client(timeout=1.5, trust_env=False) as client:
        while time.monotonic() < end:
            if process.poll() is not None:
                raise RuntimeError('The isolated native launcher exited before the health endpoint became ready.')
            try:
                response = client.get(base + '/api/health')
                if response.status_code == 200 and response.json().get('status') == 'ok':
                    return response.json()
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(.15)
    raise TimeoutError('The isolated native launcher did not become healthy within the startup limit.')


def stop_launcher(process, port):
    if process is None:
        return
    if process.poll() is None:
        try:
            os.killpg(process.pid, signal.SIGINT)
        except ProcessLookupError:
            pass
        try:
            process.wait(timeout=15)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait(timeout=5)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline and port_open(port):
        time.sleep(.1)
    if port_open(port):
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        raise RuntimeError('The isolated launcher did not release its loopback port after shutdown.')


def isolated_environment(source, base):
    prefixes = ('EMAIL_', 'ACTIONLOOP_', 'SEED_', 'DATABASE_', 'JWT_', 'REDIS_', 'OPENAI_',
                'AI_', 'AGENT_', 'SOURCE_SIMULATOR_', 'CONNECTOR_', 'AZURE_', 'GW_AZURE_',
                'EMBEDDING_', 'RETRIEVAL_', 'POSTGRES_', 'PYTHON')
    names = {'ENVIRONMENT', 'DATA_MODE', 'ALLOWED_ORIGINS', 'COOKIE_SECURE', 'MIN_CELL_SIZE',
             'ENABLE_LIVE_AI', 'APPROVE_SYNTHETIC_EGRESS', 'VIRTUAL_ENV'}
    env = {key: value for key, value in os.environ.items() if key not in names and not key.startswith(prefixes)}
    env.update(PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=str(source / 'services/api'),
               DATA_MODE='synthetic', SEED_SYNTHETIC='true', MIN_CELL_SIZE='10',
               ENABLE_LIVE_AI='false', APPROVE_SYNTHETIC_EGRESS='false',
               EMBEDDING_PROVIDER='hash', HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1',
               EMAIL_PROVIDER='console', EMAIL_LIVE_ENABLED='false', EMAIL_WORKER_ENABLED='false',
               EMAIL_APP_BASE_URL=base)
    # Intentionally allow the extracted setup.py to generate and load its own
    # fresh .env and credential files. No parent JWT or credential file is used.
    return env


def request(client, method, path, body=None, expected=200):
    response = client.request(method, path, json=body) if body is not None else client.request(method, path)
    # Never include login request bodies or unfiltered API error bodies in logs.
    require(response.status_code == expected, f'{method} {path.split("?")[0]} returned {response.status_code}; expected {expected}.')
    return response.json()


def sign_in(base, email, password):
    client = httpx.Client(base_url=base, timeout=30, trust_env=False,
                         headers={'Origin': base, 'X-Requested-With': 'ActionLoop'})
    try:
        value = request(client, 'POST', '/api/v1/auth/login', {'email': email, 'password': password})
        client.headers['Authorization'] = 'Bearer ' + value['access_token']
        require(bool(client.cookies.get('actionloop_session')), 'Native sign-in did not issue a session cookie.')
        return client
    except Exception:
        client.close()
        raise


def database_snapshot(path):
    require(path.is_file(), 'The native launcher did not create its isolated SQLite database.')
    with sqlite3.connect('file:' + str(path) + '?mode=ro', uri=True) as db:
        tables = {row[0] for row in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        counts = {name: db.execute(f'SELECT COUNT(*) FROM "{name}"').fetchone()[0] for name in
                  ('observations', 'dimensions', 'growth_definitions', 'growth_waves', 'growth_imports',
                   'growth_readings', 'management_reports') if name in tables}
        hashes = {}
        for name in ('observations', 'dimensions'):
            rows = db.execute(f'SELECT * FROM "{name}" ORDER BY id').fetchall()
            hashes[name] = sha(json.dumps(rows, separators=(',', ':'), default=str).encode())
        integrity = [row[0] for row in db.execute('PRAGMA integrity_check')]
        foreign_keys = db.execute('PRAGMA foreign_key_check').fetchall()
        require(integrity == ['ok'] and not foreign_keys, 'The isolated SQLite database failed integrity or foreign-key verification.')
        return {'counts': counts, 'legacy_row_hashes': hashes,
                'migration_heads': [row[0] for row in db.execute('SELECT version_num FROM alembic_version')],
                'integrity_check': 'ok', 'foreign_key_violations': 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-root', type=Path, default=ROOT)
    parser.add_argument('--venv', type=Path, default=ROOT / '.venv', help='Existing dependency environment, reused through a temporary symlink.')
    parser.add_argument('--output', type=Path, default=ROOT / 'docs/testing/growth-release/native-launcher-results.json')
    args = parser.parse_args()
    root, dependency_env, output = args.source_root.resolve(), args.venv.resolve(), args.output.resolve()
    checks = []
    result = {'status': 'failed', 'application_version': '2.2.0',
              'verified_at_utc': datetime.now(timezone.utc).isoformat(), 'platform': platform.platform(),
              'environment': 'Fresh extracted source ZIP; POSIX native launcher; isolated synthetic SQLite; installed dependencies explicitly reused',
              'dependency_installation': 'Not exercised: existing .venv reused by symlink with --skip-install',
              'windows_acceptance': False, 'network_first_install': False, 'native_browser_exercised': False,
              'external_ai_called': False, 'live_email_sent': False, 'source_simulator_started': False,
              'checks': checks}
    prior_private = private_snapshot(root)
    process = None
    port = None
    clients = []
    begin = time.monotonic()
    try:
        require(os.name == 'posix', 'This verification script exercises POSIX process groups and dependency symlinks; it is not Windows acceptance.')
        python = dependency_env / 'bin/python'
        require(python.is_file(), 'Select an existing installed virtual environment with --venv.')
        dependency_check = subprocess.run([str(python), '-m', 'pip', 'check'], capture_output=True, text=True, timeout=30)
        require(dependency_check.returncode == 0, 'The reused environment failed its local dependency consistency check.')
        with ExitStack() as resources:
            temporary = Path(resources.enter_context(TemporaryDirectory(prefix='actionloop-growth-native-')))
            # Stop descendants before TemporaryDirectory removes their files,
            # including on a failed assertion during HTTP acceptance.
            resources.callback(lambda: stop_launcher(process, port) if process is not None and port is not None else None)
            archive = temporary / 'growth-source.zip'
            packaged = archive_source(root, archive, output)
            result['source_archive'] = {key: value for key, value in packaged.items() if key != 'manifest'}
            with zipfile.ZipFile(archive) as source_zip:
                require(source_zip.testzip() is None, 'The fresh source ZIP failed its CRC integrity check.')
                source_zip.extractall(temporary / 'extracted')
            source = temporary / 'extracted/ActionLoop_AI_Growth_Release'
            for item in packaged['manifest']:
                require(sha((source / item['path']).read_bytes()) == item['sha256'], 'An extracted source file differs from the archived content.')
            require(not (source / '.env').exists() and not (source / '.local').exists()
                    and not (source / 'config/email.env').exists() and not (source / 'credentials.local.txt').exists(),
                    'Private runtime files unexpectedly entered the source archive.')
            (source / '.venv').symlink_to(dependency_env, target_is_directory=True)
            checks.append('A fresh ZIP excludes private configuration, credentials, databases, caches, dependencies and optional local model weights; every extracted file matches its archived SHA-256.')
            print('Fresh source extracted; starting the shipped native launcher with reused installed dependencies.', flush=True)
            port = free_port()
            base = f'http://127.0.0.1:{port}'
            env = isolated_environment(source, base)
            launcher = [str(python), str(source / 'scripts/run_local.py'), '--skip-install', '--no-simulator', '--port', str(port)]
            with (temporary / 'launcher.log').open('w', encoding='utf-8') as log:
                started = time.monotonic()
                process = subprocess.Popen(launcher, cwd=source, env=env, stdout=log, stderr=log, start_new_session=True)
                health = await_health(base, process)
                result['first_startup_seconds'] = round(time.monotonic() - started, 3)
                require(health.get('version') == '2.2.0' and health.get('database') == 'sqlite'
                        and health.get('environment') == 'local' and health.get('synthetic_only')
                        and health.get('external_model_enabled') is False, 'Native health does not describe the expected local 2.2 synthetic application.')
                checks.append('Shipped run_local.py --skip-install --no-simulator performs setup, additive migrations and bootstrap, then serves healthy ActionLoop AI 2.2.0 over a free loopback port.')
                credential_file = source / '.local/credentials.json'
                credentials = json.loads(credential_file.read_text())
                require(len(credentials) == 11 and len(set(credentials.values())) == 11
                        and all(isinstance(value, str) and len(value) >= 24 for value in credentials.values()),
                        'The native setup did not generate distinct sufficiently long credentials for each fictional account.')
                require(credential_file.stat().st_mode & 0o077 == 0, 'Generated native credentials are not private to the file owner.')
                settings = dict(line.split('=', 1) for line in (source / '.env').read_text().splitlines() if '=' in line and not line.startswith('#'))
                require(settings.get('ENABLE_LIVE_AI') == 'false' and settings.get('APPROVE_SYNTHETIC_EGRESS') == 'false'
                        and settings.get('OPENAI_API_KEY') == '', 'Fresh generated native configuration does not default to offline operation.')
                generated_env_hash = sha((source / '.env').read_bytes())
                with httpx.Client(base_url=base, timeout=15, trust_env=False) as public:
                    page = public.get('/')
                    require(page.status_code == 200 and 'ActionLoop' in page.text, 'The shipped application entrypoint is unavailable.')
                    for name in ('main.js', 'growth.js', 'reporting.js', 'styles.css'):
                        response = public.get('/assets/' + name)
                        require(response.status_code == 200 and response.content == (source / 'apps/web/dist/assets' / name).read_bytes(),
                                'A served compiled asset differs from the fresh extracted source.')
                    require(public.get('/api/v1/bootstrap').status_code == 401, 'Anonymous native bootstrap unexpectedly exposes application data.')
                admin = sign_in(base, 'admin@actionloop.local', credentials['admin@actionloop.local'])
                approver = sign_in(base, 'approver@actionloop.local', credentials['approver@actionloop.local'])
                clients.extend([admin, approver])
                boot = request(admin, 'GET', '/api/v1/bootstrap')
                require(len(boot['teams']) == 60 and boot['organization']['synthetic']
                        and boot['live_ai_enabled'] is False, 'The retained fictional tenant bootstrap is incomplete or incorrectly classified.')
                require(any(item['id'] == 'custom_growth_development' for item in boot['growth_measures']), 'Bootstrap lost the preserved custom growth dimension.')
                definitions = request(admin, 'GET', '/api/v1/growth/definitions')
                waves = request(admin, 'GET', '/api/v1/growth/waves')
                require(any(item['id'] == 'growth_demo_definition_v1' and item['state'] == 'approved' for item in definitions)
                        and len(waves) >= 4, 'Fresh bootstrap omitted the approved fictional native growth definition or waves.')
                require(request(admin, 'GET', '/api/v1/deployment/status')['release'] == '2.2.0', 'Deployment status reports an outdated release.')
                mail = request(admin, 'GET', '/api/v1/reporting/status')
                require(mail['provider'] == 'console' and mail['live_enabled'] is False
                        and mail['worker_enabled'] is False, 'Isolated reporting can attempt external delivery.')
                checks.append('Setup generates 11 unique private passwords; separate generated accounts authenticate; compiled assets, 60-team bootstrap, growth definitions/waves and disabled external providers are available.')
                db_path = source / '.local/actionloop.db'
                initial = database_snapshot(db_path)
                require(initial['counts']['observations'] == 1344 and initial['counts']['dimensions'] > 0,
                        'Fresh native bootstrap did not preserve the expected original observation population.')
                head_program = "from alembic.config import Config;from alembic.script import ScriptDirectory;import json;print(json.dumps(ScriptDirectory.from_config(Config('alembic.ini')).get_heads()))"
                heads = subprocess.run([str(python), '-c', head_program], cwd=source / 'services/api', env=env,
                                       capture_output=True, text=True, timeout=15)
                require(heads.returncode == 0, 'The extracted migration head cannot be inspected.')
                expected_heads = json.loads(heads.stdout.strip().splitlines()[-1])
                require(initial['migration_heads'] == expected_heads and len(expected_heads) == 1,
                        'The native launcher did not migrate to the single shipped head.')
                context = {'period': '2026-Q3', 'team_ids': ['org_demo_t000'], 'revision': 1}
                legacy_answer = request(admin, 'POST', '/api/v1/agent/ask', {
                    'question': 'Show employee growth and development results.', 'context': context})
                require(legacy_answer['intent'] == 'growth'
                        and legacy_answer['data']['growth']['measure']['id'] == 'custom_growth_development'
                        and legacy_answer['evidence_ids'], 'The native assistant did not resolve direct historical growth evidence.')
                definition = request(admin, 'POST', '/api/v1/growth/definitions', {
                    'instrument_key': 'launcher_restart_growth', 'label': 'Fictional launcher persistence pulse', 'version': '1.0',
                    'family': 'custom', 'description': 'A fictional native-scale aggregate used only for isolated launcher persistence acceptance.',
                    'source_reference': 'Local disposable source-archive acceptance fixture.',
                    'items': [{'key': 'opportunity', 'label': 'Custom growth opportunity fixture', 'minimum': 1, 'maximum': 5,
                               'unit': 'native points (1–5)', 'direction': 'higher', 'recall_period': 'The preceding four weeks'}]})
                definition = request(approver, 'POST', f'/api/v1/growth/definitions/{definition["id"]}/review',
                                     {'approve': True, 'note': 'Independently reviewed the fictional native scale and source for launcher acceptance.'})
                wave = request(admin, 'POST', '/api/v1/growth/waves', {'definition_id': definition['id'],
                    'label': 'Fictional restart wave', 'start_date': '2026-07-01', 'end_date': '2026-07-28', 'reporting_period': '2026-Q3'})
                native_value = 3.4567890123456
                batch = request(admin, 'POST', '/api/v1/growth/imports', {'definition_id': definition['id'], 'wave_id': wave['id'],
                    'profile': 'aggregate', 'source_name': 'fictional-launcher-acceptance.json',
                    'rows': [{'team_id': 'org_demo_t000', 'item_key': 'opportunity', 'native_mean': native_value,
                              'eligible_n': 24, 'responded_n': 20, 'valid_n': 18, 'unscored_n': 1, 'missing_n': 1}]})
                request(approver, 'POST', f'/api/v1/growth/imports/{batch["id"]}/review',
                        {'approve': True, 'note': 'Independently reviewed these fictional aggregate counts and native values.'})
                measure_id = definition['id'] + '::opportunity'
                anchor = {'measure_id': measure_id, 'wave_ids': [wave['id']], 'filters': context}
                answer = request(admin, 'POST', '/api/v1/agent/ask', {'question': 'What do these measurements show?',
                    'context': context, 'growth_context': anchor, 'live': False})
                require(answer['intent'] == 'growth' and answer['data']['growth']['measure']['id'] == measure_id
                        and answer['data']['growth']['current']['value'] == native_value
                        and answer['data']['growth']['selected_wave_ids'] == [wave['id']],
                        'The native assistant did not preserve the selected measure, wave and exact native precision.')
                frozen_id = answer['evidence_ids'][0]
                frozen = request(admin, 'GET', '/api/v1/evidence/' + frozen_id)
                require(frozen['value']['current']['value'] == native_value, 'Frozen native evidence lost source precision.')
                query = f'/api/v1/growth/measurements?measure_id={measure_id}&wave_ids={wave["id"]}&team_ids=org_demo_t000'
                reading = request(admin, 'GET', query)
                require(reading['released'][0]['native_mean'] == native_value and reading['released'][0]['valid_n'] == 18,
                        'The native measurement resolver lost the released value or valid contributor count.')
                checks.append('Actual authenticated APIs create, independently approve and publish a new native growth measure; the explicit assistant context and frozen evidence preserve its exact source value and wave.')
                request(admin, 'GET', '/api/v1/reporting/overview?period=2026-Q3&team_ids=org_demo_t000')
                report = request(admin, 'POST', '/api/v1/reporting/reports', {'kind': 'insight', 'context': context,
                    'recipient_ids': ['usr_executive'], 'manager_note': 'Fictional isolated launcher acceptance; no delivery is queued.'}, expected=201)
                report_id = report['report']['id']
                entries = report['snapshot']['growth']['measures']
                require(next(item for item in entries if item['measure']['id'] == measure_id)['current']['value'] == native_value,
                        'The management report did not freeze the native growth source at full precision.')
                report = request(approver, 'POST', '/api/v1/reporting/reports/' + report_id + '/approve',
                    {'expected_version': report['report']['version'], 'reason': 'Independently checked the fictional frozen native source and report context.'})
                require(report['report']['status'] == 'approved' and not report['deliveries'], 'The report approval path unexpectedly queued delivery.')
                report_hash = report['report']['snapshot_hash']
                checks.append('Restored management reporting freezes the new growth measurement and accepts independent approval without queueing or sending email.')
                before_restart = database_snapshot(db_path)
                require(before_restart['legacy_row_hashes'] == initial['legacy_row_hashes'],
                        'Growth API operations unexpectedly changed original observations or dimensions.')
                for client in clients:
                    client.close()
                clients.clear()
                stop_launcher(process, port)
                require(process.returncode == 0, 'The first native launcher did not stop cleanly.')
                result['first_shutdown_exit_code'] = process.returncode
                process = None
                print('First native launch verified and stopped; restarting the same extracted installation.', flush=True)
                started = time.monotonic()
                process = subprocess.Popen([*launcher, '--restart'], cwd=source, env=env, stdout=log, stderr=log, start_new_session=True)
                restarted_health = await_health(base, process)
                result['restart_startup_seconds'] = round(time.monotonic() - started, 3)
                require(restarted_health == health, 'Restart changed the native health classification or release.')
                require(json.loads(credential_file.read_text()) == credentials
                        and sha((source / '.env').read_bytes()) == generated_env_hash,
                        'Restart regenerated the native credentials or configuration.')
                admin = sign_in(base, 'admin@actionloop.local', credentials['admin@actionloop.local'])
                clients.append(admin)
                reread = request(admin, 'GET', query)
                require(reread == reading, 'Restart did not preserve the approved measurement, contributor counts and lineage exactly.')
                require(request(admin, 'GET', '/api/v1/evidence/' + frozen_id)['value'] == frozen['value'], 'Restart changed the saved assistant evidence.')
                restored_report = request(admin, 'GET', '/api/v1/reporting/reports/' + report_id)
                require(restored_report['report']['status'] == 'approved'
                        and restored_report['report']['snapshot_hash'] == report_hash
                        and restored_report['snapshot'] == report['snapshot'] and not restored_report['deliveries'],
                        'Restart changed the independently approved report or caused delivery.')
                after_restart = database_snapshot(db_path)
                require(after_restart == before_restart, 'Restart changed preserved measurement/report counts, original row hashes or database integrity.')
                require(after_restart['legacy_row_hashes'] == initial['legacy_row_hashes'], 'Original observation/dimension values did not survive restart.')
                checks.append('A clean stop and shipped-launcher restart preserve generated credentials, configuration, the newly approved measure, exact native values and lineage, frozen evidence and approved report without reseeding original rows.')
                checks.append('The single shipped migration head, 1,344 original observations, complete original observation/dimension hashes, SQLite integrity and foreign keys remain valid before and after restart.')
                result.update(initial_database=initial, final_database=after_restart,
                    expected_migration_head=expected_heads[0], generated_account_count=len(credentials),
                    unique_generated_passwords=True, credentials_preserved_on_restart=True,
                    source_rows_unchanged=True, native_test_value=native_value,
                    measurement_source_hash=reread['released'][0]['source_hash'], report_snapshot_hash=report_hash,
                    dependency_check='No broken requirements found',
                    core_requirements_sha256=sha((source / 'services/api/requirements-core.txt').read_bytes()))
                for client in clients:
                    client.close()
                clients.clear()
                stop_launcher(process, port)
                require(process.returncode == 0, 'The restarted native launcher did not stop cleanly.')
                result['second_shutdown_exit_code'] = process.returncode
                process = None
            result['status'] = 'passed'
    except Exception as error:
        result['failure'] = type(error).__name__ + ': ' + str(error)
    finally:
        for client in clients:
            client.close()
        if process is not None and port is not None:
            try:
                stop_launcher(process, port)
            except Exception as error:
                result['status'] = 'failed'
                result['cleanup_failure'] = type(error).__name__ + ': ' + str(error)
        unchanged = private_snapshot(root) == prior_private
        result['working_private_configuration_unchanged'] = unchanged
        if not unchanged:
            result['status'] = 'failed'
            result['failure'] = 'Working private configuration changed during verification; acceptance withheld.'
        result['temporary_installation_and_credentials_removed'] = True
        result['elapsed_seconds'] = round(time.monotonic() - begin, 3)
        result['check_count'] = len(checks)
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(json.dumps({'status': result['status'], 'checks': len(checks), 'elapsed_seconds': result['elapsed_seconds'],
                      'dependency_installation': result['dependency_installation'],
                      **({'failure': result['failure']} if 'failure' in result else {})}, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
