"""Local tabular staging and release of privacy-screened team-quarter aggregates."""
import csv
from collections import defaultdict
from datetime import date, datetime
import hashlib
import io
import math
import re
import secrets
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import Field, ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import MIN_CELL
from .db import get_db
from .ingestion import DIM_COLS, spreadsheet_records
from .models import DatasetOnboarding, Department, Dimension, Instrument, Intervention, Observation, Organization, Period, Team, Unit, User, now
from .registry import REQUIRED_OBSERVATION_COUNTS
from .schemas import Strict
from .security import ANALYSTS, REVIEWERS, audit, current_user, require_role, scope

router = APIRouter(prefix='/api/v1/data/onboarding')
U = Annotated[User, Depends(current_user)]
D = Annotated[Session, Depends(get_db)]

FIELDS = {
    'respondent_id': ('Respondent identifier', 'respondent_id employee_id worker_id participant_id response_key'),
    'organization': ('Organization', 'organization org company employer'),
    'unit': ('Business unit', 'business_unit unit division business_area'),
    'department': ('Department', 'department dept function'),
    'team': ('Team', 'team team_id team_name workgroup squad'),
    'period': ('Reporting period', 'period quarter reporting_period survey_date response_date'),
    'instrument': ('Survey instrument', 'instrument instrument_id instrument_version'),
    'survey_question': ('Survey question', 'survey_question question question_id item item_code'),
    'engagement_dimension': ('Engagement dimension', 'engagement_dimension dimension driver topic'),
    'score': ('Survey score', 'score rating answer_value response_score'),
    'outcome_measure': ('Outcome measure label', 'outcome_measure outcome_name'),
    'feedback_comment': ('Feedback comment', 'feedback_comment comment verbatim open_text'),
    'attendance_measure': ('Attendance measure label', 'attendance_measure absence_measure'),
    'intervention': ('Intervention reference', 'intervention intervention_id pilot_id'),
    'headcount': ('Eligible headcount', 'headcount eligible_employees eligible_staff eligible'),
    'responses': ('Survey responses', 'responses respondent_count response_count completed_surveys'),
    'leavers': ('Voluntary departures', 'leavers voluntary_exits voluntary_departures'),
    'absence_days': ('Absence days', 'absence_days days_absent days_missed'),
    'scheduled_days': ('Scheduled workdays', 'scheduled_days scheduled_workdays days_scheduled'),
    'productivity': ('Productivity index', 'productivity productivity_index output_index'),
    'quality': ('Operational quality', 'quality quality_score operational_quality'),
    'customer_satisfaction': ('Customer satisfaction', 'customer_satisfaction csat'),
    'safety_incidents': ('Safety incidents', 'safety_incidents reported_incidents'),
    **{key: (label, key) for key, label in DIM_COLS.items()},
}
OUTCOMES = ('leavers', 'absence_days', 'scheduled_days', 'productivity', 'quality', 'customer_satisfaction', 'safety_incidents')
PRIVATE_HEADER = re.compile(r'^(?:name|first_name|last_name|full_name|employee_name|respondent_name|email|email_address|phone|phone_number|address|street_address|date_of_birth|dob|ssn|salary|postcode|zip_code)$')
DIRECT_CONTACT = re.compile(r'[^\s@]+@[^\s@]+\.[^\s@]+|\b\d{3}-\d{2}-\d{4}\b|\b\d{3}[- .]\d{3}[- .]\d{4}\b')
QUARTER = re.compile(r'20\d{2}-Q[1-4]')
ISO_DATE = re.compile(r'20\d{2}-\d{2}-\d{2}')


class Mapping(Strict):
    profile: Literal['aggregate', 'respondent_wide', 'respondent_long']
    columns: dict[str, str | None]
    period_format: Literal['quarter', 'iso_date'] = 'quarter'
    score_scale: Literal['0–100', '1–5'] = '0–100'
    instrument_id: str = Field(default='', max_length=100)
    identifier_type: Literal['none', 'anonymous', 'employee'] = 'none'
    team_aliases: dict[str, str] = Field(default_factory=dict, max_length=200)
    dimension_aliases: dict[str, str] = Field(default_factory=dict, max_length=100)
    synthetic_confirmed: bool = False
    confirmed: Literal[True]
    version: int = Field(ge=1)


class Approval(Strict):
    version: int = Field(ge=1)
    note: str = Field(min_length=12, max_length=2000)


def normalized(value):
    return re.sub(r'[^a-z0-9]+', '_', value.lower()).strip('_')


def parse_dataset(filename, content):
    extension = Path(filename).suffix.lower()
    if extension not in ('.csv', '.xlsx'):
        raise HTTPException(415, 'Choose a CSV file or a single-sheet Excel workbook (.xlsx).')
    if len(content) > 5_000_000:
        raise HTTPException(413, 'Files can be up to 5 MB.')
    try:
        if extension == '.csv':
            reader = csv.reader(io.StringIO(content.decode('utf-8-sig'), newline=''), strict=True)
            header = next(reader, [])
            records = ((reader.line_num, row) for row in reader)
        else:
            header, *worksheet = spreadsheet_records(content, 100) or [()]
            records = enumerate(worksheet, start=2)
        headers = [str(value).strip() if value is not None else '' for value in header]
        while extension == '.xlsx' and headers and not headers[-1]:
            headers.pop()
        if not 1 <= len(headers) <= 100 or any(
            not re.fullmatch(r'[\w][\w .()/+%&-]{0,99}', header) or DIRECT_CONTACT.search(header)
            for header in headers
        ):
            raise HTTPException(422, 'Use 1–100 descriptive column names without contact information or personal data.')
        if len(set(map(normalized, headers))) != len(headers):
            raise HTTPException(422, 'Column names must be unique.')
        rows = []
        for line, record in records:
            values = [cell_text(value) for value in record]
            if not any(values):
                continue
            if extension == '.xlsx':
                if any(values[len(headers):]):
                    raise HTTPException(422, 'Give each populated worksheet column a header.')
                values = values[:len(headers)] + [''] * max(0, len(headers) - len(values))
            if len(values) != len(headers):
                raise HTTPException(422, 'Each record must have the same number of fields as the header.')
            rows.append((line, dict(zip(headers, values))))
            if len(rows) > 20000:
                raise HTTPException(413, 'Files can contain up to 20,000 records.')
    except (UnicodeDecodeError, csv.Error):
        raise HTTPException(422, 'Choose a valid UTF-8 CSV file.') from None
    if not rows:
        raise HTTPException(422, 'The file needs at least one data record.')
    return headers, rows


def cell_text(value):
    if value is None:
        return ''
    if isinstance(value, datetime):
        return value.date().isoformat()
    return str(value).strip()


def describe_source(headers, rows):
    by_name = {normalized(header): header for header in headers}
    suggestions = {}
    for key, (_, aliases) in FIELDS.items():
        matches = [by_name[alias] for alias in aliases.split() if alias in by_name]
        suggestions[key] = matches[0] if len(matches) == 1 else None
    guesses = {key for key, value in suggestions.items() if value is not None}
    profile = ('aggregate' if 'respondent_id' not in guesses else
               'respondent_long' if {'engagement_dimension', 'score'} <= guesses else 'respondent_wide')
    return {
        'headers': headers, 'row_count': len(rows), 'suggestions': suggestions, 'suggested_profile': profile,
        'fields': [{'key': key, 'label': label} for key, (label, _) in FIELDS.items()],
        'private_columns': [header for header in headers if PRIVATE_HEADER.fullmatch(normalized(header))],
        'samples': [{'record': line, 'populated_fields': sum(bool(value) for value in row.values())} for line, row in rows[:3]],
    }


def scoped_batch(db, user, bid, edit=False):
    require_role(user, ANALYSTS if edit else ANALYSTS | REVIEWERS)
    batch = db.get(DatasetOnboarding, bid)
    if not batch or batch.org_id != user.org_id:
        raise HTTPException(404, 'Dataset batch not found.')
    if edit and batch.actor_id != user.id:
        raise HTTPException(403, 'The uploader confirms this mapping.')
    if batch.actor_id != user.id and (batch.status == 'uploaded' or batch.report['errors']):
        raise HTTPException(404, 'Dataset batch not found.')
    if batch.report:
        scope(db, user, batch.report.get('team_ids', []))
    return batch


def batch_view(batch, db):
    result = {key: getattr(batch, key) for key in (
        'id', 'filename', 'sha256', 'actor_id', 'status', 'version', 'source', 'mapping', 'report',
        'approver_id', 'review_note', 'created_at', 'imported_at',
    )}
    result['uploader'] = db.get(User, batch.actor_id).name
    result['approver'] = db.get(User, batch.approver_id).name if batch.approver_id else None
    return result


@router.get('')
def batches(user: U, db: D):
    require_role(user, ANALYSTS | REVIEWERS)
    allowed = set(scope(db, user))
    records = db.scalars(select(DatasetOnboarding).where(DatasetOnboarding.org_id == user.org_id)
                         .order_by(DatasetOnboarding.created_at.desc()).limit(100))
    return [{key: getattr(item, key) for key in ('id', 'filename', 'status', 'created_at', 'actor_id')}
            for item in records if (item.actor_id == user.id or (item.report and not item.report['errors']))
            and (not item.report or set(item.report['team_ids']) <= allowed)]


@router.get('/{bid}')
def get_batch(bid: str, user: U, db: D):
    return batch_view(scoped_batch(db, user, bid), db)


@router.post('')
def stage(user: U, db: D, file: UploadFile = File(...)):
    require_role(user, ANALYSTS)
    content = file.file.read(5_000_001)
    filename = Path((file.filename or 'dataset.csv').replace('\\', '/')).name
    headers, rows = parse_dataset(filename, content)
    safe_filename = 'dataset' + Path(filename).suffix.lower() if DIRECT_CONTACT.search(filename) or len(filename) > 200 else filename
    batch = DatasetOnboarding(org_id=user.org_id, actor_id=user.id, filename=safe_filename,
                              sha256=hashlib.sha256(content).hexdigest(), source=describe_source(headers, rows))
    db.add(batch)
    db.flush()
    audit(db, user, 'dataset_uploaded', batch.id, {'source_sha256': batch.sha256, 'records': len(rows)})
    db.commit()
    return batch_view(batch, db)


def mapping_errors(config, source):
    columns = config.columns
    if set(columns) != FIELDS.keys():
        return ['Confirm a source column or mark it as not provided for every mapping field.']
    mapped = [column for column in columns.values() if column is not None]
    errors = []
    if set(mapped) - set(source['headers']):
        errors.append('Every mapped column must exist in the staged file.')
    if len(mapped) != len(set(mapped)):
        errors.append('Use each source column for a single canonical field.')
    if set(mapped) & (set(source['private_columns']) - {columns['feedback_comment']}):
        errors.append('Exclude direct personal identifiers such as names and contact details.')
    required = {'team', 'period', 'headcount'}
    if config.profile == 'aggregate':
        required.add('responses')
        if columns['respondent_id'] or config.identifier_type != 'none':
            errors.append('Team aggregates use survey response counts. Leave the respondent identifier unassigned.')
    else:
        required.add('respondent_id')
        if config.identifier_type == 'none':
            errors.append('Confirm the type of respondent identifier.')
        if any(columns[key] for key in (*OUTCOMES, 'responses')):
            errors.append('Map operational outcomes and response counts in a team-aggregate file. Respondent files derive their response count from distinct identifiers.')
        if config.profile == 'respondent_long':
            required.update(('survey_question', 'engagement_dimension', 'score'))
            if any(columns[key] for key in DIM_COLS):
                errors.append('Long survey files use the dimension and score columns in place of wide dimension columns.')
        elif not any(columns[key] for key in DIM_COLS):
            errors.append('Map at least one engagement dimension score column.')
    if config.profile != 'respondent_long' and any(columns[key] for key in ('survey_question', 'engagement_dimension', 'score')):
        errors.append('Survey question, dimension label and score columns are used together in the respondent long format.')
    missing = [FIELDS[key][0] for key in sorted(required) if not columns[key]]
    if missing:
        errors.append('Missing required mappings for ' + ', '.join(missing) + '.')
    if not columns['instrument'] and not config.instrument_id:
        errors.append('Select a registered survey instrument or map its identifier.')
    if bool(columns['absence_days']) != bool(columns['scheduled_days']):
        errors.append('Attendance requires both absence days and scheduled workdays.')
    if set(config.dimension_aliases.values()) - DIM_COLS.keys():
        errors.append('Each dimension alias must target a canonical dimension.')
    return errors


def numeric(value, label, maximum, minimum=0, integer=False, optional=False):
    if value == '' and optional:
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        raise ValueError(f'{label} needs a number.') from None
    if not math.isfinite(number) or not minimum <= number <= maximum or (integer and number != int(number)):
        kind = 'whole number' if integer else 'number'
        raise ValueError(f'{label} needs a {kind} from {minimum} to {maximum}.')
    return int(number) if integer else number


def score(value, scale, optional=False):
    if scale == '1–5':
        number = numeric(value, 'Survey score', 5, 1, optional=optional)
        return None if number is None else (number - 1) * 25
    return numeric(value, 'Survey score', 100, optional=optional)


def reporting_period(value, period_format, periods):
    if period_format == 'iso_date' and ISO_DATE.fullmatch(value):
        try:
            parsed = date.fromisoformat(value)
        except ValueError:
            raise ValueError('Reporting date needs a valid YYYY-MM-DD date.') from None
        value = f'{parsed.year}-Q{(parsed.month - 1) // 3 + 1}'
    elif period_format != 'quarter' or not QUARTER.fullmatch(value):
        raise ValueError('Reporting period must match the confirmed date or quarter format.')
    if value not in periods:
        raise ValueError('Register this reporting quarter before importing.')
    return value


def lookup_by_id_or_name(records, value, label):
    if value in records:
        return records[value]
    matches = [item for item in records.values() if item.name.casefold() == value.casefold()]
    if len(matches) != 1:
        raise ValueError(f'{label} must resolve to one registered value in this organization.')
    return matches[0]


def validate_rows(db, user, config, raw):
    org = db.get(Organization, user.org_id)
    teams = {item.id: item for item in db.scalars(select(Team).where(Team.org_id == user.org_id))}
    departments = {item.id: item for item in db.scalars(select(Department).where(Department.org_id == user.org_id))}
    units = {item.id: item for item in db.scalars(select(Unit).where(Unit.org_id == user.org_id))}
    periods = set(db.scalars(select(Period.id)))
    instruments = {item.id: item for item in db.scalars(select(Instrument).where(
        Instrument.org_id == user.org_id, Instrument.active.is_(True)))}
    interventions = {item.id: item for item in db.scalars(select(Intervention).where(Intervention.org_id == user.org_id))}
    existing = set(db.execute(select(Observation.team_id, Observation.period).where(Observation.org_id == user.org_id)))
    allowed = set(scope(db, user))
    errors = []
    groups = {}
    respondent_teams = {}
    seen = set()
    question_dimensions = {}
    salt = secrets.token_bytes(32)
    dimensions = {normalized(label): key for key, label in DIM_COLS.items()}
    dimensions.update({normalized(label): key for label, key in config.dimension_aliases.items()})
    if any(team not in allowed for team in config.team_aliases.values()):
        return [], [{'record': None, 'message': 'Each source team alias must target an authorized registered team.'}], 0, 0, set()
    checked_teams = set(config.team_aliases.values())

    for line, row in raw:
        def value(field):
            column = config.columns[field]
            return row[column] if column else ''

        try:
            if config.columns['organization'] and value('organization').casefold() not in (org.id.casefold(), org.name.casefold()):
                raise ValueError('Organization must match the signed-in organization.')
            team_source = value('team')
            team = lookup_by_id_or_name(teams, config.team_aliases.get(team_source, team_source), 'Team')
            if team.id not in allowed:
                raise ValueError('Team is outside your authorized scope.')
            checked_teams.add(team.id)
            department = departments.get(team.department_id)
            unit = units.get(department.unit_id) if department else None
            if not department or not unit:
                raise ValueError('The team needs a registered department and business unit.')
            for key, target in (('department', department), ('unit', unit)):
                if config.columns[key] and value(key).casefold() not in (target.id.casefold(), target.name.casefold()):
                    raise ValueError(f'{FIELDS[key][0]} must match the team hierarchy.')
            period = reporting_period(value('period'), config.period_format, periods)
            if (team.id, period) in existing:
                raise ValueError('This team and quarter already exist. Publication is append-only.')
            instrument = lookup_by_id_or_name(instruments, value('instrument') if config.columns['instrument'] else config.instrument_id,
                                              'Active survey instrument')
            intervention_id = value('intervention')
            if intervention_id and (intervention_id not in interventions or interventions[intervention_id].team_id != team.id):
                raise ValueError('Intervention reference must belong to the registered team.')
            headcount = numeric(value('headcount'), 'Eligible headcount', 100000, 1, integer=True)
            key = (team.id, period)
            group = groups.get(key)
            if group and (headcount != group['headcount'] or instrument.id != group['instrument_id']):
                raise ValueError('Rows for a team and quarter must agree on headcount and survey instrument.')
            if config.profile == 'aggregate':
                if group:
                    raise ValueError('Duplicate team-quarter record.')
                responses = numeric(value('responses'), 'Survey responses', headcount, integer=True)
                if responses == 0 and any(value(field) for field in DIM_COLS):
                    raise ValueError('Survey scores need reported survey responses.')
                outcomes = {}
                for field in OUTCOMES:
                    limit = headcount if field == 'leavers' else 100 if field in ('quality', 'customer_satisfaction') else 1e9
                    outcomes[field] = numeric(value(field), FIELDS[field][0], limit,
                                              integer=field in ('leavers', 'safety_incidents'), optional=True)
                absence, scheduled = outcomes['absence_days'], outcomes['scheduled_days']
                if (absence is None) != (scheduled is None) or (scheduled is not None and (scheduled <= 0 or absence > scheduled)):
                    raise ValueError('Attendance needs positive scheduled workdays and absence days within that total.')
                scores = {field: score(value(field), config.score_scale, optional=True) for field in DIM_COLS}
                groups[key] = {'team_id': team.id, 'department_id': department.id, 'unit_id': unit.id, 'period': period, 'instrument_id': instrument.id, 'headcount': headcount,
                               'responses': responses, 'outcomes': outcomes, 'scores': scores, 'respondents': {}}
                continue

            identifier = value('respondent_id')
            if not 1 <= len(identifier) <= 100 or DIRECT_CONTACT.search(identifier) or not re.fullmatch(r'[\w.:-]+', identifier):
                raise ValueError('Use a respondent code without names, spaces or contact details.')
            token = hashlib.blake2b(identifier.encode(), key=salt, digest_size=16).digest()
            if (period, token) in respondent_teams and respondent_teams[(period, token)] != team.id:
                raise ValueError('A respondent code cannot occur in two teams in the same quarter.')
            if config.profile == 'respondent_long':
                field = dimensions.get(normalized(value('engagement_dimension')))
                question = normalized(value('survey_question'))
                if not field or not question:
                    raise ValueError('Provide a question and a recognized engagement dimension or add a dimension alias.')
                question_key = (instrument.id, question)
                if question_key in question_dimensions and question_dimensions[question_key] != field:
                    raise ValueError('A survey question must map to one dimension per instrument.')
                values = {field: score(value('score'), config.score_scale)}
            else:
                question = ''
                values = {field: score(value(field), config.score_scale, optional=True) for field in DIM_COLS}
                if all(number is None for number in values.values()):
                    raise ValueError('A respondent row needs at least one mapped survey score.')
            if (key, token, question) in seen:
                raise ValueError('Duplicate respondent record or repeated response to the same question.')
            seen.add((key, token, question))
            respondent_teams[(period, token)] = team.id
            if question:
                question_dimensions[(instrument.id, question)] = field
            group = groups.setdefault(key, {'team_id': team.id, 'department_id': department.id, 'unit_id': unit.id, 'period': period, 'instrument_id': instrument.id,
                                            'headcount': headcount, 'respondents': {}})
            person = group['respondents'].setdefault(token, defaultdict(list))
            for field, number in values.items():
                if number is not None:
                    person[field].append(number)
        except ValueError as exc:
            errors.append({'record': line, 'message': str(exc)})

    released = []
    protected_group_count = protected_dimension_count = 0
    for group in groups.values():
        people = group['respondents']
        responses = group['responses'] if config.profile == 'aggregate' else len(people)
        if responses > group['headcount']:
            errors.append({'record': None, 'message': 'Distinct respondents exceed the eligible headcount in a team-quarter.'})
            continue
        if min(responses, group['headcount']) < MIN_CELL:
            protected_group_count += 1
            continue
        measures, counts = {}, {}
        for field in DIM_COLS:
            if config.profile == 'aggregate':
                if group['scores'][field] is not None:
                    measures[field], counts[field] = group['scores'][field], responses
            else:
                means = [sum(person[field]) / len(person[field]) for person in people.values() if person.get(field)]
                if len(means) >= MIN_CELL:
                    measures[field], counts[field] = sum(means) / len(means), len(means)
                elif means:
                    protected_dimension_count += 1
        released.append({
            **{key: group[key] for key in ('team_id', 'department_id', 'unit_id', 'period', 'instrument_id', 'headcount')},
            **group.get('outcomes', dict.fromkeys(OUTCOMES)),
            'responses': responses, 'dimensions': measures, 'dimension_counts': counts,
            'engagement': sum(measures.values()) / len(measures) if len(measures) >= 8 else None,
        })
    return released, errors, protected_group_count, protected_dimension_count, checked_teams


def dataset_questions(rows):
    answers = []

    def add(key, question, available, requirements):
        answers.append({'key': key, 'question': question, 'available': bool(available),
                        'requirements': '' if available else requirements})

    engagement = [row for row in rows if row['engagement'] is not None]
    by_team, by_period = defaultdict(set), defaultdict(set)
    for row in engagement:
        by_team[row['team_id'], row['instrument_id']].add(row['period'])
        by_period[row['period'], row['instrument_id']].add(row['team_id'])
    add('engagement', 'What is our engagement index?', engagement, 'Provide scores for at least eight eligible engagement dimensions.')
    add('engagement_trend', 'How has engagement changed?', any(len(periods) >= 2 for periods in by_team.values()),
        'Provide released engagement scores for the same team and instrument in two reporting quarters.')
    add('engagement_comparison', 'How do teams compare on engagement?', any(len(teams) >= 2 for teams in by_period.values()),
        'Provide released engagement scores for two or more teams using the same instrument in the same quarter.')
    add('dimensions', 'Which engagement dimensions are strongest or weakest?', any(len(row['dimensions']) >= 2 for row in rows),
        'Provide two or more eligible dimension scores with sufficient contributor coverage.')
    add('participation', 'How many eligible staff participated?', rows, 'Provide eligible headcount and response coverage for a releasable team.')
    metrics = (
        ('absenteeism', 'absence_days', 'absence days and scheduled workdays'),
        ('voluntary turnover', 'leavers', 'voluntary departure counts and eligible headcount'),
        ('productivity', 'productivity', 'a comparable standardized productivity index'),
        ('operational quality', 'quality', 'an operational quality score on a 0–100 scale'),
        ('customer satisfaction', 'customer_satisfaction', 'a customer satisfaction score on a 0–100 scale'),
        ('safety incidents', 'safety_incidents', 'recorded safety incident counts'),
    )
    for label, field, fields in metrics:
        observed = [row for row in rows if row[field] is not None]
        add(field, f'What was the recorded level of {label}?', observed, f'Provide {fields} in a team-aggregate file.')
        if field == 'safety_incidents':
            continue
        pairs = defaultdict(list)
        for row in observed:
            value = (row[field] / row['scheduled_days'] if field == 'absence_days' else
                     row[field] / row['headcount'] if field == 'leavers' else row[field])
            for dimension, score_value in row['dimensions'].items():
                pairs[row['instrument_id'], dimension].append((row['team_id'], score_value, value))
        ready = len({row['instrument_id'] for row in rows}) == 1 and any(
            len(values) >= 12 and len({team for team, _, _ in values}) >= 3
            and len({score_value for _, score_value, _ in values}) >= 2
            and len({value for _, _, value in values}) >= 2 for values in pairs.values()
        )
        add('association:'+field, f'Is engagement associated with {label}?', ready,
            f'Provide {fields} and a varying dimension score in at least 12 matched team-quarters across three teams using one instrument. Both measures must vary.')
    add('feedback', 'What themes appear in employee feedback?', False,
        'Provide independently reviewed aggregate theme counts with denominators through the feedback workflow.')
    add('evaluation', 'Did an intervention achieve its intended result?', False,
        'Register an approved intervention with execution dates and a success metric. Provide eligible baseline and follow-up observations and a defensible comparison.')
    return answers


@router.post('/{bid}/validate')
def validate(bid: str, user: U, db: D, mapping: Annotated[str, Form()], file: UploadFile = File(...)):
    batch = scoped_batch(db, user, bid, edit=True)
    if batch.status == 'published':
        raise HTTPException(409, 'Published batches are read-only.')
    try:
        config = Mapping.model_validate_json(mapping)
    except ValidationError:
        raise HTTPException(422, 'Confirm the mapping and supply valid format and scale choices.') from None
    if config.version != batch.version:
        raise HTTPException(409, 'The batch changed. Reopen it before validating.')
    content = file.file.read(5_000_001)
    if hashlib.sha256(content).hexdigest() != batch.sha256:
        raise HTTPException(422, 'Select the original file for this batch, or stage a new batch.')
    _, raw = parse_dataset(batch.filename, content)
    problems = mapping_errors(config, batch.source)
    if db.get(Organization, user.org_id).synthetic and not config.synthetic_confirmed:
        problems.append('Confirm that this demonstration workspace receives only fictional data.')
    errors = [{'record': None, 'message': message} for message in problems]
    if any(not key.strip() or len(key) > 100 or DIRECT_CONTACT.search(key) or '\n' in key
           for aliases in (config.team_aliases, config.dimension_aliases) for key in aliases):
        errors.append({'record': None, 'message': 'Aliases must be short labels without personal information.'})
    if errors:
        raise HTTPException(422, ' '.join(error['message'] for error in errors))
    rows, errors, protected_groups, protected_dimensions, checked_teams = validate_rows(db, user, config, raw)
    if not errors and not rows:
        errors.append({'record': None, 'message': f'No team-quarter meets the minimum of {MIN_CELL} eligible staff and responses.'})
    team_ids = sorted(checked_teams)
    names = dict(db.execute(select(Team.id, Team.name).where(Team.id.in_(team_ids))).all()) if team_ids else {}
    report = {
        'errors': errors[:100], 'error_count': len(errors), 'team_ids': team_ids,
        'minimum_group_size': MIN_CELL, 'protected_groups': protected_groups, 'protected_dimensions': protected_dimensions,
        'released_rows': len(rows), 'questions': dataset_questions(rows if not errors else []),
        'samples': [{
            'team': names[row['team_id']], 'period': row['period'], 'responses': row['responses'],
            'headcount': row['headcount'], 'engagement': row['engagement'],
            'measures': {**{key: row[key] for key in OUTCOMES if row[key] is not None},
                         **{key: round(value, 2) for key, value in row['dimensions'].items()}},
        } for row in rows[:3]],
        'missing_metrics': {key: sum(row[key] is None for row in rows) for key in ('engagement', *OUTCOMES)},
    }
    status = 'needs_changes' if errors else 'validated'
    saved_mapping = config.model_dump(exclude={'version'})
    updated = db.execute(update(DatasetOnboarding).where(
        DatasetOnboarding.id == bid, DatasetOnboarding.version == config.version, DatasetOnboarding.status != 'published'
    ).values(version=config.version + 1, status=status, mapping=saved_mapping, report=report,
             aggregates=rows if not errors else []))
    if not updated.rowcount:
        raise HTTPException(409, 'The batch changed. Reopen it before validating.')
    audit(db, user, 'dataset_validated', bid, {'status': status, 'issues': len(errors), 'released_rows': len(rows)})
    db.commit()
    return batch_view(batch, db)


@router.post('/{bid}/approve')
def approve(bid: str, decision: Approval, user: U, db: D):
    require_role(user, REVIEWERS)
    batch = scoped_batch(db, user, bid)
    if batch.actor_id == user.id:
        raise HTTPException(403, 'An independent reviewer must approve this dataset.')
    if batch.status != 'validated' or decision.version != batch.version:
        raise HTTPException(409, 'Review the latest validated batch before approving.')
    note = decision.note.strip()
    if len(note) < 12 or DIRECT_CONTACT.search(note):
        raise HTTPException(422, 'Record a review rationale without personal information.')
    if not batch.aggregates:
        raise HTTPException(409, 'There are no releasable records to publish.')
    uploader = db.get(User, batch.actor_id)
    if not uploader or not uploader.active or not set(batch.report['team_ids']) <= set(scope(db, uploader)):
        raise HTTPException(409, 'The uploader no longer has access to this scope.')
    instruments = set(db.scalars(select(Instrument.id).where(Instrument.org_id == user.org_id, Instrument.active.is_(True))))
    if not {row['instrument_id'] for row in batch.aggregates} <= instruments:
        raise HTTPException(409, 'A survey instrument changed after validation. Validate this batch again.')
    current_hierarchy = set(db.execute(select(Team.id, Department.id, Unit.id).join(
        Department, Team.department_id == Department.id).join(Unit, Department.unit_id == Unit.id
    ).where(Team.org_id == user.org_id, Department.org_id == user.org_id, Unit.org_id == user.org_id,
            Team.id.in_(batch.report['team_ids']))))
    if not {(row['team_id'], row['department_id'], row['unit_id']) for row in batch.aggregates} <= current_hierarchy:
        raise HTTPException(409, 'The team hierarchy changed after validation. Validate this batch again.')
    org = db.get(Organization, user.org_id)
    released = batch.aggregates
    try:
        updated = db.execute(update(DatasetOnboarding).where(
            DatasetOnboarding.id == bid, DatasetOnboarding.version == decision.version,
            DatasetOnboarding.status == 'validated'
        ).values(status='published', version=decision.version + 1, approver_id=user.id,
                 imported_at=now(), review_note=note, aggregates=[]))
        if not updated.rowcount:
            raise HTTPException(409, 'The batch was already changed or published.')
        for row in released:
            observation = Observation(
                org_id=user.org_id, team_id=row['team_id'], period=row['period'], instrument_id=row['instrument_id'],
                headcount=row['headcount'], responses=row['responses'], engagement=row['engagement'],
                **{key: (row[key] if row[key] is not None else 0) if key in REQUIRED_OBSERVATION_COUNTS else row[key] for key in OUTCOMES},
                tenure_counts={}, context={'onboarding_id': batch.id, 'data_classification': 'synthetic' if org.synthetic else 'real',
                    'unavailable_fields': [key for key in REQUIRED_OBSERVATION_COUNTS if row[key] is None]},
                quality_status='approved aggregate', source=f'onboarding:{batch.id}:{batch.sha256}',
            )
            db.add(observation)
            db.flush()
            db.add_all(Dimension(org_id=user.org_id, observation_id=observation.id, name=DIM_COLS[key],
                                 score=value, n=row['dimension_counts'][key]) for key, value in row['dimensions'].items())
        audit(db, user, 'dataset_published', bid, {'source_sha256': batch.sha256, 'released_rows': batch.report['released_rows']})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'A team-quarter already exists or a registered reference changed. No records were imported.') from None
    return batch_view(batch, db)
