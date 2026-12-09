"""Governed native-scale measurement, fixed-cell release, and immutable lineage.

Respondent records exist only while a request is validated. Published storage
contains item/composite team aggregates, never respondent identifiers or answers.
"""
from __future__ import annotations

import calendar
import csv
from datetime import date
import hashlib
import io
import json
import math
from pathlib import Path
import secrets

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from .config import MIN_CELL
from .models import Dimension, Evidence, Instrument, Observation, Organization, Period, User, now
from .growth_models import GrowthDefinition, GrowthImport, GrowthReading, GrowthWave
from .growth_schemas import AggregateRow, DefinitionIn, ImportIn, RespondentRow
from .ingestion import spreadsheet_records
from .security import ANALYSTS, REVIEWERS, audit, entity, require_role, scope


SCORER_VERSION = 'native-item-respondent-composite-v1'
LEGACY_ID = 'custom_growth_development'
NOTICE = 'Custom measurements are not Gallup Q12 scores or validated evidence of causal improvement. External measures retain their supplied definitions; internal approval does not certify vendor authorization or validity.'


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, default=str).encode()).hexdigest()


def definition_view(row):
    return {key: getattr(row, key) for key in ('id', 'instrument_key', 'label', 'version', 'family', 'description',
            'source_reference', 'authorization_note', 'definition_hash', 'state', 'author_id', 'reviewer_id',
            'review_note', 'supersedes_id', 'synthetic', 'created_at')} | row.specification | {'notice': NOTICE}


def definitions(db, user):
    return [definition_view(row) for row in db.scalars(select(GrowthDefinition).where(
        GrowthDefinition.org_id == user.org_id).order_by(GrowthDefinition.created_at, GrowthDefinition.id))
        if row.state == 'approved' or row.author_id == user.id or user.role in REVIEWERS]


def create_definition(db, user, request):
    require_role(user, ANALYSTS)
    if request.supersedes_id:
        prior = entity(db, GrowthDefinition, request.supersedes_id, user)
        if prior.state != 'approved' or prior.instrument_key != request.instrument_key or prior.version == request.version:
            raise HTTPException(422, 'A new version must explicitly supersede an approved version of the same instrument.')
    else:
        prior = db.scalar(select(GrowthDefinition.id).where(GrowthDefinition.org_id == user.org_id,
            GrowthDefinition.instrument_key == request.instrument_key, GrowthDefinition.state == 'approved'))
        if prior:
            raise HTTPException(422, 'Link the approved instrument version that this definition supersedes.')
    payload = request.model_dump(mode='json')
    specification = {'items': payload.pop('items'), 'composites': payload.pop('composites'), 'scorer_version': SCORER_VERSION}
    row = GrowthDefinition(org_id=user.org_id, **payload, specification=specification,
        definition_hash=digest({'definition': request.model_dump(mode='json'), 'scorer_version': SCORER_VERSION}), author_id=user.id,
        synthetic=db.get(Organization, user.org_id).synthetic)
    db.add(row)
    try:
        db.flush()
        audit(db, user, 'growth_definition_proposed', row.id, {'definition_hash': row.definition_hash})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'This instrument version already exists; create a new immutable version.') from None
    return definition_view(row)


def review_definition(db, user, definition_id, request):
    require_role(user, REVIEWERS)
    row = entity(db, GrowthDefinition, definition_id, user)
    if row.author_id == user.id:
        raise HTTPException(403, 'A separate reviewer must review the measurement definition.')
    state = 'approved' if request.approve else 'rejected'
    changed = db.execute(update(GrowthDefinition).where(GrowthDefinition.id == row.id,
        GrowthDefinition.state == 'draft').values(state=state, reviewer_id=user.id, review_note=request.note.strip()))
    if not changed.rowcount:
        db.rollback()
        raise HTTPException(409, 'This definition is already reviewed. Create a new version to change it.')
    audit(db, user, 'growth_definition_reviewed', row.id, {'approved': request.approve, 'definition_hash': row.definition_hash})
    db.commit()
    db.refresh(row)
    return definition_view(row)


def approved_definition(db, user, definition_id):
    row = entity(db, GrowthDefinition, definition_id, user)
    if row.state != 'approved':
        raise HTTPException(409, 'An independently approved definition is required.')
    return row


def measure_specs(definition):
    items = {item['key']: item for item in definition.specification['items']}
    result = {}
    for item in items.values():
        result[item['key']] = {**item, 'kind': 'item'}
    for composite in definition.specification.get('composites', []):
        first = items[composite['item_keys'][0]]
        result[composite['key']] = {**composite, 'kind': 'composite',
            'minimum': 0 if composite['scale'] == 'normalized' else first['minimum'],
            'maximum': 100 if composite['scale'] == 'normalized' else first['maximum'],
            'recall_period': 'Composite of registered item recall windows; consult the frozen definition.'}
    return result


def measure_metadata(definition, spec):
    return {**spec, 'id': definition.id + '::' + spec['key'], 'measure_id': definition.id + '::' + spec['key'],
        'definition_id': definition.id, 'definition_version': definition.version, 'definition_hash': definition.definition_hash,
        'instrument_id': definition.id, 'instrument_key': definition.instrument_key, 'instrument_label': definition.label,
        'family': definition.family, 'description': definition.description, 'source_reference': definition.source_reference,
        'scoring_version': definition.specification.get('scorer_version', SCORER_VERSION), 'synthetic': definition.synthetic,
        'classification': 'synthetic' if definition.synthetic else 'organizational', 'notice': NOTICE}


def legacy_metadata(synthetic):
    return {'id': LEGACY_ID, 'measure_id': LEGACY_ID, 'key': LEGACY_ID, 'label': 'Custom Growth and Development',
        'kind': 'legacy_dimension', 'definition_id': None, 'definition_version': 'legacy-custom-dimension-v1',
        'definition_hash': digest({'dimension': 'Growth and Development', 'scale': [0, 100], 'version': 1}),
        'instrument_key': 'legacy_core_engagement', 'instrument_id': None, 'family': 'custom', 'minimum': 0., 'maximum': 100.,
        'unit': 'points', 'direction': 'higher', 'recall_period': 'As supplied by the original survey instrument; not reconstructed.',
        'scoring_version': 'preserved-legacy-dimension-v1', 'synthetic': synthetic,
        'classification': 'synthetic' if synthetic else 'organizational',
        'description': 'The original custom Growth and Development dimension, using its own recorded contributor count. No item-level or Q12 answers are reconstructed.',
        'notice': NOTICE}


def catalog(db, user):
    result = [legacy_metadata(db.get(Organization, user.org_id).synthetic)]
    for definition in db.scalars(select(GrowthDefinition).where(GrowthDefinition.org_id == user.org_id,
            GrowthDefinition.state == 'approved').order_by(GrowthDefinition.created_at, GrowthDefinition.id)):
        result.extend(measure_metadata(definition, item) for item in measure_specs(definition).values())
    return result


def wave_view(row):
    return {key: getattr(row, key) for key in ('id', 'definition_id', 'label', 'start_date', 'end_date', 'reporting_period', 'author_id', 'created_at')}


def waves(db, user, definition_id=None):
    query = select(GrowthWave).where(GrowthWave.org_id == user.org_id)
    if definition_id:
        entity(db, GrowthDefinition, definition_id, user)
        query = query.where(GrowthWave.definition_id == definition_id)
    return [wave_view(row) for row in db.scalars(query.order_by(GrowthWave.start_date, GrowthWave.id))]


def create_wave(db, user, request):
    require_role(user, ANALYSTS)
    approved_definition(db, user, request.definition_id)
    row = GrowthWave(org_id=user.org_id, author_id=user.id, **request.model_dump())
    db.add(row)
    try:
        db.flush()
        audit(db, user, 'growth_wave_registered', row.id, {'definition_id': row.definition_id})
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'This wave label already exists for this instrument version.') from None
    return wave_view(row)


def resolve_windows(db, user, wave_ids):
    if len(wave_ids) != len(set(wave_ids)):
        raise HTTPException(422, 'Select each wave once.')
    return [{**wave_view(row), 'window_id': row.id, 'period': row.id} for row in
        (entity(db, GrowthWave, wid, user) for wid in wave_ids)]


def period_cutoff(db, period):
    row = db.get(Period, period)
    if not row:
        raise HTTPException(422, 'The as-of reporting quarter is not registered.')
    return row.end_date


def _public_cell(cell):
    released = cell['status'] == 'released' and min(cell.get('eligible_n') or 0, cell.get('responded_n') or 0, cell.get('valid_n') or 0) >= MIN_CELL
    status = cell['status'] if released or cell['status'] != 'released' else 'protected'
    return {key: cell.get(key) if released else None for key in
        ('native_mean', 'normalized_mean', 'valid_n', 'responded_n', 'eligible_n', 'unscored_n', 'missing_n')} | {
        'team_id': cell['team_id'], 'item_key': cell['item_key'], 'status': status}


def import_view(row):
    result = {key: getattr(row, key) for key in ('id', 'definition_id', 'wave_id', 'profile', 'source_name',
        'source_sha256', 'definition_hash', 'mapping_hash', 'scorer_version', 'scoring_evidence', 'team_ids',
        'report', 'status', 'author_id', 'reviewer_id', 'review_note', 'supersedes_id', 'published_at', 'created_at')}
    result['report'] = {**row.report, 'preview': [_public_cell(cell) for cell in row.report.get('preview', [])]}
    return result


def imports(db, user):
    allowed = set(scope(db, user))
    return [import_view(row) for row in db.scalars(select(GrowthImport).where(GrowthImport.org_id == user.org_id)
        .order_by(GrowthImport.created_at.desc(), GrowthImport.id)) if set(row.team_ids) <= allowed]


def _cell(team, key, value, eligible, responded, valid, unscored, missing, spec):
    state = 'missing' if valid == 0 else 'protected' if min(eligible, responded, valid) < MIN_CELL else 'released'
    normalized = None if value is None else (value - spec['minimum']) / (spec['maximum'] - spec['minimum']) * 100
    return {'team_id': team, 'item_key': key, 'native_mean': value if state == 'released' else None,
        'normalized_mean': normalized if state == 'released' else None, 'eligible_n': eligible, 'responded_n': responded,
        'valid_n': valid, 'unscored_n': unscored, 'missing_n': missing, 'status': state}


def _value(value, spec):
    if value is None or isinstance(value, str) and not value.strip():
        return 'missing', None
    if isinstance(value, str) and value.strip().casefold() in {token.casefold() for token in spec['na_values']}:
        return 'unscored', None
    if isinstance(value, bool):
        raise ValueError('Scores must be numeric values or a registered unscored code.')
    try:
        number = float(value)
    except (ValueError, TypeError):
        raise ValueError('A response is neither numeric nor a registered unscored code.') from None
    if not math.isfinite(number) or not spec['minimum'] <= number <= spec['maximum']:
        raise ValueError('A response lies outside the registered native scale.')
    if spec.get('step') and not math.isclose((number - spec['minimum']) / spec['step'], round((number - spec['minimum']) / spec['step']), abs_tol=1e-7):
        raise ValueError('A response is not an allowed scale increment.')
    return 'valid', number


def _aggregate_rows(request, specs):
    result, seen, counts = [], set(), {}
    for index, raw in enumerate(request.rows, 1):
        try:
            row = AggregateRow.model_validate(raw)
            spec = specs.get(row.item_key)
            if not spec:
                raise ValueError('Unknown item or composite key for this definition version.')
            key = (row.team_id, row.item_key)
            if key in seen:
                raise ValueError('Duplicate team and item in this wave.')
            seen.add(key)
            if row.native_mean is not None and not spec['minimum'] <= row.native_mean <= spec['maximum']:
                raise ValueError('A mean lies outside the registered native scale.')
            if spec['kind'] == 'composite' and len(request.scoring_evidence.strip()) < 12:
                raise ValueError('Externally scored composites need documented respondent-level scoring evidence. Item means alone are insufficient.')
            pair = (row.eligible_n, row.responded_n)
            if row.team_id in counts and counts[row.team_id] != pair:
                raise ValueError('All item rows for a team-wave must agree on eligible and distinct survey respondent counts.')
            counts[row.team_id] = pair
            result.append(_cell(row.team_id, row.item_key, row.native_mean, row.eligible_n, row.responded_n,
                row.valid_n, row.unscored_n, row.missing_n, spec))
        except (ValidationError, ValueError) as exc:
            message = exc.errors()[0]['msg'] if isinstance(exc, ValidationError) else str(exc)
            raise HTTPException(422, {'row': index, 'message': message, 'imported': 0}) from None
    return result


def _respondent_rows(request, definition, specs):
    people, counts, membership = {}, {}, {}
    salt = secrets.token_bytes(32)
    for index, raw in enumerate(request.rows, 1):
        try:
            row = RespondentRow.model_validate(raw)
            spec = specs.get(row.item_key)
            if not spec or spec['kind'] != 'item':
                raise ValueError('Respondent answers must reference registered items, never supplied composite scores.')
            token = hashlib.blake2b(row.respondent_id.encode(), key=salt, digest_size=16).digest()
            if token in membership and membership[token] != row.team_id:
                raise ValueError('A respondent code cannot occur in different teams in the same wave.')
            membership[token] = row.team_id
            if row.team_id in counts and counts[row.team_id] != row.eligible_n:
                raise ValueError('Rows for a team must agree on eligible staff.')
            counts[row.team_id] = row.eligible_n
            answers = people.setdefault(row.team_id, {}).setdefault(token, {})
            if row.item_key in answers:
                raise ValueError('Duplicate answer for a respondent and item in the same wave.')
            answers[row.item_key] = _value(row.value, spec)
        except (ValidationError, ValueError) as exc:
            message = exc.errors()[0]['msg'] if isinstance(exc, ValidationError) else str(exc)
            raise HTTPException(422, {'row': index, 'message': message, 'imported': 0}) from None
    result = []
    for team, records in people.items():
        responded = len(records)
        if responded > counts[team]:
            raise HTTPException(422, 'Distinct respondents exceed eligible staff; no data imported.')
        for key, spec in specs.items():
            values, unscored = [], 0
            for answers in records.values():
                if spec['kind'] == 'item':
                    state, number = answers.get(key, ('missing', None))
                    if state == 'valid':
                        values.append(number)
                    elif state == 'unscored':
                        unscored += 1
                else:
                    components = []
                    for item_key in spec['item_keys']:
                        state, value = answers.get(item_key, ('missing', None))
                        if state != 'valid':
                            continue
                        item = specs[item_key]
                        if item.get('reverse_scored'):
                            value = item['maximum'] + item['minimum'] - value
                        if spec['scale'] == 'normalized':
                            value = 100 * (value - item['minimum']) / (item['maximum'] - item['minimum'])
                        components.append((value, spec['weights'].get(item_key, 1.)))
                    if len(components) >= spec['minimum_answered']:
                        values.append(sum(value * weight for value, weight in components) / sum(weight for _, weight in components))
                    elif all(answers.get(item_key, ('missing', None))[0] != 'missing' for item_key in spec['item_keys']):
                        unscored += 1
            valid = len(values)
            result.append(_cell(team, key, sum(values) / valid if valid else None, counts[team], responded,
                valid, unscored, responded - valid - unscored, spec))
    # No respondent codes, hashes, or individual answers leave this function.
    return result


def stage_import(db, user, request, source_sha256=None):
    require_role(user, ANALYSTS)
    definition = approved_definition(db, user, request.definition_id)
    if definition.specification.get('scorer_version', SCORER_VERSION) != SCORER_VERSION:
        raise HTTPException(409, 'This definition pins another scoring implementation. Register and approve a compatible version before importing.')
    wave = entity(db, GrowthWave, request.wave_id, user)
    if wave.definition_id != definition.id:
        raise HTTPException(422, 'The wave belongs to another instrument version.')
    if not definition.synthetic and wave.end_date > date.today().isoformat():
        raise HTTPException(422, 'Organizational observations can be imported after their measurement window ends.')
    submitted_teams = [row.get('team_id') for row in request.rows]
    if any(not isinstance(team, str) or not 1 <= len(team) <= 100 for team in submitted_teams):
        raise HTTPException(422, 'Every row must identify a registered authorized team.')
    # Bound expansion to registered authorized teams before scoring a sparse
    # respondent file into its full set of item/composite aggregates.
    scope(db, user, sorted(set(submitted_teams)))
    specs = measure_specs(definition)
    aggregates = _aggregate_rows(request, specs) if request.profile == 'aggregate' else _respondent_rows(request, definition, specs)
    team_ids = sorted({cell['team_id'] for cell in aggregates})
    scope(db, user, team_ids)
    if request.supersedes_id:
        prior = entity(db, GrowthImport, request.supersedes_id, user)
        scope(db, user, prior.team_ids)
        if prior.status != 'published' or prior.wave_id != wave.id or prior.definition_id != definition.id:
            raise HTTPException(422, 'A correction must supersede a published batch for this exact wave and definition.')
        previous = set(db.execute(select(GrowthReading.team_id, GrowthReading.measure_key).where(GrowthReading.import_id == prior.id)))
        if previous != {(cell['team_id'], cell['item_key']) for cell in aggregates}:
            raise HTTPException(422, 'A correction must replace the complete original set of team-item cells; prior versions remain in history.')
    report = {'received_rows': len(request.rows), 'released_cells': sum(cell['status'] == 'released' for cell in aggregates),
        'protected_cells': sum(cell['status'] == 'protected' for cell in aggregates),
        'missing_cells': sum(cell['status'] == 'missing' for cell in aggregates), 'team_count': len(team_ids),
        'measure_keys': sorted({cell['item_key'] for cell in aggregates}), 'minimum_cell_size': MIN_CELL,
        'preview': [_public_cell(cell) for cell in aggregates[:50]], 'preview_truncated': len(aggregates) > 50,
        'raw_respondent_records_retained': False, 'notice': NOTICE}
    source_hash = source_sha256 or digest(request.model_dump(mode='json'))
    row = GrowthImport(org_id=user.org_id, definition_id=definition.id, wave_id=wave.id, profile=request.profile,
        source_name=Path(request.source_name).name, source_sha256=source_hash, definition_hash=definition.definition_hash,
        mapping_hash=digest({'profile': request.profile, 'item_keys': sorted(specs), 'definition_hash': definition.definition_hash}),
        scorer_version=SCORER_VERSION, scoring_evidence=request.scoring_evidence, team_ids=team_ids,
        aggregates=aggregates, report=report, author_id=user.id, supersedes_id=request.supersedes_id)
    db.add(row)
    db.flush()
    audit(db, user, 'growth_import_validated', row.id, {'source_sha256': source_hash, 'released_cells': report['released_cells']})
    db.commit()
    return import_view(row)


def parse_upload(filename, content, profile):
    if len(content) > 5_000_000:
        raise HTTPException(413, 'Measurement uploads are limited to 5 MB.')
    extension = Path(filename).suffix.lower()
    if extension == '.csv':
        try:
            records = list(csv.reader(io.StringIO(content.decode('utf-8-sig'))))
        except (UnicodeDecodeError, csv.Error):
            raise HTTPException(422, 'Use valid UTF-8 CSV data.') from None
    elif extension == '.xlsx':
        records = spreadsheet_records(content, 12)
    else:
        raise HTTPException(415, 'Use CSV or XLSX; JSON data uses the structured import endpoint.')
    if not records or not 1 <= len(records) - 1 <= 20000:
        raise HTTPException(422, 'Provide a header and between one and 20,000 data rows.')
    headers = [str(value).strip() if value is not None else '' for value in records[0]]
    row_schema = AggregateRow if profile == 'aggregate' else RespondentRow
    required = {name for name, field in row_schema.model_fields.items() if field.is_required()}
    if len(set(headers)) != len(headers) or set(headers) - row_schema.model_fields.keys() or not required <= set(headers):
        raise HTTPException(422, {'message': 'Use the documented measurement columns. Unknown or identifying columns are rejected.',
            'required': sorted(required), 'allowed': sorted(row_schema.model_fields)})
    rows = []
    for index, record in enumerate(records[1:], 2):
        if len(record) != len(headers):
            raise HTTPException(422, {'row': index, 'message': 'The number of cells must match the header.'})
        row = dict(zip(headers, record))
        for key, value in list(row.items()):
            if value is None or isinstance(value, str) and not value.strip():
                if key in ('native_mean', 'missing_n', 'value'):
                    row[key] = None
                elif key == 'unscored_n':
                    row[key] = 0
        rows.append(row)
    return rows


def review_import(db, user, batch_id, request):
    require_role(user, REVIEWERS)
    batch = entity(db, GrowthImport, batch_id, user)
    scope(db, user, batch.team_ids)
    if batch.author_id == user.id:
        raise HTTPException(403, 'An independent reviewer must approve publication.')
    if batch.status != 'validated':
        raise HTTPException(409, 'This batch has already been reviewed.')
    definition = approved_definition(db, user, batch.definition_id)
    author = db.get(User, batch.author_id)
    if not author or not author.active or not set(batch.team_ids) <= set(scope(db, author)):
        raise HTTPException(409, 'The uploader no longer has access to the full batch.')
    if definition.definition_hash != batch.definition_hash or batch.scorer_version != SCORER_VERSION:
        raise HTTPException(409, 'The measurement definition or scoring code changed; validate a new batch.')
    if not request.approve:
        changed = db.execute(update(GrowthImport).where(GrowthImport.id == batch.id, GrowthImport.status == 'validated')
            .values(status='rejected', reviewer_id=user.id, review_note=request.note.strip(), aggregates=[]))
        if not changed.rowcount:
            db.rollback()
            raise HTTPException(409, 'The batch was already reviewed.')
        audit(db, user, 'growth_import_rejected', batch.id)
        db.commit()
        db.refresh(batch)
        return import_view(batch)
    previous = list(db.scalars(select(GrowthReading).where(GrowthReading.org_id == user.org_id,
        GrowthReading.wave_id == batch.wave_id, GrowthReading.team_id.in_(batch.team_ids), GrowthReading.active.is_(True))))
    prior_by_key = {(row.team_id, row.measure_key): row for row in previous}
    expected = {(cell['team_id'], cell['item_key']) for cell in batch.aggregates}
    if previous and (not batch.supersedes_id or {row.import_id for row in previous} != {batch.supersedes_id} or set(prior_by_key) != expected):
        raise HTTPException(409, 'A team already has released or protected cells in this wave. Correct its complete published batch explicitly.')
    if batch.supersedes_id and not previous:
        raise HTTPException(409, 'The batch to correct is no longer the current version.')
    payload = list(batch.aggregates)
    try:
        changed = db.execute(update(GrowthImport).where(GrowthImport.id == batch.id, GrowthImport.status == 'validated')
            .values(status='published', reviewer_id=user.id, review_note=request.note.strip(), published_at=now(), aggregates=[]))
        if not changed.rowcount:
            raise HTTPException(409, 'The batch was already reviewed.')
        for cell in payload:
            previous_cell = prior_by_key.get((cell['team_id'], cell['item_key']))
            if previous_cell:
                changed = db.execute(update(GrowthReading).where(GrowthReading.id == previous_cell.id,
                    GrowthReading.active.is_(True)).values(active=False))
                if not changed.rowcount:
                    raise HTTPException(409, 'The original reading changed. Re-stage this correction.')
            source_hash = digest({'source_sha256': batch.source_sha256, 'definition_hash': batch.definition_hash,
                'mapping_hash': batch.mapping_hash, 'scorer_version': batch.scorer_version, 'wave_id': batch.wave_id, 'cell': cell})
            db.add(GrowthReading(org_id=user.org_id, definition_id=batch.definition_id, wave_id=batch.wave_id,
                team_id=cell['team_id'], measure_key=cell['item_key'], import_id=batch.id,
                **{key: cell[key] for key in ('native_mean', 'normalized_mean', 'eligible_n', 'responded_n', 'valid_n', 'unscored_n', 'missing_n', 'status')},
                source_hash=source_hash, definition_hash=batch.definition_hash, scorer_version=batch.scorer_version,
                revision=previous_cell.revision + 1 if previous_cell else 1,
                supersedes_id=previous_cell.id if previous_cell else None))
        db.flush()
        audit(db, user, 'growth_import_published', batch.id, {'source_sha256': batch.source_sha256,
            'definition_hash': batch.definition_hash, 'supersedes_id': batch.supersedes_id, 'cells': len(payload)})
        db.commit()
        db.refresh(batch)
        return import_view(batch)
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Another publication changed this wave. No cells were imported; stage the correct version again.') from None
    except HTTPException:
        db.rollback()
        raise


def _empty_row(team, window, measure, status='missing', reason=None):
    return {'team_id': team, 'period': window['period'], 'window_id': window['period'], 'wave_id': window.get('wave_id'),
        'start_date': window['start_date'], 'end_date': window['end_date'], 'reporting_period': window.get('reporting_period'),
        'value': None, 'value_native': None, 'native_mean': None, 'normalized_mean': None, 'valid_n': None, 'n_valid': None,
        'n_eligible': None, 'eligible_n': None, 'responded_n': None, 'unscored_n': None, 'missing_n': None,
        'status': status, 'reason': reason, 'unit': measure['unit'], 'direction': measure['direction'],
        'definition_version': measure['definition_version'], 'definition_id': measure['definition_id'],
        'definition_hash': measure['definition_hash'], 'scoring_version': measure['scoring_version'],
        'instrument_id': measure.get('instrument_id'),
        'source_refs': [], 'source_id': None, 'source_hash': None, 'limitations': []}


def _read_new_row(reading, batch, wave, measure, window_id=None):
    window = {'period': window_id or wave.id, 'wave_id': wave.id, 'start_date': wave.start_date,
        'end_date': wave.end_date, 'reporting_period': wave.reporting_period}
    row = _empty_row(reading.team_id, window, measure)
    state = reading.status
    if batch.status != 'published':
        state = 'unapproved'
    if state == 'released' and min(reading.eligible_n, reading.responded_n, reading.valid_n) < MIN_CELL:
        state = 'protected'
    if state != 'protected' and (reading.valid_n + reading.unscored_n + reading.missing_n != reading.responded_n
            or not 0 <= reading.valid_n <= reading.responded_n <= reading.eligible_n
            or reading.definition_hash != measure['definition_hash']
            or reading.scorer_version != measure['scoring_version']
            or state == 'released' and (reading.native_mean is None or not math.isfinite(reading.native_mean)
                or not measure['minimum'] <= reading.native_mean <= measure['maximum'])):
        state = 'invalid_source'
    row.update(status=state, current=reading.active, revision=reading.revision,
        source_id=reading.id, source_hash=reading.source_hash,
        source_refs=[{'reading_id': reading.id, 'import_id': batch.id, 'source_sha256': batch.source_sha256,
            'source_hash': reading.source_hash, 'definition_hash': reading.definition_hash,
            'mapping_hash': batch.mapping_hash, 'scorer_version': reading.scorer_version,
            'supersedes_id': reading.supersedes_id, 'approved_by': batch.reviewer_id, 'classification': measure['classification']}])
    if state == 'released':
        row.update(value=reading.native_mean, value_native=reading.native_mean, native_mean=reading.native_mean,
            normalized_mean=reading.normalized_mean, valid_n=reading.valid_n, n_valid=reading.valid_n,
            n_eligible=reading.eligible_n, eligible_n=reading.eligible_n, responded_n=reading.responded_n,
            unscored_n=reading.unscored_n, missing_n=reading.missing_n)
    else:
        row['reason'] = 'The measure is missing or its source cell does not satisfy the current release policy.'
    return row


def read_reading(db, user, reading_id):
    reading = entity(db, GrowthReading, reading_id, user)
    definition = approved_definition(db, user, reading.definition_id)
    measure = measure_metadata(definition, measure_specs(definition)[reading.measure_key])
    batch = entity(db, GrowthImport, reading.import_id, user)
    wave = entity(db, GrowthWave, reading.wave_id, user)
    return _read_new_row(reading, batch, wave, measure)


def _legacy_rows(db, user, measure, teams, periods, instrument_id, cutoff):
    if instrument_id:
        entity(db, Instrument, instrument_id, user)
        measure['instrument_id'] = instrument_id
    query = select(Observation, Dimension, Period).join(Period, Period.id == Observation.period).outerjoin(
        Dimension, (Dimension.observation_id == Observation.id) & (Dimension.org_id == user.org_id) & (Dimension.name == 'Growth and Development'))
    query = query.where(Observation.org_id == user.org_id, Observation.team_id.in_(teams))
    if cutoff:
        query = query.where(Period.end_date <= cutoff)
    if periods:
        query = query.where(Observation.period.in_(periods))
    observations = list(db.execute(query))
    periods = list(periods or sorted({observation.period for observation, _, _ in observations}))
    windows = {}
    for period in periods:
        registered = db.get(Period, period)
        if not registered:
            raise HTTPException(422, 'An outcome quarter is not registered.')
        if not cutoff or registered.end_date <= cutoff:
            windows[period] = {'period': period, 'wave_id': None, 'start_date': registered.start_date,
                'end_date': registered.end_date, 'reporting_period': period}
    rows = {(team, period): _empty_row(team, window, measure) for team in teams for period, window in windows.items()}
    instruments = set()
    for observation, dimension, period in observations:
        if observation.period not in windows:
            continue
        row = rows[(observation.team_id, observation.period)]
        protected = min(observation.headcount, observation.responses, dimension.n if dimension else 0) < MIN_CELL
        state = 'missing' if not dimension or dimension.score is None else 'protected' if protected else 'released'
        if (state != 'protected' and dimension and (not 0 <= dimension.n <= observation.responses <= observation.headcount
                or dimension.score is not None and (not math.isfinite(dimension.score) or not 0 <= dimension.score <= 100))):
            state = 'invalid_source'
        if instrument_id and observation.instrument_id != instrument_id:
            state = 'incompatible'
        row.update(status=state, instrument_id=observation.instrument_id, source_id=dimension.id if dimension else observation.id)
        if state == 'released':
            instruments.add(observation.instrument_id)
            row.update(value=dimension.score, value_native=dimension.score, native_mean=dimension.score,
                normalized_mean=dimension.score, valid_n=dimension.n, n_valid=dimension.n, n_eligible=observation.headcount,
                eligible_n=observation.headcount, responded_n=observation.responses)
        elif state == 'protected':
            row['reason'] = 'Team or dimension contributor count is below the fixed release threshold.'
        elif state == 'incompatible':
            row['reason'] = 'This observation uses another instrument version.'
        if observation.source.startswith('ingestion:'):
            row['limitations'].append('Legacy aggregate imports used total survey responses as the dimension count; item-specific counts were not supplied.')
        else:
            row['limitations'].append('Preserved historical dimension aggregate; original item answers are unavailable.')
        row['limitations'].append('Historical aggregates do not distinguish unscored answers from missing item answers.')
        source = {'observation_id': observation.id, 'dimension_id': dimension.id if dimension else None,
            'instrument_id': observation.instrument_id, 'source': observation.source,
            'classification': measure['classification'], 'definition_hash': measure['definition_hash']}
        row['source_refs'] = [source]
        row['source_hash'] = digest({'source': source, 'status': state, 'value': row['value'], 'valid_n': row['valid_n']})
    return list(rows.values()), len(instruments) <= 1


def _rollup(rows, compatible, measure):
    windows = sorted({row['window_id'] for row in rows})
    result = []
    for window in windows:
        cells = [row for row in rows if row['window_id'] == window and row['status'] == 'released']
        n = sum(row['valid_n'] for row in cells)
        released = compatible and n > 0
        template = next(row for row in rows if row['window_id'] == window)
        value = sum(row['value'] * row['valid_n'] for row in cells) / n if released else None
        result.append({'window_id': window, 'period': window, 'wave_id': template.get('wave_id'),
            'start_date': template['start_date'], 'end_date': template['end_date'],
            'value': value, 'native_mean': value, 'valid_n': n if released else None,
            'team_count': len(cells) if released else 0, 'unit': measure['unit'],
            'status': 'released' if released else 'incompatible' if not compatible else 'missing',
            'weighting': 'Valid respondents in released fixed source cells only.'})
    return result


def resolve_outcome(db, user, measure_id=LEGACY_ID, team_ids=None, periods=None, wave_ids=None, instrument_id=None,
                    metric_ref=None, legacy_periods=None, as_of_period=None, as_of_date=None):
    if metric_ref is not None:
        measure_id = metric_ref if isinstance(metric_ref, str) else metric_ref.get('measure_id', metric_ref.get('id', measure_id))
        if isinstance(metric_ref, dict) and not instrument_id:
            instrument_id = metric_ref.get('instrument_id')
    periods = list(periods or legacy_periods or [])
    wave_ids = list(wave_ids or [])
    if periods and wave_ids:
        raise HTTPException(422, 'Select dated waves or legacy reporting quarters, not both.')
    if len(periods) != len(set(periods)) or len(wave_ids) != len(set(wave_ids)):
        raise HTTPException(422, 'Select each reporting window once.')
    teams = scope(db, user, list(team_ids) if team_ids else None)
    cutoff = period_cutoff(db, as_of_period) if as_of_period else None
    if as_of_date:
        try:
            parsed = date.fromisoformat(as_of_date).isoformat()
        except (TypeError, ValueError):
            raise HTTPException(422, 'Use an ISO as-of date.') from None
        cutoff = min(cutoff, parsed) if cutoff else parsed
    synthetic = db.get(Organization, user.org_id).synthetic
    if not synthetic:
        cutoff = min(cutoff, date.today().isoformat()) if cutoff else date.today().isoformat()
    if measure_id == LEGACY_ID:
        if wave_ids:
            raise HTTPException(422, 'The legacy custom dimension uses reporting quarters, not new measurement waves.')
        measure = legacy_metadata(synthetic)
        rows, compatible = _legacy_rows(db, user, measure, teams, periods, instrument_id, cutoff)
    else:
        try:
            definition_id, key = measure_id.split('::', 1)
        except (ValueError, AttributeError):
            raise HTTPException(422, 'Select a catalog measure with an immutable definition reference.') from None
        definition = approved_definition(db, user, definition_id)
        spec = measure_specs(definition).get(key)
        if not spec:
            raise HTTPException(404, 'This item or composite is not registered in the selected version.')
        measure = measure_metadata(definition, spec)
        if instrument_id and instrument_id != definition.id:
            raise HTTPException(422, 'The selected measure and instrument version conflict.')
        if isinstance(metric_ref, dict) and str(metric_ref.get('definition_version', definition.version)) != definition.version:
            raise HTTPException(422, 'The requested measurement definition version does not match.')
        query = select(GrowthWave).where(GrowthWave.org_id == user.org_id, GrowthWave.definition_id == definition.id)
        if wave_ids:
            for window in resolve_windows(db, user, wave_ids):
                if window['definition_id'] != definition.id:
                    raise HTTPException(422, 'All selected waves must use this exact measurement definition.')
            query = query.where(GrowthWave.id.in_(wave_ids))
        if periods:
            for period in periods:
                period_cutoff(db, period)
            query = query.where(GrowthWave.reporting_period.in_(periods))
        if cutoff:
            query = query.where(GrowthWave.end_date <= cutoff)
        selected = list(db.scalars(query.order_by(GrowthWave.start_date, GrowthWave.id)))
        if periods and len({wave.reporting_period for wave in selected}) != len(selected):
            raise HTTPException(422, 'Multiple waves map to one quarter. Select the intended wave explicitly; repeated surveys are not pooled.')
        window_map = {wave.id: wave for wave in selected}
        rows_by_key = {}
        for wave in selected:
            window_id = wave.reporting_period if periods else wave.id
            window = {'period': window_id, 'wave_id': wave.id, 'start_date': wave.start_date,
                'end_date': wave.end_date, 'reporting_period': wave.reporting_period}
            for team in teams:
                rows_by_key[(team, wave.id)] = _empty_row(team, window, measure)
        if periods:
            for period in set(periods) - {wave.reporting_period for wave in selected}:
                registered = db.get(Period, period)
                if cutoff and registered.end_date > cutoff:
                    continue
                window = {'period': period, 'wave_id': None, 'start_date': registered.start_date,
                    'end_date': registered.end_date, 'reporting_period': period}
                for team in teams:
                    rows_by_key[(team, period)] = _empty_row(team, window, measure,
                        reason='No approved measurement wave is mapped to this reporting quarter.')
        readings = db.execute(select(GrowthReading, GrowthImport).join(GrowthImport, GrowthImport.id == GrowthReading.import_id)
            .where(GrowthReading.org_id == user.org_id, GrowthImport.org_id == user.org_id,
                GrowthReading.definition_id == definition.id, GrowthReading.measure_key == key,
                GrowthReading.team_id.in_(teams), GrowthReading.wave_id.in_(window_map), GrowthReading.active.is_(True)))
        for reading, batch in readings:
            wave = window_map[reading.wave_id]
            rows_by_key[(reading.team_id, reading.wave_id)] = _read_new_row(reading, batch, wave, measure,
                window_id=wave.reporting_period if periods else wave.id)
        rows, compatible = list(rows_by_key.values()), True
    if isinstance(metric_ref, dict) and metric_ref.get('definition_version') is not None and str(metric_ref['definition_version']) != str(measure['definition_version']):
        raise HTTPException(422, 'The requested measurement definition version does not match.')
    rows.sort(key=lambda row: (row['start_date'], row['window_id'], row['team_id']))
    limitations = [NOTICE]
    if not compatible:
        limitations.append('Instrument versions differ. Cross-version pooling and comparisons are withheld; choose one compatible version.')
    released = [row for row in rows if row['status'] == 'released']
    withheld = [{'team_id': row['team_id'], 'window_id': row['window_id'], 'period': row['period'],
        'status': row['status'], 'reason': row['reason'] or 'No released measure for this team and window.'} for row in rows if row['status'] != 'released']
    result = {'measure': measure, 'metric': measure, 'rows': rows, 'released': released, 'withheld': withheld,
        'scope': {'team_ids': teams, 'periods': periods, 'wave_ids': wave_ids, 'as_of_date': cutoff},
        'compatible': compatible, 'limitations': limitations, 'coverage': {'planned': len(rows), 'eligible': len(released),
            'missing': sum(row['status'] == 'missing' for row in rows), 'protected': sum(row['status'] == 'protected' for row in rows)}}
    result['rollup'] = result['weighted_rollup'] = _rollup(rows, compatible, measure)
    result['provenance_hash'] = digest({'measure': measure, 'rows': rows, 'scope': result['scope']})
    return result


resolve_growth_outcome = resolve_outcome


def create_evidence(db, user, request):
    result = resolve_outcome(db, user, **request.model_dump())
    if not result['released']:
        raise HTTPException(422, 'There is no released measurement to save as evidence.')
    payload = {'schema_version': 'growth-evidence-v1', **result}
    fingerprint = digest(payload)
    evidence_id = 'ev_growth_' + digest({'org': user.org_id, 'fingerprint': fingerprint})[:28]
    row = db.get(Evidence, evidence_id)
    if not row:
        periods = [item.get('reporting_period') for item in result['rows'] if item.get('reporting_period')]
        period = max(periods) if periods else 'dated-wave'
        row = Evidence(id=evidence_id, org_id=user.org_id, team_ids=result['scope']['team_ids'], period=period,
            metric=LEGACY_ID if request.measure_id == LEGACY_ID else 'registered_growth', value=payload,
            definition=result['measure']['description'], source='Approved native-scale measurement aggregates and frozen scoring provenance.',
            dataset_fingerprint=fingerprint)
        db.add(row)
        audit(db, user, 'growth_evidence_saved', row.id, {'fingerprint': fingerprint})
        db.commit()
    return {'id': row.id, 'fingerprint': row.dataset_fingerprint, 'payload': row.value}


def seed_demo(db):
    """Idempotent fictional pulse history; no original survey/KPI rows are changed."""
    org = db.get(Organization, 'org_demo')
    if not org or not org.synthetic or db.get(GrowthDefinition, 'growth_demo_definition_v1'):
        return {'created': False}
    author, reviewer = db.get(User, 'usr_analyst'), db.get(User, 'usr_approver')
    if not author or not reviewer:
        return {'created': False}
    definition_request = DefinitionIn(instrument_key='actionloop_demo_development', label='Fictional recent development pulse',
        version='1.0', description='A fictional custom pulse for demonstrating development opportunity and skill application measurement. Not validated and not Gallup Q12.',
        source_reference='ActionLoop synthetic fixture, growth release', items=[
            {'key': 'development_opportunity', 'label': 'Recent development opportunity (custom)', 'minimum': 1, 'maximum': 5,
             'unit': 'native points (1–5)', 'direction': 'higher', 'recall_period': 'The preceding four weeks', 'step': 1},
            {'key': 'skill_application', 'label': 'Skill application rubric (custom)', 'minimum': 0, 'maximum': 4,
             'unit': 'rubric points (0–4)', 'direction': 'higher', 'recall_period': 'The preceding four weeks', 'step': 1}])
    payload = definition_request.model_dump(mode='json')
    specification = {'items': payload.pop('items'), 'composites': payload.pop('composites'), 'scorer_version': SCORER_VERSION}
    definition = GrowthDefinition(id='growth_demo_definition_v1', org_id=org.id, **payload, specification=specification,
        definition_hash=digest({'definition': definition_request.model_dump(mode='json'), 'scorer_version': SCORER_VERSION}), author_id=author.id, reviewer_id=reviewer.id,
        review_note='Fictional independent-review state for demonstration; not an organizational approval or validity claim.',
        state='approved', synthetic=True)
    db.add(definition)
    db.flush()
    team_ids = scope(db, author)[:8]
    for index, (start, end) in enumerate([('2026-01-01', '2026-01-28'), ('2026-02-01', '2026-02-28'),
            ('2026-04-01', '2026-04-28'), ('2026-05-01', '2026-05-28')]):
        wave = GrowthWave(id=f'growth_demo_wave_{index + 1}', org_id=org.id, definition_id=definition.id,
            label=f'Fictional pulse {index + 1}', start_date=start, end_date=end,
            reporting_period=f'2026-Q{1 if index < 2 else 2}', author_id=author.id)
        db.add(wave)
        db.flush()
        rows = []
        for ti, team in enumerate(team_ids):
            for item_key, baseline in [('development_opportunity', 3.0), ('skill_application', 2.0)]:
                value = baseline + (ti % 4) * .08 + index * .025 + (.22 if ti < 4 and index >= 2 else 0)
                rows.append({'team_id': team, 'item_key': item_key, 'native_mean': value, 'eligible_n': 24,
                    'responded_n': 20, 'valid_n': 18, 'unscored_n': 1, 'missing_n': 1})
        batch = stage_import(db, author, ImportIn(definition_id=definition.id, wave_id=wave.id, profile='aggregate',
            source_name=f'fictional-growth-wave-{index + 1}.json', rows=rows))
        from .growth_schemas import ReviewIn
        review_import(db, reviewer, batch['id'], ReviewIn(approve=True,
            note='Simulated independent review of fictional demonstration aggregates; no real employee outcomes.'))
    db.commit()
    return {'created': True, 'definition_id': definition.id, 'waves': 4, 'teams': len(team_ids)}
