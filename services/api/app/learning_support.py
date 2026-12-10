"""Versioned, deterministic reading support. Not live web research.

Application definitions come from the canonical metric registry and inspected
calculations. Public method links were checked on 2026-11-16. The model cannot
invent a URL or promote a reading reference into outcome evidence.
"""
from __future__ import annotations
from copy import deepcopy
from .registry import METRICS

VERSION = 'analytics-reading-1'
CHECKED_AT = '2026-11-16'
SOURCES = {
    'growth_measurement': {'title': 'ActionLoop growth measurement and decision methods', 'publisher': 'Installed application',
        'kind': 'application_method', 'path': 'services/api/app/growth_measurements.py', 'url': None,
        'note': 'Versioned native-scale outcomes, actual valid counts, reviewed sources and explicit uncertainty.'},
    'metric_registry': {'title': 'ActionLoop KPI definitions', 'publisher': 'Installed application',
        'kind': 'application_definition', 'path': 'services/api/app/registry.py', 'url': None,
        'note': 'Definitions used by the dashboard. Local source, not an external benchmark.'},
    'analytics_code': {'title': 'ActionLoop calculation and prioritization methods', 'publisher': 'Installed application',
        'kind': 'application_method', 'path': 'services/api/app/analytics.py', 'url': None,
        'note': 'The same calculations serve the dashboard and assistant.'},
    'evaluation_code': {'title': 'ActionLoop evaluation and scenario methods', 'publisher': 'Installed application',
        'kind': 'application_method', 'path': 'services/api/app/evaluation.py', 'url': None,
        'note': 'Descriptive evaluation and assumption-based financial scenarios.'},
    'scipy_spearman': {'title': 'Spearman rank correlation', 'publisher': 'SciPy documentation',
        'kind': 'external_method_reading', 'path': None,
        'url': 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.spearmanr.html',
        'note': 'Method reference only; does not validate this organization or dataset.'},
    'scipy_pearson': {'title': 'Pearson linear correlation', 'publisher': 'SciPy documentation',
        'kind': 'external_method_reading', 'path': None,
        'url': 'https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.pearsonr.html',
        'note': 'Method reference only; does not validate this organization or dataset.'},
    'nist_ci': {'title': 'Confidence limits for the mean', 'publisher': 'NIST/SEMATECH statistical handbook',
        'kind': 'external_method_reading', 'path': None,
        'url': 'https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm',
        'note': 'Explains repeated-sampling coverage; a simple mean interval is not automatically suitable for clustered team data.'},
    'did_methods': {'title': 'Introduction to difference-in-differences with multiple time periods',
        'publisher': 'Brantly Callaway and Pedro H. C. Sant’Anna', 'kind': 'external_method_reading', 'path': None,
        'url': 'https://bcallaway11.github.io/did/articles/multi-period-did.html',
        'note': 'Background on counterfactual assumptions and multi-period designs; not evidence of an ActionLoop intervention effect.'},
}


def metric_term(key, formula, caution):
    m = METRICS[key]
    return {'id': key, 'label': m['label'], 'definition': m['definition'], 'unit': m['unit'],
            'denominator': m['denominator'], 'calculation': formula, 'interpretation': caution,
            'reference_ids': ['metric_registry', 'analytics_code']}


TERMS = {
    'growth_outcome': {
        'id':'growth_outcome','label':'Direct growth outcome','definition':'The specific registered opportunity, skill or workplace-application measure selected before the pilot.',
        'unit':'The native unit in the approved measurement definition','denominator':'Actual valid answers to the selected item or scored composite.',
        'calculation':'Compatible team means are weighted by their valid answer counts within a window. Missing, unscored and protected cells do not become zero.',
        'interpretation':'A custom measure is not an authorized external Q12 score. Compare compatible versions and collection windows; a changed mix of respondents can affect results.',
        'reference_ids':['growth_measurement']},
    'growth_chain': {
        'id':'growth_chain','label':'Delivery, learning and application','definition':'Distinct evidence stages: access and delivery, demonstrated learning, and use of the skill in work.',
        'unit':'Stage-specific counts and rates','denominator':'Eligible and assessed populations recorded independently for each stage.',
        'calculation':'Coverage = assessed / eligible. Achievement = achieved / assessed. Both require sufficient privacy-safe counts and corroboration.',
        'interpretation':'A completed meeting, course or action does not by itself establish learning, workplace application or improved employee growth.',
        'reference_ids':['growth_measurement']},
    'engagement': metric_term('engagement',
        'Organization score = sum(team engagement × eligible responses) / sum(eligible responses), using non-missing compatible scores.',
        'Read changes in index points. Missing dimensions and changing survey composition can affect comparability; incompatible instrument versions are not pooled.'),
    'participation': metric_term('participation',
        '100 × sum(released survey responses) / sum(released eligible headcount).',
        'A high response rate does not establish representativeness. Suppressed team-quarter cells are excluded from both numerator and denominator.'),
    'absence_rate': metric_term('absence_rate',
        '100 × sum(absence days) / sum(scheduled working days).',
        'A lower rate is not by itself evidence of an intervention effect. Compare aligned periods, eligibility and scheduling definitions.'),
    'turnover_rate': metric_term('turnover_rate',
        '100 × sum(voluntary leavers) / sum(stored team-quarter headcount).',
        'The registry defines headcount as average quarter headcount. The application uses the stored value; source reconciliation must establish that the upstream denominator meets this definition.'),
    'productivity': metric_term('productivity',
        'sum(available productivity index × headcount) / sum(headcount for available indices).',
        'An index is not a percentage change or currency saving. Pool only genuinely comparable outputs and baseline definitions.'),
    'percentage_points': {
        'id': 'percentage_points', 'label': 'Percentage points versus relative change',
        'definition': 'A difference between two percentage rates is a percentage-point change, not a relative percentage change.',
        'unit': 'percentage points or percent, explicitly labeled', 'denominator': 'Prior rate for relative change; none for a rate difference.',
        'calculation': 'Point change = current rate − prior rate. Relative change = 100 × (current − prior) / abs(prior); undefined at a zero prior value.',
        'interpretation': 'Teaching example only, not current data: 4% to 5% is +1 percentage point and +25% relative change.',
        'reference_ids': ['analytics_code']},
    'attention_score': {
        'id': 'attention_score', 'label': 'Team attention score',
        'definition': 'An explainable composite used to order eligible teams for managerial review.',
        'unit': '0–100 score', 'denominator': 'Rankable teams with compatible current and previous observations.',
        'calculation': '100 × sum(configured weight × normalized factor) × participation reliability. Factors: engagement deterioration, persistence, operational deterioration and weaker dimensions.',
        'interpretation': 'Weights and normalization are application choices. The score is neither an employee attrition probability nor a causal estimate; inspect the evidence components and coverage.',
        'reference_ids': ['analytics_code']},
    'spearman': {
        'id': 'spearman', 'label': 'Spearman correlation (ρ)',
        'definition': 'A rank-based measure of a monotonic relationship: values tend to move together or in opposite directions.',
        'unit': 'coefficient from −1 to +1', 'denominator': 'Complete eligible team-quarter pairs; also inspect the number of distinct teams.',
        'calculation': 'Pearson correlation of ranked values, using the library’s handling of ties.',
        'interpretation': 'The sign describes direction, not cause. Repeated observations of a team are not independent employees; the application does not report naive correlation p-values.',
        'reference_ids': ['scipy_spearman', 'analytics_code']},
    'pearson': {
        'id': 'pearson', 'label': 'Pearson correlation (r)',
        'definition': 'A standardized measure of linear association between two variables.', 'unit': 'coefficient from −1 to +1',
        'denominator': 'Complete eligible paired observations.',
        'calculation': 'Covariance(x, y) / (standard deviation(x) × standard deviation(y)).',
        'interpretation': 'Inspect outliers and the scatterplot. A weak linear coefficient can coexist with a nonlinear relationship; no correlation coefficient establishes intervention attribution.',
        'reference_ids': ['scipy_pearson', 'analytics_code']},
    'theme_prevalence': {
        'id': 'theme_prevalence', 'label': 'Feedback theme prevalence',
        'definition': 'The fraction of eligible released responses assigned a given theme.', 'unit': '%',
        'denominator': 'Sum of released denominators for that theme, not necessarily all survey responses.',
        'calculation': '100 × sum(theme mentions) / sum(eligible theme denominators).',
        'interpretation': 'A response can carry several themes, so percentages need not sum to 100. Synthetic theme aggregates are not independently validated organizational NLP results.',
        'reference_ids': ['analytics_code']},
    'confidence_interval': {
        'id': 'confidence_interval', 'label': 'Confidence interval and uncertainty',
        'definition': 'An interval procedure intended to cover an unknown parameter at a stated long-run frequency under its assumptions.',
        'unit': 'Same unit as the estimated parameter', 'denominator': 'Effective independent sampling units, not automatically the raw row count.',
        'calculation': 'The formula depends on the design and estimator. A basic mean interval uses estimate ± critical value × standard error.',
        'interpretation': 'A 95% confidence procedure has 95% long-run coverage under its assumptions; it is not a 95% probability assigned to a fixed realized interval. No interval is invented when the application lacks the required variance or design.',
        'reference_ids': ['nist_ci', 'evaluation_code']},
    'difference_in_differences': {
        'id': 'difference_in_differences', 'label': 'Difference-in-differences (DiD)',
        'definition': 'Subtract the comparison group’s before/after change from the treated group’s before/after change.',
        'unit': 'Outcome units; percentage points for rates stored as percentages',
        'denominator': 'The specified eligible teams and complete baseline/follow-up periods.',
        'calculation': '(treated follow-up − treated baseline) − (comparison follow-up − comparison baseline).',
        'interpretation': 'Causal use requires a credible untreated trend and other design assumptions. The existing single-intervention route labels this result descriptive; multi-period or staggered designs require appropriate estimators and review.',
        'reference_ids': ['did_methods', 'evaluation_code']},
    'observed_vs_attributable': {
        'id': 'observed_vs_attributable', 'label': 'Observed change versus attributable impact',
        'definition': 'Observed change reports what moved; an attributable effect asks what would have happened without the action.',
        'unit': 'The defined outcome’s unit', 'denominator': 'A specified study population and time window.',
        'calculation': 'Observed change = follow-up − baseline. Attribution additionally requires a justified counterfactual design.',
        'interpretation': 'Timing alone is insufficient. Check concurrent changes, composition, seasonality, spillovers and implementation fidelity before attributing an outcome.',
        'reference_ids': ['evaluation_code', 'did_methods']},
    'roi': {
        'id': 'roi', 'label': 'Scenario ROI versus verified savings',
        'definition': 'ROI compares attributable monetized benefit with fully loaded intervention cost. A scenario uses assumptions rather than verified benefit.',
        'unit': '% ROI; currency for benefits and costs', 'denominator': 'Fully loaded cost, which must be positive.',
        'calculation': 'ROI% = 100 × (monetized benefit − fully loaded cost) / fully loaded cost. Scenario benefit = outcome units × value per unit × assumed attribution.',
        'interpretation': 'Do not turn engagement points directly into currency. Separate realized cash, cost avoidance and capacity; financial reconciliation and causal attribution are separate checks.',
        'reference_ids': ['evaluation_code']},
    'fidelity': {
        'id': 'fidelity', 'label': 'Implementation fidelity and reviewed learning',
        'definition': 'Fidelity records how closely the delivered intervention followed its plan; reviewed learning documents what the evidence supports.',
        'unit': 'Recorded delivery measure and approved qualitative assessment', 'denominator': 'The intervention’s planned delivery activities.',
        'calculation': 'Use authorized progress and completion evidence; do not infer delivery from an AI proposal.',
        'interpretation': 'Completion is not effectiveness. A lesson must distinguish what was delivered, observed results, limitations and independent review.',
        'reference_ids': ['evaluation_code']},
}

INTENT_TERMS = {
    'growth': ['growth_outcome','growth_chain','observed_vs_attributable','fidelity'],
    'attention': ['attention_score', 'engagement', 'absence_rate', 'percentage_points', 'participation', 'observed_vs_attributable'],
    'association': ['spearman', 'pearson', 'turnover_rate', 'confidence_interval', 'observed_vs_attributable'],
    'quadrant': ['engagement', 'productivity', 'percentage_points', 'observed_vs_attributable'],
    'feedback': ['theme_prevalence', 'participation', 'observed_vs_attributable'],
    'recommendation': ['attention_score', 'observed_vs_attributable', 'difference_in_differences', 'roi', 'fidelity'],
    'evaluation': ['difference_in_differences', 'observed_vs_attributable', 'confidence_interval', 'percentage_points', 'roi'],
    'learning': ['fidelity', 'observed_vs_attributable', 'roi'],
    'abstain': ['engagement', 'observed_vs_attributable'],
}


def support_for(intent: str, citations=(), evidence_ids=()) -> dict:
    terms = [deepcopy(TERMS[k]) for k in INTENT_TERMS.get(intent, INTENT_TERMS['abstain'])]
    refs = list(dict.fromkeys(s for term in terms for s in term['reference_ids']))
    return {'version': VERSION, 'references_checked_at': CHECKED_AT, 'terms': terms,
            'references': [dict(id=s, **deepcopy(SOURCES[s])) for s in refs],
            'supporting_documents': [{k: c.get(k) for k in ('source_id', 'title', 'version', 'chunk_id')}
                                     for c in citations],
            'calculation_evidence_ids': list(evidence_ids),
            'guide_path': '/agent/learning-guide',
            'boundary': 'Method readings explain terminology; they are not evidence that this organization has a causal effect or verified savings. Links are curated, not live web search. Local and live wording share the same evidence, not independent corroboration.'}


def method_facts(intent: str) -> list[dict]:
    # Keep minimized context bounded; the full glossary remains available locally.
    return [{'category': 'method_reference',
             'text': f"{TERMS[k]['label']}: {TERMS[k]['definition']} {TERMS[k]['interpretation']}",
             'evidence_ids': ['term:' + k]}
            for k in INTENT_TERMS.get(intent, [])[:3]]


def guide_markdown() -> str:
    out = ['# ActionLoop AI — Analytics Reading Companion', '',
           f'Version: {VERSION}. Public method references checked: {CHECKED_AT}.', '',
           '## How to use this companion', '',
           'Start with the local calculated answer and its authorized evidence snapshots. Compare the live explanation as an interpretation of the same evidence, not a second independent analysis. Read the selected terms, inspect assumptions, and open approved source documents. Human approval is still required for interventions.', '',
           'This guide contains general method explanations and application definitions, not your private data. Worked examples are teaching examples. No live web search is performed. External readings require internet access; the definitions below work offline.', '']
    for term in TERMS.values():
        out += ['## ' + term['label'], '', term['definition'], '',
                '**Unit:** ' + term['unit'], '', '**Denominator / eligible units:** ' + term['denominator'], '',
                '**Calculation:** ' + term['calculation'], '', '**Interpretation and limits:** ' + term['interpretation'], '',
                '**References:** ' + ', '.join(term['reference_ids']), '']
    out += ['## Source index', '']
    for key, source in SOURCES.items():
        out += [f"### {key} — {source['title']}", '', source['publisher'], '',
                source['url'] or ('Local source: `' + source['path'] + '`'), '', source['note'], '']
    out += ['## Interpretation checklist', '',
            'Verify period, authorized population, denominator, unit, missingness and comparability. Inspect trends and alternative explanations. Do not infer a causal mechanism from correlation. Do not interpret a priority score as an employee risk prediction. Keep financial assumptions separate from reconciled cash and causal attribution. Document the next decision and its human approver.', '']
    return '\n'.join(out)
