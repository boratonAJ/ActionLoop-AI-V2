"""Server-side evidence contracts for dashboard questions and analytical answers."""
from __future__ import annotations

from dataclasses import dataclass
import re

from fastapi import HTTPException

from .analytics import association, authorized_ids, dimensions_frame, frame, metric_analysis
from .question_understanding import OUT_OF_CATALOG, UNSAFE, invalid_quarter, matching_metrics, normalized, quarters
from .registry import ANALYSIS_METRICS, ASSOCIATION_OUTCOMES, METRICS
from .schemas import AnalyticalEvidence


DASHBOARD_SOURCES = {
    **{f'kpi:{metric}': (metric,) for metric in ANALYSIS_METRICS},
    'chart:engagement_trend': ('engagement',),
    'chart:department_comparison': ('engagement',),
    'chart:team_comparison': ('engagement',),
    'chart:workforce_outcomes': ('absence_rate', 'turnover_rate'),
    'chart:dimension_association': ASSOCIATION_OUTCOMES,
}
ASSOCIATION_CHART = 'chart:dimension_association'
WHY = 'Why did this metric change?'
CONTRIBUTION = 'Which team contributed most to this result?'
NEXT = 'What should I investigate next?'
LIMITS = 'What are the limitations of this comparison?'

COVERAGE = 'Which observations are missing from this comparison?'

DEFINITIONS = {
    'attention': ('Team review priority', 'Weighted screening score using engagement deterioration, persistence, operational signals, survey dimensions and response coverage.'),
    'dimensions': ('Engagement dimensions', 'Response-weighted scores for released survey dimensions using compatible survey instruments.'),
    'themes': ('Feedback theme prevalence', 'Released mentions divided by eligible response records for each theme. One response can contribute to several themes.'),
    'quadrant': ('Engagement and productivity change', 'Quarter-over-quarter changes in team engagement and productivity, compared only for released compatible pairs.'),
    'learning': ('Approved learning records', 'Reviewer-approved implementation and evaluation lessons within the selected scope and quarter.'),
    'evaluation': ('Planned evaluation outcome', 'The outcome recorded in the selected intervention’s evaluation plan.'),
    'growth': ('Growth and development outcome', 'Native-scale measurements from independently published item or composite evidence, with original scoring version and actual valid counts.'),
    'custom_growth_development': ('Custom Growth and Development', 'The original custom 0–100 Growth and Development dimension, distinct from overall engagement and authorized external Q12 measures.'),
    'registered_growth': ('Registered growth outcome', 'The exact independently reviewed item or composite version recorded in the evaluation plan.'),
}


def validate_dashboard(db, user, context, anchor):
    if anchor.org_id != user.org_id:
        raise HTTPException(404, 'Dashboard item not found in this organization.')
    if anchor.filters != context:
        raise HTTPException(409, 'The dashboard filters changed. Ask again from the current card or chart.')
    allowed_metrics = DASHBOARD_SOURCES.get(anchor.source_id, ())
    if anchor.metric not in allowed_metrics:
        raise HTTPException(422, 'This metric does not belong to the requested dashboard item.')
    if anchor.source_id != ASSOCIATION_CHART and (anchor.lag is not None or anchor.method is not None):
        raise HTTPException(422, 'Association controls only apply to the association chart.')
    return authorized_ids(db, user, context)


def scope_text(catalog, context, label, focused=()):
    names = [catalog.teams[key].name for key in focused or context.team_ids if key in catalog.teams]
    if len(names) > 1:
        detail = ', '.join(names) if len(names) <= 2 else 'Selected teams'
    elif names:
        detail = names[0]
    elif context.department_id in catalog.departments:
        detail = catalog.departments[context.department_id].name
    elif context.unit_id in catalog.units:
        detail = catalog.units[context.unit_id].name
    else:
        return f'{catalog.organization.name} · {label}'
    return f'{catalog.organization.name} · {label} · {detail}'


def card(scope, period, metric, sample, method, baseline, limitations, source='Released team-quarter records'):
    if metric in METRICS:
        name, definition = METRICS[metric]['label'], METRICS[metric]['definition']
    else:
        name, definition = DEFINITIONS[metric]
    return AnalyticalEvidence(scope=scope, period=period, metric=name, definition=definition,
                              sample=sample, method=method, baseline=baseline,
                              limitations=list(dict.fromkeys(limitations)), source_type=source)


def coverage_limit(coverage, label):
    return (f"{label}: {coverage['missing']} released observations with missing metric data; "
            f"{coverage['protected']} protected observations excluded.")


def metric_card(scope, context, result, limitations=(), by_team=False, rank_changes=False):
    current, previous = result['coverage'], result['baseline_coverage']
    baseline = result['comparison_period']
    sample = f"{current['eligible']} released observations with metric data"
    if by_team:
        sample = f"{len(result['teams'])} teams in the comparison"
    method = ('Authorized team values and comparable changes' if rank_changes else 'Same-quarter comparison of team values'
              if by_team else 'Registered metric aggregation by quarter')
    details = [coverage_limit(current, context.period)]
    if baseline and (not by_team or rank_changes or any('change' in row for row in result['teams'])):
        details.append(coverage_limit(previous, baseline))
    elif by_team:
        baseline = f'Eligible teams in {context.period}'
    if result.get('limitation'):
        details.append(result['limitation'])
    if result['value'] is not None and result['change'] is None and not by_team:
        details.append('A comparable change needs eligible metric data in both quarters and compatible measurements.')
    if not current['eligible']:
        details.append('A result needs released team observations with a measured value and a valid denominator.')
    return card(scope, context.period, result['metric'], sample, method,
                baseline or 'No earlier registered quarter', [*details, *limitations])


def association_card(scope, context, result):
    lead = result['rows'][0] if result['rows'] else None
    sample = (f"{lead['n']} team-quarter pairs across {lead['teams']} teams for {lead['dimension']}; samples vary by dimension"
              if lead else 'No dimension met the analysis thresholds')
    lag = result['lag']
    method = 'Pearson and Spearman correlations'
    if result['method'] == 'fixed_effects':
        method += '; team and quarter fixed effects where eligible'
    baseline = 'Same-quarter engagement and outcome pairs' if not lag else f'Engagement paired with the outcome {lag} quarter(s) later'
    return card(scope, context.period, result['outcome'], sample, method, baseline,
                [result['limitation'], 'Missing and protected pairs are excluded. A dimension needs at least 12 valid pairs across three teams and variation in both measures.'],
                'Released survey dimensions and team-quarter outcomes')


def evidence_for_answer(db, user, catalog, plan, label, intent, data, snapshot, limitations, focused):
    context = plan.context
    scope = scope_text(catalog, context, label, focused if plan.intent == 'evaluation' else ())
    baseline = (snapshot or {}).get('previous_period')
    if data.get('growth'):
        result = data['growth']
        current, previous, measure = result.get('current') or {}, result.get('previous') or {}, result['measure']
        return AnalyticalEvidence(scope=scope, period=context.period, metric=measure['label'],
            definition=measure.get('description',measure['label']),
            sample=f"{current.get('valid_n') or 0} valid responses across {current.get('released_teams',0)} released teams in the latest eligible window",
            method='Native-scale valid-response-weighted mean of compatible released team cells',
            baseline=previous.get('end_date') or previous.get('period') or 'No compatible previous window',
            limitations=list(dict.fromkeys([*limitations,*result['limitations']])),
            source_type='Independently published measurement aggregates with frozen provenance')
    if intent in ('trend', 'comparison') and 'coverage' in data:
        return metric_card(scope, context, data, limitations, plan.by_team, plan.rank_changes)
    if intent == 'association' and 'outcome' in data:
        return association_card(scope, context, data)
    if intent in ('attention', 'recommendation', 'quadrant') and snapshot and not snapshot.get('empty'):
        rows = snapshot['teams']
        if intent == 'quadrant':
            count = sum(row['delta'] is not None and row['productivity_delta'] is not None for row in rows)
            return card(scope, context.period, 'quadrant', f'{count} comparable teams', 'Paired quarter-over-quarter change', baseline or 'No earlier registered quarter', limitations)
        count = sum(row['rankable'] for row in rows)
        return card(scope, context.period, 'attention', f'{count} rankable teams', 'Configured, coverage-weighted screening score',
                    baseline or 'No earlier registered quarter', [*limitations, 'Teams without comparable engagement are excluded.'],
                    'Released team-quarter outcomes and survey dimensions')
    if intent == 'drivers' and snapshot and not snapshot.get('empty'):
        survey = frame(db, user, context)
        dimensions = dimensions_frame(db, user, survey)
        count = int((dimensions.period == context.period).sum())
        return card(scope, context.period, 'dimensions', f'{count} released survey dimension records',
                    'Response-weighted averages; rank comparable changes by magnitude',
                    data.get('comparison_period') or 'No earlier registered quarter',
                    [*limitations, 'Small cells and missing dimension scores are excluded.'], 'Released survey dimensions')
    if intent == 'feedback' and snapshot and not snapshot.get('empty'):
        themes = data.get('themes', [])
        sample = (f"{themes[0]['denominator']} released response records for {themes[0]['theme']}; denominators vary"
                  if themes else 'No qualifying themes for this result')
        return card(scope, context.period, 'themes', sample, 'Mentions per released response record',
                    data.get('comparison_period') or 'Same-quarter theme prevalence', limitations, 'Released feedback theme aggregates')
    if intent == 'evaluation' and data.get('evaluation'):
        result = data['evaluation']
        sample = f"{len(result.get('trend',[]))} observed treated-team windows; {len(result['comparison_team_ids'])} eligible comparison teams"
        return card(scope, context.period, result['outcome'], sample, result['method'].replace('_', ' ').capitalize(),
                    ', '.join(result.get('baseline_periods') or result.get('baseline_wave_ids') or ['Recorded baseline windows']), limitations, 'Released intervention team outcomes and recorded evaluation plan')
    if intent == 'learning':
        return card(scope, context.period, 'learning', f"{len(data.get('lessons', []))} approved records",
                    'Filter approved lessons by authorized team and available evaluation periods',
                    'Evaluation periods are defined in each underlying record', limitations, 'Reviewed intervention learning records')
    if intent == 'abstain' and plan.intent not in ('abstain', 'dashboard'):
        metric = plan.metric or {'attention': 'attention', 'recommendation': 'attention', 'quadrant': 'quadrant',
                                 'drivers': 'dimensions', 'feedback': 'themes', 'evaluation': 'evaluation'}.get(plan.intent)
        if metric:
            return card(scope, context.period, metric, 'No eligible result', 'Analysis withheld for insufficient comparable data',
                        plan.comparison_period or baseline or 'Unavailable', limitations)
    return None


@dataclass
class DashboardReading:
    evidence: AnalyticalEvidence
    data: dict
    summary: str
    observations: list[str]
    next_steps: list[str]
    follow_ups: list[str]
    supported: bool = True


def question_kind(question):
    text = normalized(question)
    if re.search(r'\b(?:coverage|missing observations|observations are missing|eligible observations)\b', text):
        return 'coverage'
    if re.search(r'\b(contribut\w*|which team.*dr\w+)\b', text):
        return 'contribution'
    if re.search(r'\b(limit\w*|caveats?|comparab\w*|how reliable)\b', text):
        return 'limitations'
    if re.search(r'\b(investigat\w*|check next|look into|next steps?)\b', text):
        return 'next'
    if re.search(r'\b(chang\w*|trends?|increas\w*|declin\w*|drop\w*|show.*result|what does.*mean|summarize)\b', text):
        return 'change'
    return None


def follow_ups(kind, association_view):
    if kind == 'next':
        return [COVERAGE, LIMITS]
    options = [NEXT, LIMITS, 'What does this result mean?'] if association_view else [WHY, CONTRIBUTION, NEXT, LIMITS]
    current = {'change': 'What does this result mean?' if association_view else WHY,
               'contribution': CONTRIBUTION, 'limitations': LIMITS, 'next': NEXT}.get(kind)
    return [option for option in options if option != current][:3]


def dashboard_reading(db, user, context, anchor, catalog, question, label):
    scope = scope_text(catalog, context, label)
    kind = question_kind(question)
    text = normalized(question)
    association_view = anchor.source_id == ASSOCIATION_CHART
    prompts = follow_ups(kind, association_view)
    outside = matching_metrics(text)
    periods = quarters(question, context.period[:4])
    compatible_metrics = {anchor.metric, 'engagement'} if association_view else {anchor.metric}
    other_period = any(period != context.period for period in periods)
    active_scopes = {f'team:{key}' for key in context.team_ids}
    if context.department_id:
        active_scopes.add(f'department:{context.department_id}')
    if context.unit_id:
        active_scopes.add(f'unit:{context.unit_id}')
    if not active_scopes:
        active_scopes.add('organization')
    mentioned_scopes = set(catalog.scope_matches(text))
    other_scope = mentioned_scopes - active_scopes
    named_scope = re.search(r'\b(?:in|for|across) (?:the )?(?:team|department|organization) (?!this\b|last\b|next\b)\w+', text)
    refers_to_item = outside or re.search(
        r'\b(?:this|that|the) (?:metric|kpi|card|chart|comparison|result|index|change|value|analysis|finding)\b|'
        r'\b(?:did|does) (?:it|this)\b', text) or re.fullmatch(
        r'what should i investigate next|what are the limitations|which team contributed (?:the )?most', text)
    unsupported = (not kind or UNSAFE.search(text) or OUT_OF_CATALOG.search(text)
                   or not refers_to_item or set(outside) - compatible_metrics or other_period or invalid_quarter(question) or other_scope
                   or (named_scope and not mentioned_scopes))
    if unsupported:
        requirements = ('Choose the card and filters for the metric and period you want to analyze. '
                        'An explanation of causes requires independent evidence beyond a dashboard comparison.')
        metadata = card(scope, context.period, anchor.metric, 'No analysis ran for this question',
                        'Dashboard question applicability check', 'No comparison applied', [requirements])
        return DashboardReading(metadata, {}, 'This dashboard item cannot answer that question.', [],
                                [requirements], prompts, False)

    if association_view:
        result = association(db, user, context, anchor.metric, lag=anchor.lag or 0,
                             method=anchor.method or 'correlation')
        metadata = association_card(scope, context, result)
        lead = result['rows'][0] if result['rows'] else None
        label = METRICS[anchor.metric]['label'].lower()
        if not lead:
            summary = f'There are too few eligible pairs or too little variation to interpret associations with {label}.'
        elif kind == 'contribution':
            summary = 'This chart estimates associations across teams. It does not allocate the result to an individual team.'
        elif kind == 'limitations':
            summary = 'Shared timing, repeated measures and unmeasured differences can affect these associations.'
        elif kind == 'next':
            summary = f"Check how many comparable pairs were available for {lead['dimension']} before interpreting the association."
        elif kind == 'coverage':
            summary = f"{lead['dimension']} has {lead['n']} eligible team-quarter pairs across {lead['teams']} teams."
        else:
            summary = f"{lead['dimension']} has the strongest released Spearman association with {label} in this chart."
        observations = [f"Spearman ρ = {lead['spearman']:.2f} for {lead['dimension']}."] if lead else []
        steps = (['Add comparable, released engagement and outcome observations across eligible teams.'] if not lead else
                 ['Check that the survey and outcome were measured at compatible times. Compare the number of eligible pairs across dimensions before drawing conclusions.'])
        if kind == 'coverage' and lead:
            observations.append('Missing and protected pairs are excluded. Pair counts can differ by dimension.')
        return DashboardReading(metadata, {**result, 'investigation_step': kind}, summary, observations, steps, prompts)

    result = metric_analysis(db, user, context, anchor.metric, include_contributions=True)
    metadata = metric_card(scope, context, result, [
        'Quarter comparisons can reflect changes in response coverage, team mix or weights. They cannot establish a cause.',
    ])
    if anchor.source_id == 'chart:department_comparison':
        metadata.baseline = f"Departments within {context.period}; quarter-change baseline: {metadata.baseline}"
    elif anchor.source_id == 'chart:team_comparison':
        metadata.baseline = f"Teams within {context.period}; quarter-change baseline: {metadata.baseline}"
    label, unit = METRICS[anchor.metric]['label'], METRICS[anchor.metric]['unit']
    value, change = result['value'], result['change']
    baseline = result['comparison_period']
    suffix = '%' if unit == '%' else f' {unit}'
    change_unit = 'percentage points' if unit == '%' else unit
    contributions = result.get('contributions', [])
    observations = [f'{context.period}: {value:,.2f}{suffix}.'] if value is not None else []
    if change is not None:
        observations.append(f'{baseline}: {result["comparison"]:,.2f}{suffix}; change: {change:+,.2f} {change_unit}.')
    if not observations:
        summary = f'{label} is unavailable for the selected scope and quarter.'
        steps = ['Check coverage for eligible team-quarter records and ensure the metric has a valid denominator.']
    elif change is None:
        summary = f'{label} is available this quarter; a comparable change cannot be calculated.'
        steps = ['Provide eligible metric observations from an earlier quarter with compatible measurements.']
    else:
        leader = contributions[0] if contributions else None
        steps = ['Check whether response coverage, team weights or measurement definitions changed between quarters.']
        if kind == 'contribution' and leader and abs(leader['contribution']) > 0:
            summary = (f"{leader['team']} contributed the most in absolute terms to the change in {label.lower()}."
                       if len(contributions) > 1 else f"{leader['team']} is the only eligible team in this comparison.")
        elif kind == 'contribution':
            summary = 'No team has a measured contribution to the change at the displayed precision.'
        elif kind == 'limitations':
            summary = 'This is a comparison of released aggregates. Coverage and the mix of teams can change between quarters.'
        elif kind == 'next':
            summary = (f"Check which teams had eligible {label.lower()} observations in {baseline} and {context.period}. "
                       'A change in coverage can affect the comparison.')
        else:
            summary = f'The dashboard measures a change in {label.lower()} from {baseline} to {context.period}.'
        if leader and abs(leader['contribution']) > 0 and kind in ('contribution', 'change', 'next'):
            observations.append(f"Largest absolute contribution: {leader['team']}, {leader['contribution']:+,.2f} {change_unit}.")
            metadata.limitations.append('Contributions subtract each team’s weighted aggregate term across quarters. They explain the arithmetic, including changes in coverage and weights.')
    if kind == 'coverage':
        current = result['coverage']
        summary = (f"{context.period} has {current['eligible']} eligible observations, {current['missing']} with missing data "
                   f"and {current['protected']} protected observations excluded for {label.lower()}.")
        if baseline:
            previous = result['baseline_coverage']
            observations.append(f"{baseline}: {previous['eligible']} eligible, {previous['missing']} missing and "
                                f"{previous['protected']} protected.")
        if value is not None and change is not None:
            steps = ['Compare eligible observations in both quarters. If coverage differs, check team weights and metric definitions before acting on the change.']
    return DashboardReading(metadata, {**result, 'investigation_step': kind}, summary, observations, steps, prompts)
