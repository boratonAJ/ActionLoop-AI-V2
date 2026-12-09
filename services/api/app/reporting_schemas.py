from __future__ import annotations
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from pydantic import AwareDatetime, Field, field_validator, model_validator
from .schemas import Strict, Context

Kind = Literal['insight', 'progress', 'outcome', 'executive']
Provider = Literal['console', 'sendgrid', 'ses', 'smtp']


class ReportCreate(Strict):
    kind: Kind = 'insight'
    context: Context
    recipient_ids: list[str] = Field(min_length=1, max_length=20)
    intervention_id: str | None = Field(default=None, max_length=100)
    manager_note: str = Field(default='', max_length=2000)
    idempotency_key: UUID | None = None

    @field_validator('recipient_ids')
    @classmethod
    def recipients_unique(cls, value):
        if len(set(value)) != len(value) or any(not v or len(v)>100 for v in value):
            raise ValueError('Select distinct registered recipients.')
        return value


class ReportEdit(Strict):
    expected_version: int = Field(ge=1)
    manager_note: str = Field(max_length=2000)
    subject: str | None = Field(default=None, min_length=6, max_length=200)

    @field_validator('subject')
    @classmethod
    def clean_subject(cls, value):
        if value and any(ord(c)<32 or ord(c)==127 for c in value):
            raise ValueError('Subject may not contain control characters.')
        return value


class ReportCommand(Strict):
    expected_version: int = Field(ge=1)
    reason: str = Field(min_length=10, max_length=1200)


class QueueReport(ReportCommand):
    send_at: AwareDatetime | None = None


class AcknowledgeReport(Strict):
    expected_version: int = Field(ge=1)
    note: str = Field(default='', max_length=1200)


class RetryDelivery(ReportCommand):
    provider: Provider | None = None


class ScheduleCreate(ReportCreate):
    name: str = Field(min_length=3, max_length=120)
    cadence: Literal['weekly', 'monthly', 'quarterly', 'event']
    period_strategy: Literal['latest','selected'] = 'latest'
    timezone: str = Field(default='UTC', max_length=64)
    next_run_at: AwareDatetime
    trigger: Literal['attention','overdue','intervention_approved','evaluation_completed'] | None = None

    @field_validator('timezone')
    @classmethod
    def valid_timezone(cls, value):
        try: ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError): raise ValueError('Use an IANA timezone, for example America/New_York.')
        return value

    @model_validator(mode='after')
    def event_trigger(self):
        if (self.cadence=='event') != (self.trigger is not None):
            raise ValueError('Event cadence requires one trigger; calendar cadence must not have an event trigger.')
        return self


class ScheduleUpdate(Strict):
    expected_version: int = Field(ge=1)
    active: bool
