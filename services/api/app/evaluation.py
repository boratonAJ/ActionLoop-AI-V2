from __future__ import annotations
import math
import numpy as np
from sqlalchemy import select
from fastapi import HTTPException
from .models import Period
from .schemas import Context, EvaluationPlan, ROIIn
from .analytics import frame, clean
from .security import scope


def calculate(db,user,intervention):
    plan=EvaluationPlan.model_validate(intervention.evaluation_plan)
    scope(db,user,[intervention.team_id]+plan.comparison_team_ids)
    if intervention.team_id in plan.comparison_team_ids: raise HTTPException(422,'The treated team cannot also be its own comparison.')
    known={p.id for p in db.scalars(select(Period))}
    if not set(plan.baseline_periods+plan.followup_periods).issubset(known): raise HTTPException(422,'An evaluation period is not registered.')
    ctx=Context(period=max(plan.followup_periods))
    df=frame(db,user,ctx)
    outcome=plan.outcome
    if df.empty: raise HTTPException(422,'No released evaluation data.')
    if outcome=='engagement' and df[df.period.isin(plan.baseline_periods+plan.followup_periods)&df.team_id.isin([intervention.team_id]+plan.comparison_team_ids)].instrument_id.nunique()>1:
        raise HTTPException(422,'Engagement evaluation cannot combine incompatible instrument versions.')
    allperiods=sorted(set(plan.baseline_periods+plan.followup_periods))
    need=len(allperiods)
    valid=df[df.period.isin(allperiods)].dropna(subset=[outcome])
    complete=set(valid.groupby('team_id').period.nunique().loc[lambda s:s==need].index)
    if intervention.team_id not in complete: raise HTTPException(422,'The treated team has missing or suppressed outcomes in the planned periods; no imputation is performed.')
    controls=list(plan.comparison_team_ids);match=[]
    if plan.method=='matched_comparison':
        base=df[df.period.isin(plan.baseline_periods)].groupby('team_id')[['engagement','absence_rate','headcount']].mean().dropna()
        if intervention.team_id not in base.index: raise HTTPException(422,'Baseline matching data are unavailable.')
        target=base.loc[intervention.team_id];candidates=base.loc[base.index.isin(complete)].drop(index=intervention.team_id,errors='ignore')
        # Same business unit and only baseline features; never match on future outcomes.
        unit=df[df.team_id==intervention.team_id].unit_id.iloc[0]
        allowed=set(df[df.unit_id==unit].team_id)
        candidates=candidates.loc[candidates.index.isin(allowed)]
        scales=np.array([10.,2.,50.])
        distances=np.sqrt(np.sum(((candidates-target)/scales)**2,axis=1)).sort_values()
        controls=distances.head(3).index.tolist()
        match=[{'team_id':tid,'baseline_distance':float(distances.loc[tid])} for tid in controls]
    retained=[tid for tid in controls if tid in complete]
    dropped=[tid for tid in controls if tid not in complete]
    treated=valid[valid.team_id==intervention.team_id].sort_values('period')
    pre=float(treated[treated.period.isin(plan.baseline_periods)][outcome].mean())
    post=float(treated[treated.period.isin(plan.followup_periods)][outcome].mean())
    observed=post-pre;incremental=None;cp=None;cf=None;pretrend=None;model=None
    limitation=['All observations are fictional. This is not validated organizational impact.',
        'One treated team: no defensible independent-team confidence interval is reported.',
        'Seasonality, composition, concurrent changes, selection and spillovers may explain observed differences.']
    if plan.method in ['difference_in_differences','matched_comparison']:
        if not retained: raise HTTPException(422,'No complete eligible comparison team remains. Choose another comparison or a descriptive pre/post design.')
        control=valid[valid.team_id.isin(retained)]
        cp=float(control[control.period.isin(plan.baseline_periods)].groupby('team_id')[outcome].mean().mean())
        cf=float(control[control.period.isin(plan.followup_periods)].groupby('team_id')[outcome].mean().mean())
        incremental=observed-(cf-cp)
        if len(plan.baseline_periods)>=3:
            p=sorted(plan.baseline_periods)
            ty=treated[treated.period.isin(p)].set_index('period').reindex(p)[outcome].to_numpy()
            cy=control[control.period.isin(p)].groupby('period')[outcome].mean().reindex(p).to_numpy()
            pretrend=float(np.polyfit(np.arange(len(p)),ty-cy,1)[0])
        limitation.append('Difference-in-differences is descriptive here; parallel trends and a credible counterfactual have not been established.')
    elif plan.method=='interrupted_time_series':
        if len(plan.baseline_periods)<8 or len(plan.followup_periods)<4 or need<12:
            raise HTTPException(422,'Interrupted time series requires at least eight baseline and four follow-up quarters.')
        import statsmodels.api as sm
        seq=treated.set_index('period').reindex(allperiods)
        t=np.arange(need);cut=len(plan.baseline_periods);after=(t>=cut).astype(int)
        X=np.column_stack([np.ones(need),t,after,np.maximum(0,t-cut)])
        fitted=sm.OLS(seq[outcome].to_numpy(),X).fit(cov_type='HAC',cov_kwds={'maxlags':1})
        model={'level_change':float(fitted.params[2]),'slope_change':float(fitted.params[3]),
            'level_change_interval':fitted.conf_int()[2].tolist(),'covariance':'HAC, lag 1; model-based, not randomized causal uncertainty'}
        incremental=float(fitted.params[2])
        limitation.append('Segmented trend assumes stable specification and no coincident interventions. Short series and residual seasonality limit inference.')
    else:
        limitation.append('Pre/post comparison has no counterfactual. Observed change is not an incremental or attributable effect.')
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
    return clean({'status':'calculated','method':plan.method,'outcome':outcome,'treated_baseline':pre,'treated_followup':post,
        'observed_change':observed,'comparison_baseline':cp,'comparison_followup':cf,'estimated_incremental_effect':incremental,
        'confidence_interval':None,'validated_attributable_impact':False,'pretrend_difference_per_quarter':pretrend,
        'placebo_preperiod_difference':placebo,'model':model,'matched_controls':match,'comparison_team_ids':retained,
        'excluded_incomplete_comparisons':dropped,'treated_team_count':1,'comparison_team_count':len(retained),
        'baseline_periods':plan.baseline_periods,'followup_periods':plan.followup_periods,'trend':graph,
        'fully_loaded_cost':sum(intervention.costs.values()),'fidelity':intervention.fidelity,'limitations':limitation,
        'assumptions':plan.assumptions,'interpretation':'Descriptive synthetic estimate. No engagement-points-to-currency conversion.'})

def roi_scenarios(req:ROIIn):
    cost=sum(req.costs.model_dump().values())
    if cost<=0: raise HTTPException(422,'Fully loaded cost must be greater than zero for ROI.')
    result=[]
    for label,attr in [('lower attribution',max(0,req.attribution-.2)),('base assumption',req.attribution),('higher attribution',min(1,req.attribution+.2))]:
        benefit=req.units*req.value_per_unit*attr
        result.append({'scenario':label,'attribution':attr,'monetized_benefit':benefit,'cost':cost,'net_benefit':benefit-cost,'roi_percent':100*(benefit-cost)/cost})
    return clean({'scenarios':result,'benefit_unit':req.benefit_unit,'assumptions':req.assumptions,
        'validated_savings':False,'notice':'What-if financial scenarios only. Attribution is a user assumption, not a model-validated causal estimate.'})
