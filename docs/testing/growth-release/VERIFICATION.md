# ActionLoop AI 2.2.0 — Upgrade and Verification Report

**Prepared:** December 3, 2026 (America/New_York)  
**Baseline:** ActionLoop AI final merged release 2.1.0  
**Upgrade:** Growth Measurement Upgrade 2.2.0  
**Migration:** `0005_unified_release` → `0006_growth_measurement`

## Release outcome

The upgrade implements a direct growth-measurement workflow across the database, API, scoring/import functions, assistant, intervention planning, evaluation, reviewed learning, management reporting and React interface. It preserves the prior capstone application and its historical release documentation. The source, compiled frontend, migrations, tests, examples, local launchers and bundled embedding model are included in the full application package.

The executed Linux/SQLite software checks pass. Native browser acceptance remains **blocked**: the environment has a Chromium launcher without its executable, standard browser downloads were denied, and the separate cloud browser could not access the local application. The HTML feature tour contains actual styled DOM captures from passing compiled React/API interactions; these are not screenshots or a claim of native layout, cookie, CORS or CSP acceptance.

All verification uses fictional data. No organizational effectiveness, Gallup certification, live email delivery, hosted deployment or external model response is claimed.

## Aims and implemented growth objectives

ActionLoop AI supports a reviewable decision cycle: establish a measurable employee-growth problem, select and deliver an intervention, examine results against a prior plan, and retain reviewed learning for the next decision. This release addresses the measurement gaps that otherwise allow an engagement score, completed action or training attendance to be mistaken for growth.

| Objective or gap | Implemented change | Where managers see it |
|---|---|---|
| Measure growth directly | The existing Custom Growth and Development dimension is resolved using its own contributor count; registered measures preserve their native units | Growth results, assistant, evaluation outcome selector |
| Know what an instrument measures | Versioned custom/authorized-external definitions, item/composite scoring, range, direction, recall and missing-response rules | Measure definitions and source lineage |
| Avoid false Q12 equivalence | Custom and external identities remain distinct; an explicit Q12 request does not silently substitute the custom index | Definition review and assistant |
| Measure within a pilot’s real timing | Dated waves, optional quarter mapping, exact baseline/follow-up references, non-overlap checks | Waves & imports, protocols, evaluation |
| Know the actual sample and missingness | Reconciled eligible, responded, valid, unscored and missing counts; explicit coverage | Import preview and results |
| Protect small or invalid cells | Minimum cell threshold and source/privacy checks; unavailable data stays unavailable | Preview, results, reports and evaluation |
| Ingest usable evidence | Governed CSV, XLSX and JSON import, temporary respondent scoring, separate publication review | Waves & imports |
| Correct without erasing | Explicit full-batch replacement lineage and frozen fingerprints | Correction preview and evidence history |
| Separate activity from development | Delivery, skill, application, guardrail and manager-decision records with appropriate denominators and independent corroboration | Delivery evidence |
| Define success before results | Reviewed protocol, native-unit target and rationale, mechanism, protected opportunity, comparator, precision plan and decision rubric | Pilot protocols and intervention drafts |
| Evaluate the specified source | Single-team descriptive evaluation and multi-team registered-source panels using teams as clusters | Interventions and Impact & learning |
| Make uncertainty visible | Null estimates when prerequisites fail, coverage/exclusion disclosure, unavailable intervals for degenerate variation, no automatic causal claim | Evaluation and trial results |
| Learn from inconclusive results | Reviewed implementation or measurement-gap lessons with next actions | Impact & learning |
| Use consistent evidence in decisions | Exact measure/wave/team context in the assistant; versioned native growth evidence in frozen management reports | Ask ActionLoop and Reporting |

A perceived opportunity score, a demonstrated skill and workplace application answer different questions. The application now stores and presents these separately. It does not establish the validity of an instrument merely because a definition was approved. The authorized-external workflow requires an authorization note but does not verify a license or supply proprietary item wording.

## Codebase comparison and preserved milestones

The audit imports the pristine 2.1.0 application and the upgraded application in isolated processes, compares their actual OpenAPI contracts, inspects public Python declarations and call shapes, compares ORM metadata and migration history, and hashes original tests. The current OpenAPI document is generated from the current application.

| Compatibility check | Verified result |
|---|---|
| Original API operations | 105 of 105 retained |
| Current API operations | 130, including 25 additions |
| Removed operations or operation-ID changes | 0 |
| Original public Python declarations | 485 of 485 retained; 612 current |
| Existing callable signature changes | 2, both optional additions preserving prior call shapes |
| Original backend/helper test files | All 21 retained byte-for-byte; no original test names removed |
| Added storage | Six growth tables |
| Changes to original table structure | Three defaulted fields added to `lessons` |
| Migration history | Original migrations unchanged; additive `0006_growth_measurement` |
| Shipped import examples | All five definition/data artifacts validated using actual schemas, parser, independent review and publication |

All eight original workspaces remain: Dashboard, Teams, Feedback, Analytics, Interventions, Impact & learning, Reporting and Governance. Growth is added as the ninth workspace. Prior operational analytics, source onboarding/connectors, assistant controls, intervention approval and execution, financial reconciliation, management-report delivery evidence, scheduling and acknowledgment remain in the package and are exercised by the relevant regression suites.

The five original operational evaluation outcomes retain their earlier request serialization and validation. New growth references are optional additions. The comparison-team limit expands from 30 to 100. Operational observations remain separate from the new growth tables. Historical frozen report snapshots retain their original v1 hashing behavior; new snapshots use v2 to preserve exact native growth values.

### Deliberate evidence-policy changes

Preserved interfaces do not mean that every former approval remains permissible. New real growth-labelled raw panels must use an approved protocol and registered measurement source. Generic real raw-panel calculations remain available as explicitly unverified demonstrations; they cannot receive a new impact review or support financial reconciliation. This also applies to historical pending raw-real panels. Already reviewed historical records remain readable; synthetic method demonstrations remain supported.

Corrections change which evidence is current. New evaluation/report/lesson use is source-sensitive, while historical frozen snapshots remain historical records. A protected operational quarter cannot become report-eligible merely because the same team has another released growth wave. A measurement-only team can receive growth evidence without fabricated operational KPIs.

The detailed declaration/request comparison and intentional changes are recorded in `docs/testing/growth-release/code-compatibility.md` and `.json`. These checks establish interface retention and the stated tested behavior; they do not prove arbitrary semantic equivalence for every possible input.

## Executed verification

| Verification layer | Result | Scope |
|---|---|---|
| Baseline backend/helper suite | 433 passed | Unmodified 2.1.0 baseline |
| Final backend/helper suite | **484 passed, zero failures/errors/skips** | 475 API tests and 9 helper tests; isolated synthetic databases |
| Growth UI journey | **12 checks passed** | 358 real API interactions through compiled React and jsdom; zero unexpected API or DOM errors |
| Existing reporting UI journey | **12 checks passed** | Draft, edit, frozen evidence, independent approval, simulated delivery, schedules and explicit acknowledgment |
| Existing lifecycle/onboarding UI journey | **12 checks passed** | All original workspaces; finding-to-intervention-to-learning; reviewed dataset publication |
| Assistant trust benchmark | **95/95 scenarios** | 112 requests; all applicable intent, clarity, numeric, scope, source and unsupported-claim checks passed |
| Real HTTP regression | **10 checks passed** | Actual Uvicorn, session rotation/origin handling, asset service, source corrections, trial/finance review and restart |
| Fresh source-archive launcher | **7 checks passed** | Shipped native launcher, generated credentials, migrations, growth publication, report approval, clean stop and restart |
| Frontend and dependencies | **Passed** | Production build, TypeScript typecheck and `pip check` |
| Shipped examples | **Passed** | Equivalent aggregate CSV/XLSX/JSON; temporary respondent scoring and independently approved definition |
| Native browser | **Blocked** | No working Chromium executable; no native screenshots, layout or browser-security acceptance |

These are different test layers, with some overlapping workflows. Their counts must not be summed into a claim of a single number of independent tests. The latest Growth capture rerun used 358 API calls; an earlier passing run used 359. The count varies with ordinary UI fetch timing, not the twelve verified workflow assertions. The only final pytest warning is an upstream Starlette/AnyIO BlockingPortal deprecation.

### Growth cases exercised

The new backend tests cover immutable definitions and scoring, valid contributor counts, missing/unscored responses, duplicate temporary respondent identifiers, privacy thresholds, authorized publication, source correction, target and window validation, source-sensitive evaluation and learning, report precision, ordinary/growth intent separation, Q12 ambiguity handling, explicit assistant context and stale-source rejection.

The compiled Growth journey creates and independently approves a two-item/composite instrument; stages and publishes CSV data; previews a protected JSON cell; publishes an XLSX correction; completes and approves a protocol; corroborates application evidence; calculates a registered-source multi-team result; evaluates a normal intervention; records an inconclusive measurement-gap lesson; and creates a valid intervention draft from the approved protocol. It also verifies the exact selected measure, waves and team stay attached to assistant follow-up questions.

The original operational-outcome and reporting workflows remain covered by the retained regression suite and UI journeys. Tests include refusal of author self-review, clear separation of report communication from action/outcome evidence, and preservation of older dashboard periods when a new dataset is published.

### Migration and restart preservation

SQLite tests verify the additive upgrade from the prior migration head and repeat execution, retaining old column/row hashes and the original migration files. Existing upgrade tests also cover populated approvals, frozen reports, outbox and other prior records.

The native-launcher smoke test built and extracted a temporary source archive, checked CRC and file hashes, then ran `scripts/run_local.py --skip-install --no-simulator` using the already installed virtual environment through an explicit temporary symlink. It generated eleven distinct private account passwords, served the compiled assets and original sixty-team bootstrap, approved and published a new native measure, froze its exact `3.4567890123456` value in assistant evidence and a management report, and obtained independent report approval without queueing delivery.

The two launcher processes exited cleanly. Restart preserved the new measure, lineage, evidence, report, configuration and credentials. All 1,344 original observations and 13,440 dimensions retained identical complete-row hashes; SQLite integrity passed and foreign-key violations were zero. The working private configuration was unchanged and disposable credentials were removed. Optional model weights were omitted from this temporary launcher archive; the full delivered package retains the baseline bundled model.

This verifies a fresh extracted source tree with installed dependencies. It is not a first-time network dependency installation or Windows/macOS execution claim.

## Review the implemented interface

Open `ActionLoop_AI_v2_2_0_Feature_Tour.html` in the delivery files or in `docs/testing/growth-release/`. It is self-contained and requires no server or network. Its 26 chapters include fifteen new Growth states, eight preserved workspaces and three preserved lifecycle/onboarding detail states.

The captures preserve the actual compiled React markup, production CSS and current form field values from passing API journeys. They include the measure editor, approved registry, CSV preview, protected JSON preview, reviewed Excel correction, complete decision rubric, delivery form, approved application evidence, intervention draft, governed trial, normal evaluation, inconclusive lesson and contextual assistant. Capture controls are inactive. They have been inspected for expected labels/values and the absence of sign-in forms, password fields, scripts and token material. Native visual acceptance remains outstanding.

## Install and safely upgrade

### New native installation

1. Extract the complete application ZIP and open its application folder.
2. Run `python3 scripts/verify_release.py` before first startup to compare the shipped files with the SHA-256 inventory.
3. Run `python3 scripts/run_local.py`. Windows users can use `Start-ActionLoop.cmd` or `py -3.13 scripts/run_local.py`.
4. Open `http://localhost:8080`, choose **Open workspace**, and sign in using the newly generated local `credentials.local.txt`.
5. Open **Growth**, read the upgrade guide and review the clearly labelled fictional examples before connecting organizational data.

Python 3.11 or newer is supported by the shipped launcher; this release was verified with Python 3.12 on Linux. The compiled frontend is included, so Node is needed only to rebuild it. First-time Python dependency installation requires network access. Credentials and active databases are not shipped.

### Existing native installation

1. Stop the prior API and simulator. Preserve the old folder and a database backup as a rollback copy.
2. Extract the upgrade into a separate non-nested folder and do not initialize it first.
3. From the new root, run:

   ```sh
   python3 scripts/import_installation.py --from-directory "/absolute/path/to/old-actionloop" --confirm-app-stopped
   ```

4. Review copied configuration for external paths and `ACTIONLOOP_DATA_DIR`, then run `python3 scripts/run_local.py`. The existing importer copies the supported private-state subset and standard SQLite backup, retains the old installation, and refuses an already initialized target. Arbitrary external files and the old virtual environment are not copied.
5. Confirm version `2.2.0` at `/api/health`, sign in and review your existing interventions, reporting and configuration before starting a new growth protocol.

The native importer is for the standard SQLite installation. Retained Docker/Compose procedures must be used with the existing project/volumes and a database backup; Docker/PostgreSQL execution was not performed here. Do not point an old release at a migrated live database as a rollback strategy. Restore the preserved old installation and backup instead.

## Reproduce the verification

Run from the extracted application directory after installing the relevant pinned runtime and test dependencies. See `scripts/testing/README.md` for complete setup and native-browser prerequisites.

```sh
.venv/bin/python -m pytest services/api/tests scripts/tests -q
npm --prefix apps/web run build:production
npm --prefix apps/web run typecheck
.venv/bin/python -m pip check
.venv/bin/python scripts/evaluate_assistant.py --output docs/testing/growth-release/assistant-benchmark.json
.venv/bin/python scripts/testing/final_release_http_verify.py --output docs/testing/growth-release/http
.venv/bin/python scripts/testing/growth_archive_verify.py --output docs/testing/growth-release/native-launcher-results.json
```

The three JavaScript functional journeys are `growth_dom_verify.cjs`, `reporting_dom_verify.cjs` and `final_release_dom_verify.cjs`, under `scripts/testing/`. They use `ACTIONLOOP_TEST_PYTHON` and separate `ACTIONLOOP_TEST_OUTPUT` paths and run isolated real API sessions. The native browser helper is `scripts/testing/growth_browser_verify.py`; supply an installed supported browser through its `--chromium` option or `ACTIONLOOP_TEST_CHROMIUM`.

## What still requires target-environment or organizational acceptance

- **Native browser behavior:** actual layout, responsive rendering and browser-enforced cookie/CORS/CSP behavior. An executable browser is required.
- **Infrastructure:** Docker, PostgreSQL/pgvector, Redis/Celery, hosted deployment and clean Windows/macOS installation were not executed.
- **External integrations:** real email delivery and real external model responses were not invoked. Console email and mocked model transport are explicit in the evidence.
- **Organizational measurement:** authorized instrument use, construct validity, sufficient coverage, adequate number of independent teams and useful precision need assessment on actual data.
- **Decision value:** a prospective pilot must test whether the information changes managers’ decisions and whether those decisions improve employee growth without unacceptable workload or access disparities.

The software now supports this measurement and decision process. A positive synthetic result or a passed test suite cannot establish that a particular intervention works for a real organization.

## Included evidence and release integrity

The package includes the current OpenAPI contract, full source and compiled assets, prior milestone documents, the new growth methods guide, the upgrade guide, import examples, raw XML/JSON verification results, compatibility comparison, functional captures, reproduction scripts and a per-file SHA-256 inventory. The separate checksum sidecar identifies the complete delivered ZIP.

Key records are under `docs/testing/growth-release/`: `verification-summary.json`, `api-and-script-results.xml`, `assistant-benchmark.json`, `native-launcher-results.json`, `code-compatibility.json`, the three DOM result files, real HTTP result files, and `environment-limits.json`. Historical verification directories retain their original version context and do not substitute for the current results.
