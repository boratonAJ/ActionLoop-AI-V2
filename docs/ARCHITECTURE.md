> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Architecture and implementation decisions

## One connected system

The application uses one canonical relational model and one set of calculation functions. API endpoints, the assistant, charts, exports and report jobs share those functions. The assistant is a workspace capability, not a competing menu/application with duplicated KPIs.

```text
Browser: React + TypeScript
  Landing → Authentication → Shared dashboard context
  Main canvas: Overview / Teams / Feedback / Analytics / Interventions / Impact / Governance
  Persistent Ask ActionLoop: Insights / Ask / Act / Plan
       │ same-origin JSON API; bearer token in memory; HttpOnly refresh cookie
       ▼
FastAPI /api/v1
  Identity + role/tenant/team authorization
  Canonical metric / visualization registries
  Analytics + evidence snapshots
  Six-specialist deterministic agent orchestrator ── optional constrained OpenAI call
  Governed document registry → chunks → lexical or optional semantic vectors
  Proposals → independent decisions → tasks → completion → evaluation → reviewed lessons
       │ SQLAlchemy / Alembic
       ▼
Native: SQLite + in-process background reports + local artifact files
Docker: PostgreSQL/pgvector + Redis + Celery worker/beat + local mounted artifact files
       ▲
Docker edge: Nginx serves compiled web assets and proxies /api to FastAPI
```

Native and Docker modes use the same backend/frontend/domain code. They are alternative infrastructure choices, not duplicated products. They have separate database state. An installation does not silently fall back from a broken PostgreSQL connection to SQLite.

## Frontend

`apps/web/src/main.tsx` contains reusable presentation components, seven domain workspaces, the sidebar, modal forms and landing page. `charts.tsx` provides accessible SVG line/bar/scatter/histogram/heatmap displays with tabular alternatives. `store.ts` owns typed analytical context, requested view, proposal/evidence state, revision tracking and reset/undo. `api.ts` handles authorization, one-at-a-time session refresh, user-scoped query caching, cancellation and error propagation.

Every dashboard interaction changes the shared context. An assistant response contains the context revision captured when the question was asked. The frontend rejects outdated visualization changes when the user has since changed filters. It never executes code or SQL returned by the provider. Multiple-series charts with different metrics label separate axes; evaluation treatment/control charts use one shared scale.

The application uses React/TypeScript with local CSS, an equivalent lightweight typed state/query layer and SVG chart components. It does not claim to use Tailwind, TanStack Query, Zustand, Recharts, Next.js or React Hook Form. Those libraries were suggested alternatives in the supplied specification, not dependencies silently installed here.

## Backend boundaries

| Module | Responsibility |
|---|---|
| `security.py` | Password hashes, tokens, refresh rotation, role and tenant/team checks |
| `models.py`, `db.py`, `schemas.py` | Persistence, sessions and strict input/output contracts |
| `registry.py`, `analytics.py` | Definitions, privacy-safe frames, weighting, comparisons, ranking and associations |
| `agent.py`, `provider.py` | Six logical specialties, deterministic routing, evidence and optional constrained model selection |
| `rag.py` | Chunking, index versions, authorized hybrid retrieval and citations |
| `ingestion.py` | CSV/XLSX validation, stage/publish and text document parsing |
| `annotations.py` | Independent labels, adjudication, group-disjoint evaluation and model artifacts |
| `workflows.py`, `evaluation.py` | Versioned business states, execution evidence, impact calculations and financial scenarios |
| `jobs.py` | Idempotent report artifacts, local/Celery execution and retention housekeeping |
| `main.py` | Versioned REST endpoints, dependency injection, security headers and SPA serving |

Consequential changes are separate authenticated services. Analytical routes do not accept arbitrary SQL or database credentials. SQLAlchemy parameter binding is used. Runtime database credentials are not physically read-only in this demonstration; the service/API boundary separates analytical reads from authorized mutations. Production should add separate database roles and stronger database-level isolation.

## Persistence and integrity

Organizations own business units, departments, teams, instruments, observations, dimensions, themes, documents, users and workflow records. Team-quarter observations are unique. Foreign keys preserve relational integrity. Evidence snapshots capture authorized scope and period with content hashes. Interventions link evidence, decisions, tasks, progress, evaluations and lessons. Data imports and source documents have explicit states. JSON fields hold structured plans, costs, metadata and model metrics; the schema is not a fully normalized implementation of every separate enterprise entity proposed in the specification.

The Alembic revision is a **new baseline**, not a migration from the missing previous repository. Local report/model artifacts reside under `.local/reports` and `.local/models`; there is no installed S3/MinIO service. Docker volumes provide persistence, not encryption or disaster-recovery certification.

## Extensibility without duplication

Retain the canonical definitions and response contracts when replacing a component. Replace only the local database adapter, job transport, embedding implementation or authentication adapter as needed. Do not add a second assistant, parallel KPI formulas or competing intervention state machines. Follow `INTEGRATION_GUIDE.md` before applying this package to the existing repository.
