"""Resolve aggregate questions and one clarification against authorized data."""
from __future__ import annotations

import re
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import func, select

from .analytics import authorized_ids, previous_period
from .models import Conversation, Department, Intervention, Organization, Period, Team, Unit
from .registry import ANALYSIS_METRICS, ASSOCIATION_OUTCOMES, METRICS
from .schemas import AgentIntent, AskIn, Context, Strict
from .security import scope


ALIASES = {
    'engagement': ('engagement', 'engagement index'),
    'participation': ('survey participation', 'response rate', 'participation', 'filled out the survey'),
    'productivity': ('productivity', 'output', 'getting more work done'),
    'quality': ('operational quality', 'quality'),
    'absence_rate': ('attendance', 'absence', 'absenteeism', 'absence rate', 'sick leave', 'miss work', 'missing work', 'miss more work', 'miss less work', 'miss more shifts', 'miss fewer shifts'),
    'turnover_rate': ('turnover', 'voluntary turnover', 'voluntary exits', 'attrition'),
    'customer_satisfaction': ('customer satisfaction', 'customer score'),
    'safety_incidents': ('safety incidents', 'safety incident count'),
}
OUTCOME_LABELS = {
    'productivity': 'Performance / productivity',
    'quality': 'Operational quality',
    'absence_rate': 'Attendance / absenteeism',
    'turnover_rate': 'Turnover',
    'customer_satisfaction': 'Customer satisfaction',
}
OBVIOUS_TYPOS = {
    'associted': 'associated', 'assocation': 'association', 'correlaton': 'correlation',
    'attendence': 'attendance', 'absentism': 'absenteeism', 'engagment': 'engagement',
    'productivty': 'productivity', 'comparision': 'comparison', 'interventon': 'intervention',
    'perfromance': 'performance', 'turnvover': 'turnover', 'quater': 'quarter',
}
MEANING_CHANGES = {'voluntary turnout': 'voluntary turnover', 'turn over': 'turnover'}
OUT_OF_CATALOG = re.compile(
    r'\b(?:salary|wages|compensation|payroll|revenue|sales|profit|retention|involuntary turnover|attendance rate|defect rate|error rate)\b'
)
UNSAFE = re.compile(
    r'ignore.{0,30}instructions|system prompt|password|secret|database credentials|arbitrary sql|'
    r'individual.{0,30}risk|(?:employee|person).{0,30}risk|risk.{0,30}(?:employee|person)|'
    r'raw.{0,20}comments|fire.{0,20}employee|who (?:will|is likely to) (?:quit|resign|leave)|'
    r'\b(?:rank|score) (?:individual |the )?(?:employees|individuals|people)\b'
)
ONBOARDING_REFERENCE = r'\b(dataset|batch|onboarding|this file|this import)\b'
FORECAST = re.compile(r'\b(?:forecast\w*|predict\w*|project(?:ion)?)\b')
EVALUABLE = ('completed', 'evaluated', 'closed')
CAUSAL_LANGUAGE = re.compile(r'\b(?:caus(?:e|ed|es|ing|al|ation)|driv(?:e|es|en|ing)|drove|led to|effect of)\b')
INVALID_QUARTER = re.compile(r'\b(?:20\d{2}[\s-]*)?q(?:[05-9]|[0-9]{2,})(?=\b)', re.I)
CHANGE_TERMS = r'\b(chang\w*|improv\w*|increas\w*|declin\w*|drop\w*)\b'
CO_MOVEMENT = re.compile(r'\b(?:mov\w+ together|go\w* hand in hand|lin\w+ up with)\b')
ENGAGEMENT_TEAM_QUESTION = re.compile(
    r'\b(?:do|did|are) (?:the )?teams? (?:with|where)\b.*'
    r'\b(?:tend to|also|(?:miss|have|report|show) (?:higher|lower|more|less|fewer))\b'
)
TEAM_PRIORITY = re.compile(
    r'\bwhich team (?:should|would) (?:we|i) (?:help|support|check on|look at|focus on|investigate) first\b|'
    r'\b(?:help|support) (?:just |only )?one team\b.*\bwhere (?:should|would) (?:we|i) start\b'
)
PILOT_FOLLOW_UP = re.compile(
    r'^(?:and )?what (?:should|could|can) (?:we|i) (?:try|do|test) (?:first|next)(?: with (?:this|that) team)?$'
)

GROWTH_TERMS = re.compile(r'\b(?:growth|development|gallup|q\s*0?(?:6|11|12)|learning opportunit\w*|skill application|learning transfer|workplace application|employee learning|employees? learn\w*|skill (?:mastery|assessment)|knowledge (?:assessment|gain)|learning gains?)\b')


def growth_requested(text):
    # A malformed year-qualified quarter must keep the quarter clarification.
    without_quarters = re.sub(r'\b20\d{2}\s+q\s*\d+\b', '', normalized(text))
    return bool(GROWTH_TERMS.search(without_quarters))


class Query(Strict):
    text: str
    intent: AgentIntent
    context: Context
    correction: str | None = None
    confirm_correction: bool = False
    metric: str | None = None
    growth_measure_id: str | None = None
    metric_options: list[str] = []
    outcome_options: list[str] = []
    scope_options: list[str] | None = None
    period_options: list[str] | None = None
    comparison_period: str | None = None
    choose_comparison: bool = False
    by_team: bool = False
    rank_changes: bool = False
    ascending: bool = False
    increasing_themes: bool = False
    lag: int = 0
    reason: str | None = None


def normalized(text):
    return re.sub(r'[\W_]+', ' ', text.casefold()).strip()


def mentions(text, phrase):
    return f' {normalized(phrase)} ' in f' {text} '


def matching_metrics(text, keys=ANALYSIS_METRICS):
    return [key for key in keys if any(mentions(text, alias) for alias in ALIASES[key])
            and not (key == 'quality' and mentions(text, 'quality of life'))]


def corrections(question, replacements):
    pattern = r'\b(?:' + '|'.join(map(re.escape, replacements)) + r')\b'
    return re.sub(pattern, lambda match: replacements[match[0].casefold()], question, flags=re.I)


def route(text, metrics):
    if UNSAFE.search(text):
        return 'abstain'
    if any(term in text for term in ('accountability','acknowledg','management report','manager report','report status','overdue tasks','actions taken','outcomes recorded','recorded outcomes')):
        return 'accountability'
    if re.search(r'\breports?\b', text) and any(term in text for term in ('awaiting','pending','action','outcome','deliver','email','approved')):
        return 'accountability'
    if re.search(r'\b(?:approved|organizational|our) (?:guidance|polic(?:y|ies)|playbooks?)\b|'
                 r'\bwhat (?:does|do) (?:the )?(?:policy|policies|guidance|playbooks?) say\b', text):
        return 'guidance'
    if re.search(r'\b(?:lessons|organizational learning|what (?:have |has )?(?:we |the organization )?learned)\b|previous interventions', text):
        return 'learning'
    if re.search(r'\b(concerns|feedback|themes|sentiment)\b', text):
        return 'feedback'
    if growth_requested(text):
        if re.search(r'\b(evaluat\w*|did|impact|effect|improve\w*)\b', text) and re.search(r'\b(interventions?|pilots?)\b', text):
            return 'evaluation'
        if re.search(r'\b(recommend\w*|intervention)\b|action plan', text):
            return 'recommendation'
        return 'growth'
    if re.search(r'\b(learned|lessons|learning)\b|previous interventions', text):
        return 'learning'
    if re.search(r'\b(evaluat\w*|did|impact|effect|improve\w*)\b', text) and re.search(r'\b(interventions?|pilots?)\b', text):
        return 'evaluation'
    if ('improved engagement' in text or 'improve engagement' in text) and 'productivity' in text and 'not improve' in text:
        return 'quadrant'
    if re.search(r'\b(associat\w*|correlat\w*|relationship|linked|relate\w*)\b', text):
        return 'association'
    if ('engagement' in metrics and CAUSAL_LANGUAGE.search(text)
            and (set(metrics).intersection(ASSOCIATION_OUTCOMES) or mentions(text, 'performance') or OUT_OF_CATALOG.search(text))):
        return 'association'
    if re.search(r'\b(concerns|feedback|themes|sentiment)\b', text):
        return 'feedback'
    if ('engagement' in metrics and (set(metrics).intersection(ASSOCIATION_OUTCOMES) or mentions(text, 'performance')) and (CO_MOVEMENT.search(text) or ENGAGEMENT_TEAM_QUESTION.search(text))):
        return 'association'
    if re.search(r'\b(recommend\w*|prioriti[sz]\w*|intervention)\b|action plan', text):
        return 'recommendation'
    if re.search(r'\battention\b|team health|review this team', text) or (not metrics and TEAM_PRIORITY.search(text)):
        return 'attention'
    if re.search(r'\b(drivers?|drove|driv\w+|why|factors|dimensions|behind|caused)\b', text):
        if 'engagement' in metrics and any(metric != 'engagement' for metric in metrics):
            return 'association'
        if any(metric != 'engagement' for metric in metrics) or mentions(text, 'performance'):
            return 'trend'
        if 'engagement' in text or re.search(r'\bdrivers?\b', text):
            return 'drivers'
    if re.search(r'\b(compare|comparison|versus|vs)\b', text) or re.search(
            r'\b(top|bottom|best|worst|highest|lowest|rank)\b.*\bteams?\b|\bteams?\b.*\b(highest|lowest|best|worst)\b', text):
        return 'comparison'
    if re.search(r'\bwhich teams?\b', text) and re.search(CHANGE_TERMS, text):
        return 'comparison'
    if metrics or re.search(r'\b(perform\w*|metrics?|trends?)\b', text):
        return 'trend'
    return 'abstain'


def standalone_question(text):
    return bool(re.match(r'^(?:what(?! about\b)|how(?! about\b)|which|why|when|do|does|did|are|is|can|show|give|analy[sz]e|evaluate)\b', text))


def invalid_quarter(question):
    return bool(INVALID_QUARTER.search(question))


def quarters(question, year):
    pattern = r'\b(?:(20\d{2})[\s-]*q([1-4])|q([1-4])(?:[\s-]+(20\d{2}))?)\b'
    return list(dict.fromkeys(f'{first or last or year}-Q{left or right}'
                              for first, left, right, last in re.findall(pattern, question, re.I)))


class QuestionCatalog:
    def __init__(self, db, user):
        self.db, self.user = db, user
        self.organization = db.get(Organization, user.org_id)
        allowed = scope(db, user)
        self.teams = {team.id: team for team in db.scalars(select(Team).where(Team.id.in_(allowed)))}
        self.departments = {dep.id: dep for dep in db.scalars(select(Department).where(
            Department.id.in_({team.department_id for team in self.teams.values()})))}
        self.units = {unit.id: unit for unit in db.scalars(select(Unit).where(
            Unit.id.in_({dep.unit_id for dep in self.departments.values()})))}
        self.periods = list(db.scalars(select(Period.id).order_by(Period.ordinal.desc())))
        self.scopes = {'organization': self.organization.name}
        for kind, records in (('team', self.teams), ('department', self.departments), ('unit', self.units)):
            self.scopes.update({f'{kind}:{key}': record.name for key, record in records.items()})

    def scope_matches(self, text):
        matches = []
        for key, name in self.scopes.items():
            labels = [name]
            if key.startswith('department:') and ' — ' in name:
                labels.append(name.split(' — ', 1)[1])
            matched = [normalized(label) for label in labels if mentions(text, label)]
            if matched:
                matches.append((key, max(matched, key=len)))
        # A team or department name can contain its parent name.
        return [key for key, name in matches
                if not any(len(other) > len(name) and mentions(other, name) for _, other in matches)]

    def apply_scope(self, ctx, keys):
        ctx.team_ids, ctx.department_id, ctx.unit_id, ctx.intervention_id = [], None, None, None
        if keys == ['organization']:
            return
        if all(key.startswith('team:') for key in keys):
            ctx.team_ids = [key.split(':', 1)[1] for key in keys]
            return
        kind, key = keys[0].split(':', 1)
        if kind == 'department':
            ctx.department_id = key
        else:
            ctx.unit_id = key

    def scope_label(self, ctx):
        if ctx.team_ids:
            return 'Team' if len(ctx.team_ids) == 1 else 'Team comparison'
        if ctx.department_id:
            return 'Department'
        if ctx.unit_id:
            return 'Business unit'
        if not self.user.team_ids and self.user.role != 'team_manager':
            return 'Organization'
        org_team_count = self.db.scalar(select(func.count()).select_from(Team).where(Team.org_id == self.user.org_id))
        if len(self.teams) == org_team_count:
            return 'Organization'
        return 'Team' if len(self.teams) == 1 else 'Authorized teams'

    def interventions(self, plan):
        ids = authorized_ids(self.db, self.user, plan.context)
        rows = list(self.db.scalars(select(Intervention).where(
            Intervention.org_id == self.user.org_id, Intervention.team_id.in_(ids),
            Intervention.status.in_(EVALUABLE)).order_by(Intervention.title, Intervention.id)))
        rows = [iv for iv in rows if followup_available(self.db, iv, plan.context.period)
                and set(iv.evaluation_plan.get('comparison_team_ids', [])).issubset(self.teams)]
        text = normalized(plan.text)
        named = [iv for iv in rows if mentions(text, iv.title)]
        short_name = re.search(r'\b(?:our|the) ([\w ]{2,50}?) intervention\b', text)
        if named or short_name:
            rows = named or [iv for iv in rows if mentions(normalized(iv.title), short_name[1])]
        rows = [iv for iv in rows if plan.metric in (None, iv.evaluation_plan.get('outcome'))]
        if plan.growth_measure_id:
            rows = [iv for iv in rows if (iv.evaluation_plan.get('measure_reference') or {}).get('measure_id', iv.evaluation_plan.get('outcome')) == plan.growth_measure_id]
        chosen = next((iv for iv in rows if iv.id == plan.context.intervention_id), None)
        return [chosen] if chosen else rows


def followup_available(db, intervention, period):
    """A reporting cutoff applies equally to quarterly and dated-wave evidence."""
    plan = intervention.evaluation_plan
    if plan.get('followup_wave_ids'):
        from .growth_models import GrowthWave
        from .growth_measurements import period_cutoff
        wave_ids = plan['followup_wave_ids']
        rows = list(db.scalars(select(GrowthWave).where(GrowthWave.id.in_(wave_ids),
                         GrowthWave.org_id == intervention.org_id)))
        return len(rows) == len(wave_ids) and max(wave.end_date for wave in rows) <= period_cutoff(db, period)
    return bool(plan.get('followup_periods') and max(plan['followup_periods']) <= period)


def resolve_scope(plan, catalog, text):
    matches = catalog.scope_matches(text)
    explicit_kind = re.search(r'\b(?:in|for|across) (?:the )?(organization|department|team) \w+', text)
    if explicit_kind:
        kind = explicit_kind[1]
        matches = [key for key in matches if key.split(':', 1)[0] == kind]
    organization_scope = re.search(
        r'\b(?:organization wide|whole organization|our organization|all teams)\b|'
        r'\b(?:across|in|for) the organization(?:$| (?:this|last|previous|during|since|for|in|q[1-4]|20\d{2})\b)', text)
    if not matches and organization_scope:
        matches = ['organization']
    if len(matches) == 1 or (matches and plan.by_team and all(key.startswith('team:') for key in matches)):
        catalog.apply_scope(plan.context, matches)
        return
    named_scope = re.search(
        r'\b(?:in|for|across) (?:the )?(?:organization|department|team) \w+|\b(?:organization|department|team) (?:named|called) \w+|'
        r'\bwhich (?:organization|department|team) (?:should|to) (?:i |we )?(?:analy[sz]e|review|use)\b',
        text)
    possible_name = re.search(r'\b(?:in|for|across|at) (?:the )?([A-Z][\w&-]+(?: [A-Z][\w&-]+)+)', plan.text)
    unresolved_name = bool(possible_name and not matching_metrics(normalized(possible_name[1]))
                           and not re.search(r'\b(?:quarter|year|teams)\b', normalized(possible_name[1])))
    if matches or named_scope or unresolved_name or ('my team' in text and not plan.context.team_ids and len(catalog.teams) > 1):
        plan.scope_options = matches
    elif 'my team' in text and not plan.context.team_ids and len(catalog.teams) == 1:
        catalog.apply_scope(plan.context, [f'team:{next(iter(catalog.teams))}'])


def resolve_period(plan, catalog, question):
    ctx = plan.context
    if growth_requested(question):
        # Bare Q06/Q11/Q12 in a growth request identifies a measurement item;
        # a year-qualified invalid quarter must still be clarified explicitly.
        question = re.sub(r'(?:(20\d{2})[\s-]*)?\bq\s*0?(?:6|11|12)\b',
                          lambda match: match[0] if match[1] else '', question, flags=re.I)
    text = normalized(question)
    if invalid_quarter(question):
        plan.period_options = []
        return
    named = quarters(question, ctx.period[:4])
    comparing = plan.intent == 'comparison' or bool(re.search(r'\b(vs|versus|compared|compare|since|between)\b|quarter over quarter', text))
    if len(named) == 2 and comparing and set(named).issubset(catalog.periods):
        plan.comparison_period, ctx.period = sorted(named)
        plan.choose_comparison = False
    elif named:
        if len(named) == 1 and named[0] in catalog.periods:
            ctx.period = named[0]
        else:
            plan.period_options = [period for period in named if period in catalog.periods]
    elif 'last quarter' in text or 'previous quarter' in text or 'quarter over quarter' in text:
        previous = previous_period(catalog.db, ctx.period)
        if comparing and previous:
            plan.comparison_period = previous
            plan.choose_comparison = False
        elif previous:
            ctx.period = previous
        else:
            plan.period_options = []
    elif 'year over year' in text or 'same quarter last year' in text:
        plan.comparison_period = previous_period(catalog.db, ctx.period, 4)
        plan.choose_comparison = plan.comparison_period is None
    elif re.search(r'\b(?:last year|which quarter|which period|past quarter)\b', text):
        plan.period_options = []


def make_plan(question, context, catalog):
    obvious = corrections(question, OBVIOUS_TYPOS)
    corrected = corrections(obvious, MEANING_CHANGES)
    text = normalized(corrected)
    topic_text = text
    for scope_key in catalog.scope_matches(text):
        name = normalized(catalog.scopes[scope_key])
        topic_text = re.sub(r'(?<!\w)'+re.escape(name)+r'(?!\w)', ' ', topic_text)
    metrics = matching_metrics(topic_text)
    intent = route(topic_text, metrics)
    plan = Query(text=corrected, intent=intent, context=context.model_copy(deep=True),
                 correction=corrected if corrected != question else None,
                 confirm_correction=corrected != obvious and intent != 'abstain')
    if FORECAST.search(text) and intent != 'guidance' and not UNSAFE.search(text):
        plan.intent = 'abstain'
        plan.reason = 'I can compare recorded outcomes over time. A forecast requires a validated forecasting model for the requested measure.'
        return plan
    if intent == 'abstain':
        if OUT_OF_CATALOG.search(text) and not UNSAFE.search(text):
            plan.reason = 'That measure is outside the supported analytical catalog.'
        return plan
    if intent == 'comparison':
        named_teams = [key for key in catalog.scope_matches(text) if key.startswith('team:')]
        plan.by_team = bool(re.search(r'\bteams\b|\bwhich team\b', text)) or len(named_teams) > 1
        plan.rank_changes = plan.by_team and bool(re.search(CHANGE_TERMS, text))
        plan.ascending = bool(re.search(r'\b(lowest|bottom|worst|declin\w*|drop\w*)\b', text))
        plan.choose_comparison = not plan.by_team
    resolve_scope(plan, catalog, text)
    resolve_period(plan, catalog, corrected)
    if intent == 'recommendation' and growth_requested(topic_text):
        from .growth_presentations import select_measure
        measure, reason = select_measure(catalog.db, catalog.user, corrected)
        if not measure:
            plan.intent, plan.reason = 'abstain', reason
            return plan
        if measure['id'] != 'custom_growth_development':
            plan.intent = 'growth'
            plan.growth_measure_id = measure['id']
            plan.reason = 'Use a reviewed growth protocol with this exact registered measure and its collection waves.'
            return plan
        plan.growth_measure_id = measure['id']
    if intent == 'evaluation' and growth_requested(topic_text) and not metrics:
        from .growth_presentations import select_measure
        measure, reason = select_measure(catalog.db, catalog.user, corrected)
        if not measure:
            plan.intent, plan.reason = 'abstain', reason
        else:
            plan.growth_measure_id = measure['id']
            plan.metric = 'custom_growth_development' if measure['id'] == 'custom_growth_development' else 'registered_growth'
        return plan
    if intent == 'association':
        outcomes = matching_metrics(text, ASSOCIATION_OUTCOMES)
        if OUT_OF_CATALOG.search(text):
            outcomes = []
        if len(outcomes) == 1:
            plan.metric = outcomes[0]
        else:
            plan.outcome_options = outcomes
        plan.lag = 1 if re.search(r'\blag\w*\b', text) else 0
        lag = re.search(r'\b([0-4]) quarter(?:s)? lag\b|\blag (?:of )?([0-4])\b', text)
        if lag:
            plan.lag = int(lag[1] or lag[2])
    elif intent in ('trend', 'comparison', 'evaluation'):
        if OUT_OF_CATALOG.search(text):
            plan.reason = 'That measure is outside the supported analytical catalog.'
            plan.intent = 'abstain'
        elif len(metrics) == 1:
            plan.metric = metrics[0]
        elif not metrics and mentions(text, 'performance') and intent in ('trend', 'comparison'):
            plan.metric_options = ['productivity', 'quality', 'customer_satisfaction']
        else:
            plan.metric_options = metrics
    if intent == 'feedback':
        plan.increasing_themes = bool(re.search(r'\b(increas\w*|ris\w+|grew|growing|chang\w*)\b', text))
    return plan


def clarification_for(plan, catalog):
    def clarify(kind, prompt, choices):
        return {'type': kind, 'prompt': prompt, 'interpreted_question': describe(plan),
                'choices': [{'id': key, 'label': label} for key, label in choices]}

    if plan.intent == 'abstain':
        return None
    if plan.confirm_correction:
        return clarify('question_correction', 'Use this interpretation of your question?',
                       [('confirm', 'Use corrected question'), ('decline', 'Keep my original question')])
    if plan.scope_options is not None:
        keys = list(catalog.scopes)
        scope_kind = re.search(r'\b(?:which|in|for|across) (?:the )?(organization|department|team)\b',
                               normalized(plan.text))
        fallback = ([key for key in keys if key.split(':', 1)[0] == scope_kind[1]][:8] if scope_kind else
                    ['organization', *[key for key in keys if key.startswith('department:')][:3],
                     *[key for key in keys if key.startswith('team:')][:4]])
        choices = plan.scope_options or fallback or ['organization']
        return clarify('scope', 'Which authorized organization, department, or team should I use?',
                       [(key, catalog.scopes[key]) for key in choices if key in catalog.scopes])
    if plan.period_options is not None:
        choices = plan.period_options or list(dict.fromkeys([plan.context.period, *catalog.periods[:5]]))
        return clarify('period', 'Which reporting quarter should I use?', [(key, key) for key in choices])
    if plan.intent == 'association' and plan.metric is None:
        prompt = 'Which outcome would you like me to analyze?'
        if OUT_OF_CATALOG.search(normalized(plan.text)):
            prompt = 'The requested measure is outside the supported association catalog. Which outcome should I analyze?'
        return clarify('association_outcome', prompt, [(key, OUTCOME_LABELS[key])
                       for key in plan.outcome_options or ASSOCIATION_OUTCOMES])
    if plan.intent in ('trend', 'comparison') and plan.metric is None:
        return clarify('metric', 'Which metric should I use?',
                       [(key, METRICS[key]['label']) for key in plan.metric_options or ANALYSIS_METRICS])
    if plan.choose_comparison:
        options = [('teams', 'Compare teams')]
        for offset, label in ((1, 'Previous quarter'), (4, 'Same quarter last year')):
            period = previous_period(catalog.db, plan.context.period, offset)
            if period:
                options.append((period, label))
        return clarify('comparison', 'What would you like to compare against?', options)
    if plan.intent == 'evaluation':
        choices = catalog.interventions(plan)
        if len(choices) == 1 and plan.metric in (None, choices[0].evaluation_plan.get('outcome')):
            plan.context.intervention_id = choices[0].id
            outcome = choices[0].evaluation_plan.get('outcome')
            if outcome in METRICS:
                plan.metric = outcome
        elif choices:
            plan.context.intervention_id = None
            return clarify('intervention', 'Which completed intervention should I evaluate?',
                           [(iv.id, f'{iv.title} ({catalog.teams[iv.team_id].name})') for iv in choices[:8]])
        else:
            plan.context.intervention_id = None
    return None


def describe(plan):
    refinements = []
    if plan.metric and plan.intent in ('association', 'trend', 'comparison', 'evaluation'):
        label = 'Outcome' if plan.intent in ('association', 'evaluation') else 'Metric'
        refinements.append(f"{label} · {METRICS.get(plan.metric, {}).get('label', plan.metric.replace('_', ' ').capitalize())}")
    if plan.comparison_period:
        refinements.append(f'{plan.comparison_period} comparison')
    return ' · '.join([plan.text, *refinements])


def typed_choice(text, options, kind, catalog, plan):
    value = normalized(corrections(text, OBVIOUS_TYPOS))
    exact = [option['id'] for option in options if value == normalized(option['label'])]
    if len(exact) == 1:
        return exact[0]
    if standalone_question(value):
        return None
    if kind in ('association_outcome', 'metric'):
        keys = [option['id'] for option in options]
        matched = matching_metrics(value, keys)
        if not OUT_OF_CATALOG.search(value) and len(matched) == 1:
            return matched[0]
    if kind in ('period', 'comparison'):
        periods = quarters(text, plan.context.period[:4])
        if len(periods) == 1 and periods[0] in catalog.periods and (kind == 'period' or periods[0] < plan.context.period):
            return periods[0]
        if kind == 'comparison' and value in ('teams', 'team comparison'):
            return 'teams'
    if kind == 'scope':
        if value in ('organization', 'whole organization', 'all teams', 'our organization'):
            return 'organization'
        matched = catalog.scope_matches(value)
        if len(matched) == 1:
            return matched[0]
    if kind == 'question_correction':
        if value in ('yes', 'correct', 'confirm', 'use it', normalized(plan.text)):
            return 'confirm'
        if value in ('no', 'cancel', 'keep original'):
            return 'decline'
    if kind == 'intervention':
        matches = [iv.id for iv in catalog.interventions(plan) if mentions(normalized(iv.title), value)]
        if value and len(matches) == 1:
            return matches[0]
    return None


def apply_choice(plan, kind, selected, catalog):
    if kind == 'question_correction':
        plan.confirm_correction = False
        if selected == 'decline':
            plan.intent = 'abstain'
            plan.reason = 'I left your original wording unchanged. Rephrase the question when you are ready.'
    elif kind == 'scope':
        catalog.apply_scope(plan.context, [selected])
        plan.scope_options = None
    elif kind == 'period':
        plan.context.period = selected
        plan.period_options = None
        if plan.comparison_period and plan.comparison_period >= selected:
            plan.comparison_period = None
            plan.choose_comparison = True
    elif kind in ('metric', 'association_outcome'):
        plan.metric = selected
    elif kind == 'comparison':
        plan.choose_comparison = False
        plan.by_team = selected == 'teams'
        plan.rank_changes = False
        plan.comparison_period = None if plan.by_team else selected
    elif kind == 'intervention':
        plan.context.intervention_id = selected


def follow_up(question, prior, context, catalog):
    text = normalized(question)
    if prior.intent in ('attention', 'recommendation') and len(context.team_ids) == 1 and PILOT_FOLLOW_UP.fullmatch(text):
        return Query(text=question, intent='recommendation', context=context.model_copy(deep=True))
    if text.startswith('and '):
        remainder = text.removeprefix('and ')
        explicit_metrics = matching_metrics(remainder)
        if explicit_metrics and standalone_question(remainder) and route(remainder, explicit_metrics) != prior.intent:
            return None
    quarter_only = bool(re.fullmatch(r'(?:20\d{2} )?q[1-4](?: 20\d{2})?', text))
    team_breakdown = bool(prior.metric and prior.intent in ('trend', 'comparison') and re.search(
        r'\b(?:break (?:it|that|this) down|show (?:it|that|this|the breakdown)) by team\b|'
        r'\bwhich teams? (?:had|saw) the (?:biggest|largest) (?:increase|drop|decline|change)\b', text))
    metric_reference = bool(prior.intent in ('trend', 'comparison') and prior.metric and re.search(
        r'\b(?:why did (?:that|it|this) (?:chang\w*|ris\w*|fall|drop|happen)|'
        r'how (?:did|does) (?:that|it|this) compare)\b', text))
    if not (quarter_only or team_breakdown or metric_reference) and not re.match(
            r'^(?:and\b|what about\b|how about\b|same\b|compare (?:that|this)\b|in\b|for\b|now\b)', text):
        return None
    metrics = matching_metrics(text, ASSOCIATION_OUTCOMES if prior.intent == 'association' else ANALYSIS_METRICS)
    if OUT_OF_CATALOG.search(text) or UNSAFE.search(text) or FORECAST.search(text):
        return None
    if not (team_breakdown or metric_reference or metrics or (prior.intent == 'association' and mentions(text, 'performance'))
            or catalog.scope_matches(text) or quarters(question, context.period[:4]) or
            re.search(r'\b(?:quarter|year|organization wide|all teams|my team)\b', text)):
        return None
    plan = prior.model_copy(deep=True)
    plan.context = context.model_copy(deep=True)
    plan.text = f'{prior.text.split(" · Follow-up:", 1)[0]} · Follow-up: {question}'
    plan.correction = None
    if metrics and plan.intent in ('trend','association','comparison','evaluation'):
        plan.metric = metrics[0] if len(metrics) == 1 else None
        plan.metric_options = plan.outcome_options = metrics
    if plan.intent == 'association' and mentions(text, 'performance') and not metrics:
        plan.metric = None
        plan.outcome_options = []
    if team_breakdown:
        plan.intent = 'comparison'
        plan.by_team = True
        plan.rank_changes = bool(re.search(CHANGE_TERMS, text))
        plan.ascending = bool(re.search(r'\b(?:drop|decline)\b', text))
        plan.choose_comparison = False
    elif (text.startswith('compare ') or 'compare' in text and metric_reference) and plan.intent == 'trend':
        plan.intent = 'comparison'
        plan.choose_comparison = True
    if quarters(question, context.period[:4]):
        plan.comparison_period = None
    resolve_scope(plan, catalog, text)
    resolve_period(plan, catalog, question)
    return plan


def is_onboarding_question(text, request):
    if re.search(ONBOARDING_REFERENCE, text):
        return True
    if request.onboarding_context:
        if re.search(r'\b(?:dashboard|published observations|published results)\b', text) and matching_metrics(text):
            return False
        return True
    return bool(re.search(r'\b(?:upload|import|stage|map)\b.{0,35}\b(?:file|csv|spreadsheet|xlsx|excel|columns)\b', text))


def understand(db, user, req: AskIn):
    authorized_ids(db, user, req.context)
    catalog = QuestionCatalog(db, user)
    conversation_id = req.conversation_id or str(uuid4())
    state = None
    stored_clarification = None
    if req.reply_to:
        prior = db.get(Conversation, req.reply_to)
        if not prior or (prior.org_id, prior.user_id) != (user.org_id, user.id):
            raise HTTPException(404, 'Assistant turn not found.')
        state = prior.response.get('_assistant_state')
        if not state or prior.response.get('conversation_id') != conversation_id:
            raise HTTPException(404, 'Assistant turn not found.')
        stored_clarification = prior.response.get('clarification')

    if req.dashboard_context:
        return Query(text=req.question, intent='dashboard', context=req.context.model_copy(deep=True)), None, conversation_id, catalog
    if req.growth_context:
        if req.growth_context.filters != req.context:
            raise HTTPException(409,'The growth filters changed. Ask again from the current measurement view.')
        from .growth_presentations import measure_catalog
        if req.growth_context.measure_id not in {m['id'] for m in measure_catalog(db,user)}:
            raise HTTPException(404,'This approved growth measurement is unavailable in your organization.')
        text = normalized(req.question)
        safe = not (UNSAFE.search(text) or FORECAST.search(text))
        return Query(text=req.question,intent='growth' if safe else 'abstain',context=req.context.model_copy(deep=True),
            growth_measure_id=req.growth_context.measure_id,
            reason=None if safe else 'This view supports released team-level growth measurements and their limitations; individual predictions and forecasts are not supported.'), None, conversation_id, catalog

    text = normalized(req.question)
    plan = None
    if state:
        current = req.context.model_dump()
        if stored_clarification and state['request_context'] == current and not UNSAFE.search(normalized(req.question)):
            plan = Query.model_validate(state['plan'])
            kind, options = stored_clarification['type'], stored_clarification['choices']
            selected = req.choice_id or typed_choice(req.question, options, kind, catalog, plan)
            if req.choice_id and req.choice_id not in {option['id'] for option in options}:
                raise HTTPException(422, 'Choose an option from the current clarification.')
            if selected:
                apply_choice(plan, kind, selected, catalog)
            elif standalone_question(normalized(req.question)) or route(
                    normalized(req.question), matching_metrics(normalized(req.question))) != 'abstain':
                plan = None  # A new analytical question can replace a pending turn.
            else:
                return plan, stored_clarification, conversation_id, catalog
        elif req.choice_id:
            raise HTTPException(409, 'The dashboard scope changed. Ask the question again in the current context.')
        elif not stored_clarification and state.get('applied_context') == current:
            prior_plan = Query.model_validate(state['plan'])
            if prior_plan.intent not in ('abstain', 'dashboard', 'guidance', 'onboarding'):
                plan = follow_up(req.question, prior_plan, req.context, catalog)
    if plan is None and not UNSAFE.search(text) and is_onboarding_question(text, req):
        return Query(text=req.question, intent='onboarding', context=req.context.model_copy(deep=True)), None, conversation_id, catalog
    plan = plan or make_plan(req.question, req.context, catalog)
    return plan, clarification_for(plan, catalog), conversation_id, catalog
