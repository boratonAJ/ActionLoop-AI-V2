"""One privacy-screened growth presentation for reports and the local assistant.

Values come from the governed resolver. No fallback to the engagement composite,
cross-instrument pooling, reconstruction of protected cells or model arithmetic.
"""
from __future__ import annotations

from collections import defaultdict
import hashlib
import json
import math
from numbers import Integral, Real
import re

from fastapi import HTTPException
from sqlalchemy import select

from .config import MIN_CELL
from .models import Organization, Period, Team
from .security import scope


def finite_snapshot(value):
    """Retain native source precision; presentation formatting belongs in the UI."""
    if isinstance(value, dict):
        return {key: finite_snapshot(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [finite_snapshot(item) for item in value]
    if isinstance(value, bool):
        return value
    if isinstance(value, Integral):
        return int(value)
    if isinstance(value, Real):
        return float(value) if math.isfinite(value) else None
    return value


def _items(value):
    if isinstance(value, list):
        return value
    return value.get('measures', value.get('metrics', value.get('items', [])))


def measure_catalog(db, user):
    from .growth_measurements import catalog
    return _items(catalog(db, user))


def _safe_label(measure):
    return measure.get('label') or measure.get('name') or measure.get('id', 'Growth measure')


def select_measure(db, user, question):
    """An explicit vendor/item request never silently selects the custom index."""
    catalog = measure_catalog(db, user)
    text = question.casefold()
    item = re.search(r'\bq\s*0?(6|11|12)\b', text)
    external = bool(item or 'gallup' in text)
    if external:
        candidates = [m for m in catalog if m.get('family', m.get('classification')) == 'authorized_external']
        if item:
            number = item[1]
            pattern = re.compile(r'(?:q|item)[_\s-]*0?' + number + r'(?:\b|_)', re.I)
            candidates = [m for m in candidates if pattern.search(str(m.get('key', '')) + ' ' + _safe_label(m))]
    elif re.search(r'\b(application|transfer|applied|skill use)\b', text):
        candidates = [m for m in catalog if re.search(r'application|transfer|applied|skill.use',
                      str(m.get('key', '')) + ' ' + _safe_label(m), re.I)]
    elif (re.search(r'\b(?:employee(?:s[’\']?)? learning|skill(?:s)? (?:mastery|assessment|acquisition)|knowledge|learn(?:ed|ing)? new skills|skills? (?:have )?employees (?:have )?learned)\b', text)
          and not re.search(r'\blearning opportunit\w*\b', text)):
        candidates = [measure for measure in catalog if re.search(
            r'knowledge|learning[_\s-]*assess|skill[_\s-]*(?:assess|mastery|acqui)|learned[_\s-]*skill',
            str(measure.get('key', '')) + ' ' + _safe_label(measure), re.I)]
    elif re.search(r'\b(pulse|recent|monthly)\b', text):
        candidates = [m for m in catalog if m.get('id') != 'custom_growth_development' and
                      re.search(r'growth|development|opportunit', str(m.get('key', '')) + ' ' + _safe_label(m), re.I)]
    else:
        candidates = [m for m in catalog if m.get('id') == 'custom_growth_development']
    if len(candidates) == 1:
        return candidates[0], None
    if not candidates:
        return None, ('No approved authorized Q12 measure matches this question. Register the authorized item and publish its results in Growth & development.'
                      if external else 'No approved measure matches this question. Open Growth & development to review the registered measures and publish appropriate observations.')
    return None, 'More than one approved measure matches. Select the exact instrument and version in Growth & development before interpreting a result.'


def _signature(row, measure):
    return (row.get('definition_id', measure.get('definition_id')),
            row.get('definition_version', measure.get('definition_version', measure.get('version'))),
            row.get('instrument_id', measure.get('instrument_id')),
            row.get('scoring_version', measure.get('scoring_version')), row.get('unit', measure.get('unit')))


def _eligible(row):
    value, count = row.get('value'), row.get('valid_n')
    return (row.get('status') == 'released' and isinstance(value, (int, float)) and not isinstance(value, bool)
            and math.isfinite(value) and isinstance(count, (int, float)) and not isinstance(count, bool)
            and math.isfinite(count) and count >= MIN_CELL and count == int(count))


def _comparison(current, previous, cells):
    result = {'status': 'insufficient_history', 'basis': 'Difference between native means weighted by valid responses in each window.',
              'same_released_teams': False, 'common_team_count': 0, 'added_team_count': 0, 'removed_team_count': 0,
              'response_weights_changed': None, 'matched_team_change': None,
              'matched_team_basis': 'Within-team native changes for common released teams, using fixed previous-window valid-response weights.'}
    if not current or not previous:
        return None, result
    before = {row['team_id']: row for row in cells.get(previous['window_id'], []) if _eligible(row)}
    after = {row['team_id']: row for row in cells.get(current['window_id'], []) if _eligible(row)}
    common = set(before) & set(after)
    same = bool(common) and set(before) == set(after)
    result.update(common_team_count=len(common), added_team_count=len(set(after) - set(before)),
                  removed_team_count=len(set(before) - set(after)), same_released_teams=same,
                  previous_window_id=previous['window_id'], current_window_id=current['window_id'])
    if current['value'] is None or previous['value'] is None:
        result['status'] = 'incompatible_definition' if 'incompatible_definition' in (current['status'], previous['status']) else 'unavailable'
        return None, result
    if current['compatibility_key'] != previous['compatibility_key']:
        result['status'] = 'incompatible_definition'
        return None, result
    if previous.get('end_date') and current.get('start_date') and previous['end_date'] >= current['start_date']:
        result['status'] = 'overlapping_windows'
        return None, result
    if common:
        denominator = sum(before[team]['valid_n'] for team in common)
        result['matched_team_change'] = sum((after[team]['value'] - before[team]['value']) * before[team]['valid_n']
                                            for team in common) / denominator
    if not same:
        result['status'] = 'different_team_coverage'
        return None, result
    previous_n = sum(row['valid_n'] for row in before.values())
    current_n = sum(row['valid_n'] for row in after.values())
    result['response_weights_changed'] = any(not math.isclose(before[team]['valid_n'] / previous_n,
        after[team]['valid_n'] / current_n, abs_tol=1e-12) for team in common)
    result['status'] = 'comparable'
    return current['value'] - previous['value'], result


def growth_series(db, user, team_ids, period, measure_id='custom_growth_development', wave_ids=None):
    from .growth_measurements import period_cutoff, resolve_outcome
    # An explicitly empty report/assistant scope must never become the resolver's
    # "all authorized teams" default.
    team_ids = scope(db, user, list(team_ids or []))
    cutoff = period_cutoff(db, period)
    periods = list(db.scalars(select(Period.id).where(Period.id <= period).order_by(Period.ordinal)))
    kwargs = {'team_ids': team_ids, 'as_of_period': period}
    if wave_ids:
        kwargs['wave_ids'] = list(wave_ids)
    if measure_id == 'custom_growth_development':
        kwargs['periods'] = periods
    if team_ids:
        result = resolve_outcome(db, user, measure_id=measure_id, **kwargs)
    else:
        measure = next((item for item in measure_catalog(db, user) if item['id'] == measure_id), None)
        if not measure:
            raise HTTPException(404, 'This approved measurement definition is unavailable.')
        result = {'measure': measure, 'rows': [], 'limitations': ['No teams are selected.'], 'provenance_hash': None}
    measure = result.get('measure', result.get('metric', {}))
    groups = defaultdict(list)
    for row in result.get('rows', []):
        if row.get('team_id') not in team_ids or (row.get('end_date') and row['end_date'] > cutoff):
            continue
        window = row.get('wave_id') or row.get('period') or row.get('window_id')
        if window:
            groups[window].append(row)
    series = []
    for window, rows in groups.items():
        eligible = [row for row in rows if _eligible(row)]
        compatible = len({_signature(row, measure) for row in eligible}) <= 1
        n = sum(r['valid_n'] for r in eligible)
        value = sum(r['value'] * r['valid_n'] for r in eligible) / n if n and compatible else None
        ref = eligible[0] if eligible else rows[0]
        series.append({'window_id': window, 'period': ref.get('period') or ref.get('label') or window,
                       'start_date': ref.get('start_date'), 'end_date': ref.get('end_date'),
                       'value': value, 'unit': measure.get('unit', ref.get('unit', 'points')),
                       'valid_n': n if value is not None else None,
                       'released_teams': len(eligible) if compatible else 0,
                       'withheld_cells': len(rows) - len(eligible),
                       'released_team_ids': sorted(row['team_id'] for row in eligible) if compatible else [],
                       'status': 'released' if value is not None else 'incompatible_definition' if not compatible else 'unavailable',
                       'compatibility_key': list(_signature(ref, measure)) if compatible else None})
    series.sort(key=lambda row: (row.get('end_date') or row['period'], row['window_id']))
    current = series[-1] if series else None
    previous = series[-2] if len(series) > 1 else None
    change, comparison = _comparison(current, previous, groups)
    names = {t.id: t.name for t in db.scalars(select(Team).where(Team.org_id == user.org_id, Team.id.in_(team_ids)))}
    released_rows = []
    for row in (row for rows in groups.values() for row in rows):
        if not _eligible(row):
            continue
        released_rows.append({key: row.get(key) for key in ('team_id','period','wave_id','start_date','end_date','value',
                               'valid_n','unit','direction','definition_version','instrument_id','scoring_version','source_refs','source_id','source_hash')})
        released_rows[-1]['team'] = names.get(row['team_id'], 'Authorized team')
    synthetic = db.get(Organization, user.org_id).synthetic
    return finite_snapshot({'measure': measure, 'selected_period': period, 'selected_wave_ids':list(wave_ids or []), 'series': series,
                  'current': current, 'previous': previous, 'change': change, 'comparison': comparison, 'rows': released_rows,
                  'scope_team_ids': team_ids, 'provenance_hash': result.get('provenance_hash'),
                  'data_classification': 'synthetic' if synthetic else 'organizational',
                  'limitations': list(dict.fromkeys([*result.get('limitations', []),
                      'A custom growth measure is not a Gallup Q12 score.',
                      'Each wave reports valid responses, not unique people across repeated waves.',
                      'A headline change requires the same released teams, compatible definitions and nonoverlapping collection windows. Missing cells are never replaced by zero.',
                      'Different native item scales, units and versions are not pooled; normalized points are not a favorable-response percentage.',
                      'Changing participation or team composition can affect an aggregate change; inspect the released team cells.',
                      'Repeated survey recall periods may overlap even when their collection windows do not.',
                      'Observed changes do not establish causal impact.']))})


def report_snapshot(db, user, team_ids, period):
    """Freeze released native values and identities; old report snapshots stay intact."""
    measures = measure_catalog(db, user)
    results, unavailable = [], []
    for measure in measures:
        series = growth_series(db, user, team_ids, period, measure['id'])
        current = series.get('current')
        if not current or current.get('value') is None:
            unavailable.append({'measure_id': measure['id'], 'label': _safe_label(measure),
                'window_id': current.get('window_id') if current else None,
                'status': current.get('status') if current else 'unavailable',
                'withheld_cells': current.get('withheld_cells', 0) if current else 0,
                'reason': 'No compatible released native score for the latest authorized window at this cutoff.'})
            continue
        results.append({'measure': series['measure'], 'as_of_period': period,
                        'current': current, 'previous': series['previous'], 'change': series['change'], 'comparison': series['comparison'],
                        'source_rows': series['rows'], 'provenance_hash': series['provenance_hash'],
                        'limitations': series['limitations'], 'data_classification': series['data_classification']})
    payload = {'schema_version': 'growth-report-v1', 'as_of_period': period, 'measures': results, 'unavailable_measures': unavailable,
               'notice': 'Native growth outcomes, delivery, learning and application remain separate.'}
    payload['fingerprint'] = hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
    return payload
