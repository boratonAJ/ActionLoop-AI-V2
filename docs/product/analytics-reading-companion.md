# ActionLoop AI — Analytics Reading Companion

Version: analytics-reading-1. Public method references checked: 2026-11-16.

## How to use this companion

Start with the local calculated answer and its authorized evidence snapshots. Compare the live explanation as an interpretation of the same evidence, not a second independent analysis. Read the selected terms, inspect assumptions, and open approved source documents. Human approval is still required for interventions.

This guide contains general method explanations and application definitions, not your private data. Worked examples are teaching examples. No live web search is performed. External readings require internet access; the definitions below work offline.

## Engagement index

Response-weighted mean of team engagement indices. Each team index is the mean of available dimension scores; at least 8 of 10 dimensions are required.

**Unit:** points

**Denominator / eligible units:** survey responses with non-missing engagement

**Calculation:** Organization score = sum(team engagement × eligible responses) / sum(eligible responses), using non-missing compatible scores.

**Interpretation and limits:** Read changes in index points. Missing dimensions and changing survey composition can affect comparability; incompatible instrument versions are not pooled.

**References:** metric_registry, analytics_code

## Survey participation

100 × survey responses / eligible headcount. Suppressed cells are excluded from numerator and denominator.

**Unit:** %

**Denominator / eligible units:** eligible headcount in released team-quarter cells

**Calculation:** 100 × sum(released survey responses) / sum(released eligible headcount).

**Interpretation and limits:** A high response rate does not establish representativeness. Suppressed team-quarter cells are excluded from both numerator and denominator.

**References:** metric_registry, analytics_code

## Absenteeism

100 × absence days / scheduled working days.

**Unit:** %

**Denominator / eligible units:** scheduled working days

**Calculation:** 100 × sum(absence days) / sum(scheduled working days).

**Interpretation and limits:** A lower rate is not by itself evidence of an intervention effect. Compare aligned periods, eligibility and scheduling definitions.

**References:** metric_registry, analytics_code

## Voluntary turnover

100 × voluntary leavers / average quarter headcount. Not an individual attrition prediction.

**Unit:** %

**Denominator / eligible units:** average quarter headcount

**Calculation:** 100 × sum(voluntary leavers) / sum(stored team-quarter headcount).

**Interpretation and limits:** The registry defines headcount as average quarter headcount. The application uses the stored value; source reconciliation must establish that the upstream denominator meets this definition.

**References:** metric_registry, analytics_code

## Productivity index

Headcount-weighted standardized output index; 100 is the fictional baseline. Only comparable simulated units are pooled.

**Unit:** index

**Denominator / eligible units:** eligible headcount with available outcome

**Calculation:** sum(available productivity index × headcount) / sum(headcount for available indices).

**Interpretation and limits:** An index is not a percentage change or currency saving. Pool only genuinely comparable outputs and baseline definitions.

**References:** metric_registry, analytics_code

## Percentage points versus relative change

A difference between two percentage rates is a percentage-point change, not a relative percentage change.

**Unit:** percentage points or percent, explicitly labeled

**Denominator / eligible units:** Prior rate for relative change; none for a rate difference.

**Calculation:** Point change = current rate − prior rate. Relative change = 100 × (current − prior) / abs(prior); undefined at a zero prior value.

**Interpretation and limits:** Teaching example only, not current data: 4% to 5% is +1 percentage point and +25% relative change.

**References:** analytics_code

## Team attention score

An explainable composite used to order eligible teams for managerial review.

**Unit:** 0–100 score

**Denominator / eligible units:** Rankable teams with compatible current and previous observations.

**Calculation:** 100 × sum(configured weight × normalized factor) × participation reliability. Factors: engagement deterioration, persistence, operational deterioration and weaker dimensions.

**Interpretation and limits:** Weights and normalization are application choices. The score is neither an employee attrition probability nor a causal estimate; inspect the evidence components and coverage.

**References:** analytics_code

## Spearman correlation (ρ)

A rank-based measure of a monotonic relationship: values tend to move together or in opposite directions.

**Unit:** coefficient from −1 to +1

**Denominator / eligible units:** Complete eligible team-quarter pairs; also inspect the number of distinct teams.

**Calculation:** Pearson correlation of ranked values, using the library’s handling of ties.

**Interpretation and limits:** The sign describes direction, not cause. Repeated observations of a team are not independent employees; the application does not report naive correlation p-values.

**References:** scipy_spearman, analytics_code

## Pearson correlation (r)

A standardized measure of linear association between two variables.

**Unit:** coefficient from −1 to +1

**Denominator / eligible units:** Complete eligible paired observations.

**Calculation:** Covariance(x, y) / (standard deviation(x) × standard deviation(y)).

**Interpretation and limits:** Inspect outliers and the scatterplot. A weak linear coefficient can coexist with a nonlinear relationship; no correlation coefficient establishes intervention attribution.

**References:** scipy_pearson, analytics_code

## Feedback theme prevalence

The fraction of eligible released responses assigned a given theme.

**Unit:** %

**Denominator / eligible units:** Sum of released denominators for that theme, not necessarily all survey responses.

**Calculation:** 100 × sum(theme mentions) / sum(eligible theme denominators).

**Interpretation and limits:** A response can carry several themes, so percentages need not sum to 100. Synthetic theme aggregates are not independently validated organizational NLP results.

**References:** analytics_code

## Confidence interval and uncertainty

An interval procedure intended to cover an unknown parameter at a stated long-run frequency under its assumptions.

**Unit:** Same unit as the estimated parameter

**Denominator / eligible units:** Effective independent sampling units, not automatically the raw row count.

**Calculation:** The formula depends on the design and estimator. A basic mean interval uses estimate ± critical value × standard error.

**Interpretation and limits:** A 95% confidence procedure has 95% long-run coverage under its assumptions; it is not a 95% probability assigned to a fixed realized interval. No interval is invented when the application lacks the required variance or design.

**References:** nist_ci, evaluation_code

## Difference-in-differences (DiD)

Subtract the comparison group’s before/after change from the treated group’s before/after change.

**Unit:** Outcome units; percentage points for rates stored as percentages

**Denominator / eligible units:** The specified eligible teams and complete baseline/follow-up periods.

**Calculation:** (treated follow-up − treated baseline) − (comparison follow-up − comparison baseline).

**Interpretation and limits:** Causal use requires a credible untreated trend and other design assumptions. The existing single-intervention route labels this result descriptive; multi-period or staggered designs require appropriate estimators and review.

**References:** did_methods, evaluation_code

## Observed change versus attributable impact

Observed change reports what moved; an attributable effect asks what would have happened without the action.

**Unit:** The defined outcome’s unit

**Denominator / eligible units:** A specified study population and time window.

**Calculation:** Observed change = follow-up − baseline. Attribution additionally requires a justified counterfactual design.

**Interpretation and limits:** Timing alone is insufficient. Check concurrent changes, composition, seasonality, spillovers and implementation fidelity before attributing an outcome.

**References:** evaluation_code, did_methods

## Scenario ROI versus verified savings

ROI compares attributable monetized benefit with fully loaded intervention cost. A scenario uses assumptions rather than verified benefit.

**Unit:** % ROI; currency for benefits and costs

**Denominator / eligible units:** Fully loaded cost, which must be positive.

**Calculation:** ROI% = 100 × (monetized benefit − fully loaded cost) / fully loaded cost. Scenario benefit = outcome units × value per unit × assumed attribution.

**Interpretation and limits:** Do not turn engagement points directly into currency. Separate realized cash, cost avoidance and capacity; financial reconciliation and causal attribution are separate checks.

**References:** evaluation_code

## Implementation fidelity and reviewed learning

Fidelity records how closely the delivered intervention followed its plan; reviewed learning documents what the evidence supports.

**Unit:** Recorded delivery measure and approved qualitative assessment

**Denominator / eligible units:** The intervention’s planned delivery activities.

**Calculation:** Use authorized progress and completion evidence; do not infer delivery from an AI proposal.

**Interpretation and limits:** Completion is not effectiveness. A lesson must distinguish what was delivered, observed results, limitations and independent review.

**References:** evaluation_code

## Source index

### metric_registry — ActionLoop KPI definitions

Installed application

Local source: `services/api/app/registry.py`

Definitions used by the dashboard. Local source, not an external benchmark.

### analytics_code — ActionLoop calculation and prioritization methods

Installed application

Local source: `services/api/app/analytics.py`

The same calculations serve the dashboard and assistant.

### evaluation_code — ActionLoop evaluation and scenario methods

Installed application

Local source: `services/api/app/evaluation.py`

Descriptive evaluation and assumption-based financial scenarios.

### scipy_spearman — Spearman rank correlation

SciPy documentation

https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html

Method reference only; does not validate this organization or dataset.

### scipy_pearson — Pearson linear correlation

SciPy documentation

https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.pearsonr.html

Method reference only; does not validate this organization or dataset.

### nist_ci — Confidence limits for the mean

NIST/SEMATECH statistical handbook

https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm

Explains repeated-sampling coverage; a simple mean interval is not automatically suitable for clustered team data.

### did_methods — Introduction to difference-in-differences with multiple time periods

Brantly Callaway and Pedro H. C. Sant’Anna

https://bcallaway11.github.io/did/articles/multi-period-did.html

Background on counterfactual assumptions and multi-period designs; not evidence of an ActionLoop intervention effect.

## Interpretation checklist

Verify period, authorized population, denominator, unit, missingness and comparability. Inspect trends and alternative explanations. Do not infer a causal mechanism from correlation. Do not interpret a priority score as an employee risk prediction. Keep financial assumptions separate from reconciled cash and causal attribution. Document the next decision and its human approver.
