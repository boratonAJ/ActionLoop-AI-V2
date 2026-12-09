"""Canonical schema shared by API, jobs, import, seed, analytics and retrieval."""
from __future__ import annotations
import uuid
from datetime import datetime, timezone
from sqlalchemy import String, Text, Integer, Float, Boolean, JSON, ForeignKey, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def uid(): return str(uuid.uuid4())
def now(): return datetime.now(timezone.utc).isoformat()

class TenantRow:
    id: Mapped[str] = mapped_column(String(100), primary_key=True, default=uid)
    org_id: Mapped[str] = mapped_column(ForeignKey('organizations.id'), index=True)
    created_at: Mapped[str] = mapped_column(String(40), default=now)

class Organization(Base):
    __tablename__ = 'organizations'
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    sector: Mapped[str] = mapped_column(String(100))
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    settings: Mapped[dict] = mapped_column(JSON, default=dict)

class Unit(TenantRow, Base):
    __tablename__ = 'units'
    name: Mapped[str] = mapped_column(String(120))

class Department(TenantRow, Base):
    __tablename__ = 'departments'
    name: Mapped[str] = mapped_column(String(120))
    unit_id: Mapped[str] = mapped_column(ForeignKey('units.id'))

class Team(TenantRow, Base):
    __tablename__ = 'teams'
    name: Mapped[str] = mapped_column(String(120))
    department_id: Mapped[str] = mapped_column(ForeignKey('departments.id'), index=True)
    work_arrangement: Mapped[str] = mapped_column(String(30))

class Period(Base):
    __tablename__ = 'periods'
    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    ordinal: Mapped[int] = mapped_column(Integer, unique=True)
    start_date: Mapped[str] = mapped_column(String(10))
    end_date: Mapped[str] = mapped_column(String(10))

class Instrument(TenantRow, Base):
    __tablename__ = 'instruments'
    name: Mapped[str] = mapped_column(String(120))
    version: Mapped[str] = mapped_column(String(30))
    scale: Mapped[str] = mapped_column(String(30), default='0–100')
    dimensions: Mapped[list] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=True)

class Observation(TenantRow, Base):
    __tablename__ = 'observations'
    __table_args__ = (UniqueConstraint('team_id', 'period'),)
    team_id: Mapped[str] = mapped_column(ForeignKey('teams.id'), index=True)
    period: Mapped[str] = mapped_column(ForeignKey('periods.id'), index=True)
    instrument_id: Mapped[str] = mapped_column(ForeignKey('instruments.id'))
    headcount: Mapped[int] = mapped_column(Integer)
    responses: Mapped[int] = mapped_column(Integer)
    engagement: Mapped[float | None] = mapped_column(Float, nullable=True)
    leavers: Mapped[int] = mapped_column(Integer)
    absence_days: Mapped[float] = mapped_column(Float)
    scheduled_days: Mapped[float] = mapped_column(Float)
    productivity: Mapped[float | None] = mapped_column(Float, nullable=True)
    quality: Mapped[float | None] = mapped_column(Float, nullable=True)
    customer_satisfaction: Mapped[float | None] = mapped_column(Float, nullable=True)
    safety_incidents: Mapped[int] = mapped_column(Integer)
    tenure_counts: Mapped[dict] = mapped_column(JSON)
    context: Mapped[dict] = mapped_column(JSON)
    quality_status: Mapped[str] = mapped_column(String(40), default='synthetic')
    source: Mapped[str] = mapped_column(String(200))

class Dimension(TenantRow, Base):
    __tablename__ = 'dimensions'
    __table_args__ = (UniqueConstraint('observation_id', 'name'),)
    observation_id: Mapped[str] = mapped_column(ForeignKey('observations.id', ondelete='CASCADE'), index=True)
    name: Mapped[str] = mapped_column(String(80))
    score: Mapped[float | None] = mapped_column(Float, nullable=True)
    n: Mapped[int] = mapped_column(Integer)

class Theme(TenantRow, Base):
    __tablename__ = 'themes'
    __table_args__ = (UniqueConstraint('observation_id', 'theme'),)
    observation_id: Mapped[str] = mapped_column(ForeignKey('observations.id', ondelete='CASCADE'), index=True)
    theme: Mapped[str] = mapped_column(String(80))
    mentions: Mapped[int] = mapped_column(Integer)
    denominator: Mapped[int] = mapped_column(Integer)
    negative: Mapped[int] = mapped_column(Integer)
    provenance: Mapped[str] = mapped_column(String(80), default='simulated aggregate; not validated NLP')

class User(TenantRow, Base):
    __tablename__ = 'users'
    email: Mapped[str] = mapped_column(String(150), unique=True)
    name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(Text)
    role: Mapped[str] = mapped_column(String(40))
    team_ids: Mapped[list] = mapped_column(JSON, default=list)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    token_version: Mapped[int] = mapped_column(Integer, default=0)

class LoginAttempt(Base):
    __tablename__ = 'login_attempts'
    id: Mapped[str] = mapped_column(String(40), primary_key=True, default=uid)
    key: Mapped[str] = mapped_column(String(80), index=True)
    timestamp: Mapped[float] = mapped_column(Float)

class Session(TenantRow, Base):
    __tablename__ = 'sessions'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    family: Mapped[str] = mapped_column(String(40), index=True)
    expires: Mapped[float] = mapped_column(Float)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False)

class Audit(TenantRow, Base):
    __tablename__ = 'audit_events'
    actor_id: Mapped[str] = mapped_column(String(100))
    action: Mapped[str] = mapped_column(String(100))
    entity_id: Mapped[str] = mapped_column(String(150), default='')
    details: Mapped[dict] = mapped_column(JSON, default=dict)

class Evidence(TenantRow, Base):
    __tablename__ = 'evidence'
    team_ids: Mapped[list] = mapped_column(JSON)
    period: Mapped[str] = mapped_column(String(10))
    metric: Mapped[str] = mapped_column(String(100))
    value: Mapped[dict] = mapped_column(JSON)
    definition: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(String(300))
    dataset_fingerprint: Mapped[str] = mapped_column(String(64))

class Document(TenantRow, Base):
    __tablename__ = 'documents'
    title: Mapped[str] = mapped_column(String(160))
    body: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1)
    parent_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    state: Mapped[str] = mapped_column(String(30), default='draft')
    roles: Mapped[list] = mapped_column(JSON, default=list)
    team_ids: Mapped[list] = mapped_column(JSON, default=list)
    content_hash: Mapped[str] = mapped_column(String(64))
    synthetic_egress_ok: Mapped[bool] = mapped_column(Boolean, default=False)
    expires_at: Mapped[str | None] = mapped_column(String(40), nullable=True)
    owner_id: Mapped[str] = mapped_column(String(100))
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

class Chunk(TenantRow, Base):
    __tablename__ = 'chunks'
    document_id: Mapped[str] = mapped_column(ForeignKey('documents.id', ondelete='CASCADE'), index=True)
    position: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(JSON)
    embedding_model: Mapped[str] = mapped_column(String(80), default='hash-384-v1 (lexical)')

class VerifiedInsight(TenantRow, Base):
    __tablename__ = 'verified_insights'
    __table_args__ = (UniqueConstraint('org_id', 'author_id', 'turn_id'),)
    author_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    turn_id: Mapped[str] = mapped_column(String(100))
    team_ids: Mapped[list] = mapped_column(JSON)
    evidence_ids: Mapped[list] = mapped_column(JSON)
    finding: Mapped[dict] = mapped_column(JSON)
    verification_note: Mapped[str] = mapped_column(Text)

class Intervention(TenantRow, Base):
    __tablename__ = 'interventions'
    team_id: Mapped[str] = mapped_column(ForeignKey('teams.id'), index=True)
    title: Mapped[str] = mapped_column(String(160))
    problem: Mapped[str] = mapped_column(Text)
    mechanism: Mapped[str] = mapped_column(Text)
    owner: Mapped[str] = mapped_column(String(100))
    proposer_id: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(40), default='draft', index=True)
    version: Mapped[int] = mapped_column(Integer, default=1)
    start_date: Mapped[str] = mapped_column(String(10))
    end_date: Mapped[str] = mapped_column(String(10))
    review_date: Mapped[str | None] = mapped_column(String(10))
    safeguards: Mapped[str | None] = mapped_column(Text)
    insight_id: Mapped[str | None] = mapped_column(String(100))
    costs: Mapped[dict] = mapped_column(JSON)
    evidence_ids: Mapped[list] = mapped_column(JSON)
    evaluation_plan: Mapped[dict] = mapped_column(JSON)
    risks: Mapped[str] = mapped_column(Text)
    fidelity: Mapped[float | None] = mapped_column(Float, nullable=True)
    completion_evidence: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[str] = mapped_column(String(40), default=now)

class Decision(TenantRow, Base):
    __tablename__ = 'decisions'
    intervention_id: Mapped[str] = mapped_column(ForeignKey('interventions.id'), index=True)
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    from_status: Mapped[str] = mapped_column(String(40))
    to_status: Mapped[str] = mapped_column(String(40))
    reason: Mapped[str] = mapped_column(Text)
    proposal_version: Mapped[int] = mapped_column(Integer)
    disposition: Mapped[str | None] = mapped_column(String(24))
    evaluation_id: Mapped[str | None] = mapped_column(String(100))

class Task(TenantRow, Base):
    __tablename__ = 'tasks'
    intervention_id: Mapped[str] = mapped_column(ForeignKey('interventions.id'), index=True)
    title: Mapped[str] = mapped_column(String(160))
    owner: Mapped[str] = mapped_column(String(100))
    due_date: Mapped[str] = mapped_column(String(10))
    done: Mapped[bool] = mapped_column(Boolean, default=False)
    completion_note: Mapped[str] = mapped_column(Text, default='')

class Progress(TenantRow, Base):
    __tablename__ = 'progress'
    intervention_id: Mapped[str] = mapped_column(ForeignKey('interventions.id'), index=True)
    actor_id: Mapped[str] = mapped_column(String(100))
    note: Mapped[str] = mapped_column(Text)
    fidelity: Mapped[float] = mapped_column(Float)
    event_type: Mapped[str | None] = mapped_column(String(24))
    event_date: Mapped[str | None] = mapped_column(String(10))

class Evaluation(TenantRow, Base):
    __tablename__ = 'evaluations'
    intervention_id: Mapped[str] = mapped_column(ForeignKey('interventions.id'), index=True)
    method: Mapped[str] = mapped_column(String(40))
    outcome: Mapped[str] = mapped_column(String(60))
    result: Mapped[dict] = mapped_column(JSON)
    assumptions: Mapped[str] = mapped_column(Text)
    actor_id: Mapped[str] = mapped_column(String(100))

class Lesson(TenantRow, Base):
    __tablename__ = 'lessons'
    evaluation_id: Mapped[str] = mapped_column(ForeignKey('evaluations.id'))
    text: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(String(30), default='draft')
    author_id: Mapped[str] = mapped_column(String(100))
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default='')
    version: Mapped[int] = mapped_column(Integer, default=1)
    category: Mapped[str] = mapped_column(String(24), default='outcome')
    source_status: Mapped[str] = mapped_column(String(24), default='calculated')
    next_action: Mapped[str] = mapped_column(Text, default='')

class DatasetOnboarding(TenantRow, Base):
    __tablename__ = 'dataset_onboarding'
    filename: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    actor_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    status: Mapped[str] = mapped_column(String(24), default='uploaded')
    version: Mapped[int] = mapped_column(Integer, default=1)
    source: Mapped[dict] = mapped_column(JSON)
    mapping: Mapped[dict | None] = mapped_column(JSON)
    report: Mapped[dict | None] = mapped_column(JSON)
    aggregates: Mapped[list] = mapped_column(JSON, default=list)
    approver_id: Mapped[str | None] = mapped_column(ForeignKey('users.id'))
    review_note: Mapped[str | None] = mapped_column(Text)
    imported_at: Mapped[str | None] = mapped_column(String(40))

class Ingestion(TenantRow, Base):
    __tablename__ = 'ingestions'
    filename: Mapped[str] = mapped_column(String(200))
    sha256: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(40), default='staged')
    accepted: Mapped[int] = mapped_column(Integer)
    rejected: Mapped[int] = mapped_column(Integer)
    total: Mapped[int] = mapped_column(Integer)
    report: Mapped[list] = mapped_column(JSON)
    rows: Mapped[list] = mapped_column(JSON)
    actor_id: Mapped[str] = mapped_column(String(100))

class Comment(TenantRow, Base):
    __tablename__ = 'comments'
    team_id: Mapped[str] = mapped_column(ForeignKey('teams.id'), index=True)
    period: Mapped[str] = mapped_column(String(10))
    text: Mapped[str] = mapped_column(Text)
    duplicate_group: Mapped[str] = mapped_column(String(64))

class Annotation(TenantRow, Base):
    __tablename__ = 'annotations'
    __table_args__ = (UniqueConstraint('comment_id', 'reviewer_id'),)
    comment_id: Mapped[str] = mapped_column(ForeignKey('comments.id'), index=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    theme: Mapped[str] = mapped_column(String(80))
    sentiment: Mapped[str] = mapped_column(String(30))
    submitted: Mapped[bool] = mapped_column(Boolean, default=False)

class Adjudication(TenantRow, Base):
    __tablename__ = 'adjudications'
    comment_id: Mapped[str] = mapped_column(ForeignKey('comments.id'), unique=True)
    reviewer_id: Mapped[str] = mapped_column(ForeignKey('users.id'))
    theme: Mapped[str] = mapped_column(String(80))
    reason: Mapped[str] = mapped_column(Text)

class ModelVersion(TenantRow, Base):
    __tablename__ = 'model_versions'
    name: Mapped[str] = mapped_column(String(100))
    metrics: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(40))
    artifact_path: Mapped[str] = mapped_column(String(200))
    creator_id: Mapped[str] = mapped_column(String(100))
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)

class Conversation(TenantRow, Base):
    __tablename__ = 'conversations'
    user_id: Mapped[str] = mapped_column(ForeignKey('users.id'), index=True)
    question: Mapped[str] = mapped_column(Text)
    response: Mapped[dict] = mapped_column(JSON)

class ProviderBudget(Base):
    __tablename__ = 'provider_budgets'
    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    requests: Mapped[int] = mapped_column(Integer, default=0)
    reserved_usd: Mapped[float] = mapped_column(Float, default=0.)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)

class Job(TenantRow, Base):
    __tablename__ = 'jobs'
    kind: Mapped[str] = mapped_column(String(60))
    status: Mapped[str] = mapped_column(String(30))
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    idempotency_key: Mapped[str] = mapped_column(String(150), unique=True)

class Notification(TenantRow, Base):
    __tablename__ = 'notifications'
    team_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    message: Mapped[str] = mapped_column(String(250))
    entity_id: Mapped[str] = mapped_column(String(100))


class TenantProviderBudget(TenantRow, Base):
    __tablename__ = 'tenant_provider_budgets'
    __table_args__ = (UniqueConstraint('org_id','day'),)
    day: Mapped[str] = mapped_column(String(10))
    requests: Mapped[int] = mapped_column(Integer, default=0)
    reserved_usd: Mapped[float] = mapped_column(Float, default=0.)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)

class Connector(TenantRow, Base):
    __tablename__ = 'connectors'
    name: Mapped[str] = mapped_column(String(120))
    kind: Mapped[str] = mapped_column(String(30))
    config: Mapped[dict] = mapped_column(JSON)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    checkpoint: Mapped[str] = mapped_column(String(200), default='')
    created_by: Mapped[str] = mapped_column(String(100))

class ConnectorRun(TenantRow, Base):
    __tablename__ = 'connector_runs'
    __table_args__ = (UniqueConstraint('connector_id','idempotency_key'),)
    connector_id: Mapped[str] = mapped_column(ForeignKey('connectors.id'), index=True)
    idempotency_key: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30), default='staged')
    payload_hash: Mapped[str] = mapped_column(String(64))
    rows: Mapped[list] = mapped_column(JSON)
    report: Mapped[dict] = mapped_column(JSON)
    proposed_checkpoint: Mapped[str] = mapped_column(String(200), default='')
    actor_id: Mapped[str] = mapped_column(String(100))

class ObservationRevision(TenantRow, Base):
    __tablename__ = 'observation_revisions'
    observation_id: Mapped[str] = mapped_column(ForeignKey('observations.id'), index=True)
    connector_run_id: Mapped[str] = mapped_column(ForeignKey('connector_runs.id'))
    previous: Mapped[dict] = mapped_column(JSON)
    replacement: Mapped[dict] = mapped_column(JSON)

class Experiment(TenantRow, Base):
    __tablename__ = 'experiments'
    title: Mapped[str] = mapped_column(String(160))
    protocol: Mapped[dict] = mapped_column(JSON)
    observations: Mapped[list] = mapped_column(JSON)
    input_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(40), default='calculated')
    creator_id: Mapped[str] = mapped_column(String(100))
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default='')

class FinancialRecord(TenantRow, Base):
    __tablename__ = 'financial_records'
    title: Mapped[str] = mapped_column(String(160))
    experiment_id: Mapped[str] = mapped_column(ForeignKey('experiments.id'))
    lines: Mapped[list] = mapped_column(JSON)
    source_hash: Mapped[str] = mapped_column(String(64))
    result: Mapped[dict] = mapped_column(JSON)
    state: Mapped[str] = mapped_column(String(30), default='submitted')
    creator_id: Mapped[str] = mapped_column(String(100))
    reviewer_id: Mapped[str | None] = mapped_column(String(100), nullable=True)
    review_note: Mapped[str] = mapped_column(Text, default='')

class FinancialLine(TenantRow, Base):
    __tablename__ = 'financial_lines'
    __table_args__ = (UniqueConstraint('org_id','source_line_id'),)
    record_id: Mapped[str] = mapped_column(ForeignKey('financial_records.id'), index=True)
    source_line_id: Mapped[str] = mapped_column(String(150))
    amount: Mapped[str] = mapped_column(String(50))
    kind: Mapped[str] = mapped_column(String(40))

# Register additive reporting tables in the shared metadata used by migrations,
# backup/restore and tests. Existing data models and workflows remain unchanged.
from .reporting_models import (ManagementReport, ReportDelivery, ReportEvent,
    ReportAcknowledgment, ReportingSchedule, ReportingScheduleRun)

# Register the additive growth tables for every migration, native launcher and test.
from .growth_models import GrowthDefinition, GrowthWave, GrowthImport, GrowthReading
from .growth_workflow_models import GrowthProtocol, GrowthDeliveryRecord
