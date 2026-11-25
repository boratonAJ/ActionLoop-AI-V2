from __future__ import annotations
from typing import Literal
from datetime import date
from pydantic import BaseModel, ConfigDict, Field, model_validator

class Strict(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, allow_inf_nan=False)

class LoginIn(Strict):
    email: str = Field(min_length=3,max_length=150)
    password: str = Field(min_length=1,max_length=250)

class PasswordIn(Strict):
    current_password: str = Field(min_length=1,max_length=250)
    new_password: str = Field(min_length=14,max_length=200)

class Context(Strict):
    period: str = Field(pattern=r'^20\d{2}-Q[1-4]$')
    team_ids: list[str] = Field(default_factory=list,max_length=100)
    department_id: str | None = None
    unit_id: str | None = None
    intervention_id: str | None = None
    revision: int = Field(default=0, ge=0)

class AskIn(Strict):
    question: str = Field(min_length=3,max_length=1200)
    context: Context
    live: bool = False

class ChartSpec(Strict):
    type: Literal['line','bar','scatter','heatmap','histogram','table']
    metric: Literal['engagement','dimensions','absence_rate','turnover_rate','productivity','quality','themes','attention','association','quadrant','learning','evaluation']

class VizPlan(Strict):
    filters: Context
    charts: list[ChartSpec]
    highlighted_team_ids: list[str]
    open_evidence: bool = True

class Answer(Strict):
    summary: str
    observations: list[str]
    possible_explanations: list[str]
    uncertainties: list[str]
    recommended_next_steps: list[str]

class AgentResponse(Strict):
    intent: Literal['attention','association','quadrant','feedback','recommendation','evaluation','learning','abstain']
    context: Context
    interpreted_question: str | None = None
    scope_label: str = 'Organization'
    correction: dict | None = None
    clarification: dict | None = None
    answer: Answer
    local_answer: Answer | None = None
    live_status: dict | None = None
    learning_support: dict | None = None
    visualization_plan: VizPlan
    evidence_ids: list[str]
    citations: list[dict]
    proposal: dict | None = None
    requires_human_approval: bool = True
    mode: str
    specialist_trace: list[dict]
    data: dict
    latency_ms: float
    provider: dict | None = None

class Costs(Strict):
    software: float = Field(default=0, ge=0, le=1e8)
    implementation: float = Field(default=0, ge=0, le=1e8)
    integration: float = Field(default=0, ge=0, le=1e8)
    training: float = Field(default=0, ge=0, le=1e8)
    management_time: float = Field(default=0, ge=0, le=1e8)
    evaluation: float = Field(default=0, ge=0, le=1e8)
    delivery: float = Field(default=0, ge=0, le=1e8)

class EvaluationPlan(Strict):
    outcome: Literal['engagement','absence_rate','turnover_rate','productivity','quality'] = 'absence_rate'
    method: Literal['pre_post','difference_in_differences','interrupted_time_series','matched_comparison'] = 'difference_in_differences'
    baseline_periods: list[str] = Field(min_length=1,max_length=12)
    followup_periods: list[str] = Field(min_length=1,max_length=12)
    comparison_team_ids: list[str] = Field(default_factory=list,max_length=30)
    assumptions: str = Field(min_length=12,max_length=2000)
    @model_validator(mode='after')
    def disjoint(self):
        if set(self.baseline_periods) & set(self.followup_periods): raise ValueError('Baseline and follow-up periods must not overlap.')
        if max(self.baseline_periods) >= min(self.followup_periods): raise ValueError('Follow-up must occur after the complete baseline.')
        return self

class ProposalIn(Strict):
    team_id: str = Field(max_length=100)
    title: str = Field(min_length=8,max_length=160)
    problem: str = Field(min_length=12,max_length=3000)
    mechanism: str = Field(min_length=12,max_length=2000)
    owner: str = Field(min_length=2,max_length=100)
    start_date: date
    end_date: date
    costs: Costs
    evidence_ids: list[str] = Field(min_length=1,max_length=30)
    evaluation_plan: EvaluationPlan
    risks: str = Field(min_length=10,max_length=2000)
    @model_validator(mode='after')
    def dates(self):
        if self.end_date < self.start_date: raise ValueError('End date cannot precede start date.')
        return self

class TransitionIn(Strict):
    status: Literal['submitted','under_review','approved','rejected','revision_requested','draft','active','completed','closed']
    version: int = Field(ge=1)
    reason: str = Field(min_length=10,max_length=2000)
    fidelity: float | None = Field(default=None, ge=0, le=100)
    completion_evidence: str | None = Field(default=None,max_length=3000)

class TaskIn(Strict):
    title: str = Field(min_length=4,max_length=160)
    owner: str = Field(min_length=2,max_length=100)
    due_date: date

class TaskUpdate(Strict):
    done: bool
    completion_note: str = Field(min_length=5,max_length=2000)

class ProgressIn(Strict):
    note: str = Field(min_length=10,max_length=2000)
    fidelity: float = Field(ge=0,le=100)

class ReviewIn(Strict):
    approve: bool
    note: str = Field(min_length=10,max_length=2000)

class LessonIn(Strict):
    evaluation_id: str
    text: str = Field(min_length=30,max_length=3000)

class DocumentIn(Strict):
    title: str = Field(min_length=5,max_length=160)
    body: str = Field(min_length=40,max_length=150000)
    roles: list[str] = Field(default_factory=list,max_length=8)
    team_ids: list[str] = Field(default_factory=list,max_length=100)
    parent_id: str | None = None

class ROIIn(Strict):
    costs: Costs
    benefit_unit: Literal['avoided_turnover','absence_hours','incremental_margin']
    units: float = Field(ge=-1e7,le=1e7)
    value_per_unit: float = Field(ge=0,le=1e7)
    attribution: float = Field(ge=0,le=1)
    assumptions: str = Field(min_length=20,max_length=2000)

class AnnotationIn(Strict):
    comment_id: str
    theme: str = Field(max_length=80)
    sentiment: Literal['positive','neutral','negative']
    submit: bool = True

class AdjudicationIn(Strict):
    comment_id: str
    theme: str = Field(max_length=80)
    reason: str = Field(min_length=10,max_length=2000)

class SettingsIn(Strict):
    deterioration: float = Field(ge=0,le=1)
    persistence: float = Field(ge=0,le=1)
    operational: float = Field(ge=0,le=1)
    dimensions: float = Field(ge=0,le=1)
    @model_validator(mode='after')
    def normalized(self):
        if abs(sum(self.model_dump().values())-1)>.001: raise ValueError('Attention weights must sum to one.')
        return self
