"""One analytical implementation for dashboard, exports and the assistant.

All cuts use fixed team-quarter cells. Suppressed cells never contribute to
higher-level totals, preventing reconstruction by subtracting released totals.
"""
from __future__ import annotations
import hashlib, json, math
import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from .models import Observation, Team, Department, Unit, Period, Dimension, Theme, Intervention, Organization, Evidence
from .schemas import Context
from .security import scope
from .registry import METRICS, DIMENSIONS, ATTENTION_WEIGHTS
from .config import MIN_CELL


def clean(v):
    if isinstance(v, dict): return {str(k):clean(x) for k,x in v.items()}
    if isinstance(v, (list,tuple)): return [clean(x) for x in v]
    if isinstance(v, (np.integer,)): return int(v)
    if isinstance(v, (float,np.floating)): return round(float(v),4) if math.isfinite(v) else None
    if isinstance(v,np.bool_): return bool(v)
    return v

def authorized_ids(db, user, ctx: Context):
    if not db.get(Period, ctx.period): raise HTTPException(422,'Reporting period is not registered.')
    ids = scope(db,user,ctx.team_ids or None)
    if ctx.department_id:
        dep=db.get(Department,ctx.department_id)
        if not dep or dep.org_id!=user.org_id: raise HTTPException(404,'Department not found.')
        ids=list(db.scalars(select(Team.id).where(Team.id.in_(ids),Team.department_id==dep.id)))
    if ctx.unit_id:
        unit=db.get(Unit,ctx.unit_id)
        if not unit or unit.org_id!=user.org_id: raise HTTPException(404,'Business unit not found.')
        ids=list(db.scalars(select(Team.id).join(Department).where(Team.id.in_(ids),Department.unit_id==unit.id)))
    return ids

def frame(db: Session,user,ctx: Context, include_suppressed=False):
    ids=authorized_ids(db,user,ctx)
    q=select(Observation,Team.name,Department.id,Department.name,Unit.id,Unit.name).join(Team,Observation.team_id==Team.id).join(Department,Team.department_id==Department.id).join(Unit,Department.unit_id==Unit.id).where(Observation.org_id==user.org_id,Observation.team_id.in_(ids),Observation.period<=ctx.period)
    rows=[]
    for o,team,dep_id,dep,unit_id,unit in db.execute(q):
        r={c.name:getattr(o,c.name) for c in o.__table__.columns}
        r.update(team=team,department_id=dep_id,department=dep,unit_id=unit_id,unit=unit)
        r['suppressed']=o.responses<MIN_CELL or o.headcount<MIN_CELL
        r['participation']=100*o.responses/o.headcount if o.headcount else None
        r['turnover_rate']=100*o.leavers/o.headcount if o.headcount else None
        r['absence_rate']=100*o.absence_days/o.scheduled_days if o.scheduled_days else None
        if include_suppressed or not r['suppressed']: rows.append(r)
    return pd.DataFrame(rows)

def weighted(df,key,weight):
    if df.empty: return None
    valid=df[key].notna() & (df[weight]>0)
    return float(np.average(df.loc[valid,key],weights=df.loc[valid,weight])) if valid.any() else None

def previous_period(db, period, offset=1):
    current=db.get(Period,period)
    return db.scalar(select(Period.id).where(Period.ordinal==current.ordinal-offset)) if current else None

def aggregate(df):
    if df.empty: return {k:None for k in ['engagement','participation','turnover_rate','absence_rate','productivity','quality','customer_satisfaction','safety_incidents','headcount','responses','teams']}
    head=float(df.headcount.sum()); scheduled=float(df.scheduled_days.sum())
    return clean(dict(engagement=weighted(df,'engagement','responses') if df.instrument_id.nunique()==1 else None,participation=100*df.responses.sum()/head if head else None,
        turnover_rate=100*df.leavers.sum()/head if head else None,absence_rate=100*df.absence_days.sum()/scheduled if scheduled else None,
        productivity=weighted(df,'productivity','headcount'),quality=weighted(df,'quality','headcount'),
        customer_satisfaction=weighted(df,'customer_satisfaction','headcount'),safety_incidents=int(df.safety_incidents.sum()),
        headcount=int(head),responses=int(df.responses.sum()),teams=int(df.team_id.nunique())))

def dimensions_frame(db, user, df):
    if df.empty: return pd.DataFrame(columns=['observation_id','name','score','n','team_id','period'])
    rows=[{'observation_id':d.observation_id,'name':d.name,'score':d.score,'n':d.n} for d in db.scalars(select(Dimension).where(Dimension.org_id==user.org_id,Dimension.observation_id.in_(df.id.tolist()),Dimension.n>=MIN_CELL))]
    if not rows: return pd.DataFrame(columns=['observation_id','name','score','n','team_id','period'])
    return pd.DataFrame(rows).merge(df[['id','team_id','period']],left_on='observation_id',right_on='id')

def theme_summary(db,user,df,period=None):
    if df.empty: return [],[]
    rows=[]; lookup=df.set_index('id')['period'].to_dict()
    for t in db.scalars(select(Theme).where(Theme.org_id==user.org_id,Theme.observation_id.in_(df.id.tolist()))):
        # Fixed source-cell suppression, before any user-selectable aggregation.
        if t.denominator<MIN_CELL or 0<t.mentions<MIN_CELL or 0<t.denominator-t.mentions<MIN_CELL: continue
        rows.append(dict(theme=t.theme,period=lookup[t.observation_id],mentions=t.mentions,denominator=t.denominator,
                         negative=t.negative if (t.negative==0 or t.negative>=MIN_CELL) and (t.mentions-t.negative==0 or t.mentions-t.negative>=MIN_CELL) else None))
    if not rows: return [],[]
    tdf=pd.DataFrame(rows)
    def group(g):
        return {'theme':g.name if isinstance(g.name,str) else g.name[-1], 'mentions':int(g.mentions.sum()),
                'denominator':int(g.denominator.sum()),'prevalence':round(100*g.mentions.sum()/g.denominator.sum(),2),
                'negative_mentions':int(g.negative.sum()) if g.negative.notna().all() else None}
    latest=tdf[tdf.period==(period if period is not None else df.period.max())]
    current=[dict(theme=k,mentions=int(g.mentions.sum()),denominator=int(g.denominator.sum()),
        prevalence=round(100*g.mentions.sum()/g.denominator.sum(),2),
        negative_mentions=int(g.negative.sum()) if g.negative.notna().all() else None) for k,g in latest.groupby('theme')]
    trend=[dict(period=p,theme=k,prevalence=round(100*g.mentions.sum()/g.denominator.sum(),2)) for (p,k),g in tdf.groupby(['period','theme'])]
    return sorted(current,key=lambda x:x['prevalence'],reverse=True),trend

def attention(db,user,df,dims,period):
    if df.empty: return []
    periods=sorted(df.period.unique()); idx=periods.index(period) if period in periods else -1
    prev=previous_period(db,period)
    current=df[df.period==period]; prior=df[df.period==prev] if prev else df.iloc[:0]
    history_periods=[p for p in [previous_period(db,period,3),previous_period(db,period,2),prev,period] if p]
    old=prior.set_index('team_id').to_dict('index')
    org=db.get(Organization,user.org_id); weights=(org.settings or {}).get('attention_weights',ATTENTION_WEIGHTS)
    rows=[]
    for _,r in current.iterrows():
        p=old.get(r.team_id)
        valid=p is not None and p['instrument_id']==r.instrument_id and pd.notna(r.engagement) and pd.notna(p['engagement'])
        delta=float(r.engagement-p['engagement']) if valid else None
        adelta=float(r.absence_rate-p['absence_rate']) if valid else None
        tdelta=float(r.turnover_rate-p['turnover_rate']) if valid else None
        history=df[(df.team_id==r.team_id)&(df.instrument_id==r.instrument_id)].set_index('period').reindex(history_periods)
        diffs=history.engagement.diff().dropna()
        persistence=float((diffs<0).sum()/max(1,len(diffs)))
        td=dims[(dims.team_id==r.team_id)&(dims.period==period)] if not dims.empty else dims
        weakest=td.dropna(subset=['score']).sort_values('score').head(2)
        concern=float(np.clip((65-weakest.score.mean())/25,0,1)) if len(weakest) else 0
        raw={'deterioration':float(np.clip(-(delta or 0)/15,0,1)),'persistence':persistence,
             'operational':float(np.clip(max(adelta or 0,tdelta or 0)/3,0,1)),'dimensions':concern}
        reliability=float(np.clip(r.participation/80,.25,1))
        score=100*sum(raw[k]*weights[k] for k in raw)*reliability if valid else None
        components={k:round(raw[k]*weights[k]*100*reliability,2) for k in raw}
        rows.append(clean(dict(team_id=r.team_id,team=r.team,department=r.department,department_id=r.department_id,unit=r.unit,
            engagement=r.engagement,delta=delta,absence_rate=r.absence_rate,absence_delta=adelta,
            turnover_rate=r.turnover_rate,turnover_delta=tdelta,productivity=r.productivity,
            productivity_delta=float(r.productivity-p['productivity']) if valid and pd.notna(r.productivity) and pd.notna(p['productivity']) else None,
            quality=r.quality,customer_satisfaction=r.customer_satisfaction,safety_incidents=r.safety_incidents,
            participation=r.participation,headcount=r.headcount,responses=r.responses,score=score,components=components,
            weakest_dimensions=weakest[['name','score']].to_dict('records'),context=r.context,rankable=valid,
            warning='Low response coverage; interpret cautiously.' if r.participation<60 else None)))
    return sorted(rows,key=lambda x:x['score'] if x['score'] is not None else -1,reverse=True)

def distribution(values,bins=10):
    v=np.asarray([x for x in values if x is not None and np.isfinite(x)],dtype=float)
    if not len(v): return []
    count,edges=np.histogram(v,bins=bins)
    return [dict(low=round(float(edges[i]),2),high=round(float(edges[i+1]),2),count=int(c)) for i,c in enumerate(count)]

def dashboard(db,user,ctx):
    all_df=frame(db,user,ctx,include_suppressed=True)
    if all_df.empty: return {'empty':True,'period':ctx.period,'message':'No authorized observations for these filters.'}
    df=all_df[~all_df.suppressed].copy()
    if df.empty: return {'empty':True,'period':ctx.period,'message':'All selected cells are suppressed. Broaden to other authorized teams.'}
    dims=dimensions_frame(db,user,df)
    periods=sorted(all_df.period.unique()); idx=periods.index(ctx.period) if ctx.period in periods else -1
    prev=previous_period(db,ctx.period)
    yearago=previous_period(db,ctx.period,4)
    cur=df[df.period==ctx.period]; prior=df[df.period==prev]; yy=df[df.period==yearago]
    current=aggregate(cur); previous=aggregate(prior); yoy=aggregate(yy)
    compatible_current=cur.instrument_id.nunique()==1
    comparable=compatible_current and prior.instrument_id.nunique()==1 and set(cur.instrument_id)==set(prior.instrument_id)
    ranked=attention(db,user,df,dims,ctx.period)
    ids=authorized_ids(db,user,ctx)
    interventions=list(db.scalars(select(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(ids))))
    statuses={s:sum(i.status==s for i in interventions) for s in ['draft','submitted','under_review','approved','active','completed','evaluated','closed','rejected','revision_requested']}
    current['teams_attention']=sum((r['score'] or 0)>=35 for r in ranked)
    current['active_interventions']=statuses['active']
    den=sum(statuses[k] for k in ['approved','active','completed','evaluated','closed'])
    current['completion_rate']=100*sum(statuses[k] for k in ['completed','evaluated','closed'])/den if den else None
    kpis=[]
    for k,meta in METRICS.items():
        val=current.get(k); pv=previous.get(k)
        change=val-pv if val is not None and pv is not None and (k!='engagement' or comparable) else None
        kpis.append(dict(key=k,**meta,value=val,previous=pv,change=change,
            relative_change=100*change/abs(pv) if change is not None and pv else None,
            year_ago=yoy.get(k),target=(db.get(Organization,user.org_id).settings or {}).get('targets',{}).get(k),
            period=ctx.period if k not in ['active_interventions','completion_rate'] else 'current workflow state',
            denominator_value=(float(cur.loc[cur.engagement.notna(),'responses'].sum()) if k=='engagement' and compatible_current else
                None if k=='engagement' else float(cur.scheduled_days.sum()) if k=='absence_rate' else
                float(cur.loc[cur[k].notna(),'headcount'].sum()) if k in ['productivity','quality','customer_satisfaction'] else
                len(cur) if k=='safety_incidents' else sum(r['score'] is not None for r in ranked) if k=='teams_attention' else
                len(interventions) if k=='active_interventions' else den if k=='completion_rate' else current.get('headcount')),
            refreshed_at=str(cur.created_at.max()) if len(cur) else None,
            warning=('Incompatible instrument versions: pooled engagement withheld. ' if not compatible_current else '')+'Synthetic demonstration; excludes suppressed cells. Composition can change between quarters. Survey confidence intervals unavailable: respondent-level variance is not stored.'))
    trend=[dict(period=p,**aggregate(g)) for p,g in df.groupby('period')]
    departments=[dict(id=k,department=g.department.iloc[0],unit=g.unit.iloc[0],**aggregate(g)) for k,g in cur.groupby('department_id')]
    dimrows=[]; heatmap=[]
    if len(dims):
        dc=dims[dims.period==ctx.period]; dp=dims[dims.period==prev]
        for name,g in dc.groupby('name'):
            v=weighted(g,'score','n') if compatible_current else None; old=weighted(dp[dp.name==name],'score','n') if prior.instrument_id.nunique()==1 else None
            dimrows.append(dict(name=name,score=v,previous=old,delta=v-old if v is not None and old is not None and comparable else None))
        names=cur.set_index('team_id').team.to_dict()
        for tid,g in dc.groupby('team_id'):
            heatmap.append({'team_id':tid,'team':names[tid],'scores':{r['name']:r['score'] for r in g.to_dict('records')}})
    themes,theme_trend=theme_summary(db,user,df,ctx.period)
    tenure={k:0 for k in ['Under 1 year','1–3 years','3–5 years','5+ years']}
    for counts in cur.tenure_counts:
        if all(v==0 or v>=MIN_CELL for v in counts.values()):
            for k,v in counts.items(): tenure[k]+=v
    measures=['engagement','participation','turnover_rate','absence_rate','productivity','quality','customer_satisfaction','safety_incidents']
    missing={k:int(df[k].isna().sum()) for k in measures}
    q={'total_authorized_rows':int(len(all_df)),'released_rows':int(len(df)),'suppressed_rows':int(all_df.suppressed.sum()),
       'missing_values':missing,'current_eligible_teams':int(len(cur)),'current_suppressed_teams':int(((all_df.period==ctx.period)&all_df.suppressed).sum()),
       'instrument_comparable':comparable,'mixed_current_instruments':not compatible_current,'data_basis':'new reproducible fictional fixture, not historical project files',
       'coverage_rule':'Fixed team-quarter cells with <10 responses or <10 headcount excluded from EVERY rollup; no hidden contribution in organization totals.'}
    return clean(dict(empty=False,period=ctx.period,previous_period=prev,kpis=kpis,trend=trend,teams=ranked,departments=departments,
        dimensions=dimrows,heatmap=heatmap,feedback=themes,theme_trend=theme_trend,
        distributions={k:distribution(cur[k].dropna().tolist()) for k in measures},
        tenure=[dict(label=k,count=v) for k,v in tenure.items()],portfolio=statuses,quality=q,
        weights=(db.get(Organization,user.org_id).settings or {}).get('attention_weights',ATTENTION_WEIGHTS),
        projection=None,financial_impact=None,notice='All observations are synthetic. Relationships are not causal effects; no verified financial savings.'))

def association(db,user,ctx,outcome='turnover_rate',lag=0,method='correlation'):
    if outcome not in ['turnover_rate','absence_rate','productivity','quality']: raise HTTPException(422,'Unsupported outcome.')
    if lag not in [0,1,2,3,4]: raise HTTPException(422,'Lag must be 0–4 quarters.')
    df=frame(db,user,ctx)
    if df.empty: return {'rows':[],'limitation':'No eligible observations.'}
    if df.instrument_id.nunique()>1: return {'rows':[],'limitation':'Incompatible instrument versions: select a compatible cohort/time window; cross-version associations require approved harmonization.'}
    dims=dimensions_frame(db,user,df)
    rows=[]
    periods={p.id:p.ordinal for p in db.scalars(select(Period))}
    outcomes=df[['team_id','period',outcome,'department_id','participation']].copy()
    outcomes['quarter_ord']=outcomes.period.map(periods)
    for name,g in dims.groupby('name'):
        x=g[['team_id','period','score']].copy(); x['quarter_ord']=x.period.map(periods)+lag
        j=x.merge(outcomes,on=['team_id','quarter_ord'],suffixes=('_exposure','_outcome')).dropna(subset=['score',outcome])
        if len(j)<12 or j.team_id.nunique()<3 or j.score.nunique()<2 or j[outcome].nunique()<2: continue
        pearson=float(stats.pearsonr(j.score,j[outcome]).statistic)
        spearman=float(stats.spearmanr(j.score,j[outcome]).statistic)
        row=dict(dimension=name,pearson=pearson,spearman=spearman,n=int(len(j)),teams=int(j.team_id.nunique()))
        if method=='fixed_effects':
            import statsmodels.formula.api as smf
            if j.team_id.nunique()<5: row['model_status']='At least five teams required.'
            else:
                fit=smf.ols(f'{outcome} ~ score + participation + C(team_id) + C(quarter_ord)',data=j).fit(cov_type='cluster',cov_kwds={'groups':j.team_id})
                ci=fit.conf_int().loc['score'].tolist()
                row.update(coefficient=float(fit.params['score']),ci_low=float(ci[0]),ci_high=float(ci[1]),model_status='team/quarter fixed effects; team-clustered standard errors')
        rows.append(row)
    return clean({'rows':sorted(rows,key=lambda r:abs(r['spearman']),reverse=True),'outcome':outcome,'lag':lag,'method':method,
        'limitation':'Exploratory synthetic associations; repeated team-quarter observations are not independent. Correlations have no naive p-values. Fixed effects do not eliminate unmeasured confounding; multiple comparisons and selection remain. No employee risk predictions.'})

def evidence(db,user,team_ids,period,metric,value):
    scope(db,user,team_ids)
    payload=json.dumps(clean(value),sort_keys=True,separators=(',',':'))
    fingerprint=hashlib.sha256(payload.encode()).hexdigest()
    eid='ev_'+hashlib.sha256((user.org_id+period+metric+','.join(sorted(team_ids))+fingerprint).encode()).hexdigest()[:28]
    if not db.get(Evidence,eid):
        db.add(Evidence(id=eid,org_id=user.org_id,team_ids=team_ids,period=period,metric=metric,value=clean(value),
            definition=METRICS.get(metric,{}).get('definition','Authorized aggregate analytical snapshot; synthetic, not causal proof.'),
            source='Persisted synthetic observations / server analytics v1',dataset_fingerprint=fingerprint))
        db.flush()
    return eid
