# ActionLoop AI 2.2.0 — Growth Measurement Upgrade

This complete upgrade extends the merged 2.1.0 capstone application. It adds direct growth measurement and the evidence needed to distinguish intervention delivery, learning and workplace application. The original dashboard, assistant, interventions, impact workbench, reporting, onboarding, connectors, financial reconciliation and governance remain available.

The system supports managerial decisions. Its tests demonstrate software behavior on fictional data; they do not establish that an intervention improves actual employee growth or that a custom instrument is a validated Gallup Q12 measure.

## What changed and where to see it

| Measurement gap | Implemented capability | Application location |
|---|---|---|
| Overall engagement substituted for growth | Direct **Custom Growth and Development** outcome from the existing dimension, using its own contributor count | Growth → Results & coverage; intervention outcome selector; assistant |
| Undefined instrument or score | Immutable, separately reviewed item/composite definitions with native range, unit, direction, recall window, missing-answer rules and version | Growth → Measure definitions |
| Custom data mislabeled Q12 | Separate custom and authorized-external families; authorization attestation for external instruments; explicit item/version references | Measure definition and result provenance |
| Quarterly data too coarse for a pilot | Separately dated measurement waves, optional quarter mapping and exact baseline/follow-up wave selection | Growth → Waves & imports; evaluation plan |
| Unknown actual sample | Eligible, responded, valid, unscored and missing counts; coverage and fixed-cell privacy checks | Import preview and Results & coverage |
| Repeated surveys mixed with operational observations | Dedicated measurement tables; no overwrite or duplication of the original team-quarter operational rows | Growth import publication |
| Individual responses retained unnecessarily | Temporary respondent scoring and duplicate checks; only aggregate cells and provenance persist | Respondent import profile |
| Corrections overwrite history | Explicit replacement lineage, independent correction review and frozen source fingerprints | Waves & imports; evidence drawer |
| Activity mistaken for growth | Separate delivery, skill, application, guardrail and manager-decision evidence stages | Growth → Delivery evidence |
| Undefined success or decision rule | Native-unit improvement target, mechanism, protected application opportunity, comparator, power plan, guardrails and Continue/Adapt/Stop/More-evidence rubric | Growth → Pilot protocols |
| Evaluation inputs disconnected from published sources | Single-team descriptive evaluation and multi-team source panels built from the shared approved measurement resolver | Interventions; Impact & learning; Pilot protocols |
| Inconclusive results discarded | Measurement-gap and implementation lessons, explicit next actions and independent review | Impact & learning → Evaluation results / Reviewed learning |
| Reports and assistant use inconsistent measures | Shared native-scale resolution, versioned evidence and growth-aware frozen management reports | Ask ActionLoop; Reporting |

## Install or upgrade

The compiled React frontend is included. Use Python 3.11 or newer; verification used Python 3.12 on Linux. Node is needed only for rebuilding the frontend. First-time Python dependency installation needs network access.

For a new installation, extract the ZIP, open its application directory and run:

```sh
python3 scripts/run_local.py
```

On Windows, use the existing `Start-ActionLoop.cmd` launcher or `py -3.13 scripts/run_local.py`. Open `http://localhost:8080`, choose **Open workspace**, and use the locally generated `credentials.local.txt`. These credentials are created per installation and are not distributed in the package.

For an existing native installation:

1. Stop the old API and simulator. Keep the old folder and database backup as your rollback copy.
2. Extract this upgrade into a separate, non-nested folder. Do not initialize it first.
3. From the new root, run `python3 scripts/import_installation.py --from-directory "/absolute/path/to/old-actionloop" --confirm-app-stopped`.
4. Review custom external file paths and any `ACTIONLOOP_DATA_DIR` setting before startup. The importer copies the standard native SQLite database through SQLite's backup API and retains the supported private configuration, artifacts and installed model directories. It preserves the source installation, refuses an initialized target, and does not copy arbitrary external files or its virtual environment. See [the exact state-copy scope](START_HERE.md#upgrade-an-existing-native-installation).
5. Run `python3 scripts/run_local.py`, confirm **2.2.0** at `/api/health`, sign in, and open **Growth**. Review existing reporting, interventions and configuration before operating on real data.

The migration head is `0006_growth_measurement`, after the retained unified `0005_unified_release` history. The migration adds six growth tables and three defaulted lesson fields. Existing business rows, approved reports, evidence snapshots and private configuration are retained. New fictional pulse examples are added only to the existing synthetic demonstration organization when its explicit seed/bootstrap path runs; operational observations are not replaced.

For a Docker installation, use the retained Compose upgrade and database-backup procedures with the same project and volumes. The native importer is for the standard SQLite installation. Docker/PostgreSQL/Redis/Celery execution remains a target-environment verification gate.

## Walk through the growth objective

### 1. Establish the question and select a measure

Open **Growth → Results & coverage**. First examine the existing **Custom Growth and Development** dimension. It is a custom 0–100 dimension, separate from overall engagement. The seeded recent-development opportunity and skill-application measures use their own 1–5 and 0–4 scales. Their collection windows and units remain visible.

Decide whether the pilot aims to improve access to development, demonstrated learning, workplace application, or more than one of these. Define one primary outcome before observing follow-up results. Keep supporting measures distinct. A perceived opportunity score does not prove skill gain; a course or meeting count does not prove application.

### 2. Register the instrument and approve its version

In **Measure definitions**, create a custom definition or register an authorized external instrument. Record item keys, label, native range, unit, favorable direction, recall window, response step and unscored codes. Declare reverse scoring where applicable. For a composite, explicitly choose its items, weights, minimum answered, missing-data policy and native or normalized scale.

An external-family definition requires a source and authorization note. The application does not supply proprietary item wording or certify instrument validity. A separate authorized account reviews the definition. Changes create a new version; published measurements retain the version with which they were scored.

### 3. Register real collection windows

Create each baseline and follow-up wave under the approved definition. Record actual start/end dates. Optional quarter mapping must contain the whole wave. Multiple waves mapped to one quarter remain distinct; the evaluator requires explicit wave selection when quarter mapping is ambiguous.

Keep baseline windows before implementation and follow-up windows after implementation. Do not compare overlapping windows as if they were independent time points. For the included synthetic example, two waves precede March 2026 implementation and two follow it. This is fictional retrospective method practice, not prospective organizational evidence.

### 4. Import, inspect and independently publish

Stage CSV, XLSX or JSON rows. Aggregate imports require native means and actual valid counts with reconciled eligible/responded/unscored/missing counts. The respondent profile accepts temporary respondent codes and item answers for scoring, then discards the individual information.

Inspect the native values, privacy screening, counts, source hash and scorer/definition version in the preview. A different reviewer publishes the batch. Small or invalid cells remain unavailable; the system never converts them into zero. Use the included [fictional examples](data/growth-examples/README.md) to practice before onboarding an authorized source.

### 5. Prespecify the intervention and decision rule

Create a pilot protocol with the growth objective, mechanism, skill definition, delivery plan, application opportunity, evidence rule and workload/access guardrails. Select the exact measure and version, target magnitude in its native unit, implementation dates, baseline/follow-up windows, treated/comparison teams and review date.

Document comparison eligibility, assignment, missing-data policy, minimum coverage, power/precision plan and the manager decision rubric. The computational floor of four teams per arm for the multi-team estimator is not proof of adequate power. A one-team pilot produces descriptive evidence. Approve the protocol independently before organizational implementation if claiming prospective registration.

Use the normal intervention workflow to assign owners and tasks and obtain its independent approval. A protocol and a task checklist do not replace execution records. A linked approved protocol copies the frozen outcome, target and windows into the intervention plan.

### 6. Record delivery, learning and application separately

In **Delivery evidence**, identify the protocol, team, stage and window. Record eligible, assessed and achieved counts, supporting evidence references, source description, interpretation and date. Optional time spent supports implementation-burden review.

Coverage is assessed/eligible; achievement is achieved/assessed. The stage defines what “achieved” means. For example, attendance, a prespecified skill-rubric standard and observed application are different events. Independent corroboration and privacy rules apply. Use an explicit replacement version to correct a record; do not add duplicates to inflate a rate.

### 7. Evaluate against the planned outcome

Complete the approved intervention, retain fidelity and concurrent-event records, then run its planned evaluation. The result shows native units, definition, baseline/follow-up coverage, observed change, descriptive adjusted change where supported, target assessment and limitations.

For an approved multi-team protocol, **Evaluate from published measurements** constructs the panel from released source cells. It records all planned teams, including exclusions, source fingerprints and windows. It does not accept user-entered outcomes as a governed growth panel. Each team is a cluster; more respondent rows do not create more independent teams.

Missing or protected follow-up, inadequate complete-team coverage or missing organizational implementation evidence produces an inconclusive result with no effect estimate. Zero between-team variance does not produce a falsely precise confidence interval. Observed or comparison-adjusted improvement never automatically sets a validated-causal-impact flag.

### 8. Record the decision and the learning

Review the target alongside uncertainty, implementation, application and guardrails. Use Continue, Adapt, Stop or Inconclusive deliberately. An inconclusive evaluation supports an implementation or measurement-gap lesson with a next collection/action plan; it cannot support an outcome lesson that asserts improvement.

Lessons require separate review. Source changes prevent stale growth evaluations and newly linked lessons from re-entering current result lists, retrieval or newly generated reports. Historical frozen reports remain historical snapshots. A new evaluation and new reviewed lesson can document the corrected interpretation.

### 9. Brief managers using the same evidence

Ask **“Show employee growth and development results”**, **“Show recent development opportunity pulse results”**, or **“Show workplace skill application results.”** An explicit Q12 request does not silently use the custom index. A question about employee learning requires an appropriate registered learning measure. Growth answers use the deterministic calculation path and expose their evidence.

Create a management report as before. New report snapshots contain the native growth measure, version, window, actual valid counts, coverage, provenance and missing-measure status. Approval, queueing, delivery and acknowledgment remain separate from intervention execution and measured impact. The default console provider sends no email.

## Preserved behavior and deliberate changes

All prior workspaces and API paths remain. Legacy operational evaluation plans retain their original serialized shape. Existing report snapshots and hashes use their original versioned behavior. The original quarterly privacy release rule continues to govern operational report/workflow eligibility; a separate growth wave cannot bypass a suppressed quarterly cell. A measurement-only team can receive a growth report without invented operational KPIs.

Generic raw multi-team panels remain available for method demonstrations. New real-data raw panels are explicitly unverified, cannot claim prospective registration, and cannot receive a new impact review or support finance reconciliation. Real growth estimates must use approved measurement sources and a reviewed protocol. Historical stored trial and finance records are retained; the new provenance requirement applies to future approval actions. Synthetic trial demonstrations continue to run through the original route.

## Verification and limits

Read the [current verification record](docs/testing/growth-release/VERIFICATION.md) for exact executed checks, counts and commands. The package includes all test source, an API contract, a SHA-256 inventory and styled static captures of actual compiled React states obtained through functional API journeys.

The environment ran the Python/API, migration, React/TypeScript, functional DOM and real HTTP checks. The fresh source-archive native-launcher path passed seven checks with an already installed Python environment and `--skip-install --no-simulator`. That acceptance covers startup and retained state across restart; first-time network dependency installation and source-simulator startup through that launcher were not tested.

Native Chromium visual checks were blocked by a missing browser binary and denied standard download; the separate cloud browser could not reach the local server. Static tour captures are not native screenshots or evidence of responsive layout or browser-enforced cookie/CORS/CSP behavior. Docker, other operating systems, hosted infrastructure, live email and real model calls remain target-environment checks.

Finally, a prospective organizational pilot must establish instrument validity, feasible targets, adequate precision, implementation fidelity, learning transfer, access fairness and manager decision quality. No packaged synthetic test can establish those organizational outcomes.
