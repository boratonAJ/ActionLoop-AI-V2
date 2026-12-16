# ActionLoop AI v2 — installation and deployment

Application version: **2.2.0**. [Course delivery and optional hosting](README.md). Extract the entire ZIP; do not run files inside the ZIP viewer. This distribution contains the full app, not a patch. Credentials, API keys, model weights, virtual environments and private database files are intentionally not shipped.

## 1. New local installation

Use Python 3.13. Windows:

```powershell
py -3.13 scripts/run_local.py
```

Or double-click `scripts/startup/Start-ActionLoop.cmd`. macOS/Linux:

```bash
python3.13 scripts/run_local.py
```

The launcher creates `.venv`, installs pinned core dependencies, generates private secrets, applies migrations, initializes fictional data and launches both the application and its synthetic source service. First dependency installation requires internet access. Subsequent starts reuse installed dependencies and retain records.

Open `http://localhost:8080/sign-in`. Choose a workspace account or enter its email. Enter the matching password from this installation’s `credentials.local.txt`, or select **Use a sign-in file** and open that file. The browser fills the password for the selected email. Select **Enter workspace** to sign in.

To test another role, open **Your account → Sign out**. Choose **Analyst** to stage a dataset and **Approver** to review it in a separate session. Choose **Administrator** to inspect the full demo. Keep the credential file private. Use separate people for independent review during a real evaluation.

Stop with Ctrl+C. Port conflict: `python scripts/run_local.py --port 8185`. The source feed defaults to port 8090. Run only one native source service, or use `--no-simulator` with an independently configured service.

## 2. Upgrade an existing native v1 installation

Stop v1. Keep its folder as your rollback copy. Extract v2 into a different, non-nested folder and run this command **before starting v2**:

```powershell
py -3.13 scripts/import_v1_installation.py --from-directory "C:/Apps/actionloop-ai-v1" --confirm-app-stopped
py -3.13 scripts/run_local.py
```

On macOS substitute `python3.13` and the old folder path. The import takes a SQLite snapshot, copies private settings and relevant artifacts, but does not copy the virtual environment or overwrite v1. The additive migration preserves existing rows. The original 31-table row-hash preservation was tested. Do not copy a Docker/PostgreSQL installation with this native-only utility.

For an existing Docker installation, retain the same Compose project name and PostgreSQL/Redis named volumes, and back up the database before proceeding. v1 used a host `.local` bind mount for application artifacts; v2 uses the `appdata` named volume. Stop v1 writers, copy its private `.env` and `.local/credentials.json` into the clean v2 folder, run `scripts/setup.py`, set `V1_DATA_DIR` in `.env` to the absolute old `.local` path, then run:

```bash
docker compose --project-directory . -f deployment/compose/docker-compose.yml build api
docker compose --project-directory . -f deployment/compose/docker-compose.yml --profile tooling run --rm --no-deps import-v1-artifacts
python scripts/deploy.py local
```

The explicit one-time artifact migration copies reports/model artifacts with checksums and refuses overwrites. Do not run it after v2 creates new artifacts. Keep the old folder and protected backups. Do not delete any volumes. PostgreSQL/container upgrade execution was not tested in this build environment.

## 3. Enable real OpenAI requests

After local setup, run the appropriate interpreter:

```powershell
.venv\Scripts\python.exe scripts/configure_live.py
```

```bash
.venv/bin/python scripts/configure_live.py
```

The wizard asks for a Responses-compatible model available to your API project, current token prices, a hidden server-side API key and explicit `ENABLE`. It saves private `.env` settings. Configure a spending allowance with `--daily-usd 25 --requests 1000`; these are editable operating settings, not a product paywall. Choose amounts appropriate to your own API account and load test. The platform's billing/rate rules still apply.

Restart native mode with the settings saved by the wizard. In **Ask ActionLoop**, turn **Live AI** on and ask **What changed in engagement in 2026-Q3?** An accepted response shows **AI-assisted evidence presentation** alongside the locally calculated evidence.

Use a synthetic installation for provider testing. The API key is never entered in a browser field. `store=false` is requested, but that setting does not independently grant contractual zero-data-retention treatment.

Paid acceptance, using the same interpreter:

```bash
python scripts/acceptance.py --gate live --allow-paid-live --base-url http://localhost:8080
```

The command makes one paid test request. Provider authorization/model access and an actual successful response are prerequisites; a configured flag is not a pass.

## 4. Install local semantic retrieval

Stop native mode. Run with the `.venv` interpreter:

```bash
python -m pip install -r services/api/requirements-semantic.txt
python scripts/install_semantic_model.py
python scripts/reindex_knowledge.py --organization org_demo --confirm
python scripts/reindex_knowledge.py --organization org_care --confirm
python scripts/reindex_knowledge.py --organization org_factory --confirm
```

The installer downloads a pinned public 384-dimensional model revision, checks dimensions, records file hashes and updates `.env`. Model weights are not bundled. Runtime downloads are disabled. Restart the app and run `python scripts/acceptance.py --gate semantic`.

`EMBEDDING_PROVIDER=hash` is a lexical baseline, never semantic validation. `RETRIEVAL_VECTOR_BACKEND=numpy` forces the exact NumPy path; `pgvector` forces the PostgreSQL path and fails on SQLite rather than silently falling back. `auto` selects by database. Assess semantic relevance and PostgreSQL execution separately.

## 5. Run the complete container stack locally

Install a compatible Docker Engine/Desktop with Compose v2, then run from the root:

```bash
python scripts/deploy.py local
```

To build semantic dependencies and install the pinned model too:

```bash
python scripts/deploy.py local --semantic
```

This invokes the explicit migration/initialization job and starts PostgreSQL/pgvector, Redis, API, worker, scheduler, source simulator and web. Native mode and Docker web cannot both bind port 8080. Read local generated credentials from the host. Docker image builds and model downloads need internet.

```bash
python scripts/deploy.py local --action status
python scripts/deploy.py local --action logs
python scripts/deploy.py local --action down
```

The down action intentionally does not remove data volumes. The [submission report](../../FINAL_SUBMISSION_REPORT.md) records the hosted Docker evidence. Verify the stack in your target environment before sharing it.

## 6. Host on a Linux server with HTTPS

For an optional EC2 deployment, see the [AWS Learner Lab reference](AWS_LEARNER_LAB.md). The course demonstration uses the local launcher.

For browser access, hosted accounts, and optional API keys, use the [hosted prototype guide](../.legacy/HOSTED_PROTOTYPE.md).

Use an approved Linux server with Docker/Compose, a domain name and DNS pointing at the server. Permit inbound 80/443 for the Caddy TLS edge and restrict administrative access. Do not open database, Redis or API ports. Copy the application, not a developer's database or secrets, to the host.

```bash
python3 scripts/deploy.py production --domain app.YOUR-DOMAIN.com --semantic
```

Replace the hostname with your actual DNS name. The command creates private `.env.production`, enables production validation and secure cookies, builds the production frontend, obtains an HTTPS edge configuration and preserves named volumes. Certificate issuance still depends on real DNS/connectivity. This is a single-host design, not high availability.

Configure live AI in the production environment separately:

```bash
python3 scripts/configure_live.py --env-file .env.production
python3 scripts/deploy.py production --action up --no-build
```

For repeat deploys keep the same hostname, private settings and Compose project. Do not publicly expose local demo credentials. Use invite-only network access while acceptance is pending. Run acceptance from a machine with core/test dependencies against `https://app.YOUR-DOMAIN.com`.

The production web build bundles the versions pinned by the npm lockfile. See [Testing and validation](../TESTING_AND_VALIDATION.md) for the build and browser commands and the [submission report](../../FINAL_SUBMISSION_REPORT.md) for results by commit.

## 7. Exercise the new functionality

For a single case you can type through, from the first manager question to the approved evaluation decision, open the [workload case](../guides/WORKLOAD_CASE.md).

Governance → **Source systems** → Add synthetic connector → Pull next source page → inspect validation → Publish validated source page. Repeat to apply another versioned correction.

Impact & learning → **Multi-team trials** → select beneficial/null/harmful → Load synthetic trial → inspect/edit inputs → Calculate & save trial. Sign in as the separate approver to review it.

Impact & learning → **Finance reconciliation** → select that reviewed trial → Load synthetic cost ledger → inspect/edit sources and costs → Reconcile & submit ledger → separate review. Capacity value is excluded from cash ROI. The fictional source lines do not prove real company savings.

The original dashboard → Ask → cited evidence → intervention draft → separate approval → execution → evaluation → reviewed learning workflow remains available.

## 8. Read the acceptance report before a public launch

See `docs/release-v2/VERIFICATION.md` and `docs/release-v2/DEPLOYMENT_AND_ACCEPTANCE.md`. External provider, actual semantic model, PostgreSQL, Docker, clean Windows/macOS and native browser/HTTPS tests must be recorded independently. This ZIP does not manufacture a production sign-off.

## Optional model verification

Use the Phase 7 runbook for an offline model preview or one controlled live request in WSL. [Optional live model runbook](../.legacy/PHASE_7_LIVE_MODEL.md)

## Evaluation and judge evidence

The presenter guide follows a fictional case through the standard dashboard, assistant, and intervention screens. [Presenter guide](../.legacy/PHASE_9_JUDGE_WALKTHROUGH.md)

Review the Phase 8 results, documented scenarios, and reproduction commands for the offline assistant evaluation. [Evaluation and trust package](../.legacy/PHASE_8_TRUST_EVALUATION.md)
