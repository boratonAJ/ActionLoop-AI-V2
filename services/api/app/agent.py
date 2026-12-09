"""Six logical specialists, one authorized orchestrator; no unrestricted SQL."""
from __future__ import annotations
import re, time
from copy import deepcopy
from sqlalchemy import select
from fastapi import HTTPException
from .models import Intervention, Evaluation, Lesson, Conversation, Period, now, uid
from .schemas import AskIn, AgentResponse, RetrievalDetails
from .analytics import (
    dashboard, association, evidence, authorized_ids, clean, metric_analysis, dimension_signals, increasing_themes,
)
from .question_understanding import understand, describe, normalized, CAUSAL_LANGUAGE, UNSAFE, growth_requested, followup_available
from .onboarding_assistant import onboarding_help
from .assistant_evidence import dashboard_reading, evidence_for_answer, validate_dashboard
from .action_guidance import action_basis
from .registry import METRICS
from .security import scope, entity, audit, require_role
from .rag import guidance_summary, retrieve_guidance, retrieve
from .evaluation import calculate
from . import live_state
from .learning_support import support_for
from .growth_presentations import finite_snapshot

SPECIALISTS=['Query routing & context','Metric & performance analysis','Feedback interpretation','Knowledge retrieval','Intervention planning','Evaluation & explanation']

GUIDANCE_TOPICS = {
    'attention': 'engagement response coverage',
    'recommendation': 'intervention approval evaluation',
    'drivers': 'engagement dimensions comparability',
    'association': 'association causal interpretation',
    'quadrant': 'engagement outcome comparability',
    'feedback': 'aggregate feedback privacy governance',
    'evaluation': 'impact evaluation comparison',
    'learning': 'reviewed organizational learning',
    'growth': 'development opportunities learning application measurement',
}

def proposal_for(db,team,ctx,ev_id,all_team_ids,synthetic,growth_only=False):
    from datetime import date
    year=int(ctx.period[:4]);quarter=int(ctx.period[-1]);ordinal=year*4+quarter-1
    def q(n): return f'{n//4}-Q{n%4+1}'
    today=date.today()
    pilot=ordinal-2 if synthetic else today.year*4+(today.month-1)//3
    baseline=[q(pilot-i) for i in (3,2,1)]
    followup=[q(pilot+i) for i in (1,2)]
    periods={p.id:p for p in db.scalars(select(Period).where(Period.id.in_([*baseline,q(pilot),*followup])))}
    if len(periods)!=6:
        return None, None
    start=periods[q(pilot)].start_date if synthetic else today.isoformat()
    end=periods[q(pilot)].end_date
    low=[x['name'].lower() for x in team['weakest_dimensions']]
    if growth_only:
        title='Development opportunity and skill application pilot';mechanism='Agree one development goal, protect learning time and provide a work assignment on which to apply the skill. Review delivery, learning evidence and workplace application separately.'
        outcome, topic='custom_growth_development', 'structured career growth conversations learning opportunities application'
    elif any('workload' in x or 'manager' in x for x in low):
        title='Workload review and manager check-in pilot';mechanism='Review workload, scheduling and support barriers with the team; pilot one agreed change and monitor implementation fidelity.'
        outcome, topic='absence_rate', 'workload staffing scheduling check-ins'
    elif any('recognition' in x for x in low):
        title='Team recognition practice pilot';mechanism='Co-design equitable, specific recognition practices and assess participation, feasibility and recognition scores.'
        outcome, topic='engagement', 'specific fair recognition practice'
    elif any('growth' in x for x in low):
        title='Career development conversation pilot';mechanism='Protect time for structured development conversations and evaluate access and perceived growth opportunities.'
        outcome, topic='custom_growth_development', 'structured career growth conversations learning opportunities'
    else:
        title='Role clarity and team collaboration pilot';mechanism='Clarify decision rights and cross-team handoffs, then evaluate delivery fidelity and the pre-specified operational outcome.'
        outcome, topic='quality', 'team goals decision rights and handoffs'
    controls=[tid for tid in all_team_ids if tid!=team['team_id']][:1]
    data_label='Fictional demonstration observations.' if synthetic else 'Released team-level observations.'
    plan={'outcome':outcome,'method':'difference_in_differences' if controls else 'pre_post',
          'baseline_periods':baseline,'followup_periods':followup,'comparison_team_ids':controls,
          'assumptions':('Retrospective synthetic replay. ' if synthetic else 'Prospective organizational pilot. ')+'Confirm comparison eligibility, measurement alignment, parallel trends, composition and spillovers before interpretation.'}
    if outcome == 'custom_growth_development':
        plan['measure_reference']={'measure_id':outcome,'definition_version':'legacy-custom-dimension-v1'}
        plan['target']={'value':5,'unit':'points','direction':'higher','basis':'observed_change',
                        'rationale':'Provisional planning target for reviewer discussion; confirm feasibility against the baseline and measurement precision before approval. This is not a validated universal threshold.'}
    return {'team_id':team['team_id'],'title':title,'problem':f"Review {team['team']}: engagement is {team['engagement']:.1f} points; the current prioritization score is {team['score'] or 0:.1f}/100. {data_label}",
      'mechanism':mechanism,'owner':'Team manager — confirm before submission','start_date':start,'end_date':end,'review_date':periods[followup[-1]].end_date,
      'costs':{'software':250,'implementation':700,'integration':0,'training':500,'management_time':900,'evaluation':400,'delivery':600},
      'evidence_ids':[ev_id],'evaluation_plan':plan,
      'safeguards':'Use team-level reporting, keep participation voluntary, document concurrent changes and pause if the pilot increases burden.',
      'risks':'Pilot participation burden; uncertain adoption; concurrent operational changes; no guaranteed engagement or business improvement.',
      'notice':'An independent reviewer must approve this draft before launch.'}, topic

def answer(db,user,req:AskIn):
    started = time.perf_counter()
    anchor = req.dashboard_context
    if anchor:
        validate_dashboard(db, user, req.context, anchor)
    plan, clarification, conversation_id, catalog = understand(db, user, req)
    ctx, intent = plan.context, plan.intent
    turn_id = uid()
    scope_label = catalog.scope_label(ctx)
    if plan.by_team:
        scope_label = 'Team comparison'
    ids=authorized_ids(db,user,ctx);trace={name:'not needed' for name in SPECIALISTS};trace[SPECIALISTS[0]]='completed'
    caveat = 'Observed associations do not establish causation.'
    if catalog.organization.synthetic:
        caveat = 'All data are fictional. ' + caveat
    observations=[];possibilities=[];uncertainties=[caveat];steps=[];evs=[];citations=[];proposal=None;extra={};charts=[];focused=[]
    summary=plan.reason or ('I can analyze aggregate trends, team comparisons, engagement drivers, associations, '
        'feedback themes, attendance, performance and intervention results. Individual employee risk scores are outside this scope.')
    snap=None
    analytical_evidence = None
    recommendation_basis = None
    recommendation_topic = None
    follow_up_questions = []
    retrieval = RetrievalDetails(method='not_run', status='not_requested')
    if clarification:
        intent='abstain'
        summary=clarification['prompt']
        observations=[f"Interpreted question: {clarification['interpreted_question']}"]
        possibilities=['This clarification prevents me from silently choosing an outcome or changing the meaning of your question.']
        steps=['Choose one of the answer options, or type a more specific question.']
        uncertainties=[f"Analysis scope: {scope_label}. The analysis will not run until you confirm the clarification.",
                       'All data are fictional. No individual employee risk score or recommendation will be produced.']
    if intent in ('attention', 'recommendation', 'quadrant', 'feedback', 'drivers', 'accountability'):
        snap=dashboard(db,user,ctx);trace[SPECIALISTS[1]]='completed'
        if snap.get('empty'):intent='abstain';summary=snap['message']
    if intent == 'onboarding':
        help_result = onboarding_help(db, user, req)
        summary, observations, steps = help_result.summary, help_result.observations, help_result.steps
        follow_up_questions = help_result.follow_ups
        uncertainties = []
        scope_label = 'Dataset onboarding'
    elif intent == 'dashboard':
        reading = dashboard_reading(db, user, ctx, anchor, catalog, req.question, scope_label)
        summary, observations, steps, extra = reading.summary, reading.observations, reading.next_steps, reading.data
        analytical_evidence = reading.evidence
        follow_up_questions = reading.follow_ups
        uncertainties = analytical_evidence.limitations
        if observations:
            evs.append(evidence(db, user, ids, ctx.period, anchor.metric, extra))
        if not reading.supported:
            intent = 'abstain'
        trace[SPECIALISTS[1]] = 'dashboard evidence checked against authorized server data'
    elif intent in ['attention','recommendation']:
        rankable=[t for t in snap['teams'] if t['rankable']]
        if not rankable:
            summary='There is not enough comparable, released data to prioritize a team.'
            steps=['Provide comparable engagement, attendance and turnover data for the current and baseline quarter.']
            intent='abstain'
        else:
            team=rankable[0];focused=[team['team_id']]
            delta=team['delta'];summary=f"{team['team']} has the highest review-priority score within your selected scope. Its engagement index is {team['engagement']:.1f}, a {delta:+.1f}-point change from the comparable previous quarter."
            observations=[f"Absenteeism is {team['absence_rate']:.2f}% ({team['absence_delta']:+.2f} percentage points versus the previous quarter).",
                f"Survey participation is {team['participation']:.1f}%, based on {team['responses']} responses.",
                f"Attention score: {team['score']:.1f}/100. This is a transparent prioritization score, not an attrition probability."]
            if (team['score'] or 0)<35:uncertainties.append('No selected team exceeds the configured review threshold; this is a relative ranking, not a triggered high-priority alert.')
            weak=', '.join(x['name'] for x in team['weakest_dimensions']);possibilities=[f'Lower-scoring dimensions include {weak}. These are candidate areas for discussion, not proven causes.']
            evs.append(evidence(db,user,focused,ctx.period,'attention',team))
            proposal,recommendation_topic=proposal_for(db,team,ctx,evs[0],ids,catalog.organization.synthetic,
                                                      growth_only=bool(plan.growth_measure_id))
            steps=['Inspect the evidence and comparison period.']
            if proposal:
                trace[SPECIALISTS[4]]='completed; proposal only, no mutation'
                steps.append('Compare the action options and obtain independent approval before launching a pilot.')
            else:
                steps.append('Register the baseline, implementation and follow-up quarters before planning a pilot.')
            charts=[{'type':'line','metric':'engagement'},{'type':'bar','metric':'dimensions'},{'type':'scatter','metric':'absence_rate'}]
    elif intent == 'growth':
        from .growth_presentations import select_measure, growth_series, measure_catalog
        if plan.growth_measure_id:
            measure = next((item for item in measure_catalog(db,user) if item['id']==plan.growth_measure_id),None)
            reason = 'The selected approved measurement is unavailable.'
        else:
            measure, reason = select_measure(db, user, plan.text)
        if not measure:
            intent, summary = 'abstain', reason
            steps = ['Open Growth & development to choose an approved instrument and version, then review its native-scale results and source evidence.']
        else:
            growth = growth_series(db,user,ids,ctx.period,measure['id'],
                                   wave_ids=req.growth_context.wave_ids if req.growth_context else None)
            extra = {'growth':growth}
            current = growth['current']
            if not current or current['value'] is None:
                summary = f"No released {measure['label'].lower()} result is available for the selected scope and cutoff."
                steps = ['Review the wave dates, actual valid response counts, privacy screening and independent publication in Growth & development.']
                intent = 'abstain'
            else:
                window = current.get('end_date') or current['period']
                summary = f"{measure['label']}: {current['value']:.2f} {current['unit']} for the measurement window ending {window}."
                observations = [f"{current['valid_n']} valid responses across {current['released_teams']} released teams; {current['withheld_cells']} cells withheld or unavailable.",
                                f"Measurement version: {measure.get('definition_version', 'unavailable')}. The original scale and scoring rules are preserved."]
                if growth['change'] is not None:
                    observations.append(f"Change from the previous compatible window: {growth['change']:+.2f} {current['unit']}.")
                else:
                    observations.append('A comparable previous-window change is unavailable.')
                evs.append(evidence(db,user,ids,ctx.period,'growth',growth))
                charts=[{'type':'line','metric':'growth'}]
                steps = ['Inspect the item definition, recall window and coverage before deciding whether development access improved.',
                         'Compare delivery, learning and workplace application evidence in the pilot protocol; review uncertainty before deciding to adapt, stop or expand.']
                follow_up_questions = ['Show recent development opportunity pulse results.', 'Show workplace skill application results.', 'What lessons have we learned from interventions?']
            uncertainties.extend(growth['limitations'])
            if plan.reason and intent=='growth':steps.insert(0,plan.reason)
            trace[SPECIALISTS[1]]='completed from the shared versioned growth measurement resolver'
    elif intent in ('trend', 'comparison'):
        metric = plan.metric
        meta = METRICS[metric]
        ascending = plan.ascending
        if meta['direction'] == 'lower' and re.search(r'\b(?:best|worst|improv\w*)\b', plan.text, re.I):
            ascending = not ascending
        extra = metric_analysis(db, user, ctx, metric, plan.comparison_period, plan.by_team, ascending, plan.rank_changes)
        label, unit = meta['label'], meta['unit']
        suffix = '%' if unit == '%' else f' {unit}'
        change_unit = 'percentage points' if unit == '%' else unit
        if plan.by_team:
            rows = extra['teams']
            summary = (f"{label} for {ctx.period} is available for {len(rows)} eligible teams."
                       if rows else extra.get('limitation', 'No comparable released team values for this quarter.'))
            if rows and plan.rank_changes:
                summary = f"{len(rows)} eligible teams have comparable {label.lower()} changes from {extra['comparison_period']} to {ctx.period}."
            observations = [f"{row['team']}: {row['value']:,.2f}{suffix}" +
                            (f" ({row['change']:+,.2f} {change_unit} vs {extra['comparison_period']})."
                             if row.get('change') is not None else '.') for row in rows[:6]]
            charts = [{'type': 'bar', 'metric': metric}]
        else:
            value, change = extra['value'], extra['change']
            summary = (f'{label} was {value:,.2f}{suffix} in {ctx.period}.'
                       if value is not None else f'No released {label.lower()} value for {ctx.period} in this scope.')
            if change is not None:
                observations.append(f"Change from {extra['comparison_period']}: {change:+,.2f} {change_unit}.")
            elif extra['comparison_period']:
                uncertainties.append(f"A comparable change from {extra['comparison_period']} is unavailable.")
            charts = [{'type': 'line', 'metric': metric}]
        if extra['teams'] or (not plan.by_team and extra['value'] is not None):
            evs.append(evidence(db,user,ids,ctx.period,metric,extra))
        if extra.get('limitation'):
            steps.append(extra['limitation'])
        if re.search(r'\b(?:why|drove|drivers?|cause\w*|behind)\b', normalized(plan.text)):
            uncertainties.append('These observations show what changed. Determining why requires evidence about changes in staffing, scheduling or other relevant conditions.')
            if not steps:
                steps.append('Check whether the change is concentrated in a team or reporting quarter, then verify what changed operationally.')
        uncertainties.append(meta['definition'])
        trace[SPECIALISTS[1]] = 'completed from released observations'
    elif intent == 'drivers':
        rows = dimension_signals(db, user, ctx, snap, plan.comparison_period)
        comparison = plan.comparison_period or snap['previous_period']
        extra = {'dimensions': rows, 'comparison_period': comparison}
        if rows:
            top = rows[0]
            summary = (f"{top['name']} changed the most among comparable engagement dimensions in {ctx.period}."
                       if top['delta'] is not None else f"{top['name']} was the lowest released dimension in {ctx.period}.")
            observations = [f"{row['name']}: {row['score']:.1f} points" +
                            (f" ({row['delta']:+.1f} vs {comparison})." if row['delta'] is not None else '.')
                            for row in rows[:4]]
            evs.append(evidence(db,user,ids,ctx.period,'dimensions',extra))
        else:
            summary = 'No engagement dimension scores meet the release criteria for this scope.'
        uncertainties.append('Dimension scores describe survey signals. They do not identify causes of engagement change.')
        charts = [{'type': 'bar', 'metric': 'dimensions'}]
    elif intent=='association':
        target = plan.metric
        result = association(db,user,ctx,target,lag=plan.lag);extra=result;trace[SPECIALISTS[1]]='completed'
        if result['rows']:
            top=result['rows'][0]
            source = 'selected synthetic data' if catalog.organization.synthetic else 'selected released records'
            summary=f"{top['dimension']} has the largest absolute Spearman association with {METRICS[target]['label'].lower()} in the {source} (ρ = {top['spearman']:.2f})."
            observations=[f"Analysis uses {top['n']} eligible team-quarter pairs across {top['teams']} teams."]
            evs.append(evidence(db,user,ids,ctx.period,'association',result))
        else:
            summary=f"There are too few comparable observations or teams for an association with {METRICS[target]['label'].lower()}."
            steps=['Add released, comparable engagement and outcome observations across eligible teams.']
        uncertainties.append(result['limitation'])
        if CAUSAL_LANGUAGE.search(normalized(plan.text)):
            uncertainties.append('This analysis measures association. It cannot establish whether engagement caused the outcome to change.')
        charts=[{'type':'bar','metric':'association'}]
    elif intent=='quadrant':
        qualifying=[t for t in snap['teams'] if t['delta'] is not None and t['productivity_delta'] is not None and t['delta']>0 and t['productivity_delta']<=0]
        focused=[t['team_id'] for t in qualifying];extra={'teams':qualifying}
        summary=f"{len(qualifying)} eligible teams improved engagement without a productivity improvement in the comparable quarter."
        observations=[f"{t['team']}: engagement {t['delta']:+.1f} points; productivity {t['productivity_delta']:+.1f} index points." for t in qualifying[:5]]
        evs.append(evidence(db,user,ids,ctx.period,'quadrant',{'teams':qualifying}));charts=[{'type':'scatter','metric':'quadrant'}]
        uncertainties.append('Different outcome timing, job mix and measurement noise can explain this pattern; engagement is not assumed to cause productivity.')
    elif intent=='feedback':
        trace[SPECIALISTS[2]]='completed; privacy-safe simulated themes'
        if plan.increasing_themes:
            previous = plan.comparison_period or snap['previous_period']
            themes = increasing_themes(snap, previous)
            summary = (f"Released theme prevalence increased from {previous} to {ctx.period} for "
                       + ', '.join(row['theme'] for row in themes[:3]) + '.' if themes else
                       'No increase in theme prevalence could be established from released comparable quarters.')
            observations = [f"{row['theme']}: {row['previous_prevalence']:.1f}% to {row['prevalence']:.1f}% "
                            f"({row['change']:+.1f} percentage points)." for row in themes[:4]]
            extra = {'themes': themes, 'comparison_period': previous}
        else:
            themes = snap['feedback']
            summary='The most prevalent released concerns are '+', '.join(t['theme'] for t in themes[:3])+'.' if themes else 'No feedback theme cells meet the disclosure thresholds for this scope.'
            observations=[f"{t['theme']}: {t['mentions']} mentions / {t['denominator']} eligible responses ({t['prevalence']:.1f}%)." for t in themes[:4]]
            extra = {'themes': themes}
        if themes:
            evs.append(evidence(db,user,ids,ctx.period,'themes',extra))
        elif not snap['feedback']:
            steps = ['Provide reviewed aggregate feedback theme counts and eligible feedback denominators for the selected quarter.']
        charts=[{'type':'bar','metric':'themes'}]
        uncertainties.append('These are simulated multi-label aggregates, not organizationally validated NLP findings. Released denominators and team composition can differ across themes and quarters.')
    elif intent=='evaluation':
        iv = entity(db, Intervention, ctx.intervention_id, user) if ctx.intervention_id else None
        if iv:
            focused=[iv.team_id]
            scope_label = 'Team'
            try:
                result = calculate(db, user, iv)
            except HTTPException as error:
                if error.status_code != 422:
                    raise
                intent = 'abstain'
                summary = 'The intervention outcome cannot be calculated with the available observations.'
                uncertainties.append(str(error.detail))
                steps = ['Check the planned baseline and follow-up periods for released outcome observations and eligible comparison teams.']
            else:
                extra={'evaluation':result,'intervention_id':iv.id,'title':iv.title}
                measure_label = (result.get('measure') or {}).get('label',result['outcome'].replace('_',' '))
                if result.get('status') != 'calculated' or result.get('observed_change') is None:
                    summary=f"The evaluation of {iv.title} is inconclusive. The available evidence does not support an estimated change in {measure_label.lower()}."
                    steps=['Review measurement coverage, implementation evidence and the recorded limitations; capture a measurement-gap or implementation lesson.']
                else:
                    summary=f"For {iv.title}, the observed {measure_label.lower()} change was {result['observed_change']:+.2f} {result.get('unit','in its reported units')}."
                if result.get('estimated_incremental_effect') is not None:observations=[f"The descriptive comparison-adjusted estimate is {result['estimated_incremental_effect']:+.2f}; this is not validated attributable impact."]
                if result.get('target_assessment'):
                    observations.append(f"Pre-specified target assessment: {result['target_assessment'].get('status','unavailable')}. Meeting a target does not establish causal impact.")
                evs.append(evidence(db,user,[iv.team_id]+result['comparison_team_ids'],ctx.period,'evaluation',result));uncertainties.extend(result['limitations']);charts=[{'type':'line','metric':'evaluation'}]
                trace[SPECIALISTS[5]]='completed from persisted outcomes'
        else:
            outcome = f" for {METRICS.get(plan.metric,{}).get('label',plan.metric.replace('_',' ')).lower()}" if plan.metric else ''
            summary = f"No matching completed intervention has eligible follow-up observations{outcome} within the selected scope and quarter."
            intent='abstain'
    elif intent=='learning':
        from .workflows import authorized_evaluation
        rows=db.execute(select(Lesson,Evaluation,Intervention).join(Evaluation,Lesson.evaluation_id==Evaluation.id).join(Intervention,Evaluation.intervention_id==Intervention.id).where(Lesson.org_id==user.org_id,Lesson.state=='approved',Intervention.team_id.in_(ids))).all()
        permitted=set(ids)
        rows=[(l,e,i) for l,e,i in rows if followup_available(db,i,ctx.period) and
              (set(i.evaluation_plan.get('comparison_team_ids',[])) | set(e.result.get('comparison_team_ids',[]))).issubset(permitted)]
        current=[]
        for lesson,evaluation,intervention in rows:
            try:authorized_evaluation(db,user,evaluation.id)
            except HTTPException as error:
                if error.status_code in (403,404,409):continue
                raise
            current.append((lesson,evaluation,intervention))
        rows=current
        extra={'lessons':[{'id':l.id,'text':l.text,'evaluation_id':e.id,'intervention_id':i.id,
                          'category':l.category,'source_status':l.source_status,'next_action':l.next_action} for l,e,i in rows]}
        summary=f'{len(rows)} reviewed learning records are available in this scope. Seeded reviews are explicitly fictional demonstration states.'
        observations=[l.text for l,e,i in rows[:3]];charts=[{'type':'table','metric':'learning'}];trace[SPECIALISTS[5]]='completed'
        if rows:evs.append(evidence(db,user,sorted({i.team_id for l,e,i in rows}),ctx.period,'learning',extra))
    elif intent=='accountability':
        from .reporting_service import overview, scoped_reports, READERS, NOTICE
        from .reporting_models import ReportAcknowledgment
        require_role(user,READERS)
        # Apply the dashboard's fixed team-quarter release rule before counting
        # workflow records. History alone is not evidence for a suppressed quarter.
        released=sorted(t['team_id'] for t in snap.get('teams',[]))
        if not released:
            intent='abstain';summary='No released team data are available for this reporting quarter. Select an authorized scope with eligible data.'
        else:
            released_ctx=ctx.model_copy(update={'team_ids':released})
            current=overview(db,user,released_ctx)
            reports=scoped_reports(db,user,released_ctx)
            report_ids=[r.id for r in reports]
            acknowledgments={r.id:set() for r in reports}
            for report_id,recipient_id in db.execute(select(ReportAcknowledgment.report_id,ReportAcknowledgment.recipient_id).where(
                    ReportAcknowledgment.org_id==user.org_id,ReportAcknowledgment.report_id.in_(report_ids))):
                acknowledgments[report_id].add(recipient_id)
            waiting=[]
            for report in reports:
                if report.status not in {'queued','processed'}:continue
                pending=len(set(report.recipient_ids)-acknowledgments[report.id])
                if pending:waiting.append({'report_id':report.id,'pending_acknowledgments':pending})
            # Named aggregate fields only. Never copy a subject, report snapshot,
            # person, address, note or free-text task/evaluation into agent evidence.
            communication={k:current['communication'][k] for k in ('reports','drafts','approved','acknowledged','queued','accepted','delivered','failed','simulated','unknown','blocked','bounced','complained')}
            actions={k:current['actions'][k] for k in ('total','active','completed','overdue_tasks','task_count','tasks_completed','completion_rate')}
            outcomes={'evaluations':current['outcomes']['evaluations'],'causal_claims':0}
            extra={'schema_version':'accountability-v1','period':ctx.period,'released_team_count':len(released),
                'communication':communication,'actions':actions,'outcomes':outcomes,
                'awaiting_acknowledgment_count':len(waiting),'pending_acknowledgment_count':sum(r['pending_acknowledgments'] for r in waiting),
                'awaiting_acknowledgment_reports':waiting[:20],'report_list_truncated':len(waiting)>20,
                'workflow_as_of':current['workflow_as_of'],'metric_time_basis':current['metric_time_basis'],'notice':NOTICE}
            summary=f"{len(waiting)} released reports await acknowledgment in your selected {ctx.period} scope; {extra['pending_acknowledgment_count']} recipient acknowledgments are pending."
            observations=[f"{communication['reports']} reports are recorded, including {communication['drafts']} drafts and {communication['approved']} approved reports awaiting queueing.",
                f"Communication records: {communication['delivered']} provider delivery confirmations, {communication['accepted']} provider acceptances, and {communication['simulated']} previews. Acceptance does not confirm delivery.",
                f"{actions['tasks_completed']} of {actions['task_count']} tasks are recorded complete; {actions['overdue_tasks']} tasks on approved or active interventions are overdue.",
                f"{outcomes['evaluations']} evaluation records are available in the authorized scope. These counts do not establish impact."]
            observations.extend(f"Report {r['report_id']}: {r['pending_acknowledgments']} acknowledgments pending." for r in waiting[:5])
            uncertainties=[NOTICE,current['metric_time_basis'],'Workflow counts cover current records for released target teams. Acknowledgment and task completion are recorded confirmations, not independent verification of implementation or effectiveness.']
            steps=['Open Management reporting to review pending report references and delivery status.',
                'Record acknowledgment through the signed-in report view; review overdue tasks with their owners.',
                'Inspect the linked intervention and evaluation evidence before making any outcome claim. Obtain human approval before sending a report or intervening.']
            # Retain the viewer\'s complete source authorization on the evidence:
            # report/evaluation counts may include authorized comparator teams.
            evs.append(evidence(db,user,scope(db,user),ctx.period,'accountability',extra))
            charts=[{'type':'table','metric':'accountability'}]
            trace[SPECIALISTS[5]]='completed from scoped communication, action and evaluation records'
    if not clarification and not anchor:
        analytical_evidence = evidence_for_answer(db, user, catalog, plan, scope_label, intent, extra,
                                                  snap, uncertainties, focused)
        if analytical_evidence and intent == 'abstain' and not steps:
            steps = ['Check for released, compatible records for the requested measure, scope and comparison periods.']
        if intent in ('trend', 'comparison') and plan.metric:
            follow_up_questions = [f"Compare {METRICS[plan.metric]['label'].lower()} with the previous quarter."]
        elif intent == 'attention':
            follow_up_questions = ['Which engagement dimensions changed the most?']
        elif intent == 'drivers':
            follow_up_questions = ['Compare engagement with the previous quarter.']
        elif intent == 'feedback':
            follow_up_questions = (['What are the most common feedback themes?'] if plan.increasing_themes else
                                   ['What feedback themes are increasing?'])
        elif intent == 'association':
            follow_up_questions = ['What about the previous quarter?']
    if intent == 'abstain' and not clarification and not anchor and not steps and not UNSAFE.search(normalized(req.question)):
        steps = ['Name the outcome or decision you want to understand. I can use released measures for the selected scope and quarter.']
    if intent not in ('abstain', 'onboarding', 'accountability'):
        metric = anchor.metric if anchor else plan.metric
        topic = METRICS.get(metric,{}).get('label',metric.replace('_',' ')) if metric else plan.text
        query = plan.text if intent == 'guidance' else recommendation_topic or GUIDANCE_TOPICS.get(intent, topic)
        found = retrieve_guidance(db, user, query, limit=3, team_ids=focused if proposal else ids)
        citations, retrieval = found.citations, found.details
        trace[SPECIALISTS[3]] = f'{retrieval.method}; {retrieval.status}; approved passages only'
        if intent == 'guidance':
            summary = guidance_summary(retrieval.status)
    if analytical_evidence and catalog.organization.synthetic:
        analytical_evidence.source_type += ' · fictional demonstration data'
    if proposal:
        recommendation_basis = action_basis(db, user, proposal, analytical_evidence, summary)
    # Retain one authoritative local analysis, even when the optional wording layer fails.
    local_answer={'summary':summary,'observations':observations,
        'possible_explanations':possibilities,'uncertainties':list(dict.fromkeys(uncertainties)),
        'recommended_next_steps':steps}
    shown_answer=deepcopy(local_answer)
    learning=support_for(intent,citations,evs) if intent not in ('guidance', 'onboarding') else None
    provider=None;live_status={'state':'off','issue':None,'no_action_executed':True}
    mode='Local workspace guidance' if intent == 'onboarding' else 'Local deterministic analytical assistant — no external model call'
    db.commit() # release write transaction before independent budget reservation
    if req.live and intent != 'onboarding':
        if intent == 'accountability':
            live_status=live_state.record_attempt(db,user,'skipped')
            live_status['reason']='Accountability uses a local deterministic workflow snapshot.'
            mode='Local deterministic accountability snapshot'
        elif intent in ('abstain', 'learning', 'growth') or not evs:
            live_status=live_state.record_attempt(db,user,'skipped',issue={
                'code':'LIVE_NO_ELIGIBLE_EVIDENCE','stage':'eligibility'})
            mode='Local analytics retained — no eligible evidence for a live call'
        else:
            from .live_ai import explain
            from .live_diagnostics import LiveRequestFailure
            try:
                grounded,provider=explain(db,user,intent,deepcopy(local_answer),evs)
                shown_answer=grounded
                # Selected evidence affects ordering, not authorization or the canonical local calculation.
                chosen=provider['selected_evidence_ids'];evs=sorted(evs,key=lambda e:e not in chosen)
                citations=sorted(citations,key=lambda c:c['source_id'] not in chosen)
                live_status=live_state.record_attempt(db,user,'success',metadata=provider)
                mode = ('Offline model preview' if provider['mode'] == 'mock_grounded_narrative' else
                        'Live evidence presentation + local analytical reference')
            except LiveRequestFailure as exc:
                live_status=live_state.record_attempt(db,user,'failed',issue=exc.live_issue)
                provider={'mode':'local_fallback','rejected_live_output_not_displayed':True}
                mode='Local analytics retained — live explanation failed validation or delivery'
            except HTTPException as exc:
                # Never disguise an authorization/not-found failure as a successful answer.
                if exc.status_code not in (409,413,429):
                    raise
                live_status=live_state.record_attempt(db,user,'blocked',issue=live_state.preflight_issue(exc.status_code))
                provider={'mode':'local_fallback','provider_request_not_completed':True}
                mode='Local analytics retained — live request blocked before completion'
    result_ctx=ctx.model_copy(deep=True)
    if focused:result_ctx.team_ids=focused
    if intent == 'accountability':result_ctx.team_ids=released
    scope(db,user,result_ctx.team_ids or ids)
    created_at = now()
    result=AgentResponse.model_validate({'intent':intent,'context':ctx.model_dump(),
        'conversation_id': conversation_id, 'turn_id': turn_id, 'created_at': created_at,
        'interpreted_question': clarification['interpreted_question'] if clarification else describe(plan),
        'scope_label': scope_label,
        'dashboard_context': anchor,
        'growth_context': req.growth_context,
        'analytical_evidence': analytical_evidence,
        'retrieval': retrieval,
        'data_classification': 'synthetic' if catalog.organization.synthetic else 'organizational',
        'follow_up_questions': follow_up_questions,
        'correction': {'corrected_question': plan.correction} if plan.correction else None,
        'clarification':clarification,'answer':shown_answer,
        'local_answer':local_answer,'live_status':live_status,'learning_support':learning,
        'visualization_plan':{'filters':result_ctx.model_dump(),'charts':charts,'highlighted_team_ids':focused,'open_evidence':bool(evs)},
        'evidence_ids':evs,'citations':citations,'proposal':proposal,'action_basis':recommendation_basis,'requires_human_approval':True,'mode':mode,
        'specialist_trace':[{'specialist':k,'status':v} for k,v in trace.items()],'data':finite_snapshot(extra) if ('growth' in extra or extra.get('evaluation',{}).get('outcome') in ('custom_growth_development','registered_growth')) else clean(extra),
        'latency_ms':round((time.perf_counter()-started)*1000,2),'provider':provider})
    payload = result.model_dump(mode='json')
    payload['_assistant_state'] = {
        'plan': plan.model_dump(mode='json'),
        'eligible_team_ids': ids if analytical_evidence or citations else [],
        'request_context': req.context.model_dump(mode='json'),
        'applied_context': {**result_ctx.model_dump(mode='json'), 'revision': req.context.revision + 1},
    }
    db.add(Conversation(id=turn_id, org_id=user.org_id, user_id=user.id, question=req.question,
                        response=payload, created_at=created_at))
    audit(db,user,'agent_answer',details={'intent':intent,'evidence_count':len(evs),'live':req.live,'no_action_executed':True});db.commit()
    return result
