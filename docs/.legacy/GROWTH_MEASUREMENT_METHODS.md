# Growth measurement, implementation and evaluation methods

This document describes the **implemented ActionLoop AI 2.2 contracts**. It is a guide to planning and operating a growth pilot, and to interpreting the evidence the application can produce. The application does not certify a measurement instrument, prove that an intervention caused growth, verify external randomization, or demonstrate realized organizational savings.

The release preserves the established engagement index, ten custom dimensions, quarterly operational observations, legacy evaluation methods, intervention lifecycle, approval rules, frozen evidence, reporting and delivery history. It adds a direct route from a versioned growth measure to an approved protocol, implementation evidence, evaluation and reviewed learning.

The implementation is defined by [measurement schemas](../services/api/app/growth_schemas.py), [measurement services](../services/api/app/growth_measurements.py), [direct evaluation](../services/api/app/growth_evaluation.py), [protocol and implementation workflows](../services/api/app/growth_workflows.py), [team estimators](../services/api/app/experiments.py), and their acceptance tests. API paths below include the `/api/v1` prefix. Normal authenticated access, organization boundaries and team authorization apply to every route.

## 1. Keep the outcome and its evidence streams distinct

| Question | What to register or record | What the result supports |
|---|---|---|
| Do employees report a better opportunity to grow? | A clearly defined growth item or composite, its recall period, original unit, valid response count and collection wave | An observed measurement, with its coverage and limitations |
| Was the intended support delivered? | `delivery` evidence with eligible, assessed and achieved counts and an independently reviewed source | Receipt or implementation under the declared rule |
| Did participants demonstrate the capability? | `skill` evidence against a defined assessment rubric | Demonstration in the assessment context |
| Was the capability applied at work? | `application` evidence tied to an actual opportunity and a stated verification rule | Recorded application in that context |
| Were access, workload or quality safeguards met? | `guardrail` evidence and the protocol's safeguards | The stated check, subject to its coverage and source |
| Did managers make a better supported decision? | The protocol's decision rubric and a `manager_decision` record; optional recorded minutes | A documented decision process, not an automatically validated improvement in management quality |
| Did the intervention cause the change? | A credible design, comparable released measurements, implementation evidence and an appropriate counterfactual | An estimate conditional on its design and assumptions; no automatic causal certification |

Attendance, a completed task, a positive pulse response and demonstrated transfer are different facts. Do not replace one with another. A learning platform acknowledgement or an email receipt does not establish skill acquisition or application.

### Custom measures and external instruments

`custom_growth_development` refers to the existing **Growth and Development** dimension. Its stored scale remains 0–100 and its unit is `points`. It uses the dimension's recorded contributor count, plus the parent team's release restrictions. It is not the overall engagement index and does not reconstruct original item answers.

New measures use an immutable identifier of the form `<definition_id>::<item_or_composite_key>`. A definition has an instrument key, string version such as `1.0`, source reference, family, description, item definitions and optional composites. `family` is `custom` or `authorized_external`. External definitions require an authorization note. Internal approval records the review and attestation; it does not itself establish vendor authorization or psychometric validity.

The supplied demonstration instrument is custom and fictional. The release supplies no Gallup Q12 questionnaire text or certified Q12 scores. If an organization provides an authorized external definition, retain its exact construct, scale, scoring and recall period. Do not rename a custom recent-growth pulse as Q12 or interpret a twelve-month recall item as a four-week pilot measure.

## 2. Native scores, counts and privacy

### Preserve units through the whole loop

An item specifies `minimum`, `maximum`, `unit`, favorable `direction`, `recall_period`, unscored codes and optional permitted response `step`. Respondent scoring also applies the item's declared reverse-scoring rule. Aggregate uploads contain already scored native means and need the appropriate source documentation.

For a native score `x` on a scale from `a` to `b`, the optional normalized index is:

```text
normalized_mean = 100 × (x − a) / (b − a)
```

For example, 3.6 on a 1–5 scale maps to 65 on the normalized 0–100 index. The value 65 is not “65% engaged” or “65% of employees improved.” Native means remain the primary values for the registered measure, evaluation and practical target. An explicitly registered normalized composite remains an index with the unit and scoring rules stated in its definition.

Source values retain their stored precision. Display rounding does not rewrite measurement cells, source hashes, frozen evidence or evaluation provenance.

### Survey measurement counts

Aggregate imports require these counts for each team, wave and item/composite:

| Field | Meaning and constraint |
|---|---|
| `eligible_n` | Number eligible for that survey wave |
| `responded_n` | Number of distinct survey respondents in the team and wave |
| `valid_n` | Number with a valid scored value for this particular item or composite |
| `unscored_n` | Respondents with a registered unscored value, such as the supplied N/A code |
| `missing_n` | Respondents missing this item; it may be derived as `responded_n - valid_n - unscored_n` |
| `native_mean` | Mean among valid scored responses; it must be absent when `valid_n` is zero |

The contract enforces:

```text
valid_n + unscored_n + missing_n = responded_n <= eligible_n
```

Items in the same team and wave must agree on `eligible_n` and `responded_n`. Their `valid_n` values may differ. An unanswered item and an N/A response are recorded separately; neither becomes a numeric zero. Nonresponse by an eligible employee is not the same as an item missing among respondents.

Respondent-profile imports use temporary respondent codes to detect duplicate answers, establish distinct respondents and score composites at the respondent level. The application persists approved team aggregates and source lineage, not the supplied respondent codes or individual answers. Item means alone cannot establish a respondent-level composite's missingness or contributor count. Aggregate composite imports therefore require documented external scoring evidence.

The release floor is `MIN_CELL_SIZE`, constrained to be at least 10. New measurement cells require eligible, responded and item-valid counts to meet that floor. The original dimension also requires its own count and the parent observation to pass release checks. Protected cells have no released score or contributor counts. Suppressed values do not enter the response-weighted rollup, evaluation panel, report or frozen result.

The descriptive growth rollup weights **released team means by their item-valid response counts**. It describes the released respondents in that selected scope. Changes in respondents or team coverage can change the rollup. Trial estimators use a different, explicit weighting rule: equally weighted independent teams.

### Implementation and application counts

Implementation records use a different denominator contract:

```text
0 <= achieved_count <= assessed_count <= eligible_count
assessment coverage = 100 × assessed_count / eligible_count
achievement among assessed = 100 × achieved_count / assessed_count
```

“Achieved” means that the stage's documented criterion was met. For `application`, it must mean the declared application criterion, not simply training attendance. People who were not assessed are not automatically counted as failures. State who was eligible, how assessment opportunities were selected, who assessed the work and what evidence supports the criterion.

Implementation records use both minimum-cell and complementary-count protection. The eligible and assessed groups must meet the release floor. Each nonzero count among eligible, assessed, achieved, assessed-minus-achieved and eligible-minus-assessed must also meet the floor. When that condition fails, counts, rates, count-bearing narrative, recorded minutes and the input digest are withheld from the public record view. Review state and non-sensitive lineage remain visible.

Records are immutable. A correction sets `supersedes_id` and creates a higher version. There can be only one version number for a protocol/team/stage/window combination. Current summaries exclude replaced records from implementation completeness checks.

## 3. Define collection waves without rewriting quarters

Existing operational observations remain on the registered reporting-quarter axis. A new measurement wave has its own identifier, definition, label, collection start and end dates, and optional `reporting_period`.

An evaluation selects either:

1. `baseline_periods` and `followup_periods`, retaining the legacy quarterly meaning; or
2. `baseline_wave_ids` and `followup_wave_ids`, with both quarter lists empty.

The complete baseline must precede follow-up. Collection windows within a phase must not overlap. A new intervention's baseline windows must finish before implementation starts, and follow-up windows must begin after implementation ends. Review must occur on or after the last planned follow-up ends. Real execution and evaluation retain the existing date gates.

Registering future waves is permitted. Publishing real measurements before the wave ends is not. Planning uses registered wave dates, so an approved prospective protocol does not require outcomes that have not yet been observed.

Multiple registered waves can fall in one reporting quarter. They are not silently pooled into one team-quarter observation. If more than one wave maps to a requested quarter, select the intended waves explicitly.

**Collection dates are not recall periods.** A questionnaire administered after an intervention can still ask about experience before it. The protocol reviewer must choose an appropriate lag or later follow-up. The same caution applies to delayed outcomes such as retention: a short pilot cannot supply an outcome that has not had time to occur.

## 4. Standard intervention evaluation versus a team trial

### One treated team: direct growth evaluation

The established intervention workflow now accepts `outcome: "custom_growth_development"` or `outcome: "registered_growth"`. Registered measures also supply `measure_reference`. The existing five outcome values retain their prior serialization and calculation path.

The direct-growth evaluator resolves the selected measure, its exact version, released counts and windows. It does not replace unavailable growth values with the engagement index. Its methods are:

| Method | Implemented calculation | Main interpretation limit |
|---|---|---|
| `pre_post` | Mean follow-up native value minus mean baseline native value for the treated team | No counterfactual |
| `difference_in_differences` | Treated change minus the average change of complete prespecified comparison teams | Descriptive adjusted comparison; one treated team does not provide independent-team uncertainty |
| `matched_comparison` | Up to three eligible authorized comparison teams nearest in baseline native growth mean, then the same adjusted comparison | Baseline matching does not establish exchangeability or causal validity |
| `interrupted_time_series` | Segmented trend against elapsed calendar days, with a level and slope change and HAC lag-1 covariance | Model-dependent result; coincident events, seasonality and specification remain concerns |

At least two baseline and two follow-up observations are required by the descriptive calculation. Interrupted time series requires at least eight baseline and four follow-up windows. A complete treated series is required; incomplete or protected comparison teams are identified and excluded. Matching uses baseline values rather than future outcomes.

The general single-treated-team `confidence_interval` is `null`. An interrupted-time-series model may contain its own explicitly model-based interval; that is not an independent-team causal confidence interval. Results include native unit, frozen measure identity, exact released source cells, source hashes, baseline/follow-up coverage, concurrent events, follow-up end date, limitations and target assessment.

If coverage or timing cannot support the comparison, the saved result has `status: "inconclusive"`, null effect/change fields and no claimed improvement. It remains a useful record of what could not be learned.

### Multiple independent teams: governed trials

`POST /api/v1/growth/protocols/{protocol_id}/evaluate` creates an `Experiment` directly from released registered measurements. It accepts no user-entered outcome array. The approved protocol fixes the primary measure, assignment, windows, target, missing-data rule and coverage conditions.

The supported designs have a common treatment start and stable team assignment:

- **`cluster_randomized`:** compare mean follow-up team outcomes in the assigned treatment and comparison arms. Interpretation relies on the documented randomization and appropriate handling of interference and attrition. The software does not conduct or verify an external allocation process merely because the design is selected.
- **`difference_in_differences`:** compare team-level baseline-to-follow-up changes between arms. Parallel trends, no anticipation and a credible comparator are identifying assumptions. A non-significant pretrend or placebo does not establish them. Staggered adoption is not supported by this estimator.

For each team, repeated waves are averaged within phase. Independent sample sizes are the numbers of complete **teams**, not respondents, individual measurement cells or person-wave rows. Teams have equal weight. The estimator uses a Welch comparison of team follow-up means for randomized allocation, or team changes for difference-in-differences, with small-sample degrees of freedom. Pretrend diagnostics use elapsed calendar days; source wave identifiers and dates remain attached to the output. Baseline placebo and leave-one-team-out diagnostics are reported where available.

The implementation has a floor of four complete teams per arm, but **four is not a power calculation**. A protocol may set a larger minimum. It must also state a power/precision plan and a minimum percentage of planned teams that must remain complete in **each** arm. The default 70% field value is a configurable protocol starting value, not a generally acceptable missingness standard.

Only the declared `complete_case_no_imputation` policy is implemented. A team missing any selected primary-measure window is excluded from the balanced panel. Planned assignments, retained counts, excluded team identifiers and per-window protected/missing coverage are recorded. Complete-case selection can change the estimand and cause bias; meeting the coverage threshold does not remove that limitation.

For a real governed trial, every treated team also needs a confirmed completed linked intervention and independently corroborated, released `delivery` and `application` records. Missing measurement, implementation or prespecified coverage requirements save an inconclusive result. Synthetic calculations can exercise the estimator without establishing real delivery; missing corroboration is disclosed.

If between-team variance is zero or numerically unresolved, the effect is retained descriptively but an artificial point confidence interval and p-value are withheld. Review never sets `validated_organizational_impact` to true. A trial with an inconclusive result or no estimable team-level interval cannot be used to create a benefit ledger through the API.

### Practical targets and uncertainty

`target` contains a nonnegative change `value`, exact native `unit`, favorable `direction` (`higher` or `lower`), `basis` (`observed_change` or `adjusted_effect`) and a rationale. The unit and direction must match the selected measure. A pre/post plan cannot claim an adjusted-effect target. New direct-growth drafts may omit a target temporarily, but submission and approval require one. Protocols require it at creation.

The evaluator compares the signed favorable change with the prespecified magnitude. It reports `meets_target` separately from uncertainty. For an adjusted trial estimate with a usable interval, the assessment says whether the entire interval is at or above the target, entirely below it, or crosses it. A point estimate meeting the target while its interval crosses the threshold is a different decision situation from a precise estimate above the threshold.

Do not choose the target after seeing the result. Do not treat statistical significance, target attainment and causal validity as interchangeable.

## 5. Protocol and intervention governance

A protocol stores the growth goal, mechanism, skill definition, delivery plan, application opportunity and evidence rule, guardrails, primary measurement reference, practical target, teams, design, assignment documentation, comparator rationale, implementation/review dates, missing-data policy, power/coverage limitations and manager decision rubric.

The state sequence is `draft` → `submitted` → `approved` or `rejected`. The creator cannot review the protocol. Submission and review specify the expected protocol version. A change creates a new immutable record with the same lineage, a higher version and the prior record's `parent_id`; it does not overwrite an approved protocol. The new version needs its own review.

`registration_timing` is `prospective` or `retrospective`. A real prospective protocol must be created and independently approved before implementation begins. The server derives `prospective`; a supplied label cannot make a historical plan prospectively registered. Synthetic replay remains explicitly synthetic and is never labelled a prospectively registered organizational trial.

Interventions can be created **after** protocol approval. Their `evaluation_plan.protocol_id` links execution to that frozen protocol, so later execution does not require modifying the protocol or losing its prospective identity. The linked plan must retain the approved measure, target, windows, comparator assignment and compatible standard method. Explicit `intervention_ids` are also supported when the records already exist.

Implementation evidence begins `pending` and becomes `verified` or `rejected` only through a different authorized reviewer. Counts and source references are immutable. Adding a correction or changing released measurements changes current provenance. A saved result whose current source no longer matches its frozen lineage cannot be used for current review or exposure; calculate a new evaluation. The prior row remains in storage as historical evidence.

Every read and review rechecks organization and team scope, including assigned teams that were excluded or protected in a trial. Being allowed to see only the retained teams does not authorize a result that also describes an excluded team.

## 6. Exact API route map

| Operation | Route and key request fields |
|---|---|
| List definitions | `GET /api/v1/growth/definitions` |
| Create a definition | `POST /api/v1/growth/definitions`: `instrument_key`, `label`, string `version`, `family`, `description`, `source_reference`, `authorization_note`, `items`, `composites`, optional `supersedes_id` |
| Independently review definition | `POST /api/v1/growth/definitions/{id}/review`: `approve`, `note` |
| List selectable measures | `GET /api/v1/growth/catalog` or `/registry`; returns the original custom dimension and approved item/composite measures |
| Register/list waves | `POST`/`GET /api/v1/growth/waves`; create requires `definition_id`, `label`, `start_date`, `end_date`, optional `reporting_period` |
| Stage JSON measurements | `POST /api/v1/growth/imports`: `definition_id`, `wave_id`, `profile`, `rows`, `source_name`, optional `supersedes_id` and `scoring_evidence` |
| Stage a file | `POST /api/v1/growth/imports/upload`; multipart `file`, `definition_id`, `wave_id`, `profile`, optional source/correction fields |
| Read/list imports | `GET /api/v1/growth/imports` and `/imports/{id}` |
| Review and publish import | `POST /api/v1/growth/imports/{id}/review`: `approve`, `note`; a different reviewer is required |
| Resolve measurements | `GET /api/v1/growth/measurements`; `measure_id`, comma-separated `team_ids`, `periods` or `wave_ids`, optional `instrument_id`, `as_of_period`, `as_of_date` |
| Inspect one released/protected reading | `GET /api/v1/growth/readings/{id}` |
| Freeze measurement evidence | `POST /api/v1/growth/evidence`: `measure_id`, array `team_ids`, `periods` or `wave_ids`, optional `instrument_id`, `as_of_period` |
| Create/list/read protocol | `POST`/`GET /api/v1/growth/protocols`; `GET /protocols/{id}` |
| Create protocol revision | `POST /api/v1/growth/protocols/{id}/versions`; full protocol body |
| Submit protocol | `POST /api/v1/growth/protocols/{id}/submit`: `version` |
| Review protocol | `POST /api/v1/growth/protocols/{id}/review`: `version`, `approve`, `note` |
| Record/list implementation evidence | `POST`/`GET /api/v1/growth/protocols/{id}/evidence` |
| Corroborate implementation record | `POST /api/v1/growth/evidence/{id}/review`: `version`, `approve`, `note` |
| Calculate governed team trial | `POST /api/v1/growth/protocols/{id}/evaluate`; no outcome-array request body |
| Read/review saved trial | Existing `GET /api/v1/experiments/{id}` and `POST /api/v1/experiments/{id}/review` with `approve`, `note` |
| Standard intervention evaluation | Existing `POST /api/v1/interventions/{id}/evaluate`; reads the approved intervention plan |
| Propose reviewed learning | Existing `POST /api/v1/lessons`: `evaluation_id`, `text`, optional `category`, `next_action` |

Protocol responses wrap the full request in `payload` and add `id`, `lineage_id`, `parent_id`, `version`, `state`, `input_hash`, `source_snapshot`, creator/reviewer fields and `prospective`. Evidence responses similarly use `payload`, with `release_status`, `coverage_percent`, `achievement_percent`, review state and lineage. Protected evidence returns null counts and rates.

### Protocol creation fields

The create and version routes accept the same strict JSON object. Undeclared fields are rejected.

| Fields | Required contract |
|---|---|
| `title` | String, 8–160 characters |
| `goal`, `mechanism`, `delivery_plan`, `application_opportunity`, `application_evidence_rule`, `guardrails` | Each a substantive string of at least 20 characters; maximum 4,000 |
| `skill_definition` | String, 20–3,000 characters |
| `design` | `pre_post`, `cluster_randomized` or `difference_in_differences` |
| `measure_reference` | `measure_id`; optional exact `definition_version` and `instrument_id` |
| `target` | `value`, `unit`, `direction`, `basis`, `rationale` as described above |
| `treated_team_ids` | Nonempty array of distinct authorized teams; exactly one for `pre_post` |
| `comparison_team_ids` | Distinct authorized teams, disjoint from treated; required for a multi-team design and empty for `pre_post` |
| `baseline_periods`, `followup_periods`, `baseline_wave_ids`, `followup_wave_ids` | Select one complete axis; the unused pair is empty |
| `start_date`, `end_date`, `review_date` | ISO dates with registered measurement windows and lifecycle timing checks |
| `assignment_document`, `comparator_rationale` | Each 20–6,000 characters; for `pre_post`, explain why there is no comparison arm |
| `assumptions` | String, 30–2,000 characters |
| `power_plan` | String, 30–6,000 characters; the software does not perform or approve the power calculation |
| `missing_data_policy` | Only `complete_case_no_imputation`; this is the default |
| `minimum_coverage_percent` | Greater than zero and at most 100; default 70; applies to complete teams in each arm |
| `minimum_teams_per_arm` | Integer from 4 through 100; default 4; distinct team IDs do not themselves establish statistical independence |
| `manager_decision_rubric` | Four required strings, each 20–3,000 characters: `continue_criteria`, `adapt_criteria`, `stop_criteria`, `uncertainty_criteria` |
| `intervention_ids`, `evidence_ids` | Optional arrays of existing authorized records; empty arrays are permitted |
| `registration_timing` | `prospective` by default, or explicit `retrospective`; server dates determine actual prospective status |

### Example: native aggregate upload

Replace the placeholder identifiers with actual authorized records. This example describes a possible input contract, not an observed result or a recommended score.

```json
{
  "definition_id": "<approved-definition-id>",
  "wave_id": "<registered-wave-id>",
  "profile": "aggregate",
  "source_name": "authorized-growth-wave.csv",
  "rows": [
    {
      "team_id": "<authorized-team-id>",
      "item_key": "development_opportunity",
      "native_mean": 3.6,
      "eligible_n": 50,
      "responded_n": 40,
      "valid_n": 30,
      "unscored_n": 5,
      "missing_n": 5
    }
  ]
}
```

Staging does not publish the cell. An independent reviewer must approve the import. The definition must permit the native mean and declare the source unit.

### Example: direct-growth evaluation plan

This object is the `evaluation_plan` inside the existing intervention proposal. A value of `0.2` is an illustration of the schema, not a universal target. Replace it and its rationale with a justified prospective choice.

```json
{
  "outcome": "registered_growth",
  "method": "difference_in_differences",
  "measure_reference": {
    "measure_id": "<definition-id>::development_opportunity",
    "definition_version": "1.0"
  },
  "baseline_periods": [],
  "followup_periods": [],
  "baseline_wave_ids": ["<baseline-wave-1>", "<baseline-wave-2>"],
  "followup_wave_ids": ["<followup-wave-1>", "<followup-wave-2>"],
  "comparison_team_ids": ["<comparison-team-id>"],
  "assumptions": "This is a descriptive comparison. Measurement stability and the comparator rationale need independent review.",
  "target": {
    "value": 0.2,
    "unit": "native points (1–5)",
    "direction": "higher",
    "basis": "adjusted_effect",
    "rationale": "Illustrative schema value only; replace with the team's prespecified practical justification."
  },
  "protocol_id": "<approved-protocol-id>"
}
```

Omit `protocol_id` if no protocol is linked. If linked, the measure, target, windows and comparison list must exactly match that approved version. The unit must be the catalog's exact unit string. For the original dimension, use `outcome: "custom_growth_development"`, measure ID `custom_growth_development`, unit `points`, and quarter lists instead of new-wave lists.

### Example: implementation evidence

Submit this shape to the approved protocol's `/evidence` route. The source references are existing authorized **Evidence IDs**, not arbitrary URLs or filenames. Use `source_description` to identify the actual assessment procedure and supporting record. An evidence ID alone does not prove that the claimed activity occurred.

```json
{
  "team_id": "<authorized-treated-team-id>",
  "stage": "application",
  "window_id": "<followup-wave-id>",
  "eligible_count": 50,
  "assessed_count": 40,
  "achieved_count": 30,
  "source_refs": ["<authorized-frozen-evidence-id>"],
  "source_description": "The designated reviewer checked work samples against the agreed application rubric and the eligible assessment roster.",
  "interpretation": "These counts describe assessed application under the recorded rubric; they do not establish a causal growth effect.",
  "recorded_on": "2027-06-28",
  "minutes_spent": 90
}
```

The arithmetic would be 80% assessment coverage and 75% achieving the criterion among assessed, if the example were an actual authorized released record. It has not been run as an organizational observation. Real evidence cannot be recorded with a future observed date. A correction adds `supersedes_id`; the latest replacement receives a new independent review.

## 7. Plan a manager decision pilot

1. **Define the management decision.** State whose growth opportunity should change, the specific support the manager can provide and what decision will be made at review. Define a capability and a real opportunity to apply it. Make access, workload and participation safeguards explicit.
2. **Choose the primary measure before data collection.** Select the approved definition, native unit, direction, recall period and valid-count rule. Use an authorized long-recall instrument for its intended construct and timing. If a shorter custom pulse is needed, name and version it separately and disclose that it is not interchangeable with the external instrument.
3. **Register the observation schedule.** For example, two nonoverlapping baseline waves could precede a March implementation; appropriately lagged follow-ups could occur in May and June, with review after the final wave. Those dates are an illustration. Choose dates consistent with the actual recall window and practical opportunity to apply learning. Record delayed outcomes separately when they become observable.
4. **Choose the design and independent units.** A one-team feasibility pilot can answer whether the activity and measurement process worked. For an effect comparison, plan enough independent teams and a plausible comparator. If randomizing teams, document the allocation procedure and contamination controls before outcomes are seen. If using difference-in-differences, justify comparator selection and inspect multiple pre-intervention observations. Obtain a real power/precision assessment rather than relying on the software minimum.
5. **Prespecify the decision rules.** Explain the practical target in native units, the minimum complete-team coverage in each arm and the intended handling of uncertainty. Set the rubric for continuing, adapting, stopping or collecting further evidence. Include guardrails; a favorable average score alone should not settle the decision.
6. **Approve before launch.** Create and submit the protocol, obtain a different authorized reviewer's decision, then create linked interventions with `evaluation_plan.protocol_id`. The approved implementation dates, tasks and normal lifecycle gates remain in force.
7. **Record distinct implementation evidence.** Track delivery, skill assessment, application and guardrails using the right denominators. Keep source references and describe the rubric. Obtain independent corroboration. Record concurrent changes rather than treating them as invisible background.
8. **Publish and evaluate only eligible observations.** An independent reviewer publishes each measurement batch. At the approved review date, run the standard direct-growth evaluation or the governed team trial. Inspect missing/protected cells, complete-team coverage, exclusions, implementation gaps, effect size and uncertainty together.
9. **Make the decision with the recorded rubric.** State what the evidence supports and what remains unknown. Record the management decision and, if useful, time spent. A future evaluation of managerial decision value can compare decision quality and decision time against a prespecified comparator using this record; the release does not claim that comparison has already occurred.
10. **Retain an honest lesson.** Submit a specific lesson with source evaluation, scope, limitations and next action. An independent reviewer approves it for organizational retrieval. Reuse the lesson as evidence about its context and design, not a universal success rule.

### Learning from an inconclusive evaluation

`LessonIn.category` is `outcome`, `implementation` or `measurement_gap`; the default remains `outcome`. `next_action` is a separate optional string. An inconclusive evaluation may support the latter two categories, but it cannot support an outcome lesson. The server derives and stores `source_status`.

For example, an insufficient follow-up contributor count can support a lesson about voluntary response coverage and a plan for a later wave. It does not support a lesson that the intervention improved growth. A missing application assessment can support a measurement or delivery improvement without converting an unsupported effect into success.

The intervention's final disposition remains `inconclusive` when its latest evaluation is inconclusive. Recording a next operational action, approving a measurement lesson, or collecting new evidence does not rewrite that original effect or disposition. A later evaluation is a new evidence record.

## 8. Preserved APIs and the real raw-panel limitation

The legacy synthetic `/api/v1/experiments` API and its fictional beneficial, null and harmful fixtures remain available. Existing saved experiments and historical rows are retained. The new governed adapter reuses the established team estimator; its method version is distinct from the 2.2 application release version.

New real **raw-panel** uploads still support non-growth method exploration. Their source status is `unverified_raw_panel`, their data classification is `unverified_supplied_panel`, and `review_eligible` is false. Any supplied preregistration claim is retained as unverified rather than treated as established. These calculations cannot receive an impact review or enter the normal reviewed-benefit workflow. They contain no verified source registry, contributor counts, privacy release or measurement lineage.

Explicit growth/development/learning/skill/Q12-labelled real uploads are directed to the registered-measure protocol route. Renaming an arbitrary raw outcome does not make it eligible for review: all newly submitted real raw panels remain unverified method demonstrations.

The registered-source requirement applies to **every future review action on a real raw panel**, including a pending panel saved before this release. A historical pending record remains readable and is not rewritten; it cannot receive a new impact review without a new registered-source protocol evaluation. Previously reviewed historical results remain unchanged and readable. Experiment API responses add computed top-level `review_eligible` and `review_eligibility_reason` fields to explain current action eligibility without modifying frozen protocol or result data. This deliberate workflow change closes the measurement-provenance gap; it does not assert that historical supplied values were false.

## 9. Validation boundaries and reproducible checks

The release has meaningful regression tests for:

- Exact legacy evaluation-plan serialization and the separate unchanged legacy KPI calculation path.
- Use of the direct dimension and its own count rather than the engagement index or total survey count.
- Native units, explicit waves, date boundaries, prespecified targets and source precision through serialization and reauthorization.
- Independent protocol approval, immutable revisions, team scope and protected/excluded team authorization.
- Denominator constraints, corroboration, correction lineage and complementary-count protection.
- Governed panels built from released measurements, invalidation of stale source results, and inconclusive results when coverage or implementation is inadequate.
- Team-level uncertainty: increasing a respondent count to 1,000 does not increase the number of independent team clusters or artificially narrow the team interval.
- The full intervention lifecycle through a protected follow-up, an inconclusive evaluation, a reviewed measurement-gap lesson and an inconclusive final disposition.
- Preserved synthetic trial calculations and readable historical real results, with the explicit provenance requirement on future real raw-panel review actions.

Run the focused regression set from the release root:

```bash
.venv/bin/python -m pytest services/api/tests/test_growth_evaluation.py services/api/tests/test_phase_five.py services/api/tests/test_upgrade.py -q
```

Measurement import, privacy and migration tests are in `services/api/tests/test_growth_measurements.py`; assistant/reporting integration and the full release suite provide additional coverage. Use the release's verification report for the final executed totals and platform checks.

Synthetic tests establish that a defined software path performs the expected calculation and enforces the tested gates. They do not establish that a custom pulse measures the intended construct, that employees received the intervention, that skills transferred to work, that a counterfactual is credible, that a result generalizes, or that managers made better decisions. Those questions require the prospective organizational pilot, its actual source evidence, appropriate analysis and independent substantive review.
