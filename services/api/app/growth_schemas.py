"""Explicit native-scale measurement contracts. No vendor item text is supplied."""
from __future__ import annotations

from datetime import date
import math
import re
from typing import Literal

from pydantic import Field, field_validator, model_validator

from .schemas import Strict


KEY = r'^[a-z][a-z0-9_]{1,79}$'


class ItemDefinition(Strict):
    key: str = Field(pattern=KEY)
    label: str = Field(min_length=3, max_length=300)
    unit: str = Field(default='points', min_length=1, max_length=40)
    minimum: float = Field(ge=-1e6, le=1e6)
    maximum: float = Field(ge=-1e6, le=1e6)
    direction: Literal['higher', 'lower'] = 'higher'
    recall_period: str = Field(min_length=3, max_length=240)
    na_values: list[str] = Field(default_factory=lambda: ['N/A', 'NA'], max_length=20)
    reverse_scored: bool = False
    wording: str | None = Field(default=None, max_length=2000)
    step: float | None = Field(default=None, gt=0, le=1e6)

    @model_validator(mode='after')
    def scale(self):
        if not math.isfinite(self.minimum) or not math.isfinite(self.maximum) or self.maximum <= self.minimum:
            raise ValueError('Each item needs a finite increasing native scale.')
        if self.step and self.step > self.maximum - self.minimum:
            raise ValueError('The response step cannot exceed the native scale.')
        if any(not token.strip() or len(token) > 40 for token in self.na_values):
            raise ValueError('Unscored codes must be short, nonempty labels.')
        if any(_is_number(token) for token in self.na_values):
            raise ValueError('Use nonnumeric unscored codes so valid scores are unambiguous.')
        return self


def _is_number(value):
    try:
        float(value)
        return True
    except (TypeError, ValueError):
        return False


class CompositeDefinition(Strict):
    key: str = Field(pattern=KEY)
    label: str = Field(min_length=3, max_length=300)
    item_keys: list[str] = Field(min_length=2, max_length=100)
    weights: dict[str, float] = Field(default_factory=dict)
    missing_policy: Literal['complete', 'available'] = 'complete'
    minimum_answered: int = Field(ge=1, le=100)
    scale: Literal['native', 'normalized'] = 'native'
    unit: str = Field(default='points', min_length=1, max_length=40)
    direction: Literal['higher', 'lower'] = 'higher'


class DefinitionIn(Strict):
    instrument_key: str = Field(pattern=KEY)
    label: str = Field(min_length=4, max_length=160)
    version: str = Field(min_length=1, max_length=40)
    family: Literal['custom', 'authorized_external'] = 'custom'
    description: str = Field(min_length=12, max_length=4000)
    source_reference: str = Field(min_length=5, max_length=2000)
    authorization_note: str = Field(default='', max_length=4000)
    items: list[ItemDefinition] = Field(min_length=1, max_length=100)
    composites: list[CompositeDefinition] = Field(default_factory=list, max_length=30)
    supersedes_id: str | None = None

    @model_validator(mode='after')
    def specification(self):
        items = {item.key: item for item in self.items}
        keys = [item.key for item in self.items] + [measure.key for measure in self.composites]
        if len(keys) != len(set(keys)):
            raise ValueError('Item and composite keys must be unique within a version.')
        if self.family == 'authorized_external' and len(self.authorization_note.strip()) < 20:
            raise ValueError('Document the external source and authorization for use; review does not establish vendor certification.')
        for composite in self.composites:
            if len(set(composite.item_keys)) != len(composite.item_keys) or not set(composite.item_keys) <= items.keys():
                raise ValueError('Composites must reference distinct registered items in this definition.')
            if composite.minimum_answered > len(composite.item_keys):
                raise ValueError('Minimum answered exceeds the composite item count.')
            if composite.missing_policy == 'complete' and composite.minimum_answered != len(composite.item_keys):
                raise ValueError('Complete-case composites require every declared item.')
            if composite.weights and set(composite.weights) != set(composite.item_keys):
                raise ValueError('Provide one explicit weight for every composite item, or use equal weights.')
            if any(not math.isfinite(weight) or weight <= 0 for weight in composite.weights.values()):
                raise ValueError('Composite weights must be finite positive values.')
            if composite.scale == 'native' and len({(items[key].minimum, items[key].maximum, items[key].unit) for key in composite.item_keys}) != 1:
                raise ValueError('Native-scale composites need identical item scales and units; otherwise explicitly choose normalized.')
        return self


class ReviewIn(Strict):
    approve: bool
    note: str = Field(min_length=12, max_length=4000)

    @field_validator('note')
    @classmethod
    def rationale(cls, value):
        if len(value.strip()) < 12:
            raise ValueError('Provide a substantive independent review rationale.')
        return value.strip()


class WaveIn(Strict):
    definition_id: str = Field(min_length=1, max_length=100)
    label: str = Field(min_length=3, max_length=160)
    start_date: str
    end_date: str
    reporting_period: str | None = None

    @model_validator(mode='after')
    def dates(self):
        start, end = date.fromisoformat(self.start_date), date.fromisoformat(self.end_date)
        if start.isoformat() != self.start_date or end.isoformat() != self.end_date or end < start:
            raise ValueError('Use ISO dates and an end date on or after the start.')
        if self.reporting_period:
            if not re.fullmatch(r'20\d{2}-Q[1-4]', self.reporting_period):
                raise ValueError('An optional reporting period uses YYYY-Q1 through YYYY-Q4.')
            expected = lambda value: f'{value.year}-Q{(value.month - 1) // 3 + 1}'
            if expected(start) != self.reporting_period or expected(end) != self.reporting_period:
                raise ValueError('A mapped wave must lie entirely inside its reporting quarter.')
        return self


class AggregateRow(Strict):
    team_id: str = Field(min_length=1, max_length=100)
    item_key: str = Field(pattern=KEY)
    native_mean: float | None = Field(default=None, ge=-1e6, le=1e6)
    eligible_n: int = Field(ge=0, le=1000000)
    responded_n: int = Field(ge=0, le=1000000)
    valid_n: int = Field(ge=0, le=1000000)
    unscored_n: int = Field(default=0, ge=0, le=1000000)
    missing_n: int | None = Field(default=None, ge=0, le=1000000)

    @field_validator('native_mean', 'eligible_n', 'responded_n', 'valid_n', 'unscored_n', 'missing_n', mode='before')
    @classmethod
    def numeric_not_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError('Use numeric counts and scores, not boolean values.')
        return value

    @model_validator(mode='after')
    def counts(self):
        if self.missing_n is None:
            self.missing_n = self.responded_n - self.valid_n - self.unscored_n
        if self.missing_n < 0 or self.valid_n + self.unscored_n + self.missing_n != self.responded_n or self.responded_n > self.eligible_n:
            raise ValueError('Valid, unscored and missing counts must sum to respondents, which cannot exceed eligible staff.')
        if self.valid_n and self.native_mean is None:
            raise ValueError('A native mean is required when valid responses exist.')
        if not self.valid_n and self.native_mean is not None:
            raise ValueError('No valid responses means no mean, never a zero substitute.')
        if self.native_mean is not None and not math.isfinite(self.native_mean):
            raise ValueError('Native means must be finite.')
        return self


class RespondentRow(Strict):
    team_id: str = Field(min_length=1, max_length=100)
    respondent_id: str = Field(pattern=r'^[A-Za-z0-9_.:-]{1,100}$')
    item_key: str = Field(pattern=KEY)
    value: float | str | None = None
    eligible_n: int = Field(ge=1, le=1000000)

    @field_validator('value', 'eligible_n', mode='before')
    @classmethod
    def numeric_not_boolean(cls, value):
        if isinstance(value, bool):
            raise ValueError('Use numeric scores or registered unscored codes, not boolean values.')
        return value


class ImportIn(Strict):
    definition_id: str = Field(min_length=1, max_length=100)
    wave_id: str = Field(min_length=1, max_length=100)
    profile: Literal['aggregate', 'respondent']
    source_name: str = Field(default='measurement.json', min_length=1, max_length=200)
    rows: list[dict] = Field(min_length=1, max_length=20000)
    supersedes_id: str | None = None
    scoring_evidence: str = Field(default='', max_length=4000)


class EvidenceIn(Strict):
    measure_id: str = 'custom_growth_development'
    team_ids: list[str] = Field(default_factory=list, max_length=200)
    periods: list[str] = Field(default_factory=list, max_length=100)
    wave_ids: list[str] = Field(default_factory=list, max_length=100)
    instrument_id: str | None = None
    as_of_period: str | None = None
