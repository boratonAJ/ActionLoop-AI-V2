from __future__ import annotations
from typing import Literal
from datetime import date
from pydantic import BaseModel, ConfigDict, Field, model_validator, model_serializer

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

class DashboardContext(Strict):
    org_id: str = Field(min_length=1, max_length=100)
    source_id: str = Field(min_length=1, max_length=100)
    metric: str = Field(min_length=1, max_length=100)
    filters: Context
    lag: int | None = Field(default=None, ge=0, le=4)
    method: Literal['correlation','fixed_effects'] | None = None

class OnboardingContext(Strict):
    dataset_id: str | None = Field(default=None, min_length=1, max_length=100)
    version: int | None = Field(default=None, ge=1)

    @model_validator(mode='after')
    def validate_selection(self):
        if (self.dataset_id is None) != (self.version is None):
            raise ValueError('Identify both the open dataset and its version.')
        return self


class GrowthContext(Strict):
    measure_id: str = Field(min_length=1, max_length=240)
    wave_ids: list[str] = Field(default_factory=list, max_length=24)
    filters: Context


class AskIn(Strict):
    question: str = Field(min_length=1,max_length=1200)
    context: Context
    live: bool = False
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100)
    reply_to: str | None = Field(default=None, min_length=1, max_length=100)
    choice_id: str | None = Field(default=None, min_length=1, max_length=220)
    dashboard_context: DashboardContext | None = None
    onboarding_context: OnboardingContext | None = None
    growth_context: GrowthContext | None = None

    @model_validator(mode='after')
    def validate_turn(self):
        if (self.reply_to and not self.conversation_id) or (self.choice_id and not self.reply_to):
            raise ValueError('A clarification choice must identify its conversation and prior turn.')
        if self.choice_id and (self.dashboard_context or self.growth_context):
            raise ValueError('A dashboard question starts from the dashboard filters, not a previous clarification.')
        if sum(item is not None for item in (self.dashboard_context,self.onboarding_context,self.growth_context)) > 1:
            raise ValueError('Choose one dashboard, growth measurement or dataset onboarding context.')
        return self

class ChartSpec(Strict):
    type: Literal['line','bar','scatter','heatmap','histogram','table']
    metric: Literal['engagement','participation','dimensions','absence_rate','turnover_rate','productivity','quality','customer_satisfaction','safety_incidents','themes','attention','association','quadrant','learning','evaluation','accountability','growth']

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

AgentIntent = Literal['attention','association','quadrant','feedback','recommendation','evaluation','learning','trend','comparison','drivers','dashboard','guidance','onboarding','accountability','abstain','growth']

class ClarificationChoice(Strict):
    id: str
    label: str

class Clarification(Strict):
    type: Literal['question_correction','scope','period','association_outcome','metric','comparison','intervention']
    prompt: str
    interpreted_question: str
    choices: list[ClarificationChoice]

class AnalyticalEvidence(Strict):
    scope: str
    period: str
    metric: str
    definition: str
    sample: str
    method: str
    baseline: str
    limitations: list[str]
    source_type: str

class RetrievalDetails(Strict):
    method: Literal['lexical','hybrid','lexical_fallback','not_run']
    status: Literal['matched','no_match','conflict','not_requested']
    fallback_reason: Literal['embedding_unavailable','index_mismatch'] | None = None

class AgentResponse(Strict):
    intent: AgentIntent
    context: Context
    conversation_id: str | None = None
    turn_id: str | None = None
    created_at: str | None = None
    interpreted_question: str | None = None
    scope_label: str = 'Organization'
    correction: dict | None = None
    clarification: Clarification | None = None
    dashboard_context: DashboardContext | None = None
    growth_context: GrowthContext | None = None
    analytical_evidence: AnalyticalEvidence | None = None
    retrieval: RetrievalDetails | None = None
    data_classification: Literal['synthetic','organizational'] | None = None
    follow_up_questions: list[str] = Field(default_factory=list)
    answer: Answer
    local_answer: Answer | None = None
    live_status: dict | None = None
    learning_support: dict | None = None
    visualization_plan: VizPlan
    evidence_ids: list[str]
    citations: list[dict]
    proposal: dict | None = None
    action_basis: dict | None = None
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

class MeasureReference(Strict):
    measure_id: str = Field(min_length=1, max_length=240)
    definition_version: str | int | None = None
    instrument_id: str | None = Field(default=None, min_length=1, max_length=100)


class GrowthTarget(Strict):
    # A nonnegative change magnitude in the measure's original unit, never a
    # universal success cutoff or a percentage of engaged employees.
    value: float = Field(ge=0, le=1e9)
    unit: str = Field(min_length=1, max_length=100)
    direction: Literal['higher','lower']
    basis: Literal['observed_change','adjusted_effect'] = 'observed_change'
    rationale: str = Field(min_length=20, max_length=3000)


class EvaluationPlan(Strict):
    outcome: Literal['engagement','absence_rate','turnover_rate','productivity','quality','custom_growth_development','registered_growth'] = 'absence_rate'
    method: Literal['pre_post','difference_in_differences','interrupted_time_series','matched_comparison'] = 'difference_in_differences'
    baseline_periods: list[str] = Field(default_factory=list,max_length=12)
    followup_periods: list[str] = Field(default_factory=list,max_length=12)
    comparison_team_ids: list[str] = Field(default_factory=list,max_length=100)
    assumptions: str = Field(min_length=12,max_length=2000)
    measure_reference: MeasureReference | None = None
    baseline_wave_ids: list[str] = Field(default_factory=list, max_length=24)
    followup_wave_ids: list[str] = Field(default_factory=list, max_length=24)
    target: GrowthTarget | None = None
    protocol_id: str | None = Field(default=None, min_length=1, max_length=100)

    @model_validator(mode='after')
    def disjoint(self):
        growth = self.outcome in ('custom_growth_development', 'registered_growth')
        if not growth and (self.measure_reference or self.baseline_wave_ids or self.followup_wave_ids or self.target or self.protocol_id):
            raise ValueError('Registered measures, waves, targets and growth protocols require a direct growth outcome.')
        if self.outcome == 'registered_growth' and not self.measure_reference:
            raise ValueError('Select the approved version of the registered growth measure.')
        if self.outcome == 'custom_growth_development' and self.measure_reference and self.measure_reference.measure_id != 'custom_growth_development':
            raise ValueError('Use registered_growth for a registered item or composite.')
        if self.baseline_wave_ids or self.followup_wave_ids:
            if self.baseline_periods or self.followup_periods:
                raise ValueError('Use explicit measurement waves or legacy quarters, not both.')
            if not growth or not self.baseline_wave_ids or not self.followup_wave_ids:
                raise ValueError('Select baseline and follow-up waves for the direct growth outcome.')
            if len(set(self.baseline_wave_ids)) != len(self.baseline_wave_ids) or len(set(self.followup_wave_ids)) != len(self.followup_wave_ids):
                raise ValueError('Each planned measurement wave must be unique.')
            if set(self.baseline_wave_ids) & set(self.followup_wave_ids):
                raise ValueError('Baseline and follow-up waves must not overlap.')
            return self
        if not self.baseline_periods or not self.followup_periods:
            raise ValueError('Select at least one baseline and follow-up quarter.')
        if len(set(self.baseline_periods)) != len(self.baseline_periods) or len(set(self.followup_periods)) != len(self.followup_periods):
            raise ValueError('Each planned quarter must be unique.')
        if set(self.baseline_periods) & set(self.followup_periods): raise ValueError('Baseline and follow-up periods must not overlap.')
        if max(self.baseline_periods) >= min(self.followup_periods): raise ValueError('Follow-up must occur after the complete baseline.')
        return self

    @model_serializer(mode='wrap')
    def preserve_legacy_shape(self, handler):
        value = handler(self)
        if self.outcome not in ('custom_growth_development', 'registered_growth'):
            for key in ('measure_reference','baseline_wave_ids','followup_wave_ids','target','protocol_id'):
                value.pop(key, None)
        return value

class ProposalIn(Strict):
    team_id: str = Field(max_length=100)
    title: str = Field(min_length=8,max_length=160)
    problem: str = Field(min_length=12,max_length=3000)
    mechanism: str = Field(min_length=12,max_length=2000)
    owner: str = Field(min_length=2,max_length=100)
    start_date: date
    end_date: date
    review_date: date | None = None
    safeguards: str | None = Field(default=None, min_length=12, max_length=2000)
    insight_id: str | None = Field(default=None, max_length=100)
    costs: Costs
    evidence_ids: list[str] = Field(min_length=1,max_length=30)
    evaluation_plan: EvaluationPlan
    risks: str = Field(min_length=10,max_length=2000)
    @model_validator(mode='after')
    def dates(self):
        if self.end_date < self.start_date: raise ValueError('End date cannot precede start date.')
        if self.review_date and self.review_date < self.end_date: raise ValueError('Review date cannot precede the intervention end date.')
        return self

class InsightIn(Strict):
    turn_id: str = Field(min_length=1, max_length=100)
    verification_note: str = Field(min_length=12, max_length=2000)

Disposition = Literal['continue','adapt','stop','inconclusive']

class TransitionIn(Strict):
    status: Literal['submitted','under_review','approved','rejected','revision_requested','draft','active','completed','closed']
    version: int = Field(ge=1)
    reason: str = Field(min_length=10,max_length=2000)
    fidelity: float | None = Field(default=None, ge=0, le=100)
    completion_evidence: str | None = Field(default=None,max_length=3000)
    disposition: Disposition | None = None
    evaluation_id: str | None = Field(default=None, max_length=100)

    @model_validator(mode='after')
    def close_with_evaluation(self):
        if self.status == 'closed' and (not self.disposition or not self.evaluation_id):
            raise ValueError('Closing an intervention requires one disposition and its evaluation.')
        if self.status != 'closed' and (self.disposition or self.evaluation_id):
            raise ValueError('Record the disposition with the final review.')
        return self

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
    event_type: Literal['check_in','concurrent_event'] = 'check_in'
    event_date: date | None = None

    @model_validator(mode='after')
    def event_needs_date(self):
        if self.event_type == 'concurrent_event' and not self.event_date:
            raise ValueError('A concurrent event needs the date it occurred.')
        return self

class ReviewIn(Strict):
    approve: bool
    note: str = Field(min_length=10,max_length=2000)

class LessonIn(Strict):
    evaluation_id: str
    text: str = Field(min_length=30,max_length=3000)
    category: Literal['outcome','implementation','measurement_gap'] = 'outcome'
    next_action: str = Field(default='', max_length=3000)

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
