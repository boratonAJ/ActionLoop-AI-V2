"""Additive, tenant-scoped measurement history; operational observations stay intact."""
from __future__ import annotations

from sqlalchemy import Boolean, Float, ForeignKey, Integer, JSON, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base
from .models import TenantRow


class GrowthDefinition(TenantRow, Base):
    __tablename__ = 'growth_definitions'
    __table_args__ = (UniqueConstraint('org_id', 'instrument_key', 'version'),)
    instrument_key: Mapped[str] = mapped_column(String(80))
    label: Mapped[str] = mapped_column(String(160))
    version: Mapped[str] = mapped_column(String(40))
    family: Mapped[str] = mapped_column(String(24))
    description: Mapped[str] = mapped_column(Text)
    source_reference: Mapped[str] = mapped_column(Text)
    authorization_note: Mapped[str] = mapped_column(Text, default='')
    specification: Mapped[dict] = mapped_column(JSON)
    definition_hash: Mapped[str] = mapped_column(String(64))
    state: Mapped[str] = mapped_column(String(24), default='draft')
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey('growth_definitions.id'), nullable=True)
    synthetic: Mapped[bool] = mapped_column(Boolean)


class GrowthWave(TenantRow, Base):
    __tablename__ = 'growth_waves'
    __table_args__ = (UniqueConstraint('org_id', 'definition_id', 'label'),)
    definition_id: Mapped[str] = mapped_column(ForeignKey('growth_definitions.id'), index=True)
    label: Mapped[str] = mapped_column(String(160))
    start_date: Mapped[str] = mapped_column(String(10))
    end_date: Mapped[str] = mapped_column(String(10))
    reporting_period: Mapped[str | None] = mapped_column(String(10), nullable=True)
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))


class GrowthImport(TenantRow, Base):
    __tablename__ = 'growth_imports'
    definition_id: Mapped[str] = mapped_column(ForeignKey('growth_definitions.id'), index=True)
    wave_id: Mapped[str] = mapped_column(ForeignKey('growth_waves.id'), index=True)
    profile: Mapped[str] = mapped_column(String(24))
    source_name: Mapped[str] = mapped_column(String(200))
    source_sha256: Mapped[str] = mapped_column(String(64))
    definition_hash: Mapped[str] = mapped_column(String(64))
    mapping_hash: Mapped[str] = mapped_column(String(64))
    scorer_version: Mapped[str] = mapped_column(String(60))
    scoring_evidence: Mapped[str] = mapped_column(Text, default='')
    team_ids: Mapped[list] = mapped_column(JSON)
    aggregates: Mapped[list] = mapped_column(JSON)
    report: Mapped[dict] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(24), default='validated')
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    review_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey('growth_imports.id'), nullable=True)
    published_at: Mapped[str | None] = mapped_column(String(40), nullable=True)


class GrowthReading(TenantRow, Base):
    __tablename__ = 'growth_readings'
    __table_args__ = (
        UniqueConstraint('org_id', 'team_id', 'wave_id', 'measure_key', 'revision'),
        UniqueConstraint('import_id', 'team_id', 'measure_key'),
    )
    definition_id: Mapped[str] = mapped_column(ForeignKey('growth_definitions.id'), index=True)
    wave_id: Mapped[str] = mapped_column(ForeignKey('growth_waves.id'), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey('teams.id'), index=True)
    measure_key: Mapped[str] = mapped_column(String(80))
    import_id: Mapped[str] = mapped_column(ForeignKey('growth_imports.id'), index=True)
    native_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    normalized_mean: Mapped[float | None] = mapped_column(Float, nullable=True)
    eligible_n: Mapped[int] = mapped_column(Integer)
    responded_n: Mapped[int] = mapped_column(Integer)
    valid_n: Mapped[int] = mapped_column(Integer)
    unscored_n: Mapped[int] = mapped_column(Integer)
    missing_n: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24))
    source_hash: Mapped[str] = mapped_column(String(64))
    definition_hash: Mapped[str] = mapped_column(String(64))
    scorer_version: Mapped[str] = mapped_column(String(60))
    revision: Mapped[int] = mapped_column(Integer, default=1)
    active: Mapped[bool] = mapped_column(Boolean, default=True, index=True)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey('growth_readings.id'), nullable=True)


GROWTH_TABLES = (GrowthDefinition, GrowthWave, GrowthImport, GrowthReading)
