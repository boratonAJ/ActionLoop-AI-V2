"""Team-level randomized and common-start difference-in-differences evaluation.

Cluster units, not repeated rows, are the independent observations. Supports a
balanced panel only; staggered adoption and unobserved assumptions are NOT hidden
behind an automatic causal-validity flag. Synthetic trials exercise the same code.
"""
from __future__ import annotations
import hashlib,json,math,re
import numpy as np
from scipy import stats
from fastapi import HTTPException
from pydantic import Field, model_validator
from sqlalchemy import select, update
from .models import Experiment, Organization, Team, Observation, Intervention
from .schemas import Strict
from .security import scope, require_role, ANALYSTS, REVIEWERS, entity, audit

class PanelRow(Strict):
    team_id: str = Field(min_length=1,max_length=100)
    period: int = Field(ge=0,le=10000)
    treated: bool
    outcome: float = Field(ge=-1e9,le=1e9)

class Protocol(Strict):
    design: str = Field(pattern='^(cluster_randomized|difference_in_differences)$')
    outcome_name: str = Field(min_length=3,max_length=100)
    outcome_unit: str = Field(min_length=1,max_length=60)
    intervention_start: int = Field(ge=1,le=10000)
    lower_is_better: bool
    assignment_document: str = Field(min_length=20,max_length=4000)
    assumptions: str = Field(min_length=30,max_length=6000)
    implementation_evidence: str = Field(min_length=20,max_length=4000)
    intervention_ids: list[str] = Field(default_factory=list,max_length=100)
    synthetic: bool
    preregistered: bool = False

class ExperimentIn(Strict):
    title: str = Field(min_length=6,max_length=160)
    protocol: Protocol
    observations: list[PanelRow] = Field(min_length=16,max_length=20000)


def _welch(a,b):
    na,nb=len(a),len(b);va,vb=np.var(a,ddof=1),np.var(b,ddof=1)
    effect=float(np.mean(a)-np.mean(b));variance=float(va/na+vb/nb);se=math.sqrt(variance)
    if variance==0:
        return effect,[effect,effect],0.,0. if effect else 1.,None
    df=variance**2/((va/na)**2/(na-1)+(vb/nb)**2/(nb-1))
    critical=float(stats.t.ppf(.975,df));p=float(2*stats.t.sf(abs(effect/se),df))
    return effect,[effect-critical*se,effect+critical*se],se,p,float(df)


def calculate(req:ExperimentIn):
    protocol=req.protocol;rows=req.observations;by={}
    for row in rows:
        key=(row.team_id,row.period)
        if key in by:raise HTTPException(422,'Duplicate team-period in the evaluation panel.')
        by[key]=row
    teams=sorted({r.team_id for r in rows});periods=sorted({r.period for r in rows})
    pre=[p for p in periods if p<protocol.intervention_start];post=[p for p in periods if p>=protocol.intervention_start]
    if len(pre)<2 or len(post)<2:raise HTTPException(422,'At least two baseline and two follow-up periods are required.')
    if periods!=list(range(min(periods),max(periods)+1)):raise HTTPException(422,'The panel has unaccounted reporting-period gaps.')
    if len(rows)!=len(teams)*len(periods):raise HTTPException(422,'Use a balanced complete panel; missing values are not silently imputed.')
    values={};treated=[];controls=[]
    for team in teams:
        group={by[(team,p)].treated for p in periods}
        if len(group)!=1:raise HTTPException(422,'This estimator supports stable cluster assignment and a common treatment start, not staggered adoption.')
        values[team]={p:by[(team,p)].outcome for p in periods}
        (treated if group.pop() else controls).append(team)
    if min(len(treated),len(controls))<4:raise HTTPException(422,'At least four independent teams per arm are required by this estimator; precision may still be limited.')
    def means(ids,period_list):return np.array([np.mean([values[t][p] for p in period_list]) for t in ids],dtype=float)
    tp,tf,cp,cf=means(treated,pre),means(treated,post),means(controls,pre),means(controls,post)
    # Randomized ITT: follow-up team means. Common-start DID: team changes.
    x,y=(tf,cf) if protocol.design=='cluster_randomized' else (tf-tp,cf-cp)
    effect,interval,se,p,df=_welch(x,y)
    placebo=None
    if len(pre)>=4:
        half=len(pre)//2
        a=means(treated,pre[half:])-means(treated,pre[:half]);b=means(controls,pre[half:])-means(controls,pre[:half])
        pe,pi,_,pp,_=_welch(a,b);placebo={'effect':pe,'interval_95':pi,'p_value':pp,'warning':'Failure to reject a placebo is not proof of parallel trends.'}
    slopes=[float(np.polyfit(pre,[values[t][p] for p in pre],1)[0]) for t in teams]
    slope_map=dict(zip(teams,slopes));pretrend=_welch(np.array([slope_map[t] for t in treated]),np.array([slope_map[t] for t in controls]))
    # Reproducible leave-one-cluster-out sensitivity; no future-outcome matching.
    loo=[]
    for i in range(len(x)):loo.append(float(np.delete(x,i).mean()-y.mean()))
    for i in range(len(y)):loo.append(float(x.mean()-np.delete(y,i).mean()))
    trend=[{'period':p,'treated':float(np.mean([values[t][p] for t in treated])),
        'comparison':float(np.mean([values[t][p] for t in controls])),
        'phase':'baseline' if p in pre else 'follow-up'} for p in periods]
    limitations=['Independent, equally weighted team clusters are assumed. Confidence intervals use Welch small-sample degrees of freedom.',
        'Assignment evidence, attrition, measurement changes, spillovers and concurrent interventions require independent review.',
        'Statistical significance does not establish business value. A null or harmful effect is a valid outcome.']
    if protocol.design=='difference_in_differences':limitations.append('Parallel trends and no anticipation are identifying assumptions, not software-verified facts. This is not a staggered-treatment estimator.')
    if protocol.synthetic:limitations.append('Synthetic outcomes validate execution and known-effect recovery only; they are not observed organizational impact.')
    return {'method':protocol.design,'outcome':protocol.outcome_name,'unit':protocol.outcome_unit,'effect':effect,
        'confidence_interval_95':interval,'standard_error':se,'degrees_of_freedom':df,'p_value':p,
        'treated_team_count':len(treated),'comparison_team_count':len(controls),'baseline_periods':pre,'followup_periods':post,
        'treated_baseline':float(tp.mean()),'treated_followup':float(tf.mean()),'control_baseline':float(cp.mean()),'control_followup':float(cf.mean()),
        'observed_change':float((tf-tp).mean()),'pretrend_slope_difference':pretrend[0],'pretrend_interval_95':pretrend[1],
        'baseline_placebo':placebo,'leave_one_team_out_range':[min(loo),max(loo)],'trend':trend,
        'beneficial_direction':effect<0 if protocol.lower_is_better else effect>0,
        'synthetic':protocol.synthetic,'review_status':'unreviewed','validated_organizational_impact':False,
        'limitations':limitations,'estimator_version':'cluster-welch-v2.0.0'}


def create(db,user,req):
    require_role(user,ANALYSTS);org=db.get(Organization,user.org_id)
    if req.protocol.synthetic!=org.synthetic:raise HTTPException(422,'Protocol and organization classifications must match.')
    growth_label = re.search(r'\b(growth|development|q\s*1[12]|q\s*0?6|gallup|skill|learning)\b', req.protocol.outcome_name, re.IGNORECASE)
    if not org.synthetic and growth_label:
        raise HTTPException(422, 'Real growth trial outcomes must come from released registered measurements under an approved growth protocol. Raw panels have no verifiable counts, privacy or source lineage; use the governed protocol evaluation endpoint.')
    scope(db,user,list({r.team_id for r in req.observations}))
    for iid in req.protocol.intervention_ids:
        iv=entity(db,Intervention,iid,user)
        if iv.status not in ('completed','evaluated','closed'):raise HTTPException(409,'Linked interventions need confirmed execution before impact evaluation.')
    result=calculate(req);payload=req.model_dump(mode='json')
    if not org.synthetic:
        # Preserve generic real-panel method exploration without presenting a
        # free-form array as released organizational measurement. A renamed
        # growth panel cannot evade the governed-source review requirement.
        payload['protocol'] = {**payload['protocol'], 'source_status': 'unverified_raw_panel',
            'review_eligible': False, 'preregistration_claim_unverified': payload['protocol']['preregistered'], 'preregistered': False}
        result = {**result, 'source_status': 'unverified_raw_panel', 'data_classification': 'unverified_supplied_panel',
            'review_eligible': False, 'claim_scope': 'Descriptive calculation from user-supplied values; source, counts, privacy and organizational provenance are unverified.',
            'limitations': ['This raw-panel method demonstration cannot receive an impact review or support a benefit ledger. Register and release measurement sources under an approved protocol for governed growth evaluation.', *result['limitations']]}
    digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    row=Experiment(org_id=user.org_id,title=req.title,protocol=payload['protocol'],observations=payload['observations'],input_hash=digest,
        result=result,creator_id=user.id)
    db.add(row);db.flush();audit(db,user,'experiment_calculated',row.id,{'sha256':digest,'estimator':result['estimator_version']});db.commit();return row


def authorized_source(db,user,row):
    """Check every planned team, including excluded/protected trial clusters."""
    if row.org_id != user.org_id:
        raise HTTPException(404, 'Not found.')
    teams = {r['team_id'] for r in row.observations}
    teams.update(row.protocol.get('all_planned_team_ids', []))
    teams.update(row.result.get('source_provenance', {}).get('team_ids', []))
    scope(db, user, sorted(teams))
    if row.protocol.get('growth_protocol_id') or row.protocol.get('registered_source'):
        from .growth_workflows import authorize_trial_source
        authorize_trial_source(db, user, row)
    return row


def review_eligibility(row):
    if row.state != 'calculated':
        return {'review_eligible': False, 'review_eligibility_reason': 'This immutable evaluation already has a review.'}
    if not row.protocol.get('synthetic') and not (row.protocol.get('registered_source') and row.protocol.get('growth_protocol_id')):
        return {'review_eligible': False,
                'review_eligibility_reason': 'This real raw panel has no registered measurement provenance. Create an approved registered-source growth protocol evaluation before requesting impact review.'}
    if row.protocol.get('review_eligible') is False:
        return {'review_eligible': False, 'review_eligibility_reason': 'This raw-panel method demonstration is not eligible for impact review.'}
    return {'review_eligible': True, 'review_eligibility_reason': 'Independent review is available subject to role, scope and current source authorization.'}


def review(db,user,row,req):
    require_role(user,REVIEWERS)
    authorized_source(db,user,row)
    if row.creator_id==user.id:raise HTTPException(403,'An independent reviewer must assess this evaluation.')
    eligibility = review_eligibility(row)
    if not eligibility['review_eligible']:
        raise HTTPException(409, eligibility['review_eligibility_reason'])
    if row.state!='calculated':raise HTTPException(409,'This immutable evaluation already has a review. Create a new version to revise it.')
    state='reviewed' if req.approve else 'rejected'
    result={**row.result,'review_status':state,'validated_organizational_impact':False,
        'claim_scope':'independently reviewed synthetic calculation' if row.protocol['synthetic'] else 'reviewed estimate conditional on the documented design and identifying assumptions'}
    if result.get('status') == 'inconclusive':
        result = {**result, 'claim_scope': 'independently reviewed measurement or implementation gaps; no effect estimate or positive disposition is supported'}
    changed = db.execute(update(Experiment).where(Experiment.id == row.id, Experiment.org_id == user.org_id,
        Experiment.state == 'calculated').values(state=state, reviewer_id=user.id, review_note=req.note, result=result))
    if changed.rowcount != 1:
        db.rollback()
        raise HTTPException(409, 'This immutable evaluation received a concurrent review. Refresh before continuing.')
    audit(db,user,'experiment_reviewed',row.id,{'approved':req.approve});db.commit();db.refresh(row);return row


def demo_payload(db,user,scenario='beneficial'):
    """New synthetic trial observations, not a rewrite of historical KPI records."""
    if not db.get(Organization,user.org_id).synthetic:raise HTTPException(409,'Trial simulation is available only in a synthetic organization.')
    teams=scope(db,user)[:24]
    if len(teams)<8:raise HTTPException(422,'Select an authorized tenant scope with at least eight teams.')
    if scenario not in ('beneficial','null','harmful'):raise HTTPException(422,'Unknown simulation scenario.')
    rng=np.random.default_rng(91824);assignment=set(rng.choice(teams,len(teams)//2,replace=False).tolist())
    # The known treatment coefficient is only a fixture-generation parameter.
    # Neither the estimator input nor the agent receives the hidden coefficient.
    effect={'beneficial':-1.2,'null':0.,'harmful':.8}[scenario];rows=[]
    for t in teams:
        baseline=5+rng.normal(0,.25)
        for p in range(8):
            y=baseline+.08*p+.12*np.sin(p*np.pi/2)+rng.normal(0,.08)+(effect if t in assignment and p>=4 else 0)
            rows.append({'team_id':t,'period':p,'treated':t in assignment,'outcome':round(float(y),6)})
    return {'title':f'Synthetic contact-center workload trial — {scenario}',
        'protocol':{'design':'cluster_randomized','outcome_name':'Absence rate','outcome_unit':'percentage points','intervention_start':4,
            'lower_is_better':True,'assignment_document':'Fictional randomized team allocation from a fixed reproducible simulation seed.',
            'assumptions':'Independent teams, common measurement periods, complete follow-up, no spillovers; these assumptions are true by simulation design, not established for an organization.',
            'implementation_evidence':'Synthetic trial execution generated for acceptance and marketability exploration; no real workplace action is claimed.',
            'synthetic':True,'preregistered':False,'intervention_ids':[]},'observations':rows}
