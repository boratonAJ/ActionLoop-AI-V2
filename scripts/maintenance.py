"""Local-only integrity and recovery utilities. No secrets included in backups.

Backups contain a database (including password hashes) and report artifacts;
protect them as sensitive data. Stop writers before backup for a consistent
multi-file snapshot, and stop the application before restore.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, os, shutil, sqlite3, tempfile, zipfile
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]

def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()

def verify_data(root: Path = ROOT) -> dict:
    base = root / 'data/synthetic'
    manifest = json.loads((base / 'manifest.json').read_text(encoding='utf-8'))
    files = []
    for item in manifest['files']:
        path = base / item['file']
        if path.resolve().parent != base.resolve():
            raise ValueError('Invalid manifest path')
        with path.open(encoding='utf-8', newline='') as f:
            rows = sum(1 for _ in csv.DictReader(f))
        if sha(path) != item['sha256'] or rows != item['rows']:
            raise ValueError(f"Source integrity mismatch: {item['file']}")
        files.append({'file': item['file'], 'rows': rows, 'sha256_valid': True})
    if sum(x['rows'] for x in files) != manifest['total_rows']:
        raise ValueError('Total row mismatch')
    return {'status': 'passed', 'files': files, 'total_rows': manifest['total_rows'],
            'historical_project_data_included': manifest['historical_project_data_included']}

def database_check(path: Path) -> dict:
    uri = path.resolve().as_uri() + '?mode=ro'
    with closing(sqlite3.connect(uri, uri=True)) as db:
        integrity = db.execute('PRAGMA integrity_check').fetchall()
        foreign = db.execute('PRAGMA foreign_key_check').fetchall()
        if integrity != [('ok',)] or foreign:
            raise ValueError(f'Database check failed: {integrity}; foreign key violations {len(foreign)}')
        names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'")]
        counts = {name: db.execute('SELECT count(*) FROM "' + name.replace('"', '""') + '"').fetchone()[0] for name in names}
    return {'integrity': 'ok', 'foreign_key_violations': 0, 'table_counts': counts}

def create_backup(data: Path, destination: Path) -> dict:
    source = data / 'actionloop.db'
    if not source.is_file():
        raise ValueError('No native SQLite database at the specified data directory. PostgreSQL needs pg_dump.')
    if destination.exists():
        raise ValueError('Backup destination already exists; choose a new file.')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='actionloop-backup-') as temp:
        stage = Path(temp)
        with closing(sqlite3.connect(source)) as src, closing(sqlite3.connect(stage / 'actionloop.db')) as dst:
            src.backup(dst)
            dst.execute('PRAGMA journal_mode=DELETE')
        check = database_check(stage / 'actionloop.db')
        for directory in ('artifacts','reports','models'):
            artifacts = data / directory
            if not artifacts.is_dir(): continue
            for path in artifacts.rglob('*'):
                if path.is_symlink():
                    raise ValueError('Symlinks cannot be included in a backup.')
                if path.is_file():
                    target = stage / path.relative_to(data)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(path, target)
        files = [{'path': p.relative_to(stage).as_posix(), 'sha256': sha(p)} for p in sorted(stage.rglob('*')) if p.is_file()]
        manifest = {'format': 'actionloop-native-backup-v1', 'created_at': datetime.now(timezone.utc).isoformat(),
                    'files': files, 'database': check,
                    'notice': 'Unencrypted sensitive backup. JWT keys, API keys and plaintext passwords are excluded. SHA-256 detects corruption, not malicious re-signing.'}
        (stage / 'backup-manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
        with zipfile.ZipFile(destination, 'w', zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(stage.rglob('*')):
                if path.is_file(): archive.write(path, path.relative_to(stage).as_posix())
    if os.name != 'nt': destination.chmod(0o600)
    return {'status': 'created', 'file': str(destination), 'sha256': sha(destination), 'database': check}

def unpack_verified(archive: Path, target: Path) -> dict:
    with zipfile.ZipFile(archive) as z:
        if sum(i.file_size for i in z.infolist()) > 2_000_000_000:
            raise ValueError('Backup is too large for this local recovery tool.')
        names = z.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate archive entries')
        for name in names:
            if name != 'backup-manifest.json' and name != 'actionloop.db' and not any(name.startswith(prefix+'/') for prefix in ('artifacts','reports','models')):
                raise ValueError('Unexpected backup member')
            p = target / name
            if p.resolve() == target.resolve() or target.resolve() not in p.resolve().parents or '\\' in name:
                raise ValueError('Unsafe archive path')
        z.extractall(target)
    manifest = json.loads((target / 'backup-manifest.json').read_text())
    if manifest.get('format') != 'actionloop-native-backup-v1': raise ValueError('Unknown backup format')
    listed = {f['path'] for f in manifest['files']}
    if listed | {'backup-manifest.json'} != set(names): raise ValueError('Manifest member mismatch')
    for item in manifest['files']:
        if sha(target / item['path']) != item['sha256']: raise ValueError('Backup checksum mismatch')
    check = database_check(target / 'actionloop.db')
    if check != manifest['database']: raise ValueError('Restored database counts differ from backup manifest')
    return {'status': 'verified', 'database': check, 'files': len(listed)}

def verify_backup(archive: Path) -> dict:
    with tempfile.TemporaryDirectory(prefix='actionloop-restore-check-') as tmp:
        return unpack_verified(archive, Path(tmp))

def restore_backup(archive: Path, data: Path, confirmed: bool) -> dict:
    if not confirmed: raise ValueError('Stop the application, then supply --confirm-app-stopped. Existing data are never overwritten.')
    if (data / 'actionloop.db').exists() or any((data/d).exists() for d in ('artifacts','reports','models')):
        raise ValueError('Destination must not contain a database or artifacts. Move the old installation data aside first.')
    with tempfile.TemporaryDirectory(prefix='actionloop-restore-') as tmp:
        stage = Path(tmp); report = unpack_verified(archive, stage)
        # Never resume sessions restored from an older point in time.
        with closing(sqlite3.connect(stage / 'actionloop.db')) as db, db:
            names = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if 'sessions' in names: db.execute('UPDATE sessions SET revoked = 1')
            if 'users' in names: db.execute('UPDATE users SET token_version = token_version + 1')
        data.mkdir(parents=True, exist_ok=True)
        shutil.copy2(stage / 'actionloop.db', data / 'actionloop.db')
        for directory in ('artifacts','reports','models'):
            if (stage / directory).exists(): shutil.copytree(stage / directory, data / directory)
    return {**report, 'status': 'restored', 'sessions_revoked': True, 'destination': str(data)}

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['verify-data', 'backup', 'verify-backup', 'restore'])
    parser.add_argument('--data-dir', type=Path, default=ROOT / '.local')
    parser.add_argument('--file', type=Path)
    parser.add_argument('--confirm-app-stopped', action='store_true')
    args = parser.parse_args()
    if args.command != 'verify-data' and not args.file: parser.error('--file is required')
    if args.command == 'verify-data': report = verify_data()
    elif args.command == 'backup': report = create_backup(args.data_dir, args.file)
    elif args.command == 'verify-backup': report = verify_backup(args.file)
    else: report = restore_backup(args.file, args.data_dir, args.confirm_app_stopped)
    print(json.dumps(report, indent=2))
if __name__ == '__main__':
    try: main()
    except (ValueError, OSError, sqlite3.Error, zipfile.BadZipFile) as exc: raise SystemExit(f'Maintenance stopped: {exc}')
