"""Reproducible, relational demonstration fixtures; never real reviewer labels.

The generated comments are NEW fixtures, not the historical project's comments.
Latent coefficients live only in generator code, never in agent-accessible tables.
"""
from __future__ import annotations
import argparse, calendar, csv, hashlib, json, math, os
from pathlib import Path
import numpy as np
from sqlalchemy import select, func
from .db import SessionLocal
from .models import *
from .registry import DIMENSIONS, THEMES, ATTENTION_WEIGHTS
from .security import hasher
from .config import ROOT, DATA

SEED=731904
ACCOUNTS=[
 ('admin@actionloop.local','Jordan Admin','org_admin','org_demo',[]),
 ('executive@actionloop.local','Maya Executive','executive','org_demo',[]),
 ('manager@actionloop.local','Alex Manager','team_manager','org_demo',[f'org_demo_t{i:03d}' for i in range(4)]),
 ('analyst@actionloop.local','Sam Analyst','people_analyst','org_demo',[]),
 ('approver@actionloop.local','Taylor Approver','approver','org_demo',[]),
 ('hr@actionloop.local','Robin HR Partner','hr_partner','org_demo',[]),
 ('reviewer1@actionloop.local','Human Reviewer One','people_analyst','org_demo',[]),
 ('reviewer2@actionloop.local','Human Reviewer Two','people_analyst','org_demo',[]),
 ('auditor@actionloop.local','Casey Auditor','auditor','org_demo',[]),
 ('care@actionloop.local','Northstar Administrator','org_admin','org_care',[]),
 ('factory@actionloop.local','Atlas Administrator','org_admin','org_factory',[]),
]
PLAYBOOKS={
 'Workload review and scheduling pilot':'Review demand, staffing, handoffs and scheduling with the team. Pilot a small change for a defined period. Track adoption and scheduled-day absenteeism. Use an eligible comparison team where feasible. Employee participation is voluntary. Do not infer that engagement caused absence. Obtain independent approval and record fully loaded costs before execution.',
 'Recognition practice':'Co-design consistent, specific recognition with the team. Check whether recognition is fair across job roles and work arrangements. Pilot manager check-ins and peer appreciation; monitor recognition dimension scores and response coverage. No guaranteed improvement or financial benefit is assumed.',
 'Manager check-ins':'Set a regular two-way check-in cadence. Ask about work barriers and support, not personal medical information. Record completion as an aggregate implementation indicator. Agree on owners and dates. Evaluate a team-level outcome with a pre-specified baseline and comparison strategy.',
 'Career development conversations':'Offer structured growth conversations, visible learning opportunities and transparent role expectations. Assess access and feasibility. Measure participation and development scores, while monitoring possible workload burden. Do not make automated promotion or termination decisions.',
 'Communication and role clarity':'Clarify team goals, decision rights and communication routines. Run an agreed role-clarity workshop and measure completion and perception changes. Organizational restructuring is a potential competing explanation and must be documented.',
 'Team collaboration and resources':'Review cross-team handoffs and resource constraints. Identify one practical process change, an accountable owner and a baseline operational outcome. Do not conflate differences in job functions with differences in employee effort.',
 'Metric definitions and comparability':'Engagement is a response-weighted team index. Turnover divides voluntary exits by average headcount. Absence divides absence days by scheduled days. Suppressed team-quarter cells never enter organization rollups. Survey versions and outcome definitions must be compatible before comparing periods.',
 'Impact evaluation standards':'Separate observed change from incremental effect. Difference-in-differences requires a defensible comparison group, plausible parallel trends, stable composition and no material spillovers. One treated team does not justify a reliable cluster-based confidence interval. Pre/post estimates alone are not causal evidence.',
 'Privacy and aggregate reporting':'Only use authorized team-level data. Suppress cells below ten responses and never expose their contributions in higher-level totals. Do not expose raw employee comments to the assistant. Avoid arbitrary overlapping cohort filters. Use role-limited independent human annotation with adjudication.',
 'Financial scenario standards':'ROI equals attributable monetized benefit minus fully loaded intervention cost, divided by cost. Costs include software, integration, training, management time, evaluation and delivery. Do not convert engagement points directly to currency. State units, attribution assumptions and uncertainty.',
 'Reviewed organizational learning':'Capture implementation fidelity, outcome estimates, competing explanations and reviewer feedback. A separate reviewer must approve a lesson before reuse as knowledge. Do not automatically retrain models using unverified outcomes. Keep version and rollback histories.',
 'Synthetic demonstration scope':'Every organization, team, operational observation, theme and seeded intervention here is fictional. Approved fixture status is a simulated governance state, not organizational approval. This application does not establish real-world intervention effectiveness or model validity.'
}


def load_seed_passwords():
    serialized=os.getenv('SEED_CREDENTIALS_JSON')
    if serialized:
        try:
            passwords=json.loads(serialized)
        except json.JSONDecodeError as exc:
            raise RuntimeError('SEED_CREDENTIALS_JSON must contain a JSON object.') from exc
    else:
        secrets_path=Path(os.getenv('SEED_CREDENTIALS_FILE',str(DATA/'credentials.json')))
        if not secrets_path.exists(): raise RuntimeError('Run python scripts/setup.py before seeding.')
        passwords=json.loads(secrets_path.read_text())
    required={account[0] for account in ACCOUNTS}
    if not isinstance(passwords,dict) or any(
        not isinstance(passwords.get(email),str) or not passwords[email]
        for email in required
    ):
        raise RuntimeError('Seed credentials must include a non-empty password for every synthetic account.')
    return passwords


def seed(export=True):
    rng=np.random.default_rng(SEED)
    with SessionLocal() as db:
        if db.scalar(select(func.count()).select_from(Organization)):
            from .growth_measurements import seed_demo
            seed_demo(db)
            print('Existing dataset retained; seed is idempotent.'); return
        passwords=load_seed_passwords()
        orgs=[('org_demo','Meridian Works','Professional services',60),('org_care','Northstar Care','Healthcare',12),('org_factory','Atlas Manufacturing','Manufacturing',12)]
        for oid,name,sector,n in orgs:
            db.add(Organization(id=oid,name=name,sector=sector,synthetic=True,settings={'attention_weights':ATTENTION_WEIGHTS,'targets':{'engagement':75,'participation':80,'absence_rate':3.5}}))
        db.flush()
        for email,name,role,org,teams in ACCOUNTS:
            db.add(User(id='usr_'+email.split('@')[0],org_id=org,email=email,name=name,role=role,team_ids=teams,password_hash=hasher.hash(passwords[email])))
        periods=[]
        for i in range(16):
            absolute=2022*4+3+i; year=absolute//4; q=absolute%4+1; month=q*3
            p=f'{year}-Q{q}'; periods.append(p)
            db.add(Period(id=p,ordinal=i,start_date=f'{year}-{month-2:02d}-01',end_date=f'{year}-{month:02d}-{calendar.monthrange(year,month)[1]}'))
        db.flush()
        all_observations=[]; all_dimensions=[]; all_themes=[]; main_teams=[]
        for oid,name,sector,n in orgs:
            units=['Customer Operations','Commercial','Product & Technology','Corporate Services','Delivery'] if oid=='org_demo' else ['Service Operations','Corporate','Technical Services']
            deps=['East','Central','West'] if oid=='org_demo' else ['East','West']
            for ui,unit in enumerate(units):
                db.add(Unit(id=f'{oid}_u{ui}',org_id=oid,name=unit))
            db.flush()
            for ui,unit in enumerate(units):
                for di,dep in enumerate(deps):
                    db.add(Department(id=f'{oid}_d{ui}_{di}',org_id=oid,unit_id=f'{oid}_u{ui}',name=f'{unit} — {dep}'))
            instrument=f'{oid}_survey_v1'
            db.add(Instrument(id=instrument,org_id=oid,name='Core Engagement Survey',version='1.0',dimensions=DIMENSIONS))
            db.flush()
            for ti in range(n):
                per_dep=4 if oid=='org_demo' else 2
                ui=ti//(len(deps)*per_dep); di=(ti//per_dep)%len(deps); letter='ABCD'[ti%per_dep]
                tid=f'{oid}_t{ti:03d}'
                team_name=f'{units[ui]} {deps[di]} · {letter}'
                db.add(Team(id=tid,org_id=oid,name=team_name,department_id=f'{oid}_d{ui}_{di}',work_arrangement=['Hybrid','On site','Remote'][ti%3]))
                if oid=='org_demo': main_teams.append(tid)
            db.flush()
            for ti in range(n):
                tid=f'{oid}_t{ti:03d}'; team_effect=float(rng.normal(0,5)); base_n=int(rng.integers(88,160))
                lag_eng=70.; lag_pressure=0.
                for pi,period in enumerate(periods):
                    seasonal=math.sin(pi*math.pi/2); trend=.18*pi; event=0.; adopted=0.
                    pressure=.28*seasonal+float(rng.normal(0,.25))
                    if ti==0: pressure+=max(0,pi-10)*.48 + (1.2 if pi==14 else 3.0 if pi==15 else 0)
                    if ti==2: pressure+=max(0,pi-11)*.42
                    if ti==4 and pi>=12: event=1.;pressure+=.8
                    if ti==6 and pi>=13: adopted=1.
                    if ti==7 and pi>=13: adopted=.05
                    scores=[]
                    for di,d in enumerate(DIMENSIONS):
                        loading=[4,6,3,10,4,5,4,2,4,6][di]
                        val=72+team_effect+trend-loading*pressure-4*event+float(rng.normal(0,2.8))
                        if di in [1,3]: val+=adopted*6
                        if ti==1: val+=max(0,pi-9)*1.2
                        if ti==8 and pi>=13: val+=7
                        if ti==3: val+=5
                        scores.append(float(np.clip(val,22,94)))
                    if rng.random()<.025 and ti>9: scores[int(rng.integers(0,10))]=None
                    engagement=float(np.mean([x for x in scores if x is not None]))
                    headcount=base_n+int(3*math.sin(pi))+int(rng.integers(-4,5))+(25 if ti==8 and pi>=13 else 0)
                    response_rate=float(np.clip(.8-.035*pressure+rng.normal(0,.06),.42,.96))
                    responses=int(headcount*response_rate)
                    if ti==5 and pi>=13: responses=7
                    absence_pct=float(np.clip(3.1+.055*(72-lag_eng)+.9*lag_pressure+.3*seasonal-.55*adopted+rng.normal(0,.25),.5,11))
                    turnover_pct=float(np.clip(1.6+.035*(72-lag_eng)+.25*pressure+rng.normal(0,.25)+(2.5 if ti==3 and pi>=12 else 0),0,8))
                    productivity=100+team_effect*.2+pi*.3+pressure*3+seasonal*2+float(rng.normal(0,2))
                    if ti==1: productivity=99-pi*.05+float(rng.normal(0,.5))
                    if ti==2: productivity+=max(0,pi-11)*2.8
                    quality=float(np.clip(96-pressure*.6-event*.3+float(rng.normal(0,.5)),85,99.9))
                    customer=float(np.clip(80+team_effect*.3-pressure+float(rng.normal(0,1.5)),55,97))
                    scheduled=headcount*65
                    cnt=rng.multinomial(headcount,[.18,.36,.26,.2])
                    if ti==8 and pi>=13: cnt=rng.multinomial(headcount,[.40,.25,.20,.15])
                    obsid=f'obs_{tid}_{period}'
                    obs=dict(id=obsid,org_id=oid,team_id=tid,period=period,instrument_id=instrument,headcount=headcount,responses=responses,
                        engagement=round(engagement,3),leavers=min(headcount,int(round(headcount*turnover_pct/100))),
                        absence_days=round(scheduled*absence_pct/100,2),scheduled_days=float(scheduled),
                        productivity=None if ti>9 and rng.random()<.025 else round(productivity,3),quality=round(quality,3),customer_satisfaction=round(customer,3),
                        safety_incidents=int(rng.poisson(.3 if oid!='org_factory' else 1.1)),
                        tenure_counts={k:int(v) for k,v in zip(['Under 1 year','1–3 years','3–5 years','5+ years'],cnt)},
                        context={'restructuring':bool(event),'composition_change':bool(ti==8 and pi>=13),'work_arrangement':['Hybrid','On site','Remote'][ti%3]},
                        quality_status='synthetic; low response' if responses<10 else 'synthetic',source=f'generator-v1/seed-{SEED}',created_at='2026-10-01T00:00:00+00:00')
                    all_observations.append(obs)
                    for d,score in zip(DIMENSIONS,scores):
                        all_dimensions.append(dict(id=f'dim_{obsid}_{DIMENSIONS.index(d)}',org_id=oid,observation_id=obsid,name=d,score=round(score,3) if score is not None else None,n=responses,created_at=obs['created_at']))
                    for k,theme in enumerate(THEMES):
                        linked=scores[[3,1,0,4,6,2,7,9][k]]
                        prevalence=float(np.clip(.20+(75-(linked or 72))*.012+rng.normal(0,.025),.08,.65))
                        mentions=min(responses,int(round(responses*prevalence)))
                        neg=int(round(mentions*float(np.clip(.6+pressure*.05,.25,.9))))
                        all_themes.append(dict(id=f'theme_{obsid}_{k}',org_id=oid,observation_id=obsid,theme=theme,mentions=mentions,denominator=responses,negative=neg,provenance='simulated aggregate; not validated NLP',created_at=obs['created_at']))
                    lag_eng=engagement;lag_pressure=pressure
        db.bulk_insert_mappings(Observation,all_observations)
        db.bulk_insert_mappings(Dimension,all_dimensions)
        db.bulk_insert_mappings(Theme,all_themes)
        # A reproducible annotation corpus, intentionally WITHOUT completed reviewer labels.
        fragments={
          'Workload':['Our workload is difficult to sustain','The schedule leaves little time to recover','Too many urgent tasks compete for attention'],
          'Manager support':['Manager check-ins help remove barriers','I need more guidance from my manager','Our manager makes time to listen'],
          'Recognition':['Recognition does not feel consistent','Appreciation makes a difference to our team','Good work is not always acknowledged'],
          'Career development':['Learning opportunities need clearer access','Career conversations would help me plan','Development time is hard to protect'],
          'Communication':['Updates often arrive too late','Team communication has become clearer','Changes are not always explained'],
          'Role clarity':['Responsibilities could be clearer','It helps when decision ownership is explicit','Priorities are not consistently understood'],
          'Collaboration':['Handoffs between teams need improvement','Colleagues collaborate to solve problems','Coordination meetings would be more useful with clear outcomes'],
          'Resources':['We need more reliable tools','Resource constraints slow down delivery','The available equipment supports our work']}
        comments=[]
        for i in range(4689):
            theme=THEMES[i%len(THEMES)]; texts=fragments[theme]
            text=texts[(i//len(THEMES))%len(texts)]+'. '+['This has been noticeable this quarter.','A small team pilot could help.','I would welcome a structured discussion.','Our experience varies across weeks.'][i//24%4]
            comments.append(dict(id=f'comment_{i+1:05d}',org_id='org_demo',team_id=main_teams[i%60],period=periods[8+i%8],text=text,duplicate_group=hashlib.sha256(text.lower().encode()).hexdigest(),created_at='2026-10-01T00:00:00+00:00'))
        db.bulk_insert_mappings(Comment,comments)
        db.flush()
        from .rag import index_document
        for oid,*_ in orgs:
            for j,(title,body) in enumerate(PLAYBOOKS.items()):
                doc=Document(id=f'doc_{oid}_{j}',org_id=oid,title=title,body=body+'\n\nThis is fictional demonstration guidance, not an organizational policy or validated intervention.',
                    version=1,state='approved',roles=[],team_ids=[],content_hash=hashlib.sha256((body+'\n\nThis is fictional demonstration guidance, not an organizational policy or validated intervention.').encode()).hexdigest(),
                    synthetic_egress_ok=True,owner_id='simulation_fixture',reviewer_id='simulation_fixture')
                db.add(doc);db.flush();index_document(db,doc)
        statuses=['draft','submitted','under_review','approved','active','active','completed','completed','evaluated','closed','revision_requested','rejected']
        for oid,_,_,n in orgs:
            count=36 if oid=='org_demo' else 4
            for i in range(count):
                tid=f'{oid}_t{i%n:03d}'; status=statuses[i%len(statuses)]; iid=f'int_{oid}_{i:03d}'
                iv=Intervention(id=iid,org_id=oid,team_id=tid,title=list(PLAYBOOKS)[i%6],problem='Fictional seeded scenario: review eligible aggregate patterns and implementation feasibility.',
                    mechanism='Test whether the agreed team practice addresses the observed barrier; competing explanations remain.',owner='Fictional team owner',proposer_id='simulation_fixture',status=status,
                    start_date='2026-01-01',end_date='2026-09-30',costs={'software':250,'implementation':700,'integration':0,'training':500,'management_time':900,'evaluation':400,'delivery':600},evidence_ids=[],
                    evaluation_plan={'outcome':'absence_rate','method':'difference_in_differences','baseline_periods':['2025-Q2','2025-Q3','2025-Q4'],'followup_periods':['2026-Q1','2026-Q2','2026-Q3'],'comparison_team_ids':[f'{oid}_t{(i+4)%n:03d}'],
                      'assumptions':'Fictional pilot; comparison exchangeability and parallel trends are not established. No validated attributable impact.'},
                    risks='Participation burden, confounding, seasonal change and changing team composition.',fidelity=85. if status in ['completed','evaluated','closed'] else None,
                    completion_evidence='Simulated fixture completion; not a real operational execution.' if status in ['completed','evaluated','closed'] else None)
                db.add(iv);db.flush()
                db.add(Task(id=f'task_{iid}',org_id=oid,intervention_id=iid,title='Document team pilot and completion evidence',owner='Fictional team owner',due_date='2026-09-30',done=status in ['completed','evaluated','closed'],completion_note='Simulated fixture task' if status in ['completed','evaluated','closed'] else ''))
                if status in ['evaluated','closed']:
                    er=Evaluation(id=f'eval_{iid}',org_id=oid,intervention_id=iid,method='difference_in_differences',outcome='absence_rate',result={'status':'needs_recalculation','notice':'Seeded evaluation placeholder; run calculation before using numerical findings.'},assumptions=iv.evaluation_plan['assumptions'],actor_id='simulation_fixture')
                    db.add(er);db.flush()
                    db.add(Lesson(id=f'lesson_{iid}',org_id=oid,evaluation_id=er.id,text='This fictional pilot illustrates the need to record implementation fidelity and retain a defensible comparison. Recalculate its stored observations before interpreting impact.',state='approved',author_id='simulation_fixture',reviewer_id='simulation_fixture',review_note='Simulated learning record; not an independent human review.'))
        db.flush()
        from .analytics import evidence as make_evidence
        for iv in db.scalars(select(Intervention)):
            admin=db.scalar(select(User).where(User.org_id==iv.org_id,User.role=='org_admin'))
            o=db.scalar(select(Observation).where(Observation.team_id==iv.team_id,Observation.responses>=10).order_by(Observation.period.desc()))
            iv.evidence_ids=[make_evidence(db,admin,[iv.team_id],o.period,'engagement',{'engagement':o.engagement,'responses':o.responses,'headcount':o.headcount,'source':o.source})]
        db.commit()
        # Replace numerical placeholder evaluations with calculations from their actual persisted rows.
        from .evaluation import calculate
        for er in db.scalars(select(Evaluation)):
            orguser=db.scalar(select(User).where(User.org_id==er.org_id,User.role=='org_admin'))
            iv=db.get(Intervention,er.intervention_id)
            er.result=calculate(db,orguser,iv)
        for cls in [Unit,Department,Team,Instrument,Dimension,Theme,Comment,Intervention,Task,Evaluation,Lesson,Document,Evidence]:
            for item in db.scalars(select(cls)):
                item.created_at='2026-10-01T00:00:00+00:00'
                if hasattr(item,'updated_at'):item.updated_at='2026-10-01T00:00:00+00:00'
        db.commit()
        from .growth_measurements import seed_demo
        seed_demo(db)
        if export:
            out=ROOT/'data'/'synthetic';out.mkdir(parents=True,exist_ok=True)
            manifest={'dataset':'ActionLoop newly generated synthetic fixture','version':'1.0','seed':SEED,
              'historical_project_data_included':False,'historical_project_source_files_provided':False,
              'periods':periods,'files':[],'notes':['All generated rows are ingested. Privacy-suppressed rows remain stored but are excluded from every analytical rollup.','4689 comments are newly generated and are not the historical project comments.','No completed independent human labels are fabricated.']}
            for cls in [Organization,Unit,Department,Team,Period,Instrument,Observation,Dimension,Theme,Comment,Intervention,Task,Evaluation,Lesson,Document]:
                rows=list(db.scalars(select(cls))); columns=[c.name for c in cls.__table__.columns]
                path=out/f'{cls.__tablename__}.csv'
                with path.open('w',newline='',encoding='utf-8') as f:
                    w=csv.DictWriter(f,fieldnames=columns);w.writeheader()
                    for r in rows:
                        w.writerow({k:json.dumps(getattr(r,k),ensure_ascii=False,sort_keys=True) if isinstance(getattr(r,k),(dict,list)) else getattr(r,k) for k in columns})
                manifest['files'].append({'file':path.name,'table':cls.__tablename__,'rows':len(rows),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            manifest['total_rows']=sum(x['rows'] for x in manifest['files'])
            manifest['represented_headcount_latest']=sum(x['headcount'] for x in all_observations if x['period']==periods[-1])
            (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
            print(json.dumps({'seed':SEED,'tables':len(manifest['files']),'total_rows':manifest['total_rows'],'headcount_latest':manifest['represented_headcount_latest']}))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--no-export',action='store_true');args=parser.parse_args();seed(export=not args.no_export)
