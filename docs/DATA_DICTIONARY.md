> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Data dictionary and analytical methodology

## Provenance and fixture boundaries

All organizations and observations are fictional. Seed **731904** generates relational data across 16 quarters, 2022-Q4 through 2026-Q3. The reference source manifest inventories every CSV and its row count/SHA-256. It is not a recovered historical project dataset. The principal organization has 60 teams, five units and 15 departments; two additional organizations provide tenant-isolation scenarios. There are no employee-level performance or attrition records. Headcount represents simulated people in aggregate, not 10,523 individual stored employee profiles.

The 4,689 comments form a newly generated, deliberately templated annotation corpus. They are not the original project comments, a representative real workforce sample, or pre-labeled independent gold data. Repeated templates are grouped for leakage-aware splitting. Seeded feedback themes are separately simulated aggregate source records; they are not derived by a trained classifier from these comments.

## Source inventory

| File | Rows | Purpose |
|---|---:|---|
| `organizations.csv` | 3 | Fictional tenants and settings |
| `units.csv` | 11 | Business units |
| `departments.csv` | 27 | Department membership |
| `teams.csv` | 84 | Team hierarchy and work arrangement |
| `periods.csv` | 16 | Registered reporting quarters |
| `instruments.csv` | 3 | Survey version/dimension registry |
| `observations.csv` | 1,344 | Team-quarter engagement and operational aggregates |
| `dimensions.csv` | 13,440 | Ten dimension scores per team-quarter, including explicit nulls |
| `themes.csv` | 10,752 | Eight simulated theme records per team-quarter |
| `comments.csv` | 4,689 | Unlabeled fictional annotation corpus |
| `interventions.csv` | 44 | Fictional workflow portfolio |
| `tasks.csv` | 44 | Seeded task and execution state |
| `evaluations.csv` | 6 | Calculated seeded descriptive evaluations |
| `lessons.csv` | 6 | Fictional reviewed learning examples |
| `documents.csv` | 36 | Fictional versioned playbooks and definitions |

Total: **30,505 source rows**. Latest represented headcount: **10,523** across three organizations. This total excludes dynamic operational tables such as accounts, audit events, evidence snapshots, sessions, annotations, jobs and chunks. They are created by the application and are not discarded source rows.

## Simulation assumptions

`services/api/app/seed.py` is the executable specification. Team effects, seasonal pressure, trends, measurement noise and lagged relationships jointly generate dimension scores and operational outcomes. Dimensions have different pressure loadings; operational outcomes respond to prior engagement/pressure and independent noise. Small amounts of missing scores/productivity and survey nonresponse are introduced. Headcount and tenure distributions change; a composition scenario creates an apparent improvement.

Controlled scenarios include deteriorating engagement/rising absence, engagement improvement without productivity improvement, high productivity with workload pressure, strong engagement with rising turnover, restructuring, insufficient survey responses, a strongly adopted pilot, a low-adoption pilot, changing composition and common seasonal drivers. Generator coefficients are in developer source only, not evidence tables or agent tools. They are illustrative assumptions, not organizational causal estimates. The simulation is not a calibrated digital twin or a multi-industry validity study.

The seed uses an idempotent all-or-nothing database transaction and does not replace an existing dataset. Reference CSVs are exports; a new installation regenerates the statistical fixture and may differ in installation timestamps/generated workflow IDs. Persisted observation/dimension/theme values remain reproducible. Future observations beyond the selected period are excluded from analytics. No invented forecast is drawn.

## Metric registry

All calculations operate only on released, authorized cells. Engagement is an index in **points**, not a percent of employees who are engaged. Changes in rates are percentage points; relative percentage changes are separately labeled. Current workflow counts are not represented as historical quarter snapshots.

| Metric | Unit | Denominator | Definition |
|---|---|---|---|
| `engagement` / Engagement index | points | survey responses with non-missing engagement | Response-weighted mean of team engagement indices. Each team index is the mean of available dimension scores; at least 8 of 10 dimensions are required. |
| `participation` / Survey participation | % | eligible headcount in released team-quarter cells | 100 × survey responses / eligible headcount. Suppressed cells are excluded from numerator and denominator. |
| `turnover_rate` / Voluntary turnover | % | average quarter headcount | 100 × voluntary leavers / average quarter headcount. Not an individual attrition prediction. |
| `absence_rate` / Absenteeism | % | scheduled working days | 100 × absence days / scheduled working days. |
| `productivity` / Productivity index | index | eligible headcount with available outcome | Headcount-weighted standardized output index; 100 is the fictional baseline. Only comparable simulated units are pooled. |
| `quality` / Operational quality | % | eligible headcount with available outcome | Headcount-weighted simulated quality score. This is not a pooled defect rate because inspected-unit counts are unavailable. |
| `customer_satisfaction` / Customer satisfaction | points | eligible headcount with available outcome | Headcount-weighted simulated customer score, not a survey-response-weighted customer statistic. |
| `safety_incidents` / Safety incidents | count | eligible released team-quarter cells | Sum of recorded simulated safety incidents. No causal interpretation. |
| `teams_attention` / Teams requiring review | teams | rankable teams | Count of eligible teams with attention score at least 35; configurable composite, not a risk probability. |
| `active_interventions` / Active interventions | actions | authorized intervention records | Interventions in active state, as of current workflow state (not historical quarter). |
| `completion_rate` / Intervention completion | % | approved, active, completed, evaluated and closed interventions | 100 × (completed + evaluated + closed) / approved-or-later interventions. Current workflow state. |

The synthetic headcount field is used as the quarter-average/eligible headcount assumption; there are no daily employee census records to verify that assumption externally. Scheduled days are simulated as 65 times headcount. Quality and customer satisfaction use headcount-weighted synthetic scores rather than pretending unavailable defect/customer denominators exist.

## Engagement and qualitative taxonomies

Engagement dimensions: Recognition; Manager Support; Role Clarity; Workload and Well-being; Growth and Development; Psychological Safety; Communication; Team Collaboration; Organizational Trust; Resources and Enablement.

Themes: Workload; Manager support; Recognition; Career development; Communication; Role clarity; Collaboration; Resources.

Pooled engagement requires compatible survey versions. Current/previous quarter and year-ago use registered calendar ordinals, not the last conveniently available data point. Incompatible versions suppress the comparison or pooled engagement instead of treating different scales as equivalent. A team index requires at least eight valid dimension values. No respondent-level variance is stored, so survey confidence intervals are not invented. Changing team composition remains a possible explanation for changes.

## Team-attention formula

The composite uses engagement deterioration (40%), persistence (15%), operational deterioration (25%) and the two lowest dimensions (20%). Components are bounded and then discounted for lower participation. The default review threshold is 35/100. Administrators can configure weights, which are returned in the dashboard. The score is not a turnover probability, medical diagnosis or employee rating. Missing/incompatible comparison data make a team unrankable rather than assigning a definitive zero. Persistence uses the last four registered quarters and does not bridge missing quarters as though they were adjacent.

## Association and evaluation

Pearson/Spearman calculations require eligible complete pairs and enough teams/variation. Lagged joins use quarter ordinals. Correlations do not report naive significance for correlated panel observations. The fixed-effects model estimates one dimension at a time with participation, team and quarter indicators and team-clustered standard errors; it is not a simultaneous causal model of all ten dimensions. Multiple comparisons, confounding, limited clusters and selection remain.

Impact calculation uses the prespecified outcome and complete eligible baseline/follow-up periods. Pre/post is descriptive. DID subtracts the comparison-group change; matching uses baseline features only and eligible same-unit candidates. ITS requires at least eight pre and four post quarters and reports model-based HAC uncertainty. One treated team does not justify a robust independent-cluster confidence interval. No design establishes attributable organizational impact in this synthetic release.

## Fixed-cell privacy, missingness and inclusion

All source rows remain persisted. A team-quarter with fewer than ten responses/headcount is removed before any rollup. Theme mentions and their complements are similarly protected; tenure distributions with small nonzero bins are withheld. Unauthorized rows never enter a user's analytical frame. Missing outcomes/dimensions are not imputed. Distribution counts cover every released non-missing team value in the selected quarter; different metrics can legitimately have different denominators. No aggregate chart leaks a suppressed residual through a higher-level total.

## Aggregate import contract

Imports accept exactly one canonical UTF-8 CSV or one-sheet XLSX. The required columns are:

```text
team_id,period,instrument_id,headcount,responses,leavers,absence_days,scheduled_days,productivity,quality,customer_satisfaction,safety_incidents,recognition,manager_support,role_clarity,workload_and_well_being,growth_and_development,psychological_safety,communication,team_collaboration,organizational_trust,resources_and_enablement
```

Known tenant/team mappings, registered periods, active survey instruments, finite values, response/headcount consistency, ranges, dimensions, duplicate headers and existing team-quarter keys are checked. Uploads are limited to 5 MB/20,000 rows. Excel formulas are rejected. A stage report accounts for every submitted row, and publication requires zero rejected rows. Publication is atomic and does not overwrite existing observations. New data must have explicit approved mappings; columns and sheets are not silently dropped. This contract is for aggregate observations, not arbitrary HRIS tables or raw feedback.

## Visualization registry

- `engagement_trend`
- `business_outcome_trend`
- `department_comparison`
- `team_comparison`
- `dimension_heatmap`
- `attention_matrix`
- `theme_prevalence`
- `theme_trend`
- `workforce_outcomes`
- `participation_coverage`
- `operational_scatter`
- `engagement_productivity_quadrant`
- `dimension_association`
- `metric_distributions`
- `tenure_distribution`
- `intervention_portfolio`
- `evaluation_comparison`
- `roi_scenarios`

The registry covers historical trends, comparisons, heatmaps, attention/outcome scatters, themes, coverage, distributions, portfolio and evaluation/ROI views. Accessible tables provide exact values. Not every visual is a distinct independently benchmarked analytical method. Privacy exclusions and nulls remain visible in the quality panel.

## Canonical relational schema

The following inventory is generated from SQLAlchemy metadata, not inferred from a diagram. Common tenant-owned records include organization, creation time and foreign-key relations. Some business metadata use JSON rather than a separate table. Password/session fields are implementation details, never chart/assistant inputs.

### `login_attempts`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `id` | `VARCHAR(40)` | no | primary key |
| `key` | `VARCHAR(80)` | no | — |
| `timestamp` | `FLOAT` | no | — |

### `organizations`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `id` | `VARCHAR(100)` | no | primary key |
| `name` | `VARCHAR(150)` | no | — |
| `sector` | `VARCHAR(100)` | no | — |
| `synthetic` | `BOOLEAN` | no | — |
| `settings` | `JSON` | no | — |

### `periods`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `id` | `VARCHAR(10)` | no | primary key |
| `ordinal` | `INTEGER` | no | — |
| `start_date` | `VARCHAR(10)` | no | — |
| `end_date` | `VARCHAR(10)` | no | — |

### `provider_budgets`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `id` | `VARCHAR(10)` | no | primary key |
| `requests` | `INTEGER` | no | — |
| `reserved_usd` | `FLOAT` | no | — |
| `input_tokens` | `INTEGER` | no | — |
| `output_tokens` | `INTEGER` | no | — |

### `audit_events`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `actor_id` | `VARCHAR(100)` | no | — |
| `action` | `VARCHAR(100)` | no | — |
| `entity_id` | `VARCHAR(150)` | no | — |
| `details` | `JSON` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `documents`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `title` | `VARCHAR(160)` | no | — |
| `body` | `TEXT` | no | — |
| `version` | `INTEGER` | no | — |
| `parent_id` | `VARCHAR(100)` | yes | — |
| `state` | `VARCHAR(30)` | no | — |
| `roles` | `JSON` | no | — |
| `team_ids` | `JSON` | no | — |
| `content_hash` | `VARCHAR(64)` | no | — |
| `synthetic_egress_ok` | `BOOLEAN` | no | — |
| `expires_at` | `VARCHAR(40)` | yes | — |
| `owner_id` | `VARCHAR(100)` | no | — |
| `reviewer_id` | `VARCHAR(100)` | yes | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `evidence`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `team_ids` | `JSON` | no | — |
| `period` | `VARCHAR(10)` | no | — |
| `metric` | `VARCHAR(100)` | no | — |
| `value` | `JSON` | no | — |
| `definition` | `TEXT` | no | — |
| `source` | `VARCHAR(300)` | no | — |
| `dataset_fingerprint` | `VARCHAR(64)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `ingestions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `filename` | `VARCHAR(200)` | no | — |
| `sha256` | `VARCHAR(64)` | no | — |
| `status` | `VARCHAR(40)` | no | — |
| `accepted` | `INTEGER` | no | — |
| `rejected` | `INTEGER` | no | — |
| `total` | `INTEGER` | no | — |
| `report` | `JSON` | no | — |
| `rows` | `JSON` | no | — |
| `actor_id` | `VARCHAR(100)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `instruments`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `name` | `VARCHAR(120)` | no | — |
| `version` | `VARCHAR(30)` | no | — |
| `scale` | `VARCHAR(30)` | no | — |
| `dimensions` | `JSON` | no | — |
| `active` | `BOOLEAN` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `jobs`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `kind` | `VARCHAR(60)` | no | — |
| `status` | `VARCHAR(30)` | no | — |
| `result` | `JSON` | no | — |
| `idempotency_key` | `VARCHAR(150)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `model_versions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `name` | `VARCHAR(100)` | no | — |
| `metrics` | `JSON` | no | — |
| `state` | `VARCHAR(40)` | no | — |
| `artifact_path` | `VARCHAR(200)` | no | — |
| `creator_id` | `VARCHAR(100)` | no | — |
| `reviewer_id` | `VARCHAR(100)` | yes | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `notifications`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `team_id` | `VARCHAR(100)` | yes | — |
| `message` | `VARCHAR(250)` | no | — |
| `entity_id` | `VARCHAR(100)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `units`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `name` | `VARCHAR(120)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `users`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `email` | `VARCHAR(150)` | no | — |
| `name` | `VARCHAR(100)` | no | — |
| `password_hash` | `TEXT` | no | — |
| `role` | `VARCHAR(40)` | no | — |
| `team_ids` | `JSON` | no | — |
| `active` | `BOOLEAN` | no | — |
| `token_version` | `INTEGER` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `chunks`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `document_id` | `VARCHAR(100)` | no | documents.id |
| `position` | `INTEGER` | no | — |
| `content` | `TEXT` | no | — |
| `embedding` | `JSON` | no | — |
| `embedding_model` | `VARCHAR(80)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `conversations`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `user_id` | `VARCHAR(100)` | no | users.id |
| `question` | `TEXT` | no | — |
| `response` | `JSON` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `departments`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `name` | `VARCHAR(120)` | no | — |
| `unit_id` | `VARCHAR(100)` | no | units.id |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `sessions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `user_id` | `VARCHAR(100)` | no | users.id |
| `token_hash` | `VARCHAR(64)` | no | — |
| `family` | `VARCHAR(40)` | no | — |
| `expires` | `FLOAT` | no | — |
| `revoked` | `BOOLEAN` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `teams`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `name` | `VARCHAR(120)` | no | — |
| `department_id` | `VARCHAR(100)` | no | departments.id |
| `work_arrangement` | `VARCHAR(30)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `comments`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `team_id` | `VARCHAR(100)` | no | teams.id |
| `period` | `VARCHAR(10)` | no | — |
| `text` | `TEXT` | no | — |
| `duplicate_group` | `VARCHAR(64)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `interventions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `team_id` | `VARCHAR(100)` | no | teams.id |
| `title` | `VARCHAR(160)` | no | — |
| `problem` | `TEXT` | no | — |
| `mechanism` | `TEXT` | no | — |
| `owner` | `VARCHAR(100)` | no | — |
| `proposer_id` | `VARCHAR(100)` | no | — |
| `status` | `VARCHAR(40)` | no | — |
| `version` | `INTEGER` | no | — |
| `start_date` | `VARCHAR(10)` | no | — |
| `end_date` | `VARCHAR(10)` | no | — |
| `costs` | `JSON` | no | — |
| `evidence_ids` | `JSON` | no | — |
| `evaluation_plan` | `JSON` | no | — |
| `risks` | `TEXT` | no | — |
| `fidelity` | `FLOAT` | yes | — |
| `completion_evidence` | `TEXT` | yes | — |
| `updated_at` | `VARCHAR(40)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `observations`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `team_id` | `VARCHAR(100)` | no | teams.id |
| `period` | `VARCHAR(10)` | no | periods.id |
| `instrument_id` | `VARCHAR(100)` | no | instruments.id |
| `headcount` | `INTEGER` | no | — |
| `responses` | `INTEGER` | no | — |
| `engagement` | `FLOAT` | yes | — |
| `leavers` | `INTEGER` | no | — |
| `absence_days` | `FLOAT` | no | — |
| `scheduled_days` | `FLOAT` | no | — |
| `productivity` | `FLOAT` | yes | — |
| `quality` | `FLOAT` | yes | — |
| `customer_satisfaction` | `FLOAT` | yes | — |
| `safety_incidents` | `INTEGER` | no | — |
| `tenure_counts` | `JSON` | no | — |
| `context` | `JSON` | no | — |
| `quality_status` | `VARCHAR(40)` | no | — |
| `source` | `VARCHAR(200)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `adjudications`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `comment_id` | `VARCHAR(100)` | no | comments.id |
| `reviewer_id` | `VARCHAR(100)` | no | users.id |
| `theme` | `VARCHAR(80)` | no | — |
| `reason` | `TEXT` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `annotations`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `comment_id` | `VARCHAR(100)` | no | comments.id |
| `reviewer_id` | `VARCHAR(100)` | no | users.id |
| `theme` | `VARCHAR(80)` | no | — |
| `sentiment` | `VARCHAR(30)` | no | — |
| `submitted` | `BOOLEAN` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `decisions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `intervention_id` | `VARCHAR(100)` | no | interventions.id |
| `actor_id` | `VARCHAR(100)` | no | users.id |
| `from_status` | `VARCHAR(40)` | no | — |
| `to_status` | `VARCHAR(40)` | no | — |
| `reason` | `TEXT` | no | — |
| `proposal_version` | `INTEGER` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `dimensions`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `observation_id` | `VARCHAR(100)` | no | observations.id |
| `name` | `VARCHAR(80)` | no | — |
| `score` | `FLOAT` | yes | — |
| `n` | `INTEGER` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `evaluations`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `intervention_id` | `VARCHAR(100)` | no | interventions.id |
| `method` | `VARCHAR(40)` | no | — |
| `outcome` | `VARCHAR(60)` | no | — |
| `result` | `JSON` | no | — |
| `assumptions` | `TEXT` | no | — |
| `actor_id` | `VARCHAR(100)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `progress`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `intervention_id` | `VARCHAR(100)` | no | interventions.id |
| `actor_id` | `VARCHAR(100)` | no | — |
| `note` | `TEXT` | no | — |
| `fidelity` | `FLOAT` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `tasks`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `intervention_id` | `VARCHAR(100)` | no | interventions.id |
| `title` | `VARCHAR(160)` | no | — |
| `owner` | `VARCHAR(100)` | no | — |
| `due_date` | `VARCHAR(10)` | no | — |
| `done` | `BOOLEAN` | no | — |
| `completion_note` | `TEXT` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `themes`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `observation_id` | `VARCHAR(100)` | no | observations.id |
| `theme` | `VARCHAR(80)` | no | — |
| `mentions` | `INTEGER` | no | — |
| `denominator` | `INTEGER` | no | — |
| `negative` | `INTEGER` | no | — |
| `provenance` | `VARCHAR(80)` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

### `lessons`

| Field | Type | Nullable | Relation |
|---|---|---|---|
| `evaluation_id` | `VARCHAR(100)` | no | evaluations.id |
| `text` | `TEXT` | no | — |
| `state` | `VARCHAR(30)` | no | — |
| `author_id` | `VARCHAR(100)` | no | — |
| `reviewer_id` | `VARCHAR(100)` | yes | — |
| `review_note` | `TEXT` | no | — |
| `version` | `INTEGER` | no | — |
| `id` | `VARCHAR(100)` | no | primary key |
| `org_id` | `VARCHAR(100)` | no | organizations.id |
| `created_at` | `VARCHAR(40)` | no | — |

