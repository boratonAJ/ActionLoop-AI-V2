"""Versioned, direct growth outcomes without changing legacy KPI estimators.

The resolver owns measurement approval, item-valid counts and privacy. This
module never substitutes an engagement composite or a task completion rate for
the selected growth measure. One treated team remains a descriptive comparison.
"""
from __future__ import annotations
from datetime import date
import hashlib
import json
import math
import numpy as np
from fastapi import HTTPException
from sqlalchemy import select
from .models import Organization, Period, Progress
from .schemas import EvaluationPlan
from .security import scope

GROWTH_OUTCOMES = {'custom_growth_development', 'registered_growth'}
ESTIMATOR_VERSION = 'direct-growth-v1.0.0'


def finite_result(value):
    """JSON-safe finite numbers without rounding immutable source measurements."""
    if isinstance(value, dict):
        return {key: finite_result(item) for key, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [finite_result(item) for item in value]
    if isinstance(value, np.generic):
        value = value.item()
    return None if isinstance(value, float) and not math.isfinite(value) else value


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()


def reference(plan):
    return plan.measure_reference.model_dump(exclude_none=True) if plan.measure_reference else {'measure_id': 'custom_growth_development'}


def unit_of(measure):
    return measure.get('native_unit') or measure.get('unit') or measure.get('scale')


def direction_of(measure):
    value = measure.get('direction', 'higher')
    return 'lower' if value in ('lower', 'lower_is_better', 'lower_better', 'decrease') else 'higher'


def window_ids(plan):
    return (list(plan.baseline_wave_ids), list(plan.followup_wave_ids)) if plan.baseline_wave_ids else (list(plan.baseline_periods), list(plan.followup_periods))


def windows(db, user, plan):
    before, after = window_ids(plan)
    if plan.baseline_wave_ids:
        from .growth_measurements import resolve_windows
        rows = resolve_windows(db, user, before + after)
        by = {r['id']: dict(r) for r in rows}
        definition = reference(plan)['measure_id'].split('::', 1)[0]
        if any(row.get('definition_id') != definition for row in rows):
            raise HTTPException(422, 'Every selected wave must use the frozen definition of the primary growth measure.')
    else:
        records = list(db.scalars(select(Period).where(Period.id.in_(before + after))))
        by = {r.id: {'id': r.id, 'window_id': r.id, 'start_date': r.start_date, 'end_date': r.end_date, 'ordinal': r.ordinal} for r in records}
    if set(by) != set(before + after):
        raise HTTPException(422, 'A planned measurement window is not registered or authorized.')
    for phase in (before, after):
        ordered = sorted((by[key] for key in phase), key=lambda r: (r['start_date'], r['end_date'], r['id']))
        if any(a['end_date'] >= b['start_date'] for a, b in zip(ordered, ordered[1:])):
            raise HTTPException(422, 'Measurement collection windows within a phase must not overlap.')
    if max(by[key]['end_date'] for key in before) >= min(by[key]['start_date'] for key in after):
        raise HTTPException(422, 'The complete baseline must precede follow-up measurement.')
    return by


def schedule(db, user, plan, start, end, review):
    by = windows(db, user, plan)
    before, after = window_ids(plan)
    if max(by[key]['end_date'] for key in before) >= start:
        raise HTTPException(422, 'Every baseline measurement window must end before implementation starts.')
    if min(by[key]['start_date'] for key in after) <= end:
        raise HTTPException(422, 'Every follow-up measurement window must start after implementation ends.')
    last = max(by[key]['end_date'] for key in after)
    if review and review < last:
        raise HTTPException(422, 'Review after the last approved follow-up measurement window ends.')
    if plan.method == 'difference_in_differences' and not plan.comparison_team_ids:
        raise HTTPException(422, 'Difference-in-differences requires an explicit comparison team.')
    return review or last


def resolve(db, user, plan, team_ids):
    from .growth_measurements import resolve_growth_outcome
    ref = reference(plan)
    args = {'metric_ref': ref, 'team_ids': team_ids}
    if plan.baseline_wave_ids:
        args['wave_ids'] = plan.baseline_wave_ids + plan.followup_wave_ids
    else:
        args['periods'] = plan.baseline_periods + plan.followup_periods
    if ref.get('instrument_id'):
        args['instrument_id'] = ref['instrument_id']
    result = resolve_growth_outcome(db, user, **args)
    return result


def validate_target(plan, measure):
    if plan.target:
        if plan.target.unit != unit_of(measure):
            raise HTTPException(422, 'Record the target in the selected measure’s native unit; a transformed index is not a respondent percentage.')
        if plan.target.direction != direction_of(measure):
            raise HTTPException(422, 'The target direction must match the approved measurement definition.')
        if plan.target.basis == 'adjusted_effect' and plan.method == 'pre_post':
            raise HTTPException(422, 'A pre/post comparison cannot assess an adjusted-effect target.')


def target_assessment(target, observed=None, adjusted=None, interval=None):
    if target is None:
        return {'status': 'not_prespecified', 'meets_target': None,
                'notice': 'No practical improvement target was prespecified. Do not choose a cutoff after seeing the result.'}
    raw = target.model_dump() if hasattr(target, 'model_dump') else dict(target)
    value = observed if raw['basis'] == 'observed_change' else adjusted
    result = {'target': raw, 'observed_value': value, 'meets_target': None,
              'status': 'not_assessed', 'uncertainty': 'not_estimated',
              'notice': 'A contextual decision threshold is not a universal effect standard or evidence of causation.'}
    if value is None:
        return result
    sign = 1 if raw['direction'] == 'higher' else -1
    favorable = sign * value
    result.update(status='assessed', favorable_change=favorable, meets_target=favorable >= raw['value'])
    if interval is not None and raw['basis'] == 'adjusted_effect':
        low, high = sorted(sign * float(v) for v in interval)
        result['favorable_interval_95'] = [low, high]
        result['uncertainty'] = ('interval_at_or_above_target' if low >= raw['value'] else
                                 'interval_below_target' if high < raw['value'] else 'interval_crosses_target')
    return result


def source_rows(resolution):
    # Whitelisted, released aggregate cells only. Suppressed numerators and
    # unpublished values must not enter frozen evidence or hashes exposed to UI.
    fields = ('team_id', 'window_id', 'period', 'wave_id', 'start_date', 'end_date',
              'value_native', 'native_mean', 'valid_n', 'n_valid', 'n_eligible',
              'unit', 'direction', 'definition_version', 'source_refs', 'source_id', 'source_hash')
    return [{key: row.get(key) for key in fields if key in row} for row in resolution.get('rows', []) if row.get('status') == 'released']


def coverage(resolution, team_ids, selected):
    requested = {(team, window) for team in set(team_ids) for window in selected}
    cells = {(row['team_id'], row.get('window_id') or row.get('period')): row for row in resolution.get('rows', [])}
    released = protected = missing = 0
    for key in requested:
        row = cells.get(key)
        status = row.get('status') if row else 'missing'
        if status == 'released':
            released += 1
        elif status in ('suppressed', 'protected', 'privacy_withheld'):
            protected += 1
        else:
            missing += 1
    return {'planned': len(requested), 'eligible': released, 'missing': missing, 'protected': protected,
            'coverage_percent': 100 * released / len(requested) if requested else None,
            'unit': 'team-measurement windows; repeated responses are not independent employees'}


def validate_plan(db, user, plan, team_id):
    ids = [team_id, *plan.comparison_team_ids]
    scope(db, user, ids)
    windows(db, user, plan)
    resolved = resolve(db, user, plan, ids)
    validate_target(plan, resolved.get('measure') or resolved['metric'])
    if plan.protocol_id:
        from .growth_workflows import validate_linked_protocol
        validate_linked_protocol(db, user, plan.protocol_id, plan, team_id)
    return resolved


def calculate(db, user, intervention, plan, record_inconclusive=False):
    scope(db, user, [intervention.team_id, *plan.comparison_team_ids])
    if intervention.team_id in plan.comparison_team_ids:
        raise HTTPException(422, 'The treated team cannot also be its own comparison.')
    by = windows(db, user, plan)
    before, after = window_ids(plan)
    order = sorted(before + after, key=lambda key: (by[key]['start_date'], key))
    before = [key for key in order if key in before]
    after = [key for key in order if key in after]
    controls = list(plan.comparison_team_ids) if plan.method in ('matched_comparison', 'difference_in_differences') else []
    requested = sorted(set([intervention.team_id, *controls]))
    if plan.method == 'matched_comparison' and not controls:
        requested = scope(db, user)
        controls = [team for team in requested if team != intervention.team_id]
    resolved = resolve(db, user, plan, requested)
    measure = resolved.get('measure') or resolved['metric']
    validate_target(plan, measure)
    if plan.protocol_id:
        from .growth_workflows import validate_linked_protocol
        validate_linked_protocol(db, user, plan.protocol_id, plan, intervention.team_id)
    synthetic = db.get(Organization, user.org_id).synthetic
    events = list(db.scalars(select(Progress).where(Progress.org_id == user.org_id,
        Progress.intervention_id == intervention.id, Progress.event_type == 'concurrent_event').order_by(Progress.event_date, Progress.created_at)))
    retained = []
    limits = ['One treated team: no independent-team confidence interval is reported.',
              'Composition changes, seasonality, concurrent events, selection and spillovers can explain differences.',
              'Growth responses, demonstrated skill, applied learning and implementation receipt are separate evidence streams.',
              'Collection windows do not shorten the registered item recall period. Long recall windows can include pre-intervention experience and require a later, appropriately timed follow-up.']
    limits.extend(resolved.get('limitations', []))
    if synthetic:
        limits.insert(0, 'Synthetic measurements test software behavior; they do not demonstrate employee growth or organizational impact.')
    source = {'measure_reference': reference(plan), 'team_ids': requested,
              'baseline_periods': plan.baseline_periods, 'followup_periods': plan.followup_periods,
              'baseline_wave_ids': plan.baseline_wave_ids, 'followup_wave_ids': plan.followup_wave_ids,
              'provenance_hash': resolved.get('provenance_hash'), 'cells': source_rows(resolved)}
    def metadata():
        return {'method': plan.method, 'outcome': plan.outcome, 'measure': measure, 'unit': unit_of(measure),
                'measure_reference': reference(plan), 'estimator_version': ESTIMATOR_VERSION,
                'baseline_periods': plan.baseline_periods, 'followup_periods': plan.followup_periods,
                'baseline_wave_ids': plan.baseline_wave_ids, 'followup_wave_ids': plan.followup_wave_ids,
                'measurement_windows': [by[key] for key in order], 'followup_end_date': max(by[key]['end_date'] for key in after),
                'assumptions': plan.assumptions, 'fidelity': intervention.fidelity,
                'validated_attributable_impact': False, 'confidence_interval': None,
                'comparison_team_ids': retained, 'planned_comparison_team_ids': controls,
                'data_classification': 'synthetic' if synthetic else 'organizational',
                'followup_label': 'Post-intervention direct growth measurement',
                'concurrent_events': [{'date': event.event_date, 'note': event.note} for event in events],
                'source_provenance': source, 'provenance_hash': digest(source),
                'coverage': {phase: {'treated': coverage(resolved, [intervention.team_id], ids),
                                     'comparison': coverage(resolved, controls, ids)} for phase, ids in [('baseline', before), ('followup', after)]}}
    def inconclusive(reason):
        if not record_inconclusive:
            raise HTTPException(422, reason)
        return finite_result({**metadata(), 'status': 'inconclusive', 'limitations': [reason, *limits],
                      'trend': [], 'observed_change': None, 'estimated_incremental_effect': None,
                      'target_assessment': target_assessment(plan.target),
                      'interpretation': 'Comparison withheld. Measurement or implementation lessons may be recorded without claiming an effect.'})
    if max(by[key]['end_date'] for key in before) >= intervention.start_date or min(by[key]['start_date'] for key in after) <= intervention.end_date:
        return inconclusive('The measurement windows do not isolate baseline and post-completion follow-up.')
    if min(len(before), len(after)) < 2:
        return inconclusive('At least two baseline and two follow-up measurement windows are required by this descriptive estimator.')
    if resolved.get('compatible') is False:
        return inconclusive('The selected outcomes have incompatible measurement definitions, versions or scales.')
    released = [row for row in resolved.get('rows', []) if row.get('status') == 'released']
    values = {}
    for row in released:
        key = (row['team_id'], row.get('window_id') or row.get('period'))
        if key in values:
            return inconclusive('More than one eligible outcome exists for a team-window. Select one compatible measurement source.')
        value = row.get('value_native', row.get('native_mean', row.get('value')))
        if value is not None and np.isfinite(value):
            values[key] = float(value)
    complete = {team for team in requested if all((team, window) in values for window in order)}
    if intervention.team_id not in complete:
        return inconclusive('The treated team has missing or protected direct growth outcomes. No imputation was used.')
    def mean(team, selected):
        return float(np.mean([values[(team, key)] for key in selected]))
    matched = []
    if plan.method == 'matched_comparison':
        target = mean(intervention.team_id, before)
        distances = sorted((abs(mean(team, before) - target), team) for team in controls if team in complete)
        controls = [team for _, team in distances[:3]]
        matched = [{'team_id': team, 'baseline_distance_native_units': distance} for distance, team in distances[:3]]
        limits.append('Comparison selection uses baseline direct-growth means only; it does not establish exchangeability or a causal counterfactual.')
    retained = [team for team in controls if team in complete]
    dropped = [team for team in controls if team not in complete]
    pre, post = mean(intervention.team_id, before), mean(intervention.team_id, after)
    observed, adjusted, cp, cf, pretrend, model, placebo = post - pre, None, None, None, None, None, None
    time = {key: (date.fromisoformat(by[key]['start_date']) - date.fromisoformat(by[order[0]]['start_date'])).days for key in order}
    if plan.method in ('difference_in_differences', 'matched_comparison'):
        if not retained:
            return inconclusive('No complete eligible comparison team remains in the prespecified design.')
        cp, cf = (float(np.mean([mean(team, phase) for team in retained])) for phase in (before, after))
        adjusted = observed - (cf - cp)
        if len(before) >= 3:
            pretrend = float(np.polyfit([time[key] for key in before],
                [values[(intervention.team_id, key)] - np.mean([values[(team, key)] for team in retained]) for key in before], 1)[0])
        if len(before) >= 4:
            a, b = before[:len(before)//2], before[len(before)//2:]
            placebo = (mean(intervention.team_id, b) - mean(intervention.team_id, a)) - float(np.mean([mean(team, b) - mean(team, a) for team in retained]))
        limits.append('The adjusted estimate is descriptive. Parallel trends, no anticipation and a credible counterfactual are not established by software.')
    elif plan.method == 'interrupted_time_series':
        if len(before) < 8 or len(after) < 4:
            return inconclusive('Interrupted time series requires at least eight baseline and four follow-up measurement windows.')
        import statsmodels.api as sm
        t = np.array([time[key] for key in order], dtype=float)
        cut = time[after[0]]
        x = np.column_stack([np.ones(len(order)), t, (t >= cut).astype(int), np.maximum(0, t-cut)])
        y = np.array([values[(intervention.team_id, key)] for key in order])
        fitted = sm.OLS(y, x).fit(cov_type='HAC', cov_kwds={'maxlags': 1})
        adjusted = float(fitted.params[2])
        model = {'level_change': adjusted, 'slope_change_per_day': float(fitted.params[3]),
                 'level_change_interval': fitted.conf_int()[2].tolist(),
                 'covariance': 'HAC lag 1; model-based uncertainty, not independent-team or randomized uncertainty'}
        limits.append('Elapsed calendar days preserve irregular wave spacing. Segmented trends still assume a stable model and no coincident intervention.')
    else:
        limits.append('Pre/post change has no counterfactual and is not an attributable effect.')
    trend = [{'period': key, 'window_id': key, 'start_date': by[key]['start_date'],
              'treated': values[(intervention.team_id, key)],
              'comparison': float(np.mean([values[(team, key)] for team in retained])) if retained else None,
              'phase': 'baseline' if key in before else 'follow-up'} for key in order]
    return finite_result({**metadata(), 'status': 'calculated', 'treated_baseline': pre, 'treated_followup': post,
                  'observed_change': observed, 'comparison_baseline': cp, 'comparison_followup': cf,
                  'estimated_incremental_effect': adjusted, 'pretrend_difference_per_day': pretrend,
                  'placebo_preperiod_difference': placebo, 'model': model, 'matched_controls': matched,
                  'excluded_incomplete_comparisons': dropped, 'treated_team_count': 1, 'comparison_team_count': len(retained),
                  'trend': trend, 'fully_loaded_cost': sum(intervention.costs.values()), 'limitations': limits,
                  'target_assessment': target_assessment(plan.target, observed, adjusted),
                  'interpretation': 'Descriptive direct-growth comparison in native units; implementation, transfer and causal impact require separate evidence.'})


def authorize_frozen_evaluation(db, user, evaluation):
    source = evaluation.result.get('source_provenance')
    if not source:
        return
    scope(db, user, source.get('team_ids', []))
    ref = source.get('measure_reference', {})
    plan = EvaluationPlan(outcome='custom_growth_development' if ref.get('measure_id') == 'custom_growth_development' else 'registered_growth',
        method='pre_post', measure_reference=ref, assumptions='Recheck the authorized frozen source.',
        baseline_periods=source.get('baseline_periods', []), followup_periods=source.get('followup_periods', []),
        baseline_wave_ids=source.get('baseline_wave_ids', []), followup_wave_ids=source.get('followup_wave_ids', []))
    current = resolve(db, user, plan, source.get('team_ids', []))
    if digest(source_rows(current)) != digest(source.get('cells', [])):
        raise HTTPException(409, 'A frozen growth source changed or is no longer released. Re-evaluate before using this result.')
