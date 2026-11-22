# ActionLoop AI
### Intelligent Insights. Smarter Actions. Measurable Impact.

A runnable, local-first engagement-to-performance decision-support application. The central experience is **Observe → Diagnose → Recommend → Approve → Intervene → Evaluate → Learn**, with a persistent, context-aware **Ask ActionLoop** sidebar beside the dashboard.

**Release scope:** this is a new integrated implementation built from the supplied master specification and visual references. The prior application repository, historical datasets and independent-review evidence were not available. This package is therefore **not a verified in-place upgrade** of that codebase and does **not** claim that every item in the full enterprise specification is complete. See [scope and gaps](docs/SCOPE_AND_GAPS.md) and [feature coverage](docs/FEATURE_COVERAGE.md). All demonstration organizations, comments, observations, seeded approvals and outcomes are fictional.

## Start on a Windows PC — native mode

Install Python **3.13** with its launcher and pip, extract this entire archive to a writable folder, and double-click **`Start-ActionLoop.cmd`**. Keep the terminal open while using the application. The first launch creates an isolated virtual environment, installs pinned Python packages, generates unique local credentials, migrates and seeds the database, and serves the already-compiled React application.

Alternatively, from the extracted project folder:

```powershell
py -3.13 scripts/run_local.py
```

Open **`http://localhost:8080`**. The landing page leads into the workspace. Read **`credentials.local.txt`**, generated on your PC, for the different passwords for each account. Start with `admin@actionloop.local`; use `approver@actionloop.local` as a separate person/account during the approval demonstration.

A package-manager internet connection is required for the **first dependency installation**. After installation, the default application does not need an OpenAI account or a model download. Node.js is **not** required to run the included compiled frontend. Native mode uses **SQLite and local background tasks**; it does not pretend PostgreSQL, Redis or Celery are running.

On macOS/Linux, use `python3 scripts/run_local.py`, or `sh start-actionloop.sh`. If port 8080 is occupied, use `python scripts/run_local.py --port 8088`. Stop with Ctrl+C. Data remain under `.local/`; subsequent launches do not reset the dataset.

## Docker stack — separate deployment path

Docker configuration includes PostgreSQL + pgvector, Redis, FastAPI, Celery worker, Celery scheduler, and an Nginx frontend/reverse proxy. **This path was supplied but not executed in the build environment; Docker was unavailable.** Validate it on your PC before a demonstration that specifically depends on this stack.

```powershell
python scripts/setup.py
docker compose up --build
```

Open `http://localhost:8080`. Use the generated credential file. Stop with `docker compose down` **without `-v`** to preserve database volumes. Do not run native and Docker modes on the same port. They use separate databases and are not automatically synchronized.

## What is functional in the local implementation

| Workspace | Integrated behavior |
|---|---|
| Landing and executive dashboard | ActionLoop branding, 11 defined KPIs, historical comparisons, organizational drill-down, coverage disclosures and exports |
| Teams and analytics | Ten engagement dimensions, interpretable attention ranking, team and department comparisons, heatmaps, operational outcomes, correlations, lagged association, fixed effects and eight outcome distributions |
| Ask ActionLoop | Persistent resizable sidebar, seven bounded question families, authorized calculations, source citations, typed chart instructions, automatic chart/filter changes, cancellation and stale-response protection |
| Interventions | Editable evidence-linked proposals, separate approvals, version checks, owners, tasks, progress, fidelity and completion evidence |
| Impact and learning | Pre/post, difference-in-differences, matched comparison and interrupted-series calculation paths; explicit attribution limits; ROI assumption scenarios; separately reviewed lessons |
| Feedback and knowledge | Privacy-safe simulated theme aggregates; genuine independent annotation workflow; gated model training/evaluation; versioned document ingestion, approval, retrieval and deletion |
| Governance and operations | Tenant/team permissions, unique local passwords, JWT + rotating sessions, staged CSV/XLSX imports, audit trail, scoped report artifacts, backup/restore utilities and integrity checks |

The default assistant is a **deterministic analytical orchestrator**, not a hidden live LLM. Optional OpenAI integration performs constrained selection of already-calculated fictional evidence; it does not generate unrestricted answers, SQL or actions. The default retrieval combines keyword and **lexical hashed-vector** rankings, not semantic language-model embeddings. Optional local semantic embeddings and the PostgreSQL vector path are documented but were not executed here.

## Dataset included

The source manifest reconciles **15 CSV files and 30,505 rows**: 3 organizations, 11 business units, 27 departments, 84 teams, 16 quarters, 1,344 team-quarter observations, 13,440 dimension rows, 10,752 theme rows, **4,689 newly generated comments**, 44 interventions and related records. The latest simulated headcount across all organizations is 10,523. The principal demonstration organization has 60 teams and five units.

History spans **2022-Q4 through 2026-Q3**. The dashboard defaults to the latest data quarter, not the computer's current calendar quarter. The generator uses seed **731904**. CSVs are reference exports of the initial seeded fixture; startup regenerates the same statistical fixture, with installation-specific timestamps and some generated record IDs. It does not read or claim to recover absent historical project files.

All generated source rows are persisted. Unauthorized or small-cell data are intentionally not displayed or included in rollups. Raw comments feed the controlled annotation workbench, not the assistant or executive charts. “All data used” must not be interpreted as bypassing privacy or pretending that unreviewed comments are validated model findings.

```powershell
python scripts/maintenance.py verify-data
```

## Demonstrate the full decision loop

Sign in as an analyst or administrator, choose `2026-Q3`, and ask **“Which team needs attention this quarter, and why?”** Inspect the automatically focused team, evidence and editable proposal. Create a draft and execution task, submit it, then sign in separately as the approver to review and approve it. Return as the proposer to activate, confirm task completion, record fidelity and completion evidence, and run evaluation. Submit a lesson and approve it from the separate reviewer account. [The demonstration script](docs/DEMO_SCRIPT.md) includes the exact handoffs and interpretation boundaries.

## Validation and readiness

The release includes executable API/security/recovery tests, a strict TypeScript build, data checksums and a browser journey. Read [VALIDATION.md](docs/VALIDATION.md) and the machine-readable evidence in `artifacts/` for the actual final results and environment restrictions.

The browser test executed the real compiled React UI against the running FastAPI server through an **isolated HTTP test bridge** because the sandbox Chromium policy blocks native navigation. It does **not** certify native browser cookie/CORS behavior, a clean Windows installation, Docker services, external providers, production TLS, or organization-specific correctness. No real external model call was made.

This is a **synthetic local demonstration release, not production acceptance**. Production startup is deliberately gated. There is no fabricated organizational approval, empirical NLP score or attributable financial impact.

## Repository guide

```text
actionloop-ai/
  apps/web/                 React + TypeScript source, local runtime, compiled dist
  services/api/app/         FastAPI domains, SQLAlchemy models, analytics, agents, RAG
  services/api/migrations/  Alembic baseline migration
  services/api/tests/       Isolated API, permission, workflow and recovery tests
  data/synthetic/           Full reference CSV exports and SHA-256 manifest
  scripts/                  Setup, launcher, browser checks, backup/restore, reindex
  infrastructure/nginx/    Edge proxy and static frontend image
  docs/                    Product, architecture, contracts, security, operations
  artifacts/               Test evidence and screenshots (no live database/secrets)
  docker-compose.yml       Full local service composition
```

See [architecture](docs/ARCHITECTURE.md), [data dictionary](docs/DATA_DICTIONARY.md), [AI/RAG contracts](docs/AI_AND_RAG.md), [security](docs/SECURITY.md), [operations](docs/OPERATIONS.md), and [integration with the existing repository](docs/INTEGRATION_GUIDE.md).
