# ActionLoop AI

### Intelligent Insights. Smarter Actions. Measurable Impact.

ActionLoop AI is a local-first decision-support application that connects employee engagement signals with organizational outcomes and accountable interventions. Its central workflow is **Observe → Diagnose → Recommend → Approve → Intervene → Evaluate → Learn**, supported by a persistent, context-aware **Ask ActionLoop** sidebar.

> **Demonstration scope:** This is a new integrated implementation using fictional organizations, observations, comments and workflow records. It is not a verified upgrade of a previous application or a production-accepted system. The previous source repository, historical datasets and independent-review evidence were unavailable. See [scope and gaps](docs/SCOPE_AND_GAPS.md) and [feature coverage](docs/FEATURE_COVERAGE.md).

## Business scenario

An organization wants to understand which teams may need attention, decide what to do, and learn from the results. Engagement trends alone do not explain why a team is struggling or prove that an intervention caused an outcome. Decision-makers need shared evidence, appropriate privacy controls, a clear approval process and a way to record what actually happened.

In the fictional demonstration, an analyst or administrator reviews the latest quarter and asks **“Which team needs attention this quarter, and why?”** ActionLoop ranks eligible teams using factors such as deterioration, persistence, operational outcomes, dimension concerns and response coverage. The user can inspect the supporting evidence and create an editable intervention proposal.

A separately authorized approver reviews the proposal. Once approved, the owner records tasks, progress and completion evidence. An analyst can then evaluate the observed change against an appropriate design, document limitations and submit a lesson for separate review. This connects insight to an accountable decision without treating correlation, a modeled scenario or a simulated result as proof of real-world impact.

**Decision loop:** Observe trends → Diagnose concerns → Recommend an intervention → Approve independently → Intervene and record execution → Evaluate results → Review and reuse lessons.

## What the application provides

| Area | Capabilities |
|---|---|
| Dashboard and teams | KPI definitions, historical comparisons, organizational drill-down, engagement dimensions, team rankings and coverage disclosures |
| Analytics and feedback | Outcome distributions, correlations, lagged associations, fixed effects, and privacy-safe simulated feedback themes |
| Ask ActionLoop | Context-aware questions, authorized calculations, evidence citations, typed chart instructions, automatic chart/filter changes and stale-response protection |
| Interventions | Evidence-linked proposals, separate approvals, version checks, owners, tasks, progress, fidelity and completion evidence |
| Impact and learning | Pre/post, difference-in-differences, matched comparison and interrupted-series calculations; ROI assumption scenarios; separately reviewed lessons |
| Growth and development | Versioned measures, CSV/Excel/JSON staging, independent publication and team-level coverage |
| Management reporting | Scoped evidence snapshots, independent review and recorded delivery or acknowledgment |
| Governance and operations | Tenant/team permissions, JWT and rotating sessions, staged CSV/XLSX imports, audit trail, governed documents, scoped report artifacts and backup/restore utilities |

The default assistant is a **deterministic analytical orchestrator**, not a hidden live LLM. Optional OpenAI integration performs constrained selection of already-calculated fictional evidence; it does not generate unrestricted answers, SQL or actions. Default retrieval combines keyword and **lexical hashed-vector** rankings, not semantic language-model embeddings. Optional local semantic embeddings and the PostgreSQL vector path are documented but were not executed here.

## Getting started

For a course demo on an existing EC2 instance, follow the [AWS Learner Lab guide](docs/AWS_LEARNER_LAB.md).

### Native mode

On Windows, install Python **3.13** with its launcher and pip. Clone or extract the project to a writable folder and double-click **`Start-ActionLoop.cmd`**, or run:

```powershell
py -3.13 scripts/run_local.py
```

On macOS/Linux, run:

```sh
python3 scripts/run_local.py
# Alternatively: sh start-actionloop.sh
```

The first launch creates an isolated virtual environment, installs pinned Python packages, generates unique local credentials, migrates and seeds the database, and serves the compiled React application. It needs internet access for the first dependency installation. Node.js, an OpenAI account and a model download are not required to run the included frontend and default assistant.

1. Keep the terminal open and visit **`http://localhost:8080`**.
2. Read the generated **`credentials.local.txt`** for the separate account passwords. Start with `admin@actionloop.local`; use `approver@actionloop.local` for the separate approval handoff.
3. Stop the application with Ctrl+C. Data remain under `.local/`; subsequent launches do not reset the dataset.

If port 8080 is occupied, run `python scripts/run_local.py --port 8088` (using the appropriate Python command for your platform). Native mode uses **SQLite and local background tasks**; PostgreSQL, Redis and Celery are not running in this mode.

### Docker mode

The separate Docker configuration includes PostgreSQL + pgvector, Redis, FastAPI, Celery worker, Celery scheduler and an Nginx frontend/reverse proxy. **This path was supplied but not executed in the build environment; Docker was unavailable.** Validate it on the target machine before a Docker-specific demonstration.

```powershell
python scripts/setup.py
docker compose up --build
```

Visit **`http://localhost:8080`** and use the generated credential file. Stop with `docker compose down` **without `-v`** to preserve database volumes. Do not run native and Docker modes on the same port: they use separate databases and do not synchronize automatically.

## Try the decision loop

1. Sign in as an analyst or administrator and select **2026-Q3**, the latest simulated quarter.
2. Ask **“Which team needs attention this quarter, and why?”** Review the focused team, trends, evidence and editable proposal.
3. Create a draft and execution task, then submit the proposal. Sign in separately as the approver to review and approve it.
4. Return as an authorized editor to activate the intervention, confirm tasks, record progress and completion evidence, and complete it.
5. Run the planned evaluation, review the results and limitations, then submit a lesson for a separate reviewer to approve.

The data and recorded actions in this walkthrough are fictional. Evaluation results and ROI scenarios are not verified organizational outcomes or financial savings. See the [demonstration script](docs/DEMO_SCRIPT.md) for detailed handoffs, comparison choices and interpretation boundaries.

## Application architecture

![ActionLoop AI application architecture](docs/actionloop-architecture.png)

```text
Browser: React + TypeScript dashboard and Ask ActionLoop sidebar
       │ same-origin JSON API
       ▼
FastAPI /api/v1: authorization, shared metrics and analytics,
  assistant, document retrieval, ingestion and decision workflows
       │ SQLAlchemy / Alembic
       ▼
Native: SQLite + in-process jobs + local artifacts
Docker: PostgreSQL/pgvector + Redis/Celery + mounted local artifacts
```

The dashboard, assistant, charts, exports and reports share canonical metric definitions and calculation functions. The assistant works with authorized, already-calculated evidence. Docker uses Nginx to serve the compiled frontend and proxy `/api` to FastAPI; native mode serves the frontend from the local application. Both modes use the same application code but maintain separate data. See the [architecture details](docs/ARCHITECTURE.md).

## Demonstration data

The synthetic source manifest reconciles **15 CSV files and 30,505 rows**: 3 organizations, 11 business units, 27 departments, 84 teams, 16 quarters, 1,344 team-quarter observations, 13,440 dimension rows, 10,752 theme rows, **4,689 newly generated comments**, 44 interventions and related records. The latest simulated headcount across all organizations is 10,523; the principal demonstration organization has 60 teams and five units.

History spans **2022-Q4 through 2026-Q3**. The dashboard defaults to the latest data quarter, not the computer's current calendar quarter. The generator uses seed **731904**. CSVs are reference exports of the initial seeded fixture; startup regenerates the same statistical fixture with installation-specific timestamps and some generated record IDs. It does not import or claim to recover absent historical project files.

All generated source rows are persisted, but unauthorized or small-cell data are intentionally suppressed. Raw comments feed the controlled annotation workbench, not the assistant or executive charts. Simulated themes are not independently validated model findings.

To check the source data:

```sh
python scripts/maintenance.py verify-data
```

## Project structure

```text
actionloop-ai/
├── apps/web/                 React/TypeScript source, local runtime and compiled dist
├── services/api/
│   ├── app/                  FastAPI domains, models, analytics, agents and retrieval
│   ├── migrations/           Alembic baseline migration
│   └── tests/                API, permission, workflow and recovery tests
├── data/synthetic/           Fictional CSV reference exports and SHA-256 manifest
├── scripts/                  Setup, launch, browser checks, backup/restore and reindex
├── infrastructure/nginx/     Docker edge proxy and static frontend image
├── infrastructure/azure/     Azure staging infrastructure and Container Apps templates
├── infrastructure/aws/       Private EC2 demo infrastructure and SSM deployment
├── docs/                     Architecture, contracts, security, operations and guides
├── artifacts/                Validation evidence and screenshots
├── docker-compose.yml        Docker service composition
└── .env.example              Configuration template; actual credentials are local
```

## Validation and readiness

The release includes executable API/security/recovery tests, a strict TypeScript build, data checksums and a browser journey. See [validation](docs/VALIDATION.md) and the evidence in [`artifacts/`](artifacts/) for the actual results and environment restrictions.

The browser journey exercised the compiled React UI against the FastAPI server through an **isolated HTTP test bridge** because the sandbox Chromium policy blocked native navigation. It does **not** certify native browser cookie/CORS behavior, a clean Windows installation, Docker services, external providers, production TLS or organization-specific correctness. No real external model call was made.

This is a **synthetic local demonstration release, not production acceptance**. Production startup is deliberately gated. No organizational approval, empirical NLP score or attributable financial impact is claimed.

## Further documentation

- [Architecture](docs/ARCHITECTURE.md) and [AI/RAG contracts](docs/AI_AND_RAG.md)
- [Data dictionary](docs/DATA_DICTIONARY.md) and [security](docs/SECURITY.md)
- [Operations](docs/OPERATIONS.md) and [demonstration script](docs/DEMO_SCRIPT.md)
- [Azure synthetic staging deployment](docs/AZURE_DEPLOYMENT.md)
- [AWS private demo and GitHub deployment](docs/AWS_DEPLOYMENT.md)
- [Validation](docs/VALIDATION.md), [feature coverage](docs/FEATURE_COVERAGE.md) and [scope and gaps](docs/SCOPE_AND_GAPS.md)
- [Integration with the existing repository](docs/INTEGRATION_GUIDE.md)
