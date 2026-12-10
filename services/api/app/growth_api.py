"""Authenticated, reviewed growth measurement API."""
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from .db import get_db
from .models import User
from .growth_models import GrowthImport
from .growth_schemas import DefinitionIn, EvidenceIn, ImportIn, ReviewIn, WaveIn
from . import growth_measurements as service
from .security import current_user, entity, scope


router = APIRouter(prefix='/api/v1/growth', tags=['growth-measurement'])
U = Annotated[User, Depends(current_user)]
D = Annotated[Session, Depends(get_db)]


@router.get('/definitions')
def list_definitions(user: U, db: D):
    return service.definitions(db, user)


@router.post('/definitions')
def create_definition(request: DefinitionIn, user: U, db: D):
    return service.create_definition(db, user, request)


@router.post('/definitions/{definition_id}/review')
def review_definition(definition_id: str, request: ReviewIn, user: U, db: D):
    return service.review_definition(db, user, definition_id, request)


@router.get('/catalog')
@router.get('/registry')
def catalog(user: U, db: D):
    return service.catalog(db, user)


@router.get('/waves')
def list_waves(user: U, db: D, definition_id: str | None = None):
    return service.waves(db, user, definition_id)


@router.post('/waves')
def create_wave(request: WaveIn, user: U, db: D):
    return service.create_wave(db, user, request)


@router.get('/imports')
def list_imports(user: U, db: D):
    return service.imports(db, user)


@router.post('/imports')
def create_import(request: ImportIn, user: U, db: D):
    return service.stage_import(db, user, request)


@router.post('/imports/upload')
def upload_import(user: U, db: D, file: UploadFile = File(...), definition_id: str = Form(...),
                  wave_id: str = Form(...), profile: Literal['aggregate', 'respondent'] = Form(...),
                  source_name: str = Form(''), supersedes_id: str = Form(''), scoring_evidence: str = Form('')):
    import hashlib
    content = file.file.read(5_000_001)
    filename = file.filename or 'measurement.csv'
    rows = service.parse_upload(filename, content, profile)
    request = ImportIn(definition_id=definition_id, wave_id=wave_id, profile=profile, rows=rows,
        source_name=source_name or filename, supersedes_id=supersedes_id or None, scoring_evidence=scoring_evidence)
    return service.stage_import(db, user, request, source_sha256=hashlib.sha256(content).hexdigest())


@router.get('/imports/{batch_id}')
def read_import(batch_id: str, user: U, db: D):
    row = entity(db, GrowthImport, batch_id, user)
    scope(db, user, row.team_ids)
    return service.import_view(row)


@router.post('/imports/{batch_id}/review')
def review_import(batch_id: str, request: ReviewIn, user: U, db: D):
    return service.review_import(db, user, batch_id, request)


def csv_values(value):
    values = [part.strip() for part in value.split(',') if part.strip()] if value else []
    if len(values) > 200:
        raise HTTPException(422, 'Select at most 200 identifiers per filter.')
    return values


@router.get('/measurements')
def measurements(user: U, db: D, measure_id: str = service.LEGACY_ID, team_ids: str = '', periods: str = '',
                 wave_ids: str = '', instrument_id: str | None = None, as_of_period: str | None = None,
                 as_of_date: str | None = None):
    return service.resolve_outcome(db, user, measure_id, csv_values(team_ids), csv_values(periods), csv_values(wave_ids),
        instrument_id, as_of_period=as_of_period, as_of_date=as_of_date)


@router.get('/readings/{reading_id}')
def reading(reading_id: str, user: U, db: D):
    return service.read_reading(db, user, reading_id)


@router.post('/evidence')
def evidence(request: EvidenceIn, user: U, db: D):
    return service.create_evidence(db, user, request)
