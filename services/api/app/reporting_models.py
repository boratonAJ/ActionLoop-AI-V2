"""Management reporting records, immutable evidence and a durable mail outbox.

Communication state is deliberately independent of intervention/evaluation state.
All records belong to an organization; service checks also enforce every source team.
"""
from __future__ import annotations
from datetime import datetime, timezone
from uuid import uuid4
from sqlalchemy import String, Text, Integer, JSON, Boolean, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base
def now():
    return datetime.now(timezone.utc).isoformat()


class TenantRow:
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=lambda: str(uuid4()))
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    created_at: Mapped[str] = mapped_column(String(40), default=now)


class ManagementReport(TenantRow, Base):
    __tablename__ = 'management_reports'
    __table_args__ = (UniqueConstraint('org_id', 'creator_id', 'idempotency_key'),)
    kind: Mapped[str] = mapped_column(String(24))
    subject: Mapped[str] = mapped_column(String(200))
    period: Mapped[str] = mapped_column(String(10))
    context: Mapped[dict] = mapped_column(JSON)
    team_ids: Mapped[list] = mapped_column(JSON)
    recipient_ids: Mapped[list] = mapped_column(JSON)
    recipient_addresses: Mapped[dict] = mapped_column(JSON)
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    # Retained when an authorized editor becomes the current author. Nullable
    # for imported records; newly composed reports always set it explicitly.
    creator_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    reviewer_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'), nullable=True)
    intervention_id: Mapped[str | None] = mapped_column(ForeignKey('interventions.id'), nullable=True)
    status: Mapped[str] = mapped_column(String(24), default='draft', index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    manager_note: Mapped[str] = mapped_column(Text, default='')
    snapshot: Mapped[dict] = mapped_column(JSON)
    snapshot_hash: Mapped[str] = mapped_column(String(64))
    approved_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    scheduled_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    request_hash: Mapped[str] = mapped_column(String(64))


class ReportDelivery(TenantRow, Base):
    __tablename__ = 'report_deliveries'
    __table_args__ = (UniqueConstraint('report_id', 'recipient_id'),)
    report_id: Mapped[str] = mapped_column(ForeignKey('management_reports.id'), index=True)
    recipient_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    recipient_email: Mapped[str] = mapped_column(String(150))
    provider: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(24), default='queued', index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    next_attempt_at: Mapped[str] = mapped_column(String(40), index=True)
    claimed_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    provider_message_id: Mapped[str | None] = mapped_column(String(512), nullable=True, index=True)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)
    accepted_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    delivered_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)


class ReportEvent(TenantRow, Base):
    __tablename__ = 'report_events'
    __table_args__ = (UniqueConstraint('provider', 'external_id'),)
    report_id: Mapped[str] = mapped_column(ForeignKey('management_reports.id'), index=True)
    delivery_id: Mapped[str | None] = mapped_column(ForeignKey('report_deliveries.id'), nullable=True)
    actor_id: Mapped[str] = mapped_column(String(100))
    type: Mapped[str] = mapped_column(String(50))
    note: Mapped[str] = mapped_column(Text, default='')
    provider: Mapped[str | None] = mapped_column(String(20), nullable=True)
    external_id: Mapped[str | None] = mapped_column(String(200), nullable=True)


class ReportAcknowledgment(TenantRow, Base):
    __tablename__ = 'report_acknowledgments'
    __table_args__ = (UniqueConstraint('report_id', 'recipient_id'),)
    report_id: Mapped[str] = mapped_column(ForeignKey('management_reports.id'), index=True)
    recipient_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    note: Mapped[str] = mapped_column(String(1200), default='')


class ReportingSchedule(TenantRow, Base):
    __tablename__ = 'reporting_schedules'
    name: Mapped[str] = mapped_column(String(120))
    owner_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    context: Mapped[dict] = mapped_column(JSON)
    team_ids: Mapped[list] = mapped_column(JSON)
    recipient_ids: Mapped[list] = mapped_column(JSON)
    kind: Mapped[str] = mapped_column(String(24))
    period_strategy: Mapped[str] = mapped_column(String(20), default='latest')
    intervention_id: Mapped[str | None] = mapped_column(ForeignKey('interventions.id'), nullable=True)
    cadence: Mapped[str] = mapped_column(String(20))
    timezone: Mapped[str] = mapped_column(String(64))
    trigger: Mapped[str | None] = mapped_column(String(40), nullable=True)
    next_run_at: Mapped[str] = mapped_column(String(40), index=True)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    last_error_code: Mapped[str | None] = mapped_column(String(100), nullable=True)


class ReportingScheduleRun(TenantRow, Base):
    __tablename__ = 'reporting_schedule_runs'
    __table_args__ = (UniqueConstraint('schedule_id', 'occurrence_key'),)
    schedule_id: Mapped[str] = mapped_column(ForeignKey('reporting_schedules.id'), index=True)
    occurrence_key: Mapped[str] = mapped_column(String(180))
    report_id: Mapped[str] = mapped_column(ForeignKey('management_reports.id'))


REPORTING_TABLES = [ManagementReport, ReportDelivery, ReportEvent,
                   ReportAcknowledgment, ReportingSchedule, ReportingScheduleRun]
