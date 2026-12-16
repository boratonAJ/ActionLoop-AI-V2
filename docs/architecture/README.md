# Architecture

ActionLoop AI serves a React and TypeScript workspace from `apps/web`. The FastAPI service in `services/api` owns authorization, data access, calculations, workflow transitions, and audit records. Ask ActionLoop shares the dashboard’s scope and period while keeping its evidence and follow-up controls in view.

| Component | Responsibility |
| --- | --- |
| [Web workspaces](../../apps/web/src/) | Dashboard, Ask ActionLoop, Growth, Interventions, Impact & learning, Reporting, and Governance |
| [API and domain services](../../services/api/app/) | Authenticated APIs, tenant filtering, analytics, knowledge retrieval, intervention and reporting workflows |
| [Models](../../services/api/app/models.py) and [migrations](../../services/api/migrations/) | Relational records, explicit schema upgrades, and versioned evidence |
| [Synthetic sources](../../data/synthetic/) and [source simulator](../../scripts/source_simulator.py) | Reproducible demo inputs and a local simulation of incremental source revisions |
| [Native launcher](../../scripts/run_local.py) | One host process serves the app and API, backed by local SQLite. The launcher also starts the synthetic source service |
| [Compose topology](../../deployment/compose/docker-compose.yml) | PostgreSQL with pgvector, Redis, Celery workers and scheduling, API, local source simulator, and reverse proxy. A [production overlay](../../deployment/compose/compose.production.yml) adds the HTTPS edge |

## From question to decision

1. The browser submits the question with chart or metric context, tenant scope, period, and filters. The API resolves the authenticated principal and allowed scope before analytical access.
2. The assistant identifies intent and can ask a focused question about an ambiguous measure or comparison. Registered tools calculate results from eligible observations. Evidence records carry the scope, period, coverage, method, and limitations.
3. Approved knowledge-base passages can support interpretation or a recommendation. The workspace labels calculated evidence, retrieved guidance, and explanatory text so a reviewer can inspect their sources.
4. Responses can open a matching chart. The frontend checks request and context freshness before applying a response or displaying clarification controls. Navigating to a linked chart focuses its heading once the destination is rendered.
5. The user can verify an insight, compare actions, and draft an intervention. Approval, task completion, checkpoints, evaluation, and disposition are recorded through authorized transitions. A separate review controls whether a lesson is available for reuse.

## Data boundaries and configuration

The local demonstration has generated accounts, a synthetic dataset, deterministic analytics, and local retrieval. The server owns database credentials and optional provider configuration. Live explanations require explicit enablement and governed data egress. Start with [the data dictionary](../.legacy/DATA_DICTIONARY.md), [source contracts](../release-v2/SOURCE_CONTRACT.md), and [API guide](../api/README.md) for details. [Optional deployment](../deployment/README.md) documents the container operating model.
