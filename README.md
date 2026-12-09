# ActionLoop AI

**Unified 2.3.0 candidate:** See [integration decisions and limits](docs/UNIFIED_UPGRADE.md).

### Intelligent Insights. Smarter Actions. Measurable Impact.

ActionLoop AI is a local-first decision-support application that connects employee engagement signals with organizational outcomes and accountable interventions. Its central workflow is **Observe → Diagnose → Recommend → Approve → Intervene → Evaluate → Learn**, supported by a persistent, context-aware **Ask ActionLoop** sidebar.

> **Growth upgrade 2.2.0:** The complete merged capstone release now includes versioned direct growth measures, dated measurement waves, independently reviewed publication, native-unit targets, delivery/skill/application evidence, governed source trials and inconclusive learning. All earlier workspaces remain. Read [START_HERE.md](START_HERE.md), the [growth upgrade guide](GROWTH_UPGRADE_GUIDE.md), the [measurement methods](docs/GROWTH_MEASUREMENT_METHODS.md), and the [current verification record](docs/testing/growth-release/VERIFICATION.md). The prior [2.1 merge report](MERGE_REPORT.md) remains historical provenance.

Inspect the [implemented feature tour](docs/testing/growth-release/ActionLoop_AI_v2_2_0_Feature_Tour.html) for 26 actual captured application states. It is a self-contained static HTML tour; controls in the captured screens are inactive and native-browser visual acceptance remains outstanding.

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
| Interventions | Verified-insight links, evidence-linked proposals, safeguards, review dates, separate approvals, version checks, owners, tasks, progress, concurrent events, fidelity, completion evidence and final dispositions |
| Growth and development | Versioned custom/authorized-external instruments, native item/composite scores, dated waves, actual valid counts, reviewed CSV/XLSX/JSON imports, source corrections, pilot protocols and corroborated delivery/skill/application evidence |
| Impact and learning | Pre/post, difference-in-differences, matched comparison and interrupted-series calculations; ROI assumption scenarios; separately reviewed lessons |
| Dataset onboarding | CSV/XLSX upload, column mapping, validation, privacy-safe aggregates, independent review, publication and contextual help |
| Management reporting | Evidence snapshots, four briefing types, independent review, scheduled/event drafts, durable email queue, SendGrid/SES/company SMTP, authenticated acknowledgment and separate action/outcome measures |
| Governance and operations | Tenant/team permissions, JWT and rotating sessions, staged CSV/XLSX imports, audit trail, governed documents, scoped report artifacts and backup/restore utilities |

The default assistant is a **deterministic analytical orchestrator**. Optional OpenAI integration explains authorized, already-calculated evidence through the existing governed AI path; it does not generate unrestricted SQL or execute actions. Reporting accountability questions use local calculations even when live explanation is selected. Default retrieval combines keyword and **lexical hashed-vector** rankings. Optional local semantic embeddings and the PostgreSQL vector path remain available as documented in the existing AI configuration.

## Getting started

- [GitHub repository QR code](docs/actionloop-github-qr.png): the repository is private; recipients need GitHub access.
- [Local app QR code](docs/actionloop-local-qr.png): opens `http://localhost:8080` only on the device running the app. It is not a public access link.

Select **Open workspace** on the landing page to sign in. The landing page uses larger, responsive typography for desktop and mobile.
The landing page also includes an interactive **Ask ActionLoop** preview. Try spotting a trend with the quarterly engagement chart, drafting an action, or evaluating impact. The examples are scripted with fictional data and do not call the assistant API or an external model.

### Native mode

The launcher requires Python 3.11 or newer. The 2.2.0 verification environment used Python 3.12 on Linux; the Windows launcher selects Python 3.13 when the `py` launcher is available.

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

### New: management reporting and email configuration

Open **Reporting** from the main navigation. Select a quarter and team scope, create an insight, progress, outcome or executive report, and choose recipients from the authorized account directory. A different reviewer must approve the frozen version before it can be queued. Native background jobs and the existing Docker worker use the same durable outbox.

The separate **`config/email.env`** file stores this module's server settings. The shipped file and **`config/email.env.example`** contain no credentials and select `EMAIL_PROVIDER=console` with `EMAIL_LIVE_ENABLED=false`. Preview delivery does not contact a mailbox. Choose `sendgrid`, `ses` or `smtp` only after configuring your authorized sender, credentials, application URL and exact recipient-domain allowlist. See the [email configuration guide](docs/EMAIL_CONFIGURATION.md) for each provider, TLS, IAM, delivery receipts and operator controls.

Weekly, monthly, quarterly and event-triggered schedules create fresh **drafts**, each requiring review. A manager's explicit acknowledgment records receipt; it does not complete an action or certify an outcome. Intervention tasks, implementation evidence, evaluations and approved lessons supply the separate evidence of follow-through.

Ask the persistent assistant **“Which reports are awaiting acknowledgment, and what actions or outcomes are recorded?”** to open the reporting dashboard with authorized context and calculated counts. The assistant does not send or acknowledge reports automatically.

For an existing installation, follow the [current 2.2.0 upgrade instructions](START_HERE.md#upgrade-an-existing-native-installation) before starting this release. Import the stopped native installation into a separate clean folder to retain its database and supported private configuration; review any external paths separately. The retained unified `0005_unified_release` history is followed by additive `0006_growth_measurement` for the new measurement tables and lesson fields. The [earlier reporting upgrade guide](docs/MANAGEMENT_REPORTING_UPGRADE.md) remains available for module-specific history.

### Docker mode

The separate Docker configuration includes PostgreSQL + pgvector, Redis, FastAPI, Celery worker, Celery scheduler and an Nginx frontend/reverse proxy. Use **Docker Compose 2.30 or newer** for the private email environment-file configuration. **This path was supplied but not executed in the build environment; Docker was unavailable.** Validate it on the target machine before a Docker-specific demonstration.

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

The landing-page header logo rotates continuously to echo the decision loop. Select **Pause logo motion** to stop it. All brand marks stay still when reduced motion is enabled, and the browser favicon is static.

The landing tagline animates once as it comes into view: the outer phrases sweep in from opposite sides, while **Smarter Actions.** stays centered with a soft teal pulse. With reduced motion enabled, all three phrases remain static.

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

The retained core synthetic source manifest reconciles **15 CSV files and 30,505 rows**: 3 organizations, 11 business units, 27 departments, 84 teams, 16 quarters, 1,344 team-quarter observations, 13,440 dimension rows, 10,752 theme rows, **4,689 newly generated comments**, 44 interventions and related records. The latest simulated headcount across all organizations is 10,523; the principal demonstration organization has 60 teams and five units.

History spans **2022-Q4 through 2026-Q3**. The dashboard defaults to the latest data quarter, not the computer's current calendar quarter. The generator uses seed **731904**. CSVs are reference exports of the initial seeded fixture; startup regenerates the same statistical fixture with installation-specific timestamps and some generated record IDs. It does not import or claim to recover absent historical project files.

The 2.2 growth seed separately adds one fictional custom definition, two measures, four waves and 64 native team-item readings for eight teams. This additive example does not overwrite the core operational observations or supply licensed survey wording.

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
│   ├── migrations/           Versioned Alembic upgrades, including reporting tables
│   └── tests/                API, permission, workflow and recovery tests
├── data/synthetic/           Fictional CSV reference exports and SHA-256 manifest
├── config/email.env.example  Separate server email configuration template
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

The growth upgrade was checked against the pristine merged 2.1.0 release before integration. Backend regression tests, migrations from both original source builds, strict TypeScript compilation, a production React build, assistant trust scenarios, compiled-UI/real-API interactions, actual loopback HTTP, and persistence across restart are recorded in [the current verification record](docs/testing/growth-release/VERIFICATION.md). The release report explains which behavior was preserved or deliberately strengthened.

The UI interaction harness uses **compiled React in jsdom connected to the real FastAPI application**. Actual HTTP checks independently exercise Uvicorn, authentication/session rotation, source corrections, trial/finance review and restart. A fresh source-archive native-launcher check passed seven checks using an already installed Python environment with `--skip-install --no-simulator`; it did not test first-time dependency downloads or source-simulator startup through that launcher.

Native browser rendering, responsive layout and browser-enforced cookie/CORS/CSP behavior could not be exercised here. Functional DOM snapshots and the styled tour captures are not native-browser screenshots. First-time network installation on a clean machine, Windows/macOS operation, Docker/PostgreSQL/Redis/Celery execution, cloud deployment, real model calls and real email delivery remain target-environment gates. No live email or paid model request was sent.

Historical evidence in `artifacts/`, `docs/legacy-v1/`, `docs/testing/management-reporting/` and the original phase guides remains available for provenance. Those earlier results are not the growth upgrade's acceptance record. This remains a synthetic local demonstration release; no organizational sign-off or attributable financial impact is claimed.

## Further documentation

- [Management reporting module](docs/MANAGEMENT_REPORTING.md), [email configuration](docs/EMAIL_CONFIGURATION.md) and [upgrade guide](docs/MANAGEMENT_REPORTING_UPGRADE.md)
- [Architecture](docs/ARCHITECTURE.md) and [AI/RAG contracts](docs/AI_AND_RAG.md)
- [Data dictionary](docs/DATA_DICTIONARY.md) and [security](docs/SECURITY.md)
- [Operations](docs/OPERATIONS.md) and [demonstration script](docs/DEMO_SCRIPT.md)
- [Azure synthetic staging deployment](docs/AZURE_DEPLOYMENT.md)
- [AWS private demo and GitHub deployment](docs/AWS_DEPLOYMENT.md)
- [Validation](docs/VALIDATION.md), [feature coverage](docs/FEATURE_COVERAGE.md) and [scope and gaps](docs/SCOPE_AND_GAPS.md)
- [Integration with the existing repository](docs/INTEGRATION_GUIDE.md)
