# Architecture and upgrade map

## One application, two deployment modes

Browser → React/TypeScript → same-origin `/api/v1` → FastAPI → existing authorized analytics, RAG, intervention and learning services. Local mode persists to SQLite and runs report tasks in process. Docker/hosted mode persists to PostgreSQL, stores vectors with pgvector, and uses Redis/Celery workers and scheduler. Nginx serves the frontend; Caddy is the external TLS edge in hosted mode.

No new top-level navigation or duplicate dashboard was introduced. New tabs sit in Governance and Impact & learning. The original Ask ActionLoop remains the one assistant.

## Important files

| Responsibility | Location |
|---|---|
| Production/native configuration, file-backed secrets | `services/api/app/config.py` |
| Existing analytical orchestration plus visible live narrative | `app/agent.py`, `app/live_ai.py` |
| Separate semantic and PostgreSQL retrieval paths | `app/rag.py` |
| Source adapters, publication, correction lineage | `app/connectors.py`, `app/ingestion.py` |
| Multi-team effect estimators and review | `app/experiments.py` |
| Financial line validation and review | `app/finance_review.py` |
| Additive authenticated routes | `app/platform_api.py` |
| Additive schema | `migrations/versions/0002_live_platform.py` |
| Integrated UI extensions | `apps/web/src/platform.tsx`, existing `main.tsx` |
| Explicit migration/init vs normal startup | `app/bootstrap.py`, `app/database_permissions.py`, Compose initialize service |
| Fictional source API | `scripts/source_simulator.py` |
| Local/deploy/live/model setup | `scripts/run_local.py`, `deploy.py`, `configure_live.py`, `install_semantic_model.py` |
| Native/target acceptance | `scripts/acceptance.py`, `browser_policy_test.py`, `browser_test.py`, `platform_http_test.py` |

Paths beginning `app/` are under `services/api/`. Models are deliberately not distributed. Native preview React assets are retained from v1; hosted web uses `build-production.cjs` and a separate multistage Dockerfile. The legacy v1 source-level provider selection contract remains for backward regression coverage; v2 live application calls use `live_ai.py` instead.

## Live explanation boundary

The orchestrator computes results using existing authorized tools. It constructs numbered fact objects from approved calculated evidence and authorized document excerpts. The model returns schema-validated narrative passages containing fact IDs and `{{F1}}`-style placeholders. The backend verifies allowed IDs, rejects unsupported bare digits/links/HTML and explicit unsupported causal assertions, and substitutes calculated facts. The validated explanation is displayed; selected evidence priority is reflected in the answer. Dashboard instructions stay server-generated and schema/authorization checked.

The original question, raw feedback, database credentials and future simulation coefficients are not sent to the model. Qualitative wording is still fallible; schema and numeric validation do not prove causal truth. Failures return an explicit error rather than pretending a local fallback was a live model response. Aggregate real-data egress requires a current model-specific organization authorization in addition to the server key. Review such authorization through organizational governance, not a synthetic-demo flag.

## Persistence and upgrades

Seven new tables: tenant_provider_budgets, connectors, connector_runs, observation_revisions, experiments, financial_records and financial_lines. Original observations, approvals, evidence, feedback annotations and learning records are retained. The actual v1 SQLite migration to v2 was tested for unchanged row hashes across all 31 original tables and repeated-upgrade idempotency.

Synthetic fixtures are not branch-specific mock APIs: source events pass through the same validators and transactional publication service; trial and ledger forms call the real backend and persist review/audit records. The fictional source service is the upstream system simulator, not a replacement for the application backend.

## Retrieval modes

Embedding identity and storage path are independent. Hash vectors are lexical. Sentence-transformer vectors are semantic. Either can be scored through the exact NumPy path; PostgreSQL performs a cosine candidate query using `ORDER BY ... <=> ... LIMIT`. Hybrid results fuse authorized lexical and vector candidates. Model artifact hash, dimension and preprocessing identity prevent accidental mixing after a model change. Reindex through the explicit initializer/reindex command.

There is no 5,000-chunk cutoff in lexical candidate coverage. This does not mean unlimited-memory scalability: the current lexical search loads the authorized corpus in memory. Establish realistic corpus/load limits by measurement. HNSW approximate search with restrictive authorization filters requires recall/plan testing; correctness of SQL shape alone is not a benchmark.

## Retained boundaries

Role/tenant/team authorization, secure sessions, source freshness, minimum group size, independent approval, audit trails and explicit cost controls remain enabled. No individual employee risk scoring or automated employment actions were introduced. The synthetic label is retained because the underlying organizations and outcomes are fictional.
