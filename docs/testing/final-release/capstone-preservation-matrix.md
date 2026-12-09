# Capstone preservation audit

## Baseline and scope

The final baseline is the November 19 `ActionLoop_AI_Management_Reporting.zip`. The incoming December competition ZIP is a divergent branch: it adds insight verification, richer assistant interpretation, reviewed dataset onboarding and UI refinements, but does not contain the reporting branch. A whole-folder overwrite would remove established reporting behavior.

The earlier supplied `engagement-performance-agent.zip` and `EngageAI_M2_v1.zip` supply historical milestone requirements. Their original PostgreSQL/Next.js implementation, instrument definitions and source records are not the same data model as the later canonical ActionLoop release. The November baseline explicitly records that its earlier release was a new implementation, not a proven import of all old source/data. This merge must not silently turn that historical limitation into a claim of complete legacy-code or original-corpus migration.

## Preservation matrix

| Established capability or constraint | Source evidence | Canonical release implementation / regression evidence | Required merge treatment |
|---|---|---|---|
| Observe → diagnose → recommend → approve → intervene → evaluate → learn | Baseline README; legacy M10–M12 documents | `agent.py`, `workflows.py`, `evaluation.py`; `test_full_intervention_to_reviewed_learning_lifecycle` | Retain one connected workflow; incorporate insight verification and final disposition without removing prior tasks, evaluations or lesson review. |
| Aggregate evidence, fixed scope and authenticated authorization | Legacy M8 evidence contract; baseline security docs | `security.py`, `analytics.py`, scoped route dependencies; tenant/manager/suppression tests | Maintain deny-before-read tenant/team checks; no individual employee risk scoring. |
| Null, suppressed and insufficient data are distinct from zero | M2 behavior-test requirements; M8 evidence contract | Analytics null/suppression tests; incoming missing-measure onboarding/dashboard tests | Keep missing measures unavailable; never fabricate operational outcomes from survey-only uploads. |
| Canonical KPI formulas, denominators and instrument comparability | M2 schema/metric design; M6 metric dictionary | `registry.py`, `analytics.py`; weighted KPI, exact-calendar and incompatible-instrument tests | Preserve shared calculations across dashboard, assistant and reports; adopt corrected distributions. |
| Historical periods and response coverage | M2 and M6; baseline README | Seeded 16-quarter canonical fixture and dashboard context | Preserve current fixture and persisted installation observations; do not replace it with a different old instrument or calendar. |
| Synthetic data and hidden evaluation truth boundaries | M2 README and `docs/NEXT_STEPS.md` | Canonical generator and source manifest; raw comments restricted to annotation | Keep `evaluation_private`/latent labels out of the assistant and knowledge store. M2 corpus is a separate original fixture, not automatically equivalent to the canonical corpus. |
| Optional NLP must not disable quantitative analysis | Legacy M7/M8 contracts | Annotation workflow, quantitative analytics and explicit simulated-theme provenance | Preserve unavailability/synthetic labels and independent label/release gates; do not claim an empirically validated organizational NLP model. |
| Read-only governed assistant and no unrestricted SQL/actions | Legacy M10 evidence and guardrail contracts | `agent.py`, `provider.py`, `live_ai.py`, typed charts; seven-intent and injection tests | Preserve calculated fact provenance and explicit approval; new follow-up routing must retain scope, selected outcome and period. |
| Evidence IDs, exact source versions and reviewed knowledge | Legacy M9/M10 source/citation contracts | `rag.py`, document lifecycle, stale-quote and ACL tests | Merge exact-section citation enhancements while retaining revocation, expiry and role/team filtering. |
| Live model egress, cost budgets and honest fallback labels | Legacy M10 provider restrictions; v2 architecture | `config.py`, `provider.py`, `live_ai.py`, hybrid tests | Preserve opt-in and data minimization; separate local mock preview, Azure/OpenAI responses and errors; do not claim real provider execution from mocks. |
| Independent exact-version intervention approval | Legacy M11 approval workflow | `workflows.py`; lifecycle/version/scope tests | Preserve proposer/reviewer separation, approval history and optimistic version checks; new insight/disposition columns must be additive. |
| Execution evidence and evaluation distinct from recommendation | Legacy M11/M12 | Tasks, progress, fidelity, completion evidence and authorized evaluation | Preserve persisted evidence and task ownership; missing follow-up must yield explicit unavailable evaluation rather than effect estimate. |
| Evaluation limits and financial reconciliation | Legacy M12; v2 experiments/finance | `evaluation.py`, `experiments.py`, `finance_review.py`; DID/Welch/ledger tests | Preserve observations-versus-causality distinction, comparison eligibility, approved trials and independent financial review. |
| Approved learning and document reuse | Legacy M11/M12; canonical lifecycle | Lessons and reviewed document publication | Keep separate lesson review and citation provenance; no automatic retraining or automatic lesson approval. |
| CSV/XLSX staging, atomic publication and connector lineage | Baseline v2 architecture | `ingestion.py`, `connectors.py`; rejection/replay/concurrency tests | Add onboarding mapping/review without bypassing row validation, current tenant/scope or publication conflict checks. |
| Management reporting, frozen evidence and independent release | November reporting upgrade | Seven reporting/email API modules, `reporting.tsx`, six tables and reporting tests | Retain all baseline modules and navigation; incoming ZIP lacks them. Reports must continue to use frozen reviewed versions. |
| Queued, provider-accepted, delivered, simulated and acknowledged states remain distinct | November reporting verification | `reporting_jobs.py`, `email_delivery.py`, `email_receipts` tests | Retain durable outbox, authenticated receipt correlation, unknown-acceptance no-retry policy and explicit recipient acknowledgment. |
| Email preview defaults and protected server configuration | Email configuration guide | `config/email.env.example`, `email_settings.py`, provider tests | Preserve console mode/live disabled; no credentials in browser/source deliverables and no actual email during verification. |
| Reporting schedules prepare independently reviewed drafts | November reporting module | `reporting_jobs.py`, schedules/run records and recurrence tests | Preserve draft-only preparation, occurrence deduplication, due-event batching and explicit queue confirmation. |
| Local startup, existing installation data and restore | Reporting upgrade and operations guides | `run_local.py`, `setup.py`, Alembic, maintenance/recovery tests | Preserve `.local/`, private configuration, credentials and data; migrate both historical branches to one head without reseeding. |

## Concrete divergence and release gates

- Incoming source omits seven reporting/email API modules, two reporting UI files, six reporting tables/migration, four reporting/email test modules, email settings templates and the existing compiled-UI/API verification harness.
- Incoming `0003_insight_to_action` and baseline `0003_management_reporting` both descend from `0002_live_platform`. Incoming `0004_dataset_onboarding` descends from its insight branch. Preserve these IDs and join with an additive merge revision so existing installations on either branch can upgrade.
- Incoming changes add columns to interventions, decisions and progress. Existing row values and approved reporting snapshot hashes must remain unchanged, including after a repeated upgrade.
- Existing reporting migration tests hardcode the previous head; adapt that terminal revision assertion without weakening row/hash/foreign-key checks.
- Existing broad tests remain a required floor, plus incoming source tests, migration preservation from both branches, strict frontend compilation and actual UI/API lifecycle execution.
- Existing external limitations remain: Docker/PostgreSQL/Redis/Celery, cloud deployment, real model calls, real mail delivery and organizational impact are verified only if actually exercised in the current environment. Historical acceptance logs are not a substitute for a current run.

## Earlier-project boundaries that predate this merge

The canonical release does not retain the original legacy API namespace/contracts or the exact M2 dataset as its operational schema. Original M2 data has 24 questions across eight dimensions, eight survey cycles and employee-level analyst/private tables; canonical ActionLoop uses its documented ten-dimension aggregate fixture and 16 quarters. Automatically loading the old employee/private records into the assistant would violate the original project separation. Preserve source provenance and document a separate, explicit mapping if a future data migration is requested. Current merge acceptance should be stated as preservation of the identified final release plus the applicable milestone invariants, not proof that every historical implementation and dataset is operationally interchangeable.

## Existing intervention records after upgrade

The additive migration leaves the new `review_date`, `safeguards` and linked-insight fields empty on existing records. It does not invent a review date, rewrite an approval or alter a report snapshot.

- **Draft:** its proposer or administrator opens **Edit current draft**, supplies review date and safeguards, and checks the baseline/follow-up periods. Save creates a new version; independent approval follows normally.
- **Submitted / under review:** the independent reviewer opens review and requests a revision; the proposer returns the record to draft, edits the dates/safeguards and resubmits. Existing review history remains.
- **Approved with genuine current-version independent approval:** the existing approval decision remains valid for launch; the new launch gate checks that recorded decision. It does not require the new nullable fields to be backfilled silently.
- **Approved fixture label without an independent approval decision:** launch is blocked. The reviewer can request a revision from the approved state, followed by draft edit and a fresh review. A seeded status label is not a substitute for an actual approval record.
- **Active / completed:** existing execution, tasks and evidence remain available. A missing historical review date does not force editing an active record. Evaluation keeps historical limitations, and missing or overlapping follow-up is reported explicitly rather than fabricated.
- **Evaluated:** existing results and lessons remain intact. New closure decisions select the latest authorized evaluation and an explicit disposition; an unavailable comparison permits only **Inconclusive**.

New or revised proposals must have baseline quarters ending before launch, follow-up quarters beginning after implementation ends, and a review date on or after the final follow-up quarter. These stricter checks apply when the proposal is explicitly edited; the migration does not reinterpret historical records.
