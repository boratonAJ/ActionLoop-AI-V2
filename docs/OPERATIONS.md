> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Installation, development, backup and troubleshooting

## Native installation

Extract the ZIP completely into a writable local folder. Use Python 3.13; the build environment verified Python 3.13.5. From the project root, run `python scripts/run_local.py`, or the Windows/macOS/Linux launcher documented in the README. The script creates `.venv`, installs the pinned core requirements, generates secrets if absent, runs Alembic, seeds once and starts Uvicorn on loopback. The frontend is already compiled. First-time package installation needs network access. A fresh Windows package installation was not executed in this Linux build environment.

The generated `.env`, `credentials.local.txt`, `.local/credentials.json` and `.local/actionloop.db` are private installation state and intentionally absent from the distributable ZIP. Startup never deletes an existing organization or resets an existing password. The plaintext credential file contains the original generated passwords; after changing a password in the UI, the old file entry is no longer valid. Protect or securely remove the plaintext file after documenting credentials appropriately.

`--port 8088` changes the loopback listener and allowed native origins. Do not manually launch with an arbitrary Origin setting. `--skip-install` skips pip only after dependencies exist in `.venv`. It does not make a new empty environment runnable. Native mode deliberately forces SQLite/local jobs rather than reusing Docker's container hostname. Native and Docker databases are separate.

## Docker installation

Run `python scripts/setup.py`, then `docker compose up --build`. Compose creates database and Redis volumes; the API runs the baseline migration and seed before becoming healthy. The worker and scheduler depend on the API health check. Nginx serves the same compiled frontend and proxies API requests. Only loopback port 8080 is published. `.local` is mounted for generated credentials, reports and model artifacts. On Linux, run setup as your normal account so bind-mounted file permissions match `LOCAL_UID`/`LOCAL_GID`.

This configuration was not executed here. Validate image availability, pinned Python-extra compatibility, Docker permissions, container health, PostgreSQL migrations, native vector retrieval, Redis authentication, worker retries and Nginx/browser behavior on the intended machine. No SQL/Redis host ports should be published. Do not use `docker compose down -v` unless intentionally deleting the local Docker databases.

Useful commands:

```text
docker compose ps
docker compose logs --tail=100 api worker scheduler web
docker compose stop
docker compose start
docker compose down
```

Logs should not be pasted publicly if users entered confidential content. This release has request-duration headers, health checks, audit records and visible job states, not a fully installed Prometheus/Grafana/APM stack.

## Rebuild frontend

The shipped `dist` works without Node. To edit TypeScript/CSS, use Node and install the build dependency in `apps/web`:

```text
cd apps/web
npm install
npm run build
npm run typecheck
```

`build.cjs` uses TypeScript to compile local ES modules and copies local runtime/style/assets. There is no runtime CDN. React and ReactDOM were vendored from the installed JupyterLab frontend assets because network package installation was unavailable in the build sandbox. The runtime reports React 18.2.0 and ReactDOM `18.2.0-next-9e3b772b8-20220608`. Upstream MIT notices are included. This is an auditable offline dependency choice, not a claim that these versions are the newest or security-audited. Replace the vendor runtime with a reviewed pinned production distribution before an enterprise release, then rerun all browser tests.

## Run tests

Install `requirements-test.txt` in the same Python environment. From `services/api`, run:

```text
python -m pytest -q --junitxml=../../artifacts/pytest.xml
```

Tests generate an isolated temporary fictional database and do not use your installed database. For normal browser E2E on your machine, install Playwright's Chromium (`python -m playwright install chromium`), start ActionLoop separately, and from the root run:

```text
python scripts/browser_test.py --base-url http://localhost:8080
```

Use only the disposable fictional installation: the browser test creates interventions and learning records. It needs the local generated credentials. `--smoke-only` limits it to rendering, navigation and attention/evidence checks. The build-environment evidence used `--isolated-transport`; that mode exists solely to render actual compiled React against a real HTTP bridge when native browser navigation is policy-blocked. Run **without that flag** for target-machine cookie/navigation acceptance.

## Integrity and backups

Verify every bundled reference CSV count and SHA-256:

```text
python scripts/maintenance.py verify-data
```

Stop writers before backup for a consistent database-plus-artifact snapshot. Native SQLite backup uses SQLite's backup API, not a copy of a live WAL file. It includes `.local/actionloop.db`, reports/models/artifacts where present, an inventory and per-file checksums. It excludes `.env` and plaintext credential files.

```text
python scripts/maintenance.py backup --file backups/demo-before-review.zip
python scripts/maintenance.py verify-backup --file backups/demo-before-review.zip
```

Restore verification extracts into a temporary directory, checks every checksum, SQLite integrity, foreign keys and table counts. Backups are **unencrypted** and contain sensitive database content/password hashes. Protect them separately from the source ZIP.

To restore, stop the app, move the old `.local/actionloop.db` and report/model/artifact directories aside, preserve the installation's configuration and known credentials, and restore into the now-empty destination. The tool refuses to overwrite an existing database/artifact directory and revokes restored sessions:

```text
python scripts/maintenance.py restore --file backups/demo-before-review.zip --confirm-app-stopped
```

A different `--data-dir` can be used for an isolated recovery exercise. The tool trusts the local operator's app-stopped confirmation; it is not a distributed lock. Recovery does not invent new matching passwords for a restored database. Keep the valid passwords securely outside the backup.

PostgreSQL uses a different workflow. Use a custom-format `pg_dump`, copy out the dump, preserve local report/model artifacts and restore into a separate disposable PostgreSQL database with the same extension/schema dependencies. For example, the local container can create the dump with:

```text
docker compose exec db pg_dump -U actionloop -d actionloop -Fc -f /tmp/actionloop.dump
docker compose cp db:/tmp/actionloop.dump backups/actionloop.dump
```

These PostgreSQL commands are provided for target-environment validation; they were not executed here. Do not treat SQLite recovery evidence as PostgreSQL disaster-recovery evidence.

## Jobs and maintenance

Report requests are idempotent per user, organization, quarter and day, and produce immutable scope-specific JSON artifacts. Native mode uses in-process background execution; Docker uses Celery/Redis. Failed/expired-running jobs can be retried through the authorized request. This is not a formally proven exactly-once distributed execution system. UI states and artifact hashes expose completion/failure.

Celery beat schedules housekeeping; native mode does not run a hidden scheduler. To perform it manually, activate the environment, change to `services/api`, and run `python -c "from app.jobs import housekeeping; housekeeping()"`. Housekeeping removes expired sessions/login attempts and old conversations, not every business record. Reindex knowledge using `scripts/reindex_knowledge.py` after an embedding change; back up and stop writers first.

## Troubleshooting

| Symptom | Action |
|---|---|
| `python` or `py` not found | Install/configure the supported Python runtime and reopen the terminal |
| pip cannot reach a package index | Restore approved package access; first install is not fully offline |
| Port 8080 already in use | Start native mode with `--port 8088`, or stop the conflicting local service |
| Login fails after a password change | Use the changed password; the generated text file is not a live password vault |
| 401 after session reuse | Sign in again; the family was invalidated deliberately |
| 403 during approval | Use a different authorized approver, not the proposer account |
| 409 during transition/edit | Reload the intervention; another action changed its version or state |
| Evaluation cannot run | Check completed tasks, explicit completion evidence, planned periods and eligible comparison data |
| No values for a small team | Expected privacy behavior; do not reduce the threshold to bypass it |
| No live-model toggle | Consent, server key, model, prices and budgets are all required; default mode works without them |
| `MODEL_UNAVAILABLE` | Obtain real independent annotations and adjudication; do not fabricate metrics to clear the gate |
| Semantic retrieval requests reindex | Restore the prior embedding configuration or reindex with the approved local model |
| Docker cannot write `.local` | Check normal-user ownership and UID/GID mapping; do not solve this by making secrets world-readable |

OpenAPI JSON is served at `/api/openapi.json` and a static copy is included under `docs/api/`. FastAPI's `/api/docs` interactive viewer uses its standard external UI assets and is not guaranteed offline; the main application itself uses local assets only.
