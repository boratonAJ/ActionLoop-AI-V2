# Deployment, acceptance and recovery

## Release decision

A passing calculation suite does not establish live-provider behavior, native browser policy behavior, semantic relevance, PostgreSQL correctness, container recovery or clean desktop installation. Run and record these separately. The supplied release is **2.0.0-rc1**, not a pre-approved production certificate.

The included `acceptance.py` reports **passed**, **failed** or **blocked** per executed gate. An omitted gate is not accepted. Smoke gates are labeled with their actual scope and must not substitute for broader operational or statistical reviews. Reports include the target URL, platform, release and evidence. Keep deployment-specific traces private and redact tokens, passwords, raw prompts and personal data.

## Preparation

Use a disposable synthetic environment for write tests. Install test dependencies in the application virtual environment:

```bash
python -m pip install -r services/api/requirements-test.txt
python -m playwright install chromium firefox webkit
```

Commands below use that interpreter. For a Docker-only host, create a separate QA virtual environment and install `httpx` and `playwright`; the app image itself does not need browser tooling. Windows/Linux/macOS browser prerequisites must be satisfied on the target; a Linux UI render is not desktop acceptance.

## Individual gates

```bash
python scripts/acceptance.py --gate api --base-url http://localhost:8080
python scripts/acceptance.py --gate live --allow-paid-live --base-url http://localhost:8080
python scripts/acceptance.py --gate semantic --base-url http://localhost:8080
python scripts/acceptance.py --gate pgvector --base-url http://localhost:8080
python scripts/acceptance.py --gate docker --base-url http://localhost:8080
python scripts/acceptance.py --gate browser --browser chromium --base-url http://localhost:8080
```

Use a distinct `--output artifacts/your-gate.json` for each result; the default report is replaced on subsequent runs. For the production overlay add `--target production` and the exact HTTPS origin. Credentials come from private `.local/credentials.json` or `ACTIONLOOP_TEST_PASSWORD` for the supplied `--email`; no credential is included in the report. Browser logout tests revoke the selected account's sessions; use a test account, not an active user's session.

| Gate | Automated scope | Additional sign-off evidence |
|---|---|---|
| API | Health, authentication, authorized dashboard, anonymous denial | Full roles, tenant boundaries and required use cases on target data |
| Live | One paid real request, provider ID, rendered validated narrative, evidence IDs | Held-out/adversarial cases, refusal/timeout/budget failures, latency/cost, secure payload review |
| Semantic | Actual configured sentence-transformer artifact and successful retrieval | Independent labeled query set, paraphrases/negatives, Recall@k/nDCG, thresholds, model license/revision |
| pgvector | Actual PostgreSQL and reported vector retrieval path | Extension/index metadata, NumPy parity, authorization/lifecycle, query plan, filtered recall, persistence/restore |
| Docker | Real container state/health and Celery-produced report | New empty volumes, scheduler job, restart persistence, failure recovery, rollback, isolated restore |
| Browser | Native navigation, CSP, cookie flags/path, refresh header/rotation, logout/token rejection | Hostile cross-origin behavior, expiry/concurrent tabs, full workflow, CSP console, real Safari where required |
| Windows/macOS | Provided CI definitions and native launch scripts | Clean machines with no inherited cache/virtualenv; native and Docker; intended CPU/browser matrix |

`--gate all` does not authorize a paid call unless `--allow-paid-live` is also supplied. Missing prerequisites are **blocked**, never a synthetic pass.

## Workflow tests

```bash
python scripts/browser_test.py --base-url http://localhost:8080
python scripts/browser_test.py --base-url http://localhost:8080 --platform-workspaces
python scripts/platform_http_test.py --base-url http://localhost:8080 --confirm-synthetic-writes
```

The first covers the original manager-to-learning workflow. The second covers the new trial, finance and source UI controls. The third makes actual HTTP requests through the API and source simulator and changes fictional source records. On a release target use ordinary browser transport: **do not pass `--isolated-transport` for native browser acceptance**. That explicit fallback is only a UI-rendering/application integration test for environments that prohibit navigation. Its results are labeled and cannot validate cookies, CORS or TLS.

## Separate retrieval matrix

Test four combinations on isolated datasets: hashed lexical + NumPy, hashed lexical + PostgreSQL, semantic + NumPy, and semantic + PostgreSQL. A PostgreSQL result with lexical vectors is not semantic success. Model downloads and shape checks are not relevance evaluation. Use the same immutable model revision to compare paths. Test document replacement, expiry, deletion, role restriction and exact authorized team scope before and after reindexing.

The PostgreSQL candidate query is shaped for nearest-neighbor index use, but indexes/filtered recall need actual plans and measurements. The lexical portion currently materializes the eligible corpus and should be load-tested; there is no arbitrary 5,000-chunk truncation, but hardware remains finite.

## HTTPS deployment and secrets

Use `scripts/deploy.py production --domain <your-hostname>` rather than setting the old v1 `ENVIRONMENT=production` alone. Production validation requires PostgreSQL, Redis, explicit HTTPS origins, secure cookies and strong secrets. The initializer uses migration-owner credentials; normal API/worker services use a separate DML runtime role without database/role creation privileges. PostgreSQL and Redis are private services with persistent volumes. Runtime containers drop capabilities and run as non-root where configured; the explicit initialization job has the limited privilege needed to read host secret files.

The Nginx web proxy preserves the trusted HTTPS forwarding scheme. Uvicorn trusts the exact configured internal web address, not all incoming proxy headers. Keep the dedicated network/subnet consistent or explicitly update the trusted address configuration. Caddy handles the public TLS edge; certificate/DNS/firewall success must be demonstrated on the real host. Host and backup encryption is the operator's responsibility; a Compose volume is not an assertion of encrypted storage.

Secrets live in private environment files or supported file-backed settings, never React bundles. The source registry contains URL and token-variable names only; token values belong in private `.env.connectors`/secret storage. `.dockerignore` and `.gitignore` exclude private environment files and local databases. API-key rotation requires new server configuration and process/container recreation. Do not print rendered `docker compose config` output: it can include secrets; use `config --quiet` for validation.

The production frontend has its own networked build using pinned direct npm versions. Generate and retain its lockfile/SBOM in your build pipeline, review transitive dependencies/licenses and run vulnerability checks before promotion. The bundled native preview runtime is inherited from v1 and includes a pre-release ReactDOM identifier; do not treat the offline-preview asset as the accepted hosted production build. This build environment could not fetch npm/Python packages, so clean dependency resolution and hosted React rebuild remain unverified.

## Native backup and restore

Stop application writers. The existing `scripts/maintenance.py` supports checksum verification, SQLite backup and isolated restoration. Backups contain sensitive records and password hashes, but not plaintext setup secrets; store them with approved encryption/access controls. Preserve server secrets separately in a secret manager. Never restore over a running database.

```bash
python scripts/maintenance.py --help
python scripts/maintenance.py verify-data
```

See the retained operations guide and CLI subcommand help for destination parameters. Restoring the SQLite backup into a new folder revokes old sessions and increments token versions. Test a workflow against the restored installation, not only its checksum.

## PostgreSQL recovery

Use the correct Compose files/environment for the target. Stop API/worker/scheduler/web writers before a coordinated database/artifact backup; keep the database available. Do not destroy volumes.

```bash
python scripts/postgres_recovery.py backup --target production --file backups/actionloop-release.zip --confirm-writers-stopped
python scripts/postgres_recovery.py verify-restore --target production --file backups/actionloop-release.zip
```

The utility captures a PostgreSQL custom-format dump, selected application artifact directories and hashes. The drill restores into a new randomly named database, compares key table counts, checks artifact integrity and removes only that temporary database. It never overwrites the live database. This is not yet a restored application test: deploy an isolated app against an isolated restored database/artifact volume, verify auth/evidence/workflows, record recovery duration and compare with agreed objectives. The PostgreSQL utility has not been executed in the build environment.

Do not automatically downgrade after a failed rollout. Stop writers, preserve logs, identify whether schema/data writes occurred and choose a tested forward fix or restore the compatible code/database/artifact snapshot. A code-only rollback is safe only when its schema contract remains compatible.

## Operational acceptance still needed

Record clean installation, source-system ownership/permissions, actual providers, dependencies, secret rotation, backups, restore drills, concurrency/load limits, monitoring/alerts, scheduler execution, outage behavior, incident ownership, access review and deletion/retention rules. Enterprise SSO, high availability and managed object storage are not supplied as accepted features. Default logging/health/audit endpoints are useful diagnostics, not a fully managed monitoring service.

## Technical references used for the upgrade

OpenAI Structured Outputs and Responses API documentation: https://developers.openai.com/api/docs/guides/structured-outputs and https://developers.openai.com/api/reference/resources/responses/methods/create . JSON shape validation is distinct from verifying claims.

OpenAI data controls: https://developers.openai.com/api/docs/guides/your-data . `store=false` is not itself Zero Data Retention authorization.

Docker production overrides and secrets: https://docs.docker.com/compose/how-tos/production/ and https://docs.docker.com/compose/how-tos/use-secrets/ . Deployment and host permissions require actual target testing.

pgvector query/index guidance: https://github.com/pgvector/pgvector . Confirm index use and filtered recall rather than infer performance from installed extension metadata.

Playwright browser installation/coverage: https://playwright.dev/python/docs/browsers . Native browser-engine testing and actual Safari acceptance are distinct.
