> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Delivered scope and remaining acceptance work

## This is not a verified migration of the old application

The available materials were the attached master development prompt, visible dashboard/brand references and project conversation summaries. The shared conversation link did not expose a readable source repository. No existing backend/frontend source, prior migration history, original synthetic data files, original 4,689-comment corpus, previous gold annotations or historical test evidence was available for inspection.

Consequently, this deliverable is a new canonical implementation. The local package avoids duplication within its own code by sharing schema, metrics, authorization, workflows and assistant tools. It cannot establish that the absent old application was preserved, that old features were not duplicated, that every prior milestone passed, or that 100% of absent historical data was used. The 4,689 included comments are newly generated fixtures with the same illustrative count, **not the original corpus**.

## Working local scope

The integrated native path has real persisted data, authentication, server authorization, a React dashboard, deterministic natural-language routing, evidence/citations, automatic dashboard updates, intervention approvals/execution, impact calculations, independently reviewed lessons, staged imports, document governance, annotation workflow, audit/export, local jobs and verified SQLite recovery. It is not merely static HTML or a mock API. The test report records what was actually exercised.

## Areas that are limited, gated or not verified

| Area | Exact boundary |
|---|---|
| Existing-application upgrade | No original repository comparison, code merge, legacy data migration or old-regression proof |
| Full-stack Docker deployment | Compose, PostgreSQL/pgvector, Redis, Celery and Nginx configuration supplied; not run in this environment |
| Clean PC installation | Launcher and dependency pins supplied; running Linux environment verified, fresh Windows/macOS install not executed |
| Browser acceptance | Actual compiled React plus actual API tested with an isolated transport; native cookie/CORS/navigation must be retested on the target PC |
| General-purpose LLM | Default is deterministic and bounded. Optional live model only selects existing evidence. No live-provider evaluation or open-ended generation |
| Semantic RAG | Default vectors are lexical. Local sentence-transformer and PostgreSQL vector integration paths supplied, not executed here |
| Retrieval/agent quality metrics | Functional/regression and adversarial cases exist; no comprehensive human relevance, hallucination, citation-accuracy or intent-accuracy benchmark with defensible population-level rates |
| NLP model findings | No independently reviewed gold labels supplied; startup model unavailable. Training/evaluation code exists, but no empirical organizational NLP performance is asserted |
| Released NLP inference | No production batch-inference/serving pipeline; simulated theme aggregates remain separate from human-trained model findings |
| Statistical breadth | Correlations, lagged associations, fixed effects and four evaluation designs exist. No full mixed-effects model family, randomized-assignment engine, broad forecasting suite or validated causal attribution |
| Fairness/representativeness | Coverage, missingness, composition context and caveats are visible; no protected-attribute fairness audit or organizational bias validation |
| Organization administration | Separate fictional tenant accounts and in-tenant users/roles are supported; no enterprise tenant provisioning, cross-tenant organization switcher, SSO/MFA or SCIM |
| External source systems | Canonical CSV/XLSX aggregate imports and policy document upload work. No real HRIS, survey, attendance, REST connector or write-back integration |
| Artifact infrastructure | Local versioned records and files; no managed object-storage connector, formal backup retention service or disaster-recovery orchestration |
| Enterprise operations/security | No TLS termination deployment, encryption/KMS, full monitoring stack, penetration test, supply-chain vulnerability audit or external immutable audit service |
| Models/playbooks | Reviewed lessons can enter governed knowledge and document versions can be restored; no autonomous retraining or complete model roll-forward/rollback serving system |
| Commercialization | Landing page is present. Billing, subscriptions, payments, marketing capture and SaaS provisioning are not implemented |

No gap is cleared merely because a screen, configuration file or endpoint exists. In particular, independent human review, organizational validation and live provider acceptance cannot be replaced with generated approval artifacts.

## Data coverage interpretation

Every newly generated fixture row is persisted and reconciled. Authorization and fixed-cell privacy deliberately prevent every row from appearing in every user's charts. Missing numeric fields remain missing; raw comments stay in the controlled annotation workbench. Dataset source exports include 30,505 rows across 15 files. Startup regenerates the statistical fixture rather than importing absent historical files. Supporting dynamic tables such as evidence, users, sessions, audit, labels and jobs are created/updated by the application and are not part of that 15-file row total.

## Target-PC acceptance before demonstration

Run the normal launcher and native-browser E2E on a disposable dataset; verify session refresh, refresh-cookie policy, responsiveness and evidence/approval behavior. For a Docker-specific presentation, additionally prove migration, vector retrieval, worker execution, artifact persistence and backup/restore in Compose. For a live-model presentation, explicitly approve only fictional minimized evidence, set a small request/cost boundary, execute and inspect the actual provider trace. Keep all UI and presentation claims aligned with the verified path.
