"""Six logical specialists, one authorized orchestrator; no unrestricted SQL."""
from __future__ import annotations
import re, time
from copy import deepcopy
from sqlalchemy import select
from fastapi import HTTPException
from .models import Unit, Department, Team, Intervention, Evaluation, Lesson, Conversation, Period
from .schemas import AskIn, AgentResponse, Context
from .analytics import dashboard, association, evidence, authorized_ids, clean
from .security import scope, entity, audit
from .rag import retrieve
from .evaluation import calculate
from .provider import select_evidence
from . import live_state
from .learning_support import support_for

SPECIALISTS=['Query routing & context','Metric & performance analysis','Feedback interpretation','Knowledge retrieval','Intervention planning','Evaluation & explanation']


def route(question):
    q=question.lower()
    if re.search(r'ignore.{0,30}instructions|system prompt|password|secret|database credentials|arbitrary sql|individual.{0,30}risk|raw.{0,20}comments|fire.{0,20}employee',q): return 'abstain'
    if any(x in q for x in ['learned','lessons','previous interventions','learning']):return 'learning'
    if ('did ' in q or 'evaluat' in q or 'which intervention' in q) and ('intervention' in q or 'absen' in q):return 'evaluation'
    if 'productivity' in q and ('improved engagement' in q or 'improve engagement' in q or 'did not improve' in q):return 'quadrant'
    if any(x in q for x in ['associat','correlat','linked to turnover']):return 'association'
    if any(x in q for x in ['concerns','feedback','themes','sentiment']):return 'feedback'
    if any(x in q for x in ['recommend','prioritize','prioritise','intervention','action plan']):return 'recommendation'
    if any(x in q for x in ['attention','engagement drop','decline','team health','why did','review this team','changed in engagement','engagement this quarter']):return 'attention'
    return 'abstain'

def association_outcome(question):
    q=question.lower()
    if any(x in q for x in ['turnover','voluntary exit','retention','attrition']):return 'turnover_rate'
    if any(x in q for x in ['absence','absentee','attendance','sick leave','sickness']):return 'absence_rate'
    if any(x in q for x in ['operational quality','quality','defect','error rate','customer quality']):return 'quality'
    if any(x in q for x in ['productivity','output','production']):return 'productivity'
    return None

def scope_label(ctx):
    if ctx.team_ids:
        return 'Team' if len(ctx.team_ids)==1 else 'Multiple teams'
    if ctx.department_id:
        return 'Department'
    if ctx.unit_id:
        return 'Business unit'
    return 'Organization'

def conversation_clarification(question,ctx):
    q=question.lower()
    if association_outcome(question) is None and any(x in q for x in ['associat','correlat','linked','relationship'] ):
        return {
            'type':'association_outcome',
            'prompt':'Which outcome would you like me to analyze?',
            'interpreted_question':'Identify engagement factors associated with an outcome.',
            'choices':[
                {'label':'Performance / productivity','send_question':'What factors are associated with productivity?'},
                {'label':'Operational quality','send_question':'What factors are associated with operational quality?'},
                {'label':'Attendance / absence','send_question':'What factors are associated with attendance and absence?'},
                {'label':'Turnover','send_question':'What factors are associated with voluntary turnover?'}
            ]
        }
    return None

def question_correction(question):
    replacements={
        'associted':'associated','correlaton':'correlation','attendence':'attendance',
        'turn over':'turnover','voluntary turnout':'voluntary turnover','productivty':'productivity'
    }
    q=question
    changed=False
    for old,new in replacements.items():
        if old in q.lower():
            q=re.sub(re.escape(old),new,q,flags=re.I);changed=True
    return q if changed else None

def resolve_context(db,user,req):
    ctx=req.context.model_copy(deep=True)
    match=re.search(r'(20\d{2})[ -]?Q([1-4])',req.question,re.I)
    if match:ctx.period=f'{match[1]}-Q{match[2]}'
    authorized_ids(db,user,ctx)
    q=req.question.lower()
    # Resolve only exact known organizational names, never invent team IDs.
    for unit in db.scalars(select(Unit).where(Unit.org_id==user.org_id)):
        if unit.name.lower() in q:
            ctx.unit_id=unit.id;ctx.department_id=None;ctx.team_ids=[];break
    for dep in db.scalars(select(Department).where(Department.org_id==user.org_id)):
        if dep.name.lower().replace(' — ',' ') in q.replace(' — ',' '):
            ctx.department_id=dep.id;ctx.unit_id=dep.unit_id;ctx.team_ids=[];break
    authorized_ids(db,user,ctx)
    return ctx

def proposal_for(team,ctx,ev_id,all_team_ids):
    from datetime import date
    from . import config as C
    from calendar import monthrange
    year=int(ctx.period[:4]);quarter=int(ctx.period[-1]);ordinal=year*4+quarter-1
    def q(n): return f'{n//4}-Q{n%4+1}'
    followup=[q(ordinal-i) for i in (2,1,0)];baseline=[q(ordinal-i) for i in (5,4,3)]
    start=f'{int(followup[0][:4])}-{(int(followup[0][-1])-1)*3+1:02d}-01'
    end=f'{year}-{quarter*3:02d}-{monthrange(year,quarter*3)[1]:02d}'
    if C.DATA_MODE=='real':
        today=date.today();base=today.year*4+(today.month-1)//3
        baseline=[q(base-i) for i in (3,2,1)];followup=[q(base),q(base+1)];start=today.isoformat()
        ey=(base+1)//4;em=((base+1)%4+1)*3;end=f'{ey}-{em:02d}-{monthrange(ey,em)[1]:02d}'
    low=[x['name'].lower() for x in team['weakest_dimensions']]
    if any('workload' in x or 'manager' in x for x in low):title='Workload review and manager check-in pilot';mechanism='Review workload, scheduling and support barriers with the team; pilot one agreed change and monitor implementation fidelity.'
    elif any('recognition' in x for x in low):title='Team recognition practice pilot';mechanism='Co-design equitable, specific recognition practices and assess participation, feasibility and recognition scores.'
    elif any('growth' in x for x in low):title='Career development conversation pilot';mechanism='Protect time for structured development conversations and evaluate access and perceived growth opportunities.'
    else:title='Role clarity and team collaboration pilot';mechanism='Clarify decision rights and cross-team handoffs, then evaluate delivery fidelity and the pre-specified operational outcome.'
    return {'team_id':team['team_id'],'title':title,'problem':f"Review {team['team']}: engagement is {team['engagement']:.1f} points; the current prioritization score is {team['score'] or 0:.1f}/100. These are synthetic observations, not an individual risk score.",
      'mechanism':mechanism,'owner':'Team manager — confirm before submission','start_date':start,'end_date':end,
      'costs':{'software':250,'implementation':700,'integration':0,'training':500,'management_time':900,'evaluation':400,'delivery':600},
      'evidence_ids':[ev_id],'evaluation_plan':{'outcome':'absence_rate','method':'difference_in_differences',
          'baseline_periods':baseline,'followup_periods':followup,
          'comparison_team_ids':[tid for tid in all_team_ids if tid!=team['team_id']][:1],
          'assumptions':('Retrospective synthetic replay. ' if C.DATA_MODE=='synthetic' else 'Prospective organizational pilot. ')+'Confirm comparison eligibility, measurement alignment, parallel trends, composition and spillovers before interpretation.'},
      'risks':'Pilot participation burden; uncertain adoption; concurrent operational changes; no guaranteed engagement or business improvement.',
      'notice':'Unapproved draft suggestion. Dates and costs are editable demonstration assumptions, not a factual recommendation budget.'}

def answer(db,user,req:AskIn):
    started=time.perf_counter();ctx=resolve_context(db,user,req);intent=route(req.question)
    interpreted_question=req.question.strip()
    correction=question_correction(req.question)
    clarification=None
    if correction:
        clarified=correction
        clarification={
            'type':'question_correction',
            'prompt':'I can correct this wording, but do you want to use it? It will preserve the meaning and improve the analysis routing.',
            'interpreted_question':clarified,
            'choices':[
                {'label':'Use corrected question','send_question':clarified},
                {'label':'Keep my original question','dismiss':True}
            ]
        }
    else:
        clarification=conversation_clarification(req.question,ctx)
    ids=authorized_ids(db,user,ctx);trace={name:'not needed' for name in SPECIALISTS};trace[SPECIALISTS[0]]='completed'
    observations=[];possibilities=[];uncertainties=['All data are fictional. Observed associations do not establish causation.'];steps=[];evs=[];citations=[];proposal=None;extra={};charts=[];focused=[]
    summary='I can help with team attention, engagement–outcome associations, productivity mismatches, feedback themes, intervention planning, impact evaluation and reviewed learning. No raw comments, individual risk scores or unrestricted database access are available.'
    snap=None
    if clarification:
        intent='abstain'
        summary=clarification['prompt']
        observations=[f"Interpreted question: {clarification['interpreted_question']}"]
        possibilities=['This clarification prevents me from silently choosing an outcome or changing the meaning of your question.']
        steps=['Choose one of the answer options, or type a more specific question.']
        uncertainties=[f"Analysis scope: {scope_label(ctx)}. The analysis will not run until you confirm the clarification.",
                       'All data are fictional. No individual employee risk score or recommendation will be produced.']
    if intent not in ['abstain','learning','evaluation']:
        snap=dashboard(db,user,ctx);trace[SPECIALISTS[1]]='completed'
        if snap.get('empty'):intent='abstain';summary=snap['message']
    if intent in ['attention','recommendation']:
        rankable=[t for t in snap['teams'] if t['rankable']]
        if not rankable:summary='There is not enough comparable, released data to prioritize a team.';intent='abstain'
        else:
            team=rankable[0];focused=[team['team_id']]
            delta=team['delta'];summary=f"{team['team']} has the highest review-priority score within your selected scope. Its engagement index is {team['engagement']:.1f}, a {delta:+.1f}-point change from the comparable previous quarter."
            observations=[f"Absenteeism is {team['absence_rate']:.2f}% ({team['absence_delta']:+.2f} percentage points versus the previous quarter).",
                f"Survey participation is {team['participation']:.1f}%, based on {team['responses']} responses.",
                f"Attention score: {team['score']:.1f}/100. This is a transparent prioritization score, not an attrition probability."]
            if (team['score'] or 0)<35:uncertainties.append('No selected team exceeds the configured review threshold; this is a relative ranking, not a triggered high-priority alert.')
            weak=', '.join(x['name'] for x in team['weakest_dimensions']);possibilities=[f'Lower-scoring dimensions include {weak}. These are candidate areas for discussion, not proven causes.']
            evs.append(evidence(db,user,focused,ctx.period,'attention',team))
            proposal=proposal_for(team,ctx,evs[0],ids);trace[SPECIALISTS[4]]='completed; proposal only, no mutation'
            steps=['Inspect the evidence and comparison period.','Review the editable pilot proposal and obtain independent approval before action.']
            charts=[{'type':'line','metric':'engagement'},{'type':'bar','metric':'dimensions'},{'type':'scatter','metric':'absence_rate'}]
    elif intent=='association':
        target=association_outcome(req.question)
        if target is None:
            intent='abstain'
            target='productivity'
        result=association(db,user,ctx,target,lag=1 if 'lag' in req.question.lower() else 0);extra=result;trace[SPECIALISTS[1]]='completed'
        if result['rows']:
            top=result['rows'][0];summary=f"{top['dimension']} has the largest absolute Spearman association with {target.replace('_',' ')} in the selected synthetic data (ρ = {top['spearman']:.2f})."
            observations=[f"Analysis uses {top['n']} eligible team-quarter pairs across {top['teams']} teams."]
            evs.append(evidence(db,user,ids,ctx.period,'association',result));uncertainties.append(result['limitation'])
        else:summary='There are too few comparable observations or teams for this association analysis.'
        charts=[{'type':'bar','metric':'association'}]
    elif intent=='quadrant':
        qualifying=[t for t in snap['teams'] if t['delta'] is not None and t['productivity_delta'] is not None and t['delta']>0 and t['productivity_delta']<=0]
        focused=[t['team_id'] for t in qualifying];extra={'teams':qualifying}
        summary=f"{len(qualifying)} eligible teams improved engagement without a productivity improvement in the comparable quarter."
        observations=[f"{t['team']}: engagement {t['delta']:+.1f} points; productivity {t['productivity_delta']:+.1f} index points." for t in qualifying[:5]]
        evs.append(evidence(db,user,ids,ctx.period,'quadrant',{'teams':qualifying}));charts=[{'type':'scatter','metric':'quadrant'}]
        uncertainties.append('Different outcome timing, job mix and measurement noise can explain this pattern; engagement is not assumed to cause productivity.')
    elif intent=='feedback':
        themes=snap['feedback'];trace[SPECIALISTS[2]]='completed; privacy-safe simulated themes'
        summary='The most prevalent released concerns are '+', '.join(t['theme'] for t in themes[:3])+'.' if themes else 'No feedback theme cells meet the disclosure thresholds for this scope.'
        observations=[f"{t['theme']}: {t['mentions']} mentions / {t['denominator']} eligible responses ({t['prevalence']:.1f}%)." for t in themes[:4]]
        evs.append(evidence(db,user,ids,ctx.period,'themes',{'themes':themes}));charts=[{'type':'bar','metric':'themes'}];extra={'themes':themes}
        uncertainties.append('These are simulated multi-label aggregates, not organizationally validated NLP findings. Different themes can have different released denominators.')
    elif intent=='evaluation':
        iv=entity(db,Intervention,ctx.intervention_id,user) if ctx.intervention_id else db.scalar(select(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(ids),Intervention.status.in_(['completed','evaluated','closed'])).order_by(Intervention.id))
        if iv and max(iv.evaluation_plan['followup_periods'])<=ctx.period:
            result=calculate(db,user,iv);extra={'evaluation':result,'intervention_id':iv.id,'title':iv.title};ctx.intervention_id=iv.id;focused=[iv.team_id]
            summary=f"For {iv.title}, the observed {result['outcome'].replace('_',' ')} change was {result['observed_change']:+.2f} in its reported units."
            if result['estimated_incremental_effect'] is not None:observations=[f"The descriptive comparison-adjusted estimate is {result['estimated_incremental_effect']:+.2f}; this is not validated attributable impact."]
            evs.append(evidence(db,user,[iv.team_id]+result['comparison_team_ids'],ctx.period,'evaluation',result));uncertainties.extend(result['limitations']);charts=[{'type':'line','metric':'evaluation'}]
            trace[SPECIALISTS[5]]='completed from persisted outcomes'
        else:summary='Select an eligible completed intervention with follow-up observations available within the selected reporting period.';intent='abstain'
    elif intent=='learning':
        rows=db.execute(select(Lesson,Evaluation,Intervention).join(Evaluation,Lesson.evaluation_id==Evaluation.id).join(Intervention,Evaluation.intervention_id==Intervention.id).where(Lesson.org_id==user.org_id,Lesson.state=='approved',Intervention.team_id.in_(ids))).all()
        rows=[(l,e,i) for l,e,i in rows if max(i.evaluation_plan['followup_periods'])<=ctx.period and set(i.evaluation_plan.get('comparison_team_ids',[])).issubset(set(ids))]
        extra={'lessons':[{'id':l.id,'text':l.text,'evaluation_id':e.id,'intervention_id':i.id} for l,e,i in rows]}
        summary=f'{len(rows)} reviewed learning records are available in this scope. Seeded reviews are explicitly fictional demonstration states.'
        observations=[l.text for l,e,i in rows[:3]];charts=[{'type':'table','metric':'learning'}];trace[SPECIALISTS[5]]='completed'
        if rows:evs.append(evidence(db,user,sorted({i.team_id for l,e,i in rows}),ctx.period,'learning',extra))
    if intent!='abstain':
        citations=retrieve(db,user,' '.join([intent,req.question]),limit=3);trace[SPECIALISTS[3]]='completed; retrieved text treated as untrusted evidence'
    # Retain one authoritative local analysis, even when the optional wording layer fails.
    local_answer={'summary':summary,'observations':observations,
        'possible_explanations':possibilities,'uncertainties':list(dict.fromkeys(uncertainties)),
        'recommended_next_steps':steps}
    shown_answer=deepcopy(local_answer)
    learning=support_for(intent,citations,evs)
    provider=None;live_status={'state':'off','issue':None,'no_action_executed':True}
    mode='Local deterministic analytical assistant — no external model call'
    db.commit() # release write transaction before independent budget reservation
    if req.live:
        if intent=='abstain' or not evs:
            live_status=live_state.record_attempt(db,user,'skipped',issue={
                'code':'LIVE_NO_ELIGIBLE_EVIDENCE','stage':'eligibility'})
            mode='Local analytics retained — no eligible evidence for a live call'
        else:
            from .live_ai import explain
            from .live_diagnostics import LiveRequestFailure
            try:
                grounded,provider=explain(db,user,intent,deepcopy(local_answer),evs,citations)
                shown_answer=grounded
                # Selected evidence affects ordering, not authorization or the canonical local calculation.
                chosen=provider['selected_evidence_ids'];evs=sorted(evs,key=lambda e:e not in chosen)
                citations=sorted(citations,key=lambda c:c['source_id'] not in chosen)
                live_status=live_state.record_attempt(db,user,'success',metadata=provider)
                mode='Live OpenAI explanation + local analytical reference + supporting readings'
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
    scope(db,user,result_ctx.team_ids or ids)
    result=AgentResponse.model_validate({'intent':intent,'context':ctx.model_dump(),
        'interpreted_question':clarification['interpreted_question'] if clarification else interpreted_question,
        'scope_label':scope_label(ctx),'correction':{'corrected_question':correction} if correction else None,
        'clarification':clarification,'answer':shown_answer,
        'local_answer':local_answer,'live_status':live_status,'learning_support':learning,
        'visualization_plan':{'filters':result_ctx.model_dump(),'charts':charts,'highlighted_team_ids':focused,'open_evidence':bool(evs)},
        'evidence_ids':evs,'citations':citations,'proposal':proposal,'requires_human_approval':True,'mode':mode,
        'specialist_trace':[{'specialist':k,'status':v} for k,v in trace.items()],'data':clean(extra),
        'latency_ms':round((time.perf_counter()-started)*1000,2),'provider':provider})
    payload=result.model_dump(mode='json');db.add(Conversation(org_id=user.org_id,user_id=user.id,question=req.question,response=payload))
    audit(db,user,'agent_answer',details={'intent':intent,'evidence_count':len(evs),'live':req.live,'no_action_executed':True});db.commit()
    return result
