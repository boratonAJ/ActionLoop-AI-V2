from __future__ import annotations
import numpy as np
from sqlalchemy import select
from fastapi import HTTPException
from .models import Organization, Period, Progress
from .schemas import Context, EvaluationPlan, ROIIn
from .analytics import frame, clean
from .security import scope


def planned_periods(db, plan):
    ids = set(plan.baseline_periods + plan.followup_periods)
    periods = {row.id: row for row in db.scalars(select(Period).where(Period.id.in_(ids)))}
    if set(periods) != ids:
        raise HTTPException(422, 'An evaluation period is not registered.')
    return periods


def evaluation_schedule(db, plan, start, end, review, user=None):
    if plan.outcome in ('custom_growth_development', 'registered_growth'):
        from .growth_evaluation import schedule
        if user is None:
            raise HTTPException(422, 'Authorize the selected growth measurement windows before scheduling.')
        return schedule(db, user, plan, start, end, review)
    periods = planned_periods(db, plan)
    if max(periods[p].end_date for p in plan.baseline_periods) >= start:
        raise HTTPException(422, 'Every baseline quarter must end before the intervention starts.')
    if min(periods[p].start_date for p in plan.followup_periods) <= end:
        raise HTTPException(422, 'Every follow-up quarter must start after the intervention ends.')
    last_followup = max(periods[p].end_date for p in plan.followup_periods)
    if review and review < last_followup:
        raise HTTPException(422, 'Review date must be on or after the last planned follow-up quarter ends.')
    if plan.method == 'difference_in_differences' and not plan.comparison_team_ids:
        raise HTTPException(422, 'Difference-in-differences requires an explicit comparison team.')
    return review or last_followup


def sample_coverage(rows, team_ids, periods, outcome):
    expected = len(set(team_ids)) * len(periods)
    if rows.empty:
        return {'planned': expected, 'eligible': 0, 'missing': expected, 'protected': 0}
    selected = rows[rows.team_id.isin(team_ids) & rows.period.isin(periods)]
    eligible = int((~selected.suppressed & selected[outcome].notna()).sum())
    protected = int(selected.suppressed.sum())
    return {'planned': expected, 'eligible': eligible, 'missing': expected-eligible-protected, 'protected': protected}


def calculate(db,user,intervention,record_inconclusive=False):
    plan=EvaluationPlan.model_validate(intervention.evaluation_plan)
    if plan.outcome in ('custom_growth_development', 'registered_growth'):
        from .growth_evaluation import calculate as calculate_growth
        return calculate_growth(db, user, intervention, plan, record_inconclusive=record_inconclusive)
    scope(db,user,[intervention.team_id]+plan.comparison_team_ids)
    if intervention.team_id in plan.comparison_team_ids: raise HTTPException(422,'The treated team cannot also be its own comparison.')
    periods = planned_periods(db, plan)
    start, end = intervention.start_date, intervention.end_date
    if intervention.review_date:
        evaluation_schedule(db, plan, start, end, intervention.review_date)
    followup_start = min(periods[p].start_date for p in plan.followup_periods)
    overlaps = followup_start <= end
    ctx=Context(period=max(plan.followup_periods))
    rows=frame(db,user,ctx,include_suppressed=True)
    outcome=plan.outcome
    synthetic = db.get(Organization, user.org_id).synthetic
    events = db.scalars(select(Progress).where(Progress.org_id == user.org_id,
        Progress.intervention_id == intervention.id, Progress.event_type == 'concurrent_event').order_by(Progress.event_date, Progress.created_at)).all()
    controls = list(plan.comparison_team_ids) if plan.method in ('matched_comparison','difference_in_differences') else []
    retained = []
    def metadata():
        return {'method':plan.method, 'outcome':outcome, 'baseline_periods':plan.baseline_periods, 'followup_periods':plan.followup_periods,
                'assumptions':plan.assumptions, 'fidelity':intervention.fidelity, 'validated_attributable_impact':False,
                'confidence_interval':None, 'comparison_team_ids':retained, 'data_classification':'synthetic' if synthetic else 'organizational',
                'followup_label':'Observed during implementation or later' if overlaps else 'Post-intervention follow-up',
                'concurrent_events':[{'date':event.event_date, 'note':event.note} for event in events],
                'coverage':{label:{'treated':sample_coverage(rows, [intervention.team_id], window, outcome),
                                   'comparison':sample_coverage(rows, controls, window, outcome)}
                            for label, window in [('baseline', plan.baseline_periods), ('followup', plan.followup_periods)]}}

    limitations = ['One treated team: no defensible independent-team confidence interval is reported.',
                   'Seasonality, composition, concurrent changes, selection and spillovers may explain observed differences.']
    if synthetic:
        limitations.insert(0, 'Fictional demonstration outcomes. Observed changes do not establish organizational impact.')
    if overlaps:
        limitations.append('The historical follow-up begins during implementation. It cannot show post-completion change.')

    def withhold(message):
        if not record_inconclusive:
            raise HTTPException(422, message)
        return clean({**metadata(), 'status':'inconclusive', 'limitations':[message, *limitations], 'trend':[],
                      'interpretation':'Comparison withheld. The available evidence cannot support an evaluated conclusion.'})

    if max(periods[p].end_date for p in plan.baseline_periods) >= start or followup_start < start:
        return withhold('The baseline and follow-up dates do not isolate the approved start of implementation.')
    if min(len(plan.baseline_periods), len(plan.followup_periods)) < 2:
        return withhold('At least two baseline and two follow-up team-quarter observations are required.')
    if rows.empty:
        return withhold('No released evaluation data are available.')
    df=rows[~rows.suppressed]
    allperiods=sorted(set(plan.baseline_periods+plan.followup_periods))
    need=len(allperiods)
    valid=df[df.period.isin(allperiods)].dropna(subset=[outcome])
    complete=set(valid.groupby('team_id').period.nunique().loc[lambda s:s==need].index)
    if intervention.team_id not in complete:
        return withhold('The treated team has missing or protected outcomes in the planned quarters. No imputation was used.')
    match=[]
    if plan.method=='matched_comparison':
        base=df[df.period.isin(plan.baseline_periods)].groupby('team_id')[['engagement','absence_rate','headcount']].mean().dropna()
        if intervention.team_id not in base.index: return withhold('Baseline matching data are unavailable.')
        target=base.loc[intervention.team_id];candidates=base.loc[base.index.isin(complete)].drop(index=intervention.team_id,errors='ignore')
        # Same business unit and only baseline features; never match on future outcomes.
        unit=df[df.team_id==intervention.team_id].unit_id.iloc[0]
        allowed=set(df[df.unit_id==unit].team_id)
        candidates=candidates.loc[candidates.index.isin(allowed.intersection(controls) if controls else allowed)]
        scales=np.array([10.,2.,50.])
        distances=np.sqrt(np.sum(((candidates-target)/scales)**2,axis=1)).sort_values()
        controls=distances.head(3).index.tolist()
        match=[{'team_id':tid,'baseline_distance':float(distances.loc[tid])} for tid in controls]
    retained=[tid for tid in controls if tid in complete]
    dropped=[tid for tid in controls if tid not in complete]
    used = [intervention.team_id] + (retained if plan.method in ('matched_comparison','difference_in_differences') else [])
    if outcome=='engagement' and valid[valid.team_id.isin(used)].instrument_id.nunique()>1:
        return withhold('Engagement evaluation requires compatible survey instrument versions.')
    treated=valid[valid.team_id==intervention.team_id].sort_values('period')
    pre=float(treated[treated.period.isin(plan.baseline_periods)][outcome].mean())
    post=float(treated[treated.period.isin(plan.followup_periods)][outcome].mean())
    observed=post-pre;incremental=None;cp=None;cf=None;pretrend=None;model=None
    if plan.method in ['difference_in_differences','matched_comparison']:
        if not retained: return withhold('No complete eligible comparison team remains in the planned design.')
        control=valid[valid.team_id.isin(retained)]
        cp=float(control[control.period.isin(plan.baseline_periods)].groupby('team_id')[outcome].mean().mean())
        cf=float(control[control.period.isin(plan.followup_periods)].groupby('team_id')[outcome].mean().mean())
        incremental=observed-(cf-cp)
        if len(plan.baseline_periods)>=3:
            p=sorted(plan.baseline_periods)
            ty=treated[treated.period.isin(p)].set_index('period').reindex(p)[outcome].to_numpy()
            cy=control[control.period.isin(p)].groupby('period')[outcome].mean().reindex(p).to_numpy()
            pretrend=float(np.polyfit(np.arange(len(p)),ty-cy,1)[0])
        limitations.append('The adjusted comparison is descriptive. Parallel trends and a credible counterfactual have not been established.')
    elif plan.method=='interrupted_time_series':
        if len(plan.baseline_periods)<8 or len(plan.followup_periods)<4 or need<12:
            return withhold('Interrupted time series requires at least eight baseline and four follow-up quarters.')
        ordinals = sorted(periods[p].ordinal for p in allperiods)
        # An implementation window can leave a gap between the pre/post phases.
        # Fit against actual quarter spacing instead of treating the gap as one quarter.
        import statsmodels.api as sm
        seq=treated.set_index('period').reindex(allperiods)
        t=np.array(ordinals)-ordinals[0];cut=t[len(plan.baseline_periods)];after=(t>=cut).astype(int)
        X=np.column_stack([np.ones(need),t,after,np.maximum(0,t-cut)])
        fitted=sm.OLS(seq[outcome].to_numpy(),X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
        model={'level_change':float(fitted.params[2]),'slope_change':float(fitted.params[3]),
            'level_change_interval':fitted.conf_int()[2].tolist(),'covariance':'HAC, lag 1; model-based, not randomized causal uncertainty'}
        incremental=float(fitted.params[2])
        limitations.append('Segmented trend assumes stable specification and no coincident interventions. Short series and residual seasonality limit inference.')
    else:
        limitations.append('Pre/post comparison has no counterfactual. Observed change does not estimate an attributable effect.')
    graph=[]
    for p in allperiods:
        tr=treated[treated.period==p]
        co=valid[(valid.team_id.isin(retained))&(valid.period==p)]
        graph.append({'period':p,'treated':float(tr[outcome].mean()),'comparison':float(co[outcome].mean()) if len(co) else None,'phase':'baseline' if p in plan.baseline_periods else 'follow-up'})
    # Placebo sensitivity uses pre-treatment outcomes only.
    placebo=None
    if len(plan.baseline_periods)>=4 and retained:
        p=sorted(plan.baseline_periods);mid=len(p)//2;ctrl=valid[valid.team_id.isin(retained)]
        placebo=(float(treated[treated.period.isin(p[mid:])][outcome].mean())-float(treated[treated.period.isin(p[:mid])][outcome].mean()))-(float(ctrl[ctrl.period.isin(p[mid:])][outcome].mean())-float(ctrl[ctrl.period.isin(p[:mid])][outcome].mean()))
    return clean({**metadata(),'status':'calculated','treated_baseline':pre,'treated_followup':post,
        'observed_change':observed,'comparison_baseline':cp,'comparison_followup':cf,'estimated_incremental_effect':incremental,
        'pretrend_difference_per_quarter':pretrend,
        'placebo_preperiod_difference':placebo,'model':model,'matched_controls':match,'comparison_team_ids':retained,
        'excluded_incomplete_comparisons':dropped,'treated_team_count':1,'comparison_team_count':len(retained),
        'trend':graph,'fully_loaded_cost':sum(intervention.costs.values()),'limitations':limitations,
        'interpretation':('Descriptive fictional comparison.' if synthetic else 'Descriptive organizational comparison.')})

def roi_scenarios(req:ROIIn):
    cost=sum(req.costs.model_dump().values())
    if cost<=0: raise HTTPException(422,'Fully loaded cost must be greater than zero for ROI.')
    result=[]
    for label,attr in [('lower attribution',max(0,req.attribution-.2)),('base assumption',req.attribution),('higher attribution',min(1,req.attribution+.2))]:
        benefit=req.units*req.value_per_unit*attr
        result.append({'scenario':label,'attribution':attr,'monetized_benefit':benefit,'cost':cost,'net_benefit':benefit-cost,'roi_percent':100*(benefit-cost)/cost})
    return clean({'scenarios':result,'benefit_unit':req.benefit_unit,'assumptions':req.assumptions,
        'validated_savings':False,'notice':'What-if financial scenarios only. Attribution is a user assumption, not a model-validated causal estimate.'})
