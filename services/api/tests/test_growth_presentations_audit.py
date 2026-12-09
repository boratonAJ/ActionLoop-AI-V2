"""Cross-surface growth presentation safeguards, using published source records."""
import json

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.growth_presentations import growth_series, report_snapshot, select_measure
from app.models import Dimension, Instrument, Observation, User
from test_growth_measurements import workspace, prepared, aggregate, stage, publish, load, ROOT


def legacy_cell(db, team, period, value, n, instrument_id=None):
    observation = db.scalar(select(Observation).where(Observation.team_id == team, Observation.period == period))
    dimension = db.scalar(select(Dimension).where(Dimension.observation_id == observation.id, Dimension.name == 'Growth and Development'))
    observation.headcount = max(50, n + 10)
    observation.responses = max(30, n)
    dimension.score, dimension.n = value, n
    if instrument_id:
        observation.instrument_id = instrument_id


def test_changed_team_coverage_never_becomes_a_headline_growth_change(workspace):
    _, sessions = workspace
    teams = ['org_demo_t000', 'org_demo_t001']
    with sessions() as db:
        for period in ('2026-Q2', '2026-Q3'):
            legacy_cell(db, teams[0], period, 20, 10)
            legacy_cell(db, teams[1], period, 80, 10 if period == '2026-Q2' else 9)
        db.commit()
        result = growth_series(db, db.get(User, 'usr_analyst'), teams, '2026-Q3')
    assert result['previous']['value'] == 50 and result['current']['value'] == 20
    assert result['change'] is None
    assert result['comparison']['status'] == 'different_team_coverage'
    assert result['comparison']['common_team_count'] == 1 and result['comparison']['removed_team_count'] == 1
    assert result['comparison']['matched_team_change'] == 0
    assert not any(row['team_id'] == teams[1] and row['period'] == '2026-Q3' for row in result['rows'])


def test_response_weight_shift_is_disclosed_separately_from_within_team_change(workspace):
    _, sessions = workspace
    teams = ['org_demo_t000', 'org_demo_t001']
    with sessions() as db:
        legacy_cell(db, teams[0], '2026-Q2', 20, 10)
        legacy_cell(db, teams[1], '2026-Q2', 80, 20)
        legacy_cell(db, teams[0], '2026-Q3', 20, 20)
        legacy_cell(db, teams[1], '2026-Q3', 80, 10)
        db.commit()
        result = growth_series(db, db.get(User, 'usr_analyst'), teams, '2026-Q3')
    assert result['previous']['value'] == 60 and result['current']['value'] == 40
    assert result['change'] == -20
    assert result['comparison']['response_weights_changed'] is True
    assert result['comparison']['matched_team_change'] == 0
    assert 'valid responses' in result['comparison']['basis']


@pytest.mark.parametrize('mixed_current', [True, False])
def test_instrument_changes_are_never_pooled_or_compared(workspace, mixed_current):
    _, sessions = workspace
    teams = ['org_demo_t000', 'org_demo_t001']
    with sessions() as db:
        db.add(Instrument(id='audit_incompatible_instrument', org_id='org_demo', name='Changed custom question wording', version='2.0',
            scale='0–100', dimensions=['Growth and Development']))
        db.flush()
        for team in teams:
            legacy_cell(db, team, '2026-Q2', 40, 20)
            legacy_cell(db, team, '2026-Q3', 60, 20,
                instrument_id=None if mixed_current and team == teams[0] else 'audit_incompatible_instrument')
        db.commit()
        result = growth_series(db, db.get(User, 'usr_analyst'), teams, '2026-Q3')
    assert result['change'] is None and result['comparison']['status'] == 'incompatible_definition'
    if mixed_current:
        assert result['current']['value'] is None
    else:
        assert result['current']['value'] == 60 and result['previous']['value'] == 40


def test_explicit_empty_scope_never_expands_and_unauthorized_team_is_rejected(workspace):
    _, sessions = workspace
    with sessions() as db:
        analyst = db.get(User, 'usr_analyst')
        empty = growth_series(db, analyst, [], '2026-Q3')
        assert empty['rows'] == [] and empty['series'] == [] and empty['current'] is None and empty['scope_team_ids'] == []
        with pytest.raises(HTTPException) as error:
            growth_series(db, db.get(User, 'usr_care'), ['org_demo_t000'], '2026-Q3')
        assert error.value.status_code == 403


def test_future_waves_cannot_enter_prior_report_and_native_precision_is_preserved(workspace):
    users, sessions = workspace
    definition, wave = prepared(users)
    precise = 3.123456789012
    publish(users, stage(users, definition, wave, [aggregate(value=precise)]))
    future = load(users['analyst'].post(ROOT + '/waves', json={'definition_id': definition['id'], 'label': 'Later custom measurement',
        'start_date': '2026-10-01', 'end_date': '2026-10-28', 'reporting_period': '2026-Q4'}))
    publish(users, stage(users, definition, future, [aggregate(value=4.9)]))
    with sessions() as db:
        user = db.get(User, 'usr_analyst')
        result = growth_series(db, user, ['org_demo_t000'], '2026-Q1', definition['id'] + '::opportunity')
        report = report_snapshot(db, user, ['org_demo_t000'], '2026-Q1')
    assert len(result['series']) == 1 and result['current']['value'] == precise
    assert result['rows'][0]['value'] == precise and result['rows'][0]['value'] != (precise - 1) * 25
    entry = next(row for row in report['measures'] if row['measure']['id'] == definition['id'] + '::opportunity')
    assert entry['source_rows'][0]['value'] == precise
    assert future['id'] not in json.dumps(entry)


def test_overlapping_collection_windows_withhold_previous_window_change(workspace):
    users, sessions = workspace
    definition, first = prepared(users)
    publish(users, stage(users, definition, first, [aggregate(value=2)]))
    second = load(users['analyst'].post(ROOT + '/waves', json={'definition_id': definition['id'], 'label': 'Overlapping collection window',
        'start_date': '2026-01-15', 'end_date': '2026-02-12', 'reporting_period': '2026-Q1'}))
    publish(users, stage(users, definition, second, [aggregate(value=4)]))
    with sessions() as db:
        result = growth_series(db, db.get(User, 'usr_analyst'), ['org_demo_t000'], '2026-Q1', definition['id'] + '::opportunity')
    assert result['current']['value'] == 4 and result['previous']['value'] == 2
    assert result['change'] is None and result['comparison']['status'] == 'overlapping_windows'


def test_latest_protected_growth_is_explicitly_unavailable_in_new_snapshot(workspace):
    _, sessions = workspace
    with sessions() as db:
        legacy_cell(db, 'org_demo_t000', '2026-Q2', 60, 20)
        legacy_cell(db, 'org_demo_t000', '2026-Q3', 95.1234567, 9)
        db.commit()
        snapshot = report_snapshot(db, db.get(User, 'usr_analyst'), ['org_demo_t000'], '2026-Q3')
    assert not any(row['measure']['id'] == 'custom_growth_development' for row in snapshot['measures'])
    missing = next(row for row in snapshot['unavailable_measures'] if row['measure_id'] == 'custom_growth_development')
    assert missing['status'] == 'unavailable' and missing['withheld_cells'] == 1
    assert '95.1234567' not in json.dumps(snapshot)


def test_employee_learning_never_silently_becomes_growth_perception_or_lessons(workspace):
    _, sessions = workspace
    with sessions() as db:
        user = db.get(User, 'usr_analyst')
        for question in ('Has employee learning improved?', 'What skills have employees learned?', 'Show knowledge assessment results.'):
            selected, reason = select_measure(db, user, question)
            assert selected is None and 'No approved measure' in reason
