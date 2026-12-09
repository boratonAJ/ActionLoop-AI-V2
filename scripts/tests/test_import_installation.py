"""Native upgrades preserve existing databases and private settings."""
from pathlib import Path
import hashlib
import shutil
import sqlite3
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]


def fixture(tmp_path):
    source, target = tmp_path / 'old', tmp_path / 'new'
    (source / '.local').mkdir(parents=True)
    (source / 'config').mkdir()
    (target / 'scripts').mkdir(parents=True)
    for name in ('import_installation.py', 'import_v1_installation.py'):
        shutil.copy2(ROOT / 'scripts' / name, target / 'scripts' / name)
    with sqlite3.connect(source / '.local/actionloop.db') as db:
        db.execute('CREATE TABLE retained (id TEXT PRIMARY KEY, evidence TEXT)')
        db.execute('INSERT INTO retained VALUES (?, ?)', ('record', 'frozen original evidence'))
    files = {
        '.env': 'ENABLE_LIVE_AI=false\nAPPROVE_SYNTHETIC_EGRESS=false\n',
        '.env.connectors': '# retained connector settings\n',
        'credentials.local.txt': 'test-only credential fixture\n',
        '.local/credentials.json': '{"test-only": "fixture"}\n',
        '.local/source-systems.json': '{"test-connector": "fixture"}\n',
        'config/email.env': 'EMAIL_PROVIDER=console\nEMAIL_LIVE_ENABLED=false\nEMAIL_SENDER_NAME=Existing Name\n',
        '.local/reports/record.json': '{"frozen": "evidence"}\n',
    }
    for name, value in files.items():
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value)
    return source, target, files


def run(source, target):
    return subprocess.run([sys.executable, str(target / 'scripts/import_installation.py'),
        '--from-directory', str(source), '--confirm-app-stopped'], capture_output=True, text=True)


def test_native_import_keeps_database_credentials_email_and_original_untouched(tmp_path):
    source, target, files = fixture(tmp_path)
    original = hashlib.sha256((source / '.local/actionloop.db').read_bytes()).hexdigest()
    result = run(source, target)
    assert result.returncode == 0, result.stdout + result.stderr
    for name, value in files.items():
        assert (target / name).read_text() == value
        assert (source / name).read_text() == value
    assert hashlib.sha256((source / '.local/actionloop.db').read_bytes()).hexdigest() == original
    with sqlite3.connect(target / '.local/actionloop.db') as db:
        assert db.execute('PRAGMA integrity_check').fetchone() == ('ok',)
        assert db.execute('SELECT * FROM retained').fetchall() == [('record', 'frozen original evidence')]
    assert not (target / '.venv').exists()


def test_initialized_target_is_not_overwritten(tmp_path):
    source, target, _ = fixture(tmp_path)
    (target / '.env').write_text('existing-target-settings\n')
    result = run(source, target)
    assert result.returncode != 0
    assert (target / '.env').read_text() == 'existing-target-settings\n'
    assert not (target / '.local/actionloop.db').exists()


def test_linked_private_data_fails_before_copy(tmp_path):
    source, target, _ = fixture(tmp_path)
    external = tmp_path / 'external.json'
    external.write_text('not part of this installation')
    (source / '.local/reports/link.json').symlink_to(external)
    result = run(source, target)
    assert result.returncode != 0 and 'symlink' in result.stderr
    assert not (target / '.local/actionloop.db').exists()
    assert not (target / '.env').exists()
