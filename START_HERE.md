# ActionLoop AI 2.2.0 — Growth Measurement Upgrade

This complete application extends the merged 2.1.0 capstone release with direct growth measurement, dated waves with independently reviewed publication, implementation evidence, governed pilot protocols and honest inconclusive learning. The compiled React frontend is included. Use this directory as the application root.

Start with [GROWTH_UPGRADE_GUIDE.md](GROWTH_UPGRADE_GUIDE.md) for the feature walkthrough and [the current verification record](docs/testing/growth-release/VERIFICATION.md) for executed checks and environment limits. The current migration head is `0006_growth_measurement`; the earlier branch histories and [2.1 merge report](MERGE_REPORT.md) remain preserved.

## New local installation

Use Python 3.11 or newer. Python 3.13 is the existing Windows launcher default; the merged release was exercised with Python 3.12 on Linux. First launch needs internet access to install the pinned Python dependencies. Node.js is only needed when editing/rebuilding the frontend.

macOS or Linux:

```sh
python3 scripts/run_local.py
```

Windows:

```powershell
py -3.13 scripts/run_local.py
```

Alternatively, use `Start-ActionLoop.cmd` on Windows or `sh start-actionloop.sh` on macOS/Linux.

The launcher creates its virtual environment and private configuration, applies additive migrations, initializes a new fictional demonstration database, and starts the API, compiled frontend and synthetic source service. Startup retains an existing populated database. Open **http://localhost:8080** and choose **Open workspace**. Read the locally generated `credentials.local.txt` for the separate account passwords.

Use `admin@actionloop.local` or `analyst@actionloop.local` for analysis and proposals. Use `approver@actionloop.local` in a separate session for independent review. The fictional accounts are not evidence of independent real-world reviewers.

Keep the terminal open. Stop with Ctrl+C. For an occupied application port:

```sh
python3 scripts/run_local.py --port 8088
```

The source simulator normally uses port 8090. `--no-simulator` omits it when a separately configured source is already running. Linux/WSL users may use `--restart` to stop only this directory's matching native API process; other systems require stopping its original terminal first.

## Upgrade an existing native installation

Keep your existing installation intact and transfer its private state explicitly. The upgrade package contains source, compiled assets and fictional examples, with no installation passwords or active database.

1. Stop the original application and its simulator. Keep the original folder as a rollback copy.
2. Extract this release into a separate, non-nested folder. Do not start it yet.
3. From the new release root, run:

```sh
python3 scripts/import_installation.py --from-directory "/absolute/path/to/old-actionloop" --confirm-app-stopped
```

On Windows, use `py -3.13` and the actual old Windows folder path. The old name `scripts/import_v1_installation.py` remains a compatible entry point.

The importer takes a SQLite backup and copies the supported state: `.env`, `.env.connectors`, `credentials.local.txt`, **`config/email.env`**, root-level `models/`, `.local/credentials.json`, `.local/source-systems.json`, `.local/reports/`, `.local/artifacts/` and `.local/models/`. It retains the source folder, refuses an already initialized target, and rejects symlinks in copied private state. It does not copy the old virtual environment or arbitrary external files. The source database must be the standard native `.local/actionloop.db`; the native launcher explicitly uses this database.

4. Before starting, review custom absolute paths and any `ACTIONLOOP_DATA_DIR` setting in the copied private configuration. Transfer any separately managed data/model/secret files explicitly and point the new installation at the intended locations. Keep the original folder and its private configuration intact for rollback.
5. Start the new release, confirm **2.2.0** at `/api/health`, then sign in with the retained credentials and inspect existing interventions, reports and settings:

```sh
python3 scripts/run_local.py
```

Alembic recognizes either the reporting revision (`0003_management_reporting`) or the competition revision (`0004_dataset_onboarding`), applies the missing branch, and joins both at `0005_unified_release`, then applies `0006_growth_measurement`. Existing domain rows and frozen report evidence are not backfilled or rewritten. Existing lessons receive three defaulted metadata fields; new fictional growth tables are seeded only by the explicit synthetic bootstrap path. Do not downgrade the unified database into an old code folder; use the stopped original folder/backup for rollback.

### Existing intervention records

New proposals require an implementation window, follow-up windows after implementation, a review date and safeguards. Operational plans use quarters; registered growth plans may use explicit dated waves. Existing drafts need an explicit edit before submission. For a submitted or under-review proposal, request a revision, return it to draft, edit, and obtain fresh independent approval. An already approved record with a genuine current-version independent decision can still launch. An old synthetic status label alone does not substitute for an approval decision.

Existing active/completed/evaluated records and their evidence remain available. A final closure records the latest authorized evaluation and a disposition: Continue, Adapt, Stop or Inconclusive. Missing or incompatible comparisons must stay inconclusive.

## Demonstrate growth measurement

Open **Growth** for Results & coverage, Measure definitions, Waves & imports, Delivery evidence and Pilot protocols. Follow the full [growth walkthrough](GROWTH_UPGRADE_GUIDE.md#walk-through-the-growth-objective), or use the [fictional CSV/XLSX/JSON examples](data/growth-examples/README.md). A custom growth measure is distinct from authorized external Q12 data.

## Demonstrate the preserved decision loop

1. **Observe:** choose a quarter, organization scope and metric on Dashboard. Open a metric/chart question to carry that exact context into Ask ActionLoop.
2. **Diagnose:** inspect the local calculation, eligible sample, limitations and approved guidance. Answer a clarification when the question is ambiguous.
3. **Recommend:** verify a finding, compare the proposed actions and create an editable intervention linked to the evidence.
4. **Approve:** submit it; a different authorized account reviews the current version and approves it.
5. **Intervene:** launch, complete tasks, record check-ins or concurrent events, and provide fidelity and completion evidence.
6. **Evaluate:** calculate a supported pre/post or comparison design; retain uncertainty and distinguish observed change from attributable effect.
7. **Learn:** record and independently review a lesson; review the latest evaluation before recording the final disposition.
8. **Report:** create an insight, progress, outcome or executive report, freeze its evidence through independent review, queue a preview, and acknowledge it from an authorized recipient account.

Governance also provides the newer **dataset onboarding** flow: upload CSV/XLSX, map columns, inspect validation and privacy-safe aggregates, obtain independent review, and publish supported observations. Survey-only files do not fabricate missing operational outcomes. The existing source connectors, direct staged imports, annotation workbench and governed knowledge documents remain available. The supplied sample CSV uses `2034-Q3`; first register that quarter under **Governance → Data quality & ingestion → Reporting period registry** if it is absent. See [the sample walkthrough](docs/PHASE_6_DATA_ONBOARDING.md) for the independent publisher handoff.

Impact & learning retains multi-team trial analysis and financial reconciliation, including editable full inputs, source references, independent review and safeguards against double counting. Financial scenarios and synthetic trials are not verified company savings.

## Email and optional AI

Email defaults remain `EMAIL_PROVIDER=console` and `EMAIL_LIVE_ENABLED=false`. No mailbox is contacted in preview mode. Configure supported SendGrid, SES or SMTP delivery only through private server settings and the existing [email guide](docs/EMAIL_CONFIGURATION.md). The review/queue/acknowledgment workflow remains distinct from delivery and demonstrated impact.

The assistant works locally without an external model. Optional OpenAI or local classroom Azure configuration is described in [Phase 7](docs/PHASE_7_LIVE_MODEL.md). The new installer defaults to explicit egress approval disabled. Existing private settings are retained. An offline mock is labeled as a preview and must not be presented as a successful external-model call. Current verification used mocked provider transport and sent no paid model requests.

The delivered release retains the baseline local embedding model files and semantic-installation tooling. The native importer also preserves an existing installation's supported local model directories. Semantic dependencies and configuration remain optional; default lexical/hash retrieval does not require model loading and is not proof of semantic-model or PostgreSQL-vector acceptance.

## Developer verification

Install the core/test requirements into an isolated environment. From the release root:

```sh
python scripts/verify_release.py
python -m pip install -r services/api/requirements-core.txt -r services/api/requirements-test.txt
python -m pytest services/api/tests scripts/tests -q
python scripts/evaluate_assistant.py --output artifacts/assistant-benchmark.json
python scripts/maintenance.py verify-data
```

From `apps/web`:

```sh
npm ci --ignore-scripts --no-audit --no-fund
npm run typecheck
npm run build:production
```

Run `python scripts/verify_release.py` before first launch, before the benchmark writes its output, and before a source rebuild; legitimate generated artifacts or rebuilds can change files covered by the release hashes. The exact backend command and UI/HTTP harness commands are recorded in `docs/testing/growth-release/VERIFICATION.md` and `scripts/testing/README.md`. Browser-policy checks require an available browser binary and remain a separate gate from DOM interaction tests.

## Docker, hosted systems and remaining gates

The retained Docker path uses PostgreSQL/pgvector, Redis, Celery, Nginx and the same application source. Keep the same Compose project, existing database volumes and private settings for a Docker upgrade; back up before migration. The native importer is for SQLite installations only. Compose 2.30+ is required by the existing raw email configuration declaration.

The current Linux environment passed seven fresh source-archive native-launcher checks, including restart and retained state, using a preinstalled Python environment and `--skip-install --no-simulator`. That disposable test archive omitted optional model weights; the delivered full release retains them. First-time network dependency installation and source-simulator startup through that launcher were not exercised. Actual loopback HTTP and compiled React interactions through jsdom were verified separately.

Native-browser acceptance was blocked by a missing executable and denied standard download; no native-browser screenshot, responsive-layout or cookie/CORS/CSP acceptance is claimed. Docker, Windows/macOS operation, container services, cloud hosting, live email and real model responses remain target-environment checks. Run the supplied acceptance checks in those environments before claiming acceptance there. No deployed service was changed by this source merge.
