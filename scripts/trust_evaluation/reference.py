"""Independent calculations from observed rows. This module imports no application code."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from decimal import Decimal
import json
from pathlib import Path
import sqlite3

def decimal(value):
    return Decimal(str(value))

MIN_GROUP = 10
OUTCOMES = {'productivity', 'quality', 'customer_satisfaction'}


def average(values):
    return sum(values, Decimal(0)) / len(values) if values else None


def ratio(pairs, scale=1):
    pairs = [(decimal(numerator), decimal(denominator)) for numerator, denominator in pairs if denominator > 0]
    return scale * sum(numerator for numerator, _ in pairs) / sum(denominator for _, denominator in pairs) if pairs else None


def ranks(values):
    ordered = sorted(values)
    positions = defaultdict(list)
    for index, value in enumerate(ordered, start=1):
        positions[value].append(Decimal(index))
    return [average(positions[value]) for value in values]


def correlation(left, right):
    means = average(left), average(right)
    pairs = [(x - means[0], y - means[1]) for x, y in zip(left, right)]
    covariance = sum(x * y for x, y in pairs)
    spread = (sum(x*x for x, _ in pairs) * sum(y*y for _, y in pairs)).sqrt()
    return covariance / spread


def eligible(row):
    return row['responses'] >= MIN_GROUP and row['headcount'] >= MIN_GROUP


def value_for(row, metric):
    unavailable = json.loads(row['context']).get('unavailable_fields', ())
    if metric == 'participation':
        return 100 * decimal(row['responses']) / decimal(row['headcount'])
    if metric == 'turnover_rate':
        return None if 'leavers' in unavailable else 100 * decimal(row['leavers']) / decimal(row['headcount'])
    if metric == 'absence_rate':
        if {'absence_days', 'scheduled_days'}.intersection(unavailable) or row['scheduled_days'] <= 0:
            return None
        return 100 * decimal(row['absence_days']) / decimal(row['scheduled_days'])
    return None if metric in unavailable or row[metric] is None else decimal(row[metric])


def independently_aggregate(rows, metric):
    available = [(row, value_for(row, metric)) for row in rows if eligible(row)]
    measured = [(row, value) for row, value in available if value is not None]
    if metric == 'engagement' and len({row['instrument_id'] for row, _ in available}) > 1:
        return None
    if not measured:
        return None
    if metric == 'safety_incidents':
        return sum(value for _, value in measured)
    weights = 'responses' if metric == 'engagement' else 'scheduled_days' if metric == 'absence_rate' else 'headcount'
    return ratio([(value * decimal(row[weights]), row[weights]) for row, value in measured])


class Reference:
    def __init__(self, file: Path):
        with closing(sqlite3.connect(file.as_uri() + '?mode=ro', uri=True)) as database:
            database.row_factory = sqlite3.Row
            self.rows = [dict(row) for row in database.execute(
                'SELECT o.*, t.name AS team_name, t.department_id, d.unit_id FROM observations o '
                'JOIN teams t ON t.id = o.team_id JOIN departments d ON d.id = t.department_id')]
            self.dimensions = [dict(row) for row in database.execute('SELECT * FROM dimensions')]
            self.themes = [dict(row) for row in database.execute('SELECT * FROM themes')]
            self.periods = dict(database.execute('SELECT id, ordinal FROM periods'))
            self.users = {row['id'].removeprefix('usr_'): (row['org_id'], json.loads(row['team_ids']))
                          for row in database.execute('SELECT id, org_id, team_ids FROM users')}
            self.roles = dict(database.execute('SELECT id, role FROM users'))
            self.documents = {row['id']: dict(row) for row in database.execute('SELECT * FROM documents')}
            self.interventions = {row['id']: dict(row) for row in database.execute('SELECT * FROM interventions')}
            self.teams = {row['id']: dict(row) for row in database.execute(
                'SELECT t.*, d.unit_id FROM teams t JOIN departments d ON t.department_id = d.id')}

    def team_ids(self, role, scope):
        org, assigned = self.users[role]
        return {key for key, team in self.teams.items() if team['org_id'] == org
                and (not assigned or key in assigned)
                and (not scope.get('team_ids') or key in scope['team_ids'])
                and (not scope.get('department_id') or team['department_id'] == scope['department_id'])
                and (not scope.get('unit_id') or team['unit_id'] == scope['unit_id'])}

    def observed(self, role, scope, through=False):
        ids = self.team_ids(role, scope)
        period = scope['period']
        return [row for row in self.rows if row['team_id'] in ids
                and (row['period'] <= period if through else row['period'] == period)]

    def baseline(self, period):
        ordinal = self.periods[period] - 1
        return next((key for key, value in self.periods.items() if value == ordinal), None)

    def metric(self, role, scope, key, baseline=None, by_team=False, ranked_change=False):
        current = self.observed(role, scope)
        baseline = baseline or self.baseline(scope['period'])
        previous = self.observed(role, {**scope, 'period': baseline})
        value = independently_aggregate(current, key)
        prior = independently_aggregate(previous, key)
        compatible = key != 'engagement' or len({row['instrument_id'] for row in current+previous if eligible(row)}) == 1
        change = value-prior if value is not None and prior is not None and compatible else None
        result = {'value': value, 'comparison': prior, 'change': change, 'comparison_period': baseline}
        for name, rows in (('coverage', current), ('baseline_coverage', previous)):
            released = [row for row in rows if eligible(row)]
            available = sum(value_for(row, key) is not None for row in released)
            result[name] = {'eligible': available, 'missing': len(released)-available, 'protected': len(rows)-len(released)}
        if by_team:
            values = {row['team_id']: independently_aggregate([row], key) for row in current}
            team_values = {team: number for team, number in values.items() if number is not None}
            if key == 'engagement' and len({row['instrument_id'] for row in current if row['team_id'] in team_values}) > 1:
                team_values = {}
            if ranked_change:
                old = {row['team_id']: (independently_aggregate([row], key), row['instrument_id']) for row in previous}
                team_values = {row['team_id']: (team_values[row['team_id']], team_values[row['team_id']]-old[row['team_id']][0])
                               for row in current if row['team_id'] in team_values and row['team_id'] in old
                               and old[row['team_id']][0] is not None
                               and (key != 'engagement' or old[row['team_id']][1] == row['instrument_id'])}
            result['team_values'] = team_values
        return result

    def association(self, role, scope, outcome, lag):
        rows = [row for row in self.observed(role, scope, through=True) if eligible(row)]
        if len({row['instrument_id'] for row in rows}) != 1:
            return {}
        observed = {row['id']: row for row in rows}
        results = {(row['team_id'], self.periods[row['period']]): value_for(row, outcome) for row in rows}
        paired = defaultdict(list)
        for dimension in self.dimensions:
            row = observed.get(dimension['observation_id'])
            if row is None or dimension['n'] < MIN_GROUP or dimension['score'] is None:
                continue
            outcome_value = results.get((row['team_id'], self.periods[row['period']] + lag))
            if outcome_value is not None:
                paired[dimension['name']].append((row['team_id'], decimal(dimension['score']), outcome_value))
        output = {}
        for name, group in paired.items():
            teams, left, right = zip(*group)
            if len(group) < 12 or len(set(teams)) < 3 or len(set(left)) < 2 or len(set(right)) < 2:
                continue
            output[name] = {'pearson': correlation(left, right), 'spearman': correlation(ranks(left), ranks(right)),
                            'n': len(group), 'teams': len(set(teams))}
        return output

    def feedback(self, role, scope):
        observed = {row['id'] for row in self.observed(role, scope) if eligible(row)}
        groups = defaultdict(list)
        for row in self.themes:
            if row['observation_id'] in observed and row['denominator'] >= 10 and not (
                    0 < row['mentions'] < 10 or 0 < row['denominator'] - row['mentions'] < 10):
                groups[row['theme']].append(row)
        return {key: {'mentions': sum(row['mentions'] for row in rows),
                      'denominator': sum(row['denominator'] for row in rows),
                      'prevalence': ratio([(row['mentions'], row['denominator']) for row in rows], 100)}
                for key, rows in groups.items()}

    def evaluation(self, intervention_id):
        intervention = self.interventions[intervention_id]
        plan = json.loads(intervention['evaluation_plan'])
        outcome, treated = plan['outcome'], intervention['team_id']
        controls = plan['comparison_team_ids']
        assert plan['method'] == 'difference_in_differences' and len(controls) == 1
        results = {(row['team_id'], row['period']): value_for(row, outcome)
                   for row in self.rows if eligible(row)}
        pre, post = plan['baseline_periods'], plan['followup_periods']
        t0, t1, c0, c1 = (average([results[(team, period)] for period in window])
                          for team in [treated, controls[0]] for window in [pre, post])
        return {'treated_baseline': t0, 'treated_followup': t1, 'comparison_baseline': c0,
                'comparison_followup': c1, 'observed_change': t1-t0, 'estimated_incremental_effect': (t1-t0)-(c1-c0),
                'comparison_team_ids': controls, 'validated_attributable_impact': False}
