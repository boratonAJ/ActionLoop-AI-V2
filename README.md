# ActionLoop AI — integrated upgrade 2.0.0-rc1

**Intelligent Insights. Smarter Actions. Measurable Impact.**

This is a complete source distribution upgrading the delivered v1 application in place: the same React dashboard, FastAPI API, database model, authorization layer, evidence, intervention and learning workflows. It is not a second application or a static mockup.

Start with **START_HERE.md**. Current acceptance evidence is in **docs/release-v2/VERIFICATION.md** and **artifacts/**. Historical documentation under docs/legacy-v1 describes the previous release; it is not v2 acceptance evidence.

## What changed

The synthetic organization can use the actual persisted source-ingestion, analytical, approval, trial-evaluation and finance-reconciliation workflows. New features are integrated into Governance and Impact & learning; the Ask ActionLoop sidebar stays in its existing location.

| Area | Upgrade |
|---|---|
| Live AI | Visible evidence-grounded narrative through the OpenAI Responses API; server-rendered numeric facts, validated citations, tenant budgets, real-data egress authorization and explicit failure states |
| Retrieval | Separate lexical/semantic embedding choice and NumPy/PostgreSQL scoring choice; model-artifact fingerprints, complete eligible lexical corpus, indexed-style pgvector candidate query |
| Sources | Authenticated fictional source-system HTTP service; canonical HTTPS REST adapter; staged incremental pulls, replay keys, correction history and atomic publication/checkpoints |
| Effects | Multi-team randomized-pilot and common-start difference-in-differences calculations, team-level uncertainty, baseline placebo and leave-one-team-out sensitivity, separate review |
| Finance | Source-line reconciliation to cents, cash/avoidance/capacity separation, full-cost accounting, duplicate prevention and independent reviewer |
| Deployment | Explicit initializer, least-privileged runtime database role, native launcher, Docker Compose, HTTPS Caddy overlay, semantic-model installer and secure key configuration |
| Operations | Native upgrade/import and recovery, PostgreSQL backup/isolated restore utilities, acceptance CLI, native browser policy runner and cross-platform CI definition |

## Run locally

Install Python 3.13, extract the entire folder, and double-click `Start-ActionLoop.cmd` on Windows. On macOS/Linux run `python3.13 scripts/run_local.py`. Open `http://localhost:8080` and read the privately generated `credentials.local.txt`.

The first installation needs network access to install dependencies. Native mode uses SQLite and local report jobs. Docker mode uses PostgreSQL/pgvector, Redis and Celery. An OpenAI key is not bundled and is not necessary for local calculated answers.

## What this release does not certify

This is a **release candidate with observed acceptance results**, not a claim that every target platform or external service passed. Real OpenAI calls, downloaded semantic embeddings, PostgreSQL execution, Docker, Windows/macOS, the hosted HTTPS edge, production frontend rebuild and native browser policies were not accepted in the build environment. Their runners/configurations are supplied; their tests must run against the actual target.

Synthetic trials can validate software calculations and support product demonstrations. They cannot prove customer causal impact, actual company savings, human annotation quality, vendor integration approval, market demand or operational reliability in an untested environment. Security, independent approval and privacy controls are functional product requirements, not demo restrictions.

No named HRIS/survey vendor has been connected. The REST connector accepts the documented aggregate contract; adapting a vendor API still requires its authorized credentials and mapping. Enterprise SSO, high availability, object-storage integration, externally audited security and formal load/recovery objectives are not delivered as validated features.

## Documentation

- `START_HERE.md`: installation, migration, live AI and hosting commands.
- `docs/release-v2/ARCHITECTURE_AND_CHANGES.md`: reuse, model/data flows and key file map.
- `docs/release-v2/SOURCE_CONTRACT.md`: source-system registration, security, incremental publication and real-tenant preparation.
- `docs/release-v2/EVALUATION_AND_FINANCE.md`: estimator/ledger definitions and claim boundaries.
- `docs/release-v2/DEPLOYMENT_AND_ACCEPTANCE.md`: target acceptance, HTTPS, secrets, recovery and incident response.
- `docs/release-v2/VERIFICATION.md`: exactly what passed, what was blocked and artifact references.
- `docs/release-v2/MARKETABILITY_WALKTHROUGH.md`: practical product evaluation using live synthetic workflows.

The original analytical definitions, user guide, data dictionary, full source dataset, annotations workflow and evaluation limitations remain in `docs/` and the retained code. Current release documents take precedence for changed behavior.
