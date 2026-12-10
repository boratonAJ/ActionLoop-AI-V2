"""One analytical implementation for dashboard, exports and the assistant.

All cuts use fixed team-quarter cells. Suppressed cells never contribute to
higher-level totals, preventing reconstruction by subtracting released totals.
"""
from __future__ import annotations
import hashlib, json, math
from decimal import Decimal
import numpy as np
import pandas as pd
from scipy import stats
from sqlalchemy import select
from sqlalchemy.orm import Session
from fastapi import HTTPException
from .models import Observation, Team, Department, Unit, Period, Dimension, Theme, Intervention, Organization, Evidence
from .schemas import Context
from .security import scope
from .registry import ANALYSIS_METRICS, ASSOCIATION_OUTCOMES, METRICS, DIMENSIONS, ATTENTION_WEIGHTS, METRIC_INPUTS, REQUIRED_OBSERVATION_COUNTS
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
        if ctx.unit_id and dep.unit_id != ctx.unit_id:
            raise HTTPException(422, 'The selected department and business unit conflict.')
        ids=list(db.scalars(select(Team.id).where(Team.id.in_(ids),Team.department_id==dep.id)))
    if ctx.unit_id:
        unit=db.get(Unit,ctx.unit_id)
        if not unit or unit.org_id!=user.org_id: raise HTTPException(404,'Business unit not found.')
        ids=list(db.scalars(select(Team.id).join(Department).where(Team.id.in_(ids),Department.unit_id==unit.id)))
    if ctx.team_ids and set(ids) != set(ctx.team_ids):
        raise HTTPException(422, 'The selected teams conflict with the department or business unit.')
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
        for field in o.context.get('unavailable_fields', ()):
            if field in REQUIRED_OBSERVATION_COUNTS:
                r[field] = None
        r['turnover_rate'] = 100 * r['leavers'] / o.headcount if o.headcount and r['leavers'] is not None else None
        r['absence_rate'] = (100 * r['absence_days'] / r['scheduled_days']
                             if r['scheduled_days'] and r['absence_days'] is not None else None)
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
    head = float(df.headcount.sum())
    turnover = df[df.turnover_rate.notna()]
    attendance = df[df.absence_rate.notna()]
    incidents = df.safety_incidents.dropna()
    return clean(dict(engagement=weighted(df,'engagement','responses') if df.instrument_id.nunique()==1 else None,participation=100*df.responses.sum()/head if head else None,
        turnover_rate=100*turnover.leavers.sum()/turnover.headcount.sum() if not turnover.empty else None,
        absence_rate=100*attendance.absence_days.sum()/attendance.scheduled_days.sum() if not attendance.empty else None,
        productivity=weighted(df,'productivity','headcount'),quality=weighted(df,'quality','headcount'),
        customer_satisfaction=weighted(df,'customer_satisfaction','headcount'),safety_incidents=int(incidents.sum()) if len(incidents) else None,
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
        adelta = float(r.absence_rate - p['absence_rate']) if valid and pd.notna(r.absence_rate) and pd.notna(p['absence_rate']) else None
        tdelta = float(r.turnover_rate - p['turnover_rate']) if valid and pd.notna(r.turnover_rate) and pd.notna(p['turnover_rate']) else None
        rankable = adelta is not None and tdelta is not None
        history=df[(df.team_id==r.team_id)&(df.instrument_id==r.instrument_id)].set_index('period').reindex(history_periods)
        diffs=history.engagement.diff().dropna()
        persistence=float((diffs<0).sum()/max(1,len(diffs)))
        td=dims[(dims.team_id==r.team_id)&(dims.period==period)] if not dims.empty else dims
        weakest=td.dropna(subset=['score']).sort_values('score').head(2)
        concern=float(np.clip((65-weakest.score.mean())/25,0,1)) if len(weakest) else 0
        raw={'deterioration':float(np.clip(-(delta or 0)/15,0,1)),'persistence':persistence,
             'operational':float(np.clip(max(adelta or 0,tdelta or 0)/3,0,1)),'dimensions':concern}
        reliability=float(np.clip(r.participation/80,.25,1))
        score=100*sum(raw[k]*weights[k] for k in raw)*reliability if rankable else None
        components={k:round(raw[k]*weights[k]*100*reliability,2) for k in raw}
        rows.append(clean(dict(team_id=r.team_id,team=r.team,department=r.department,department_id=r.department_id,unit=r.unit,
            engagement=r.engagement,delta=delta,absence_rate=r.absence_rate,absence_delta=adelta,
            turnover_rate=r.turnover_rate,turnover_delta=tdelta,productivity=r.productivity,
            productivity_delta=float(r.productivity-p['productivity']) if valid and pd.notna(r.productivity) and pd.notna(p['productivity']) else None,
            quality=r.quality,customer_satisfaction=r.customer_satisfaction,safety_incidents=r.safety_incidents,
            participation=r.participation,headcount=r.headcount,responses=r.responses,score=score,components=components,
            weakest_dimensions=weakest[['name','score']].to_dict('records'),context=r.context,rankable=rankable,
            warning='Low response coverage; interpret cautiously.' if r.participation<60 else None)))
    return sorted(rows,key=lambda x:x['score'] if x['score'] is not None else -1,reverse=True)

def distribution(values,bins=10,*,discrete=False):
    v=np.asarray([x for x in values if x is not None and np.isfinite(x)],dtype=float)
    if not len(v): return []
    low, high = float(v.min()), float(v.max())
    if low == high:
        return [{'low':low, 'high':high, 'count':len(v)}]
    if discrete:
        width = math.ceil((high - low + 1) / bins)
        edges = np.arange(int(low), int(high) + width + 1, width)
        counts, _ = np.histogram(v, bins=edges)
        return [{'low':int(edges[i]), 'high':min(int(high), int(edges[i+1])-1), 'count':int(count)}
                for i, count in enumerate(counts)]
    # Use the same decimal boundaries for bucketing and display. The final bin includes its upper edge.
    span_per_bin = (high - low) / bins
    scale = Decimal(10) ** math.floor(math.log10(span_per_bin))
    step = max(Decimal('0.0001'), next(scale * n for n in (1,2,5,10) if float(scale * n) >= span_per_bin))
    first = math.floor(Decimal(str(low)) / step)
    last = math.ceil(Decimal(str(high)) / step)
    edges = [float(step * i) for i in range(first, last + 1)]
    counts, _ = np.histogram(v, bins=edges)
    return [{'low':edges[i], 'high':edges[i+1], 'count':int(count)} for i, count in enumerate(counts)]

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
    org = db.get(Organization, user.org_id)
    classification = 'Synthetic demonstration; ' if org.synthetic else ''
    compatible_current=cur.instrument_id.nunique()==1
    comparable=compatible_current and prior.instrument_id.nunique()==1 and set(cur.instrument_id)==set(prior.instrument_id)
    ranked=attention(db,user,df,dims,ctx.period)
    ids=authorized_ids(db,user,ctx)
    interventions=list(db.scalars(select(Intervention).where(Intervention.org_id==user.org_id,Intervention.team_id.in_(ids))))
    statuses={s:sum(i.status==s for i in interventions) for s in ['draft','submitted','under_review','approved','active','completed','evaluated','closed','rejected','revision_requested']}
    rankable = [row for row in ranked if row['rankable']]
    current['teams_attention'] = sum(row['score'] >= 35 for row in rankable) if rankable else None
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
                None if k=='engagement' else float(cur.loc[cur.absence_rate.notna(), 'scheduled_days'].sum()) if k=='absence_rate' else
                float(cur.loc[cur[k].notna(),'headcount'].sum()) if k in ['turnover_rate','productivity','quality','customer_satisfaction'] else
                int(cur.safety_incidents.notna().sum()) if k=='safety_incidents' else sum(r['score'] is not None for r in ranked) if k=='teams_attention' else
                len(interventions) if k=='active_interventions' else den if k=='completion_rate' else current.get('headcount')),
            refreshed_at=str(cur.created_at.max()) if len(cur) else None,
            warning=('Incompatible instrument versions: pooled engagement withheld. ' if not compatible_current else '')+classification+'Excludes suppressed cells. Composition can change between quarters. Survey confidence intervals unavailable: respondent-level variance is not stored.'))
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
    tenure = {}
    for counts in cur.tenure_counts:
        if counts and all(v == 0 or v >= MIN_CELL for v in counts.values()):
            for key, value in counts.items():
                tenure[key] = tenure.get(key, 0) + value
    measures=['engagement','participation','turnover_rate','absence_rate','productivity','quality','customer_satisfaction','safety_incidents']
    missing={k:int(df[k].isna().sum()) for k in measures}
    q={'total_authorized_rows':int(len(all_df)),'released_rows':int(len(df)),'suppressed_rows':int(all_df.suppressed.sum()),
       'missing_values':missing,'current_eligible_teams':int(len(cur)),'current_suppressed_teams':int(((all_df.period==ctx.period)&all_df.suppressed).sum()),
       'instrument_comparable':comparable,'mixed_current_instruments':not compatible_current,'data_basis':'Fictional demonstration observations' if org.synthetic else 'Released team-quarter aggregates',
       'coverage_rule':'Fixed team-quarter cells with <10 responses or <10 headcount excluded from EVERY rollup; no hidden contribution in organization totals.'}
    return clean(dict(empty=False,period=ctx.period,previous_period=prev,kpis=kpis,trend=trend,teams=ranked,departments=departments,
        dimensions=dimrows,heatmap=heatmap,feedback=themes,theme_trend=theme_trend,
        distributions={k:distribution(cur[k].dropna().tolist(),discrete=k=='safety_incidents') for k in measures},
        tenure=[dict(label=k,count=v) for k,v in tenure.items()],portfolio=statuses,quality=q,
        weights=(db.get(Organization,user.org_id).settings or {}).get('attention_weights',ATTENTION_WEIGHTS),
        projection=None,financial_impact=None,notice=classification+'Observational relationships alone cannot establish causal effects.'))

METRIC_WEIGHTS = {
    'engagement': 'responses', 'participation': 'headcount', 'turnover_rate': 'headcount',
    'absence_rate': 'scheduled_days', 'productivity': 'headcount', 'quality': 'headcount',
    'customer_satisfaction': 'headcount',
}


def metric_rows(rows, metric):
    weight = METRIC_WEIGHTS.get(metric)
    values = rows[rows[metric].notna()]
    return values[values[weight] > 0] if weight else values


def metric_coverage(data, period, metric):
    if data.empty or period is None:
        return {'eligible': 0, 'missing': 0, 'protected': 0}
    observed = data[data.period == period]
    released = observed[~observed.suppressed]
    eligible = len(metric_rows(released, metric))
    return {'eligible': eligible, 'missing': len(released) - eligible,
            'protected': len(observed) - len(released)}


def metric_contributions(current, previous, metric):
    def terms(rows):
        available = metric_rows(rows, metric)
        weight = METRIC_WEIGHTS.get(metric)
        values = available[metric]
        if weight and not available.empty:
            values = values * available[weight] / available[weight].sum()
        return dict(zip(available.team_id, values))

    current_values, previous_values = terms(current), terms(previous)
    names = dict(zip(previous.team_id, previous.team)) | dict(zip(current.team_id, current.team))
    return sorted(
        [{'team_id': team, 'team': names[team],
          'contribution': current_values.get(team, 0.) - previous_values.get(team, 0.)}
         for team in current_values.keys() | previous_values.keys()],
        key=lambda row: (-abs(row['contribution']), row['team_id']))


def metric_analysis(db, user, ctx, metric, comparison_period=None, by_team=False, ascending=False,
                    rank_changes=False, include_contributions=False):
    if metric not in ANALYSIS_METRICS:
        raise HTTPException(422, 'Unsupported metric.')
    baseline = comparison_period or previous_period(db, ctx.period)
    if baseline and (not db.get(Period, baseline) or baseline >= ctx.period):
        raise HTTPException(422, 'The comparison must be a registered quarter before the reporting quarter.')
    all_data = frame(db, user, ctx, include_suppressed=True)
    result = {'metric': metric, 'period': ctx.period, 'comparison_period': baseline,
              'value': None, 'comparison': None, 'change': None, 'trend': [], 'teams': [],
              'coverage': metric_coverage(all_data, ctx.period, metric),
              'baseline_coverage': metric_coverage(all_data, baseline, metric)}
    if all_data.empty:
        return {**result, 'limitation': 'This metric needs released team-quarter data with ' + METRIC_INPUTS[metric] + '.'}
    data = all_data[~all_data.suppressed]
    current, previous = data[data.period == ctx.period], data[data.period == baseline]
    result['value'] = aggregate(current)[metric]
    result['comparison'] = aggregate(previous)[metric]
    if result['value'] is None and not result['coverage']['eligible']:
        result['limitation'] = 'This metric needs released team-quarter data with ' + METRIC_INPUTS[metric] + '.'
    comparable = metric != 'engagement' or (
        current.instrument_id.nunique() == 1 and set(current.instrument_id) == set(previous.instrument_id))
    if comparable and result['value'] is not None and result['comparison'] is not None:
        result['change'] = result['value'] - result['comparison']
        if include_contributions:
            result['contributions'] = metric_contributions(current, previous, metric)
    result['trend'] = [{'period': period, 'value': aggregate(rows)[metric]}
                       for period, rows in data.groupby('period')]
    if by_team:
        compare_teams = bool(comparison_period or rank_changes)
        old_teams = {team_id: (aggregate(rows)[metric], rows.instrument_id.iloc[0])
                     for team_id, rows in previous.groupby('team_id')} if compare_teams else {}
        teams = [{'team_id': team_id, 'team': rows.team.iloc[0], 'value': aggregate(rows)[metric],
                  'instrument': rows.instrument_id.iloc[0]} for team_id, rows in current.groupby('team_id')]
        teams = [team for team in teams if team['value'] is not None]
        if metric == 'engagement' and len({team['instrument'] for team in teams}) > 1:
            result['limitation'] = 'Engagement comparisons require the same survey instrument across teams.'
        else:
            for team in teams:
                prior, old_instrument = old_teams.get(team['team_id'], (None, None))
                instrument = team.pop('instrument')
                if compare_teams:
                    team['change'] = (team['value'] - prior if prior is not None and
                                      (metric != 'engagement' or instrument == old_instrument) else None)
            order_by = 'change' if rank_changes else 'value'
            if rank_changes:
                teams = [team for team in teams if team['change'] is not None]
            result['teams'] = sorted(teams, key=lambda team: (
                team[order_by] if ascending else -team[order_by], team['team']))
    return clean(result)


def dimension_signals(db, user, ctx, snapshot, comparison_period=None):
    if comparison_period and comparison_period != snapshot['previous_period']:
        survey = frame(db, user, ctx)
        if survey.empty:
            return []
        current = survey[survey.period == ctx.period]
        prior = survey[survey.period == comparison_period]
        dimensions = dimensions_frame(db, user, survey)
        comparable = current.instrument_id.nunique() == 1 and set(current.instrument_id) == set(prior.instrument_id)
        now = dimensions[dimensions.period == ctx.period]
        before = dimensions[dimensions.period == comparison_period]
        rows = []
        if current.instrument_id.nunique() == 1:
            for name, values in now.groupby('name'):
                score = weighted(values, 'score', 'n')
                old = weighted(before[before.name == name], 'score', 'n') if comparable else None
                rows.append({'name': name, 'score': score, 'previous': old,
                             'delta': score - old if score is not None and old is not None else None})
    else:
        rows = snapshot['dimensions']
    rows = [row for row in rows if row['score'] is not None]
    comparable = [row for row in rows if row['delta'] is not None]
    return clean(sorted(comparable, key=lambda row: (-abs(row['delta']), row['name']))
                 if comparable else sorted(rows, key=lambda row: (row['score'], row['name'])))


def increasing_themes(snapshot, comparison_period=None):
    previous = comparison_period or snapshot['previous_period']
    baseline = {row['theme']: row['prevalence'] for row in snapshot['theme_trend'] if row['period'] == previous}
    changes = [dict(row, previous_prevalence=baseline[row['theme']],
                    change=row['prevalence'] - baseline[row['theme']])
               for row in snapshot['feedback'] if row['theme'] in baseline
               and row['prevalence'] > baseline[row['theme']]]
    return clean(sorted(changes, key=lambda row: (-row['change'], row['theme'])))


def association(db,user,ctx,outcome='turnover_rate',lag=0,method='correlation'):
    if outcome not in ASSOCIATION_OUTCOMES: raise HTTPException(422,'Unsupported outcome.')
    if lag not in [0,1,2,3,4]: raise HTTPException(422,'Lag must be 0–4 quarters.')
    base = {'rows': [], 'outcome': outcome, 'lag': lag, 'method': method}
    df=frame(db,user,ctx)
    if df.empty or not df[outcome].notna().any():
        return {**base, 'limitation': 'This association needs released team-quarter data with ' + METRIC_INPUTS[outcome] + '.'}
    if df.instrument_id.nunique()>1: return {**base,'limitation':'Incompatible instrument versions: select a compatible cohort/time window; cross-version associations require approved harmonization.'}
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
    source = 'synthetic associations' if db.get(Organization, user.org_id).synthetic else 'associations'
    return clean({'rows':sorted(rows,key=lambda r:abs(r['spearman']),reverse=True),'outcome':outcome,'lag':lag,'method':method,
        'limitation':f'Exploratory {source}; repeated team-quarter observations are not independent. Correlations have no naive p-values. Fixed effects do not eliminate unmeasured confounding; multiple comparisons and selection remain. No employee risk predictions.'})

def evidence(db,user,team_ids,period,metric,value):
    scope(db,user,team_ids)
    from .growth_presentations import finite_snapshot
    exact = metric in ('growth','custom_growth_development','registered_growth') or (metric=='evaluation' and value.get('outcome') in ('custom_growth_development','registered_growth'))
    captured = finite_snapshot(value) if exact else clean(value)
    payload=json.dumps(captured,sort_keys=True,separators=(',',':'))
    fingerprint=hashlib.sha256(payload.encode()).hexdigest()
    eid='ev_'+hashlib.sha256((user.org_id+period+metric+','.join(sorted(team_ids))+fingerprint).encode()).hexdigest()[:28]
    if not db.get(Evidence,eid):
        db.add(Evidence(id=eid,org_id=user.org_id,team_ids=team_ids,period=period,metric=metric,value=captured,
            definition=METRICS.get(metric,{}).get('definition','Authorized aggregate analytical snapshot. Observed relationships do not establish causes.'),
            source=('Persisted synthetic observations' if db.get(Organization, user.org_id).synthetic else
                    'Persisted authorized observations'),dataset_fingerprint=fingerprint))
        db.flush()
    return eid
