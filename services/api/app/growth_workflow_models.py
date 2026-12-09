"""Additive records for frozen growth protocols and corroborated implementation.

Only model declarations live here so all entrypoints can register the same
metadata without importing route dependencies during database initialization.
"""
from __future__ import annotations
from sqlalchemy import String, Text, Integer, Boolean, JSON, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
from .models import TenantRow


class GrowthProtocol(TenantRow, Base):
    __tablename__ = 'growth_protocols'
    __table_args__ = (UniqueConstraint('org_id', 'lineage_id', 'version'),)
    title: Mapped[str] = mapped_column(String(160))
    lineage_id: Mapped[str] = mapped_column(String(100), index=True)
    parent_id: Mapped[str | None] = mapped_column(ForeignKey('growth_protocols.id'), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    payload: Mapped[dict] = mapped_column(JSON)
    input_hash: Mapped[str] = mapped_column(String(64))
    source_snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    state: Mapped[str] = mapped_column(String(30), default='draft')
    creator_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default='')
    reviewed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    prospective: Mapped[bool] = mapped_column(Boolean, default=False)


class GrowthDeliveryRecord(TenantRow, Base):
    __tablename__ = 'growth_delivery_records'
    __table_args__ = (UniqueConstraint('org_id', 'protocol_id', 'team_id', 'stage', 'window_id', 'version'),)
    protocol_id: Mapped[str] = mapped_column(ForeignKey('growth_protocols.id'), index=True)
    team_id: Mapped[str] = mapped_column(ForeignKey('teams.id'), index=True)
    stage: Mapped[str] = mapped_column(String(30))
    window_id: Mapped[str] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON)
    input_hash: Mapped[str] = mapped_column(String(64))
    source_snapshot: Mapped[list] = mapped_column(JSON, default=list)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey('growth_delivery_records.id'), nullable=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    state: Mapped[str] = mapped_column(String(30), default='pending')
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default='')
    reviewed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
