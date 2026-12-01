"""Source adapters feed the same staged aggregate-ingestion contract as files.

Endpoint addresses and credentials are operator-managed, never browser-supplied.
A source run is immutable, idempotent and explicitly published; corrections retain
previous metric/dimension values and invalidate dependent qualitative aggregates.
"""
from __future__ import annotations
import csv, hashlib, io, json, os
from urllib.parse import urlsplit
from datetime import date
import httpx
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from . import config as C, ingestion
from .models import (Connector, ConnectorRun, Observation, ObservationRevision, Organization,
                     Dimension, Theme, Period, Instrument, Ingestion)
from .security import require_role, ADMINS, ANALYSTS, scope, audit, entity
from .schemas import Strict
from .workflows import serialize

class ConnectorIn(Strict):
    name: str = Field(min_length=3,max_length=120)
    kind: str = Field(pattern='^(simulator|rest)$')
    source_key: str = Field(default='synthetic-contact-center',pattern=r'^[a-zA-Z0-9_-]{1,80}$')

class PullIn(Strict):
    idempotency_key: str = Field(min_length=8,max_length=100,pattern=r'^[A-Za-z0-9_-]+$')


def registry():
    path=os.getenv('SOURCE_SYSTEMS_JSON_FILE')
    if not path:return {}
    try:
        data=json.loads(open(path,encoding='utf-8').read())
        if not isinstance(data,dict):raise ValueError()
        return data
    except (OSError,ValueError):raise HTTPException(503,'Operator source registry is invalid or unavailable.')


def create(db,user,req):
    require_role(user,ADMINS);org=db.get(Organization,user.org_id)
    if req.kind=='simulator' and not org.synthetic:raise HTTPException(422,'Simulation sources belong in synthetic tenants.')
    if req.kind=='rest' and req.source_key not in registry():raise HTTPException(422,'Choose a source key from the operator-installed registry.')
    obj=Connector(org_id=user.org_id,name=req.name,kind=req.kind,config={'source_key':req.source_key},created_by=user.id)
    db.add(obj);db.flush();audit(db,user,'connector_created',obj.id,{'kind':obj.kind});db.commit();return obj


def fetch_events(connector):
    if connector.kind=='simulator':
        endpoint=os.getenv('SOURCE_SIMULATOR_URL','http://127.0.0.1:8090').rstrip('/')+'/v1/events'
        token=C.secret('SOURCE_SIMULATOR_TOKEN')
        expected='synthetic'
        parsed=urlsplit(endpoint)
        if parsed.hostname not in ('localhost','127.0.0.1','source-simulator') or parsed.scheme!='http':
            raise HTTPException(503,'The synthetic simulator must use the configured local sandbox endpoint.')
    else:
        conf=registry().get(connector.config['source_key'])
        if not conf:raise HTTPException(503,'Source configuration was removed.')
        endpoint=conf.get('url','');parsed=urlsplit(endpoint)
        if parsed.scheme!='https' or not parsed.hostname or parsed.username or parsed.password or parsed.fragment:
            raise HTTPException(503,'Real source endpoints must be credential-free HTTPS URLs in the operator registry.')
        token=C.secret(conf.get('token_env','SOURCE_SYSTEM_TOKEN'));expected=conf.get('data_classification','real')
        if not token:raise HTTPException(503,'The configured server-side source credential is unavailable.')
    try:
        with httpx.Client(timeout=30,follow_redirects=False,trust_env=False) as client:
            with client.stream('GET',endpoint,params={'cursor':connector.checkpoint,'organization_id':connector.org_id},
                               headers={'Authorization':'Bearer '+token,'Accept':'application/json'}) as response:
                response.raise_for_status();raw=bytearray()
                for block in response.iter_bytes():
                    raw.extend(block)
                    if len(raw)>5_000_000:raise ValueError('Source page exceeds 5 MB')
                data=json.loads(raw)
        if set(data)!={'schema_version','data_classification','events','next_cursor'} or data['schema_version']!='1.0':raise ValueError('Invalid source envelope')
        if data['data_classification']!=expected or expected not in ('synthetic','real'):raise ValueError('Source classification mismatch')
        if not isinstance(data['events'],list) or len(data['events'])>20000:raise ValueError('Invalid source page size')
        if not isinstance(data['next_cursor'],str) or len(data['next_cursor'])>200:raise ValueError('Invalid source cursor')
        return data
    except (httpx.HTTPError,ValueError,TypeError,KeyError) as exc:
        raise HTTPException(502,'Source synchronization failed contract validation. No rows were published or checkpoint advanced.') from exc


def observation_hash(db,o):
    if not o:return None
    data={k:v for k,v in serialize(o).items() if k not in ('created_at',)}
    data['dimensions']=[{'name':d.name,'score':d.score,'n':d.n} for d in db.scalars(select(Dimension).where(Dimension.observation_id==o.id).order_by(Dimension.name))]
    return hashlib.sha256(json.dumps(data,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def stage_pull(db,user,connector,key):
    require_role(user,ANALYSTS)
    if not connector.enabled:raise HTTPException(409,'Connector is disabled.')
    existing=db.scalar(select(ConnectorRun).where(ConnectorRun.connector_id==connector.id,ConnectorRun.idempotency_key==key))
    if existing:
        scope(db,user,list({row['team_id'] for row in existing.rows}));return existing
    envelope=fetch_events(connector);org=db.get(Organization,user.org_id)
    kind=envelope['data_classification']
    if org.synthetic!=(kind=='synthetic'):raise HTTPException(422,'Source and tenant classifications must match. Real data cannot enter a synthetic tenant.')
    events=envelope['events'];ids=[];rows=[]
    for e in events:
        if not isinstance(e,dict) or set(e)!={'event_id','source_revision','row'}:raise HTTPException(422,'Invalid source event envelope.')
        if not isinstance(e['event_id'],str) or not e['event_id'] or len(e['event_id'])>150:raise HTTPException(422,'Invalid event identifier.')
        if type(e['source_revision']) is not int or e['source_revision']<1:raise HTTPException(422,'Invalid source revision.')
        ids.append(e['event_id']);rows.append(e['row'])
    if len(ids)!=len(set(ids)):raise HTTPException(422,'Duplicate source event IDs in one page.')
    if any(not isinstance(row,dict) or set(row)!=set(ingestion.REQUIRED) for row in rows):raise HTTPException(422,'Source rows must match the aggregate contract exactly.')
    output=io.StringIO();writer=csv.DictWriter(output,fieldnames=ingestion.REQUIRED);writer.writeheader();writer.writerows(rows)
    # Reuse the canonical field, range, period, instrument and tenant validator.
    batch=ingestion.stage(db,user,'source-'+connector.id+'.csv',output.getvalue().encode(),allow_existing=True)
    baseline={}
    for row in batch.rows:
        current=db.scalar(select(Observation).where(Observation.org_id==user.org_id,Observation.team_id==row['team_id'],Observation.period==row['period']))
        baseline[row['team_id']+'|'+row['period']]=observation_hash(db,current)
    digest=hashlib.sha256(json.dumps(envelope,sort_keys=True,separators=(',',':')).encode()).hexdigest()
    run=ConnectorRun(org_id=user.org_id,connector_id=connector.id,idempotency_key=key,payload_hash=digest,
        rows=batch.rows,proposed_checkpoint=envelope['next_cursor'],actor_id=user.id,
        report={'total':len(rows),'accepted':batch.accepted,'rejected':batch.rejected,'data_classification':kind,
            'events':[{k:e[k] for k in ('event_id','source_revision')} for e in events],
            'row_report':batch.report,'batch_id':batch.id,'base_checkpoint':connector.checkpoint,'baseline_hashes':baseline})
    db.add(run)
    try:
        db.flush();audit(db,user,'connector_staged',run.id,{'rows':len(rows),'sha256':digest});db.commit()
    except IntegrityError:
        db.rollback();found=db.scalar(select(ConnectorRun).where(ConnectorRun.connector_id==connector.id,ConnectorRun.idempotency_key==key))
        if found:scope(db,user,list({row['team_id'] for row in found.rows}))
        return found
    return run


def publish(db,user,run):
    require_role(user,ADMINS)
    # Serialize publication for this source; different sources also compare snapshots.
    connector=db.scalar(select(Connector).where(Connector.id==run.connector_id,Connector.org_id==user.org_id).with_for_update())
    db.refresh(run)
    if run.status=='published':return run
    if run.status!='staged' or run.report['rejected']:raise HTTPException(409,'Only a fully validated staged source page can be published.')
    if connector.checkpoint!=run.report['base_checkpoint']:raise HTTPException(409,'Another source page advanced the cursor. Pull again.')
    for row in run.rows:
        scope(db,user,[row['team_id']])
        obj=db.scalar(select(Observation).where(Observation.org_id==user.org_id,Observation.team_id==row['team_id'],Observation.period==row['period']).with_for_update())
        if observation_hash(db,obj)!=run.report['baseline_hashes'].get(row['team_id']+'|'+row['period']):
            raise HTTPException(409,'An observation changed after staging. Re-pull before publishing.')
    inserted=updated=0
    for row in run.rows:
        obj=db.scalar(select(Observation).where(Observation.org_id==user.org_id,Observation.team_id==row['team_id'],Observation.period==row['period']))
        values={k:v for k,v in row.items() if k not in ingestion.DIM_COLS}
        if obj:
            old=serialize(obj);old['dimensions']=[serialize(d) for d in db.scalars(select(Dimension).where(Dimension.observation_id==obj.id))]
            old['themes']=[serialize(t) for t in db.scalars(select(Theme).where(Theme.observation_id==obj.id))]
            db.add(ObservationRevision(org_id=user.org_id,observation_id=obj.id,connector_run_id=run.id,previous=old,replacement=row))
            for k,v in values.items():setattr(obj,k,v)
            db.execute(delete(Dimension).where(Dimension.observation_id==obj.id));db.execute(delete(Theme).where(Theme.observation_id==obj.id))
            updated+=1
        else:
            obj=Observation(org_id=user.org_id,**values,tenure_counts={},context={},source='pending',quality_status='source aggregate')
            db.add(obj);db.flush();inserted+=1
        obj.context={**{key: value for key, value in obj.context.items() if key not in ('onboarding_id', 'unavailable_fields')},
            'data_classification':run.report['data_classification'],'connector_id':connector.id,
            'connector_run_id':run.id,'qualitative_themes_invalidated':True}
        obj.quality_status=('synthetic source aggregate' if run.report['data_classification']=='synthetic' else 'imported real aggregate')
        obj.source='connector:'+run.id+':'+run.payload_hash
        for key,name in ingestion.DIM_COLS.items():db.add(Dimension(org_id=user.org_id,observation_id=obj.id,name=name,score=row[key],n=row['responses']))
    run.status='published';run.report={**run.report,'inserted':inserted,'updated':updated,'publication_date':date.today().isoformat()}
    connector.checkpoint=run.proposed_checkpoint
    batch=db.get(Ingestion,run.report['batch_id']);batch.status='published'
    audit(db,user,'connector_published',run.id,{'inserted':inserted,'updated':updated,'sha256':run.payload_hash})
    db.commit();return run
