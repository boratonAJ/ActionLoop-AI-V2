# ActionLoop AI 2.1.0 — comparison, merge decisions and verification

**Prepared:** December 2, 2026 (America/New_York)  
**Result:** A complete merged application, including source, compiled frontend, additive database migrations, reference data, existing local model assets, operational scripts and reproducible verification.

## 1. Which builds were compared

The baseline is **ActionLoop_AI_Management_Reporting.zip**, version 1 of the package last modified November 19, 2026. It is the latest final package located for this project and matches the established management-reporting milestone. The update source is the newly supplied **ActionLoop-AI-V2-competition.zip**.

The earlier **EngageAI_M2_v1.zip** and **engagement-performance-agent.zip** were also inspected for milestone requirements and historical boundaries. Their employee-level data, private evaluation truth, older instrument definitions and earlier API architecture were not substituted for the canonical final application's aggregate schema.

The competition archive is a divergent branch. It adds substantial dashboard, assistant, onboarding and intervention improvements, but lacks the final package's reporting and email modules. A complete replacement with that archive would regress the project. This release therefore starts from the final reporting build and integrates the competition changes while explicitly retaining the reporting branch and capstone constraints.

### File-level comparison

After excluding private installation state, dependency folders, caches and macOS metadata, the comparison covered **316 distinct source/asset/document paths**:

| Relationship between the two input packages | Paths |
|---|---:|
| Identical in both | 166 |
| Present in both with different contents | 71 |
| Present only in the competition branch | 30 |
| Present only in the final reporting build | 49 |

The complete per-file decisions and source SHA-256 values are in `docs/testing/final-release/source-comparison.json`. Every baseline path remains represented in the merged package. Modified historical release manifests are also retained under `docs/testing/prior-release/`. The top-level `release-manifest.json` identifies the actual delivered contents.

Private `.env` files, connector credentials, local passwords, runtime databases, patch backups and installed environments from the incoming ZIP were excluded from the distributable. Those originals were not altered. The supplied native importer provides an explicit route for retaining an existing installation's state and settings when upgrading.

## 2. What was merged and what was preserved

| Area | Competition updates integrated | Established final-build behavior retained | Main implementation evidence |
|---|---|---|---|
| Landing and branding | Updated workspace/sign-in integration | Interactive landing demonstration, animated logo, pause/resume control, reduced-motion support and tagline | `apps/web/src/main.tsx`, `styles.css` |
| Dashboard | Metric/chart questions carry exact scope, period, metric, method and lag; clearer distributions and charts | Canonical KPI definitions, history, team scope, coverage and protected-cell behavior | `analytics.py`, `registry.py`, `assistant_evidence.py`, `charts.tsx` |
| Ask ActionLoop | Clarifications, typo interpretation, follow-up questions, individual history deletion, timestamps, dashboard/onboarding context and stale-response rejection | Authorized local calculations, evidence references, typed visualization changes and non-executing advice | `agent.py`, `question_understanding.py`, `schemas.py`, `store.ts` |
| Knowledge and evidence | Exact approved passages, source versions, explicit retrieval status/conflicts and separate calculated-evidence cards | Source authorization, expiry/revocation behavior and distinction between guidance and outcome evidence | `rag.py`, `assistant_evidence.py`, document routes in `main.py` |
| Insight to action | Human-verified insight register, action alternatives and insight-linked proposals | Evidence-linked planning and explicit managerial approval | `action_guidance.py`, `VerifiedInsight`, intervention UI |
| Intervention execution | Safeguards, review dates, execution timeline, concurrent events and final Continue/Adapt/Stop/Inconclusive dispositions | Proposer/reviewer separation, exact-version decisions, task ownership, progress, fidelity and completion evidence | `workflows.py`, `schemas.py`, `models.py` |
| Evaluation and learning | More explicit sample coverage, temporal validation, concurrent-event context and inconclusive results | Pre/post, difference-in-differences, matched comparison, interrupted-series support, uncertainty and separately reviewed lessons | `evaluation.py`, `workflows.py`, Impact & learning UI |
| Dataset onboarding | CSV/XLSX staging, mapping, validation, privacy-screened aggregate preview, independent publication and contextual assistance | Existing direct imports, source connectors, row validation and atomic publication | `onboarding.py`, `onboarding_assistant.py`, `ingestion.py`, `onboarding.tsx` |
| Reporting | Integrated into the new navigation, assistant and evidence drawer | All reporting/email modules, frozen evidence, independent approval, durable outbox, schedules, report links and explicit acknowledgment | `reporting_*.py`, `email_*.py`, `reporting.tsx`, `reporting.css` |
| Trials and finance | Clearer forms, diagnostic displays and readable source records | Full editable inputs, independent reviews, source lineage, cash/capacity separation and prevention of double counting | `platform.tsx`, existing experiment/finance modules |
| Optional AI | Improved evidence-only response contract, local mock preview, classroom Azure mode and bounded transport handling | Optional OpenAI path, authorization, budgets, local fallback and honest diagnostics | `provider.py`, `live_ai.py`, `live_state.py`, configuration scripts |
| Operations | Native restart/native URL corrections and portable editor tasks | Local startup, private settings, email dependencies, reporting worker/scheduler, backup/recovery and deployment structure | `run_local.py`, `setup.py`, `jobs.py`, Docker/AWS files |

The core lifecycle remains **Observe → Diagnose → Recommend → Approve → Intervene → Evaluate → Learn**. Reporting remains an accountability layer over recorded communication, execution and evaluation; a delivered or acknowledged report does not automatically prove implementation or impact.

## 3. Important merge conflicts and repairs

### Reporting would otherwise disappear

The incoming branch omits seven reporting/email API modules, both reporting UI files, six reporting tables, the reporting migration, four reporting/email test modules, email configuration and the existing reporting DOM harness. Its edits to shared files also remove reporting navigation, the accountability intent, native background processing and the Celery reporting schedule.

All of these were retained. `reporting.tsx` and `reporting.css` remain byte-identical to the baseline. The shared router, models, schemas, assistant and navigation were merged so the old reporting feature and new competition features are available in one application. Report-accountability questions still run locally and cannot trigger a provider call, send mail, or acknowledge a report.

### The two database histories needed a real merge

Both packages published a different revision after `0002_live_platform`. Renaming or discarding either revision would strand existing installations. The release retains both IDs and adds a merge revision:

```mermaid
flowchart TD
    B["0002_live_platform"] --> R["0003_management_reporting"]
    B --> I["0003_insight_to_action"]
    I --> D["0004_dataset_onboarding"]
    R --> U["0005_unified_release"]
    D --> U
```

An installation already on either branch applies only the missing branch and then reaches one head. The merge revision itself rewrites no domain data. The incoming columns are nullable for existing rows, preserving historical decisions and frozen evidence without fabricating new safeguards, review dates or dispositions.

### Evidence, trial and finance interfaces needed corrections

The final review repaired several concrete regressions beyond the mechanical merge:

- The incoming evidence drawer hid saved values for management reports, accountability and evaluations. It now includes an expandable **Saved snapshot & provenance** section with the exact stored payload and fingerprint. A regression assertion compares the rendered report payload and SHA-256 value against the API response.
- The incoming trial placebo result is an object; passing it to a numeric formatter displayed an unavailable value. The UI now displays its effect, interval, p-value and warning correctly.
- The polished trial/ledger forms had removed the original full-input editors. Validated optional structured-data editors preserve those capabilities.
- Baseline-slope diagnostics, complete calculation records and finance source-line/document references remain inspectable.
- Chart bounds now support allowed negative trial values without reversing the scale.
- An outstanding document request can no longer open its evidence drawer after the signed-in identity changes.
- SVG tooltip titles use single strings, removing the React 19 title warning.

The build checks TypeScript configuration/diagnostics before emitting, includes reporting styles, and delivers a production React **19.3.1** runtime. The shipped offline runtime and licenses were aligned with that same tested bundle, so a normal local rebuild does not silently revert to the older React runtime.

### Operational integration fixes

The native importer now preserves `config/email.env` as well as database, credentials, connector configuration and relevant artifacts. It checks linked private paths before copying and refuses an initialized target. `scripts/import_installation.py` is a clearer entry point; the previous importer name remains available.

New installations default to live AI disabled and explicit synthetic-egress approval disabled. Existing private settings are retained. The existing email preview defaults remain unchanged. The AWS workflow now includes the safe email template required by the retained setup/deployment scripts; this packaging correction was reviewed statically, not deployed to AWS.

## 4. Interface compatibility and deliberate validation changes

The regenerated OpenAPI schema contains **105 path/method operations**. All **96** operations in the final baseline are still present. The **9 additions** provide per-turn history deletion, onboarding list/upload/detail/validation/approval, verified-insight list/creation, and deletion of an eligible unreviewed intervention draft. See `docs/api/openapi.json` and `docs/testing/final-release/api-compatibility.json`.

The assistant request/response schemas combine the new conversational and dashboard fields with the existing `accountability` intent and chart. No existing test function was removed from the six modified baseline test files; their new cases and adapted contract assertions are indexed in `test-function-comparison.json`. Reporting, email and authorization tests remain part of the merged suite.

Some workflow validation is deliberately stronger. An unchanged endpoint does not mean every previously accepted ambiguous input should remain accepted:

- New plans place baseline quarters before implementation and follow-up quarters after it, and record a review date and safeguards.
- Tasks are confirmed after an approved intervention is launched.
- Closing an intervention requires the latest authorized evaluation and an explicit disposition. An unavailable comparison permits only Inconclusive.
- A status label alone is not proof of independent approval.

Existing drafts can be edited. Submitted/under-review records can use revision-request → draft → edit → independent review. Existing genuinely approved records retain their decisions and can launch without a migration inventing new fields. Active/completed records remain accessible. The exact upgrade test demonstrated a previously approved intervention launching after migration.

## 5. Verification results

All tests used synthetic fixtures and isolated accounts. The underlying private installation in the attached archive was not used as a testing database.

| Check | Current result |
|---|---|
| Baseline before integration | **337 backend tests passed**, 12 reporting DOM/API checks passed |
| Merged backend | **424 passed**, 0 failed |
| Deployment and native-import helpers | **9 passed**, 0 failed |
| Release-root test discovery | **433 tests** discovered (424 backend + 9 helpers) |
| Management reporting compiled-React/API interaction checks | **12 passed**, including exact evidence snapshot/fingerprint |
| Complete lifecycle/onboarding compiled-React/API checks | **12 passed**, no React errors |
| Real Uvicorn/source-service HTTP acceptance | **10 passed** |
| Fresh archive and documented native launcher | **5 passed** |
| Assistant trust scenarios | **95/95 passed**, 112 requests, no paid requests |
| Strict TypeScript and production build | **Passed** |
| Original-source database migrations | **Both passed**, repeated upgrade unchanged, foreign keys valid |

The detailed record, commands and machine-readable outputs are in `docs/testing/final-release/VERIFICATION.md`. The sole backend warning is an existing Starlette test-client use of a deprecated AnyIO alias; it did not fail any test.

### End-to-end behaviors exercised

The compiled React interface was driven through landing/login, all eight workspaces, assistant layout controls, authorized diagnosis, evidence/source inspection, human insight verification, linked proposal creation, separate approval, activation, tasks, progress, concurrent events, completion, evaluation, separately reviewed learning and final disposition. It also exercised multipart dataset upload, mapping/privacy declarations, validation, self-publication rejection, independent publication, new-quarter visibility and historical dashboard preservation.

Reporting separately passed creation, frozen evidence, versioned edits, independent approval, queue confirmation, console delivery, draft-only scheduling, authenticated links, explicit acknowledgment, audit history and assistant accountability navigation.

Real HTTP tests started Uvicorn and the synthetic source service on local sockets. They exercised authentication/session rotation, server-side origin denial, compiled assets, 60 source rows and corrections, idempotent publication, independently reviewed multi-team trials, finance reconciliation/deduplication and API restart persistence.

The clean-launch test extracted an application archive with no existing virtual environment, credentials or database, ran the documented launcher, installed dependencies, migrated/seeded successfully, authenticated with its generated credentials and served the 60-team demonstration dashboard plus Reporting. The database had **1,344 observations**, valid foreign keys and revision `0005_unified_release`.

### Database preservation proof

| Database created using the actual original source | Original domain tables whose old-column row hashes were retained | Final domain tables | Repeat-upgrade result |
|---|---:|---:|---|
| Management Reporting build | **44** | 46 | Unchanged |
| Competition build | **40** | 46 | Unchanged |

The reporting fixture included independently approved frozen reports, queued and simulated deliveries, acknowledgment, schedule/run records and a genuine approved intervention. The competition fixture included verified insight and onboarding records. Both migrations preserve old-column row hashes, and both pass foreign-key checks. Portable regression tests reproduce both branch shapes and a fresh install.

## 6. How to run or upgrade

For a new macOS/Linux installation, extract the complete release, open its root directory and run:

```sh
python3 scripts/run_local.py
```

On Windows, use `Start-ActionLoop.cmd` or:

```powershell
py -3.13 scripts/run_local.py
```

Open **http://localhost:8080** and use the locally generated `credentials.local.txt`. First launch requires access to the pinned Python dependencies. The compiled frontend is included; Node.js is needed only to rebuild it.

For an existing native installation, stop it, retain its folder as rollback, extract this release into a separate non-nested folder, and run the importer **before** starting the new app:

```sh
python3 scripts/import_installation.py --from-directory "/absolute/path/to/old-actionloop" --confirm-app-stopped
python3 scripts/run_local.py
```

The importer is for the standard native SQLite location, not Docker/PostgreSQL. Review custom absolute paths in private configuration when relocating an installation. Keep Docker volumes and the existing Compose project for a Docker upgrade; back up before applying migrations. The supplied sample CSV uses **2034-Q3**, which must be registered in the governance period registry before validation/publication. Detailed instructions are in `START_HERE.md`.

## 7. Remaining boundaries

This release passed the exercised local application paths. It does not constitute a blanket guarantee for every external environment.

An executable native browser was unavailable, and the standard browser download was blocked by the permitted gateway. UI interaction tests therefore use compiled React in **jsdom connected to the real FastAPI application**. They do not establish native rendering, responsive layout, screenshots or browser-enforced cookie/CORS/CSP behavior. Separate real HTTP tests verify server-side behavior. The supplied native-browser scripts were aligned statically and remain available for execution on a browser-enabled machine.

Docker was unavailable. PostgreSQL/pgvector, Redis/Celery, container networking, cloud hosting/HTTPS, Windows/macOS first installation, semantic embedding inference, actual OpenAI/Azure responses and real SendGrid/SES/SMTP delivery remain target-environment checks. No real email or external model request was sent, and no deployed service was changed.

The milestone audit also preserves a pre-existing historical boundary: the canonical final release was not a verified migration of every earlier Next.js/PostgreSQL API or the original M2 corpus. Those earlier datasets use different questions, dimensions, calendars and private analyst/evaluation tables. This merge preserves the identified final build and the applicable capstone invariants; it does not claim that all historical schemas are interchangeable. Private evaluation truth remains outside the assistant.

## 8. Package contents and traceability

The ZIP includes the complete merged source and compiled application; both migration histories and the merge head; the original synthetic reference data and local model assets; management-reporting/email modules and safe templates; onboarding/insight/assistant updates; operational and upgrade scripts; automated tests; current verification outputs; a milestone-preservation matrix; a path-by-path comparison; regenerated API documentation; and a SHA-256 release inventory.

Historical acceptance reports remain labeled by their original directories. The authoritative current results are in `docs/testing/final-release/`. `scripts/verify_release.py` checks shipped files against the top-level inventory; run it before changing source or rebuilding. The external SHA-256 checksum supplied with the ZIP supports download-integrity checking.
