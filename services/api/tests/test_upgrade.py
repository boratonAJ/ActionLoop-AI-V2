"""V2 tests. External providers/model downloads are explicitly mocked here.

Native HTTP, actual browsers and target-environment checks are separate artifacts.
"""
import copy,hashlib,json,uuid
from pathlib import Path
from decimal import Decimal
import numpy as np
import pytest,httpx
from fastapi import HTTPException
from pydantic import ValidationError
from scipy import stats
from sqlalchemy import select,func
from conftest import mock_openai
from app import config as C,rag,provider,live_ai,connectors,experiments,finance_review
from app.models import *
from app.schemas import ReviewIn
from app.experiments import ExperimentIn
from app.finance_review import FinanceIn

CTX={'period':'2026-Q3','team_ids':[],'department_id':None,'unit_id':None,'intervention_id':None,'revision':0}
def call(client,path,data=None,status=200):
    r=client.post('/api/v1'+path,json=data or {})
    assert r.status_code==status,r.text
    return r.json()
def actor(db,name='admin'):return db.scalar(select(User).where(User.email==name+'@actionloop.local'))


def test_production_configuration_is_supported_not_unconditionally_blocked(monkeypatch):
    for k,v in {'ENVIRONMENT':'production','DATABASE_URL':'postgresql+psycopg://user:pass@db/app','REDIS_URL':'redis://redis/0',
        'COOKIE_SECURE':True,'ORIGINS':['https://demo.example.com'],'LIVE_AI':False}.items():monkeypatch.setattr(C,k,v)
    C.validate()
    monkeypatch.setattr(C,'COOKIE_SECURE',False)
    with pytest.raises(RuntimeError,match='secure cookies'):C.validate()

@pytest.mark.parametrize('origins',[['*'],['http://demo.example.com'],['https://demo.example.com/path']])
def test_hosted_configuration_rejects_insecure_origin(monkeypatch,origins):
    for k,v in {'ENVIRONMENT':'production','DATABASE_URL':'postgresql+psycopg://user:pass@db/app','REDIS_URL':'redis://redis/0',
        'COOKIE_SECURE':True,'ORIGINS':origins,'LIVE_AI':False}.items():monkeypatch.setattr(C,k,v)
    with pytest.raises(RuntimeError):C.validate()


@pytest.mark.parametrize(('data_mode', 'approved', 'available'), [
    ('synthetic', True, True), ('synthetic', False, False), ('real', True, False),
])
def test_hosted_azure_requires_a_fictional_installation_and_egress_approval(monkeypatch, data_mode, approved, available):
    for name, value in {
        'ENVIRONMENT': 'production', 'DATA_MODE': data_mode, 'AI_APPROVED': approved,
        'DATABASE_URL': 'postgresql+psycopg://user:pass@db/app', 'REDIS_URL': 'redis://redis/0',
        'COOKIE_SECURE': True, 'ORIGINS': ['https://demo.example.com'],
        'LIVE_AI': True, 'AI_PROVIDER_MODE': 'azure', 'AZURE_RESOURCE': 'gw-sb-02',
        'AZURE_DEPLOYMENT': 'classroom-deployment', 'AZURE_KEY': 'fictional-key-for-tests',
        'INPUT_USD_PER_M': 1., 'OUTPUT_USD_PER_M': 2., 'AI_DAILY_REQUESTS': 1, 'AI_DAILY_USD': 1.,
    }.items():
        monkeypatch.setattr(C, name, value)
    C.validate()
    assert provider.enabled() is available
    assert provider.organization_enabled(Organization(synthetic=True, settings={})) is available
    assert not provider.organization_enabled(Organization(synthetic=False, settings={}))

def test_secret_file_precedence(monkeypatch,tmp_path):
    path=tmp_path/'key';path.write_text('private-server-value\n');monkeypatch.setenv('TEST_SECRET_FILE',str(path));monkeypatch.setenv('TEST_SECRET','wrong')
    assert C.secret('TEST_SECRET')=='private-server-value'

def good_narrative(evidence='E1'):
    return {'summary':{'text':'Review the evidence: {{F1}}','fact_ids':['F1']},
        'observations':[{'text':'The calculated observation is {{F1}}','fact_ids':['F1']}],
        'possible_explanations':[], 'uncertainties':[{'text':'This does not establish a causal relationship.','fact_ids':['F1']}],
        'recommended_next_steps':[{'text':'Check the following: {{F1}}','fact_ids':['F1']}],
        'selected_evidence_ids':[evidence]}

def test_live_template_resolves_verified_numbers_not_model_arithmetic():
    out,selected=live_ai.validate_and_render(good_narrative(),[{'id':'F1','text':'Engagement is 67.3 points.','evidence_ids':['E1']}],{'E1'})
    assert '67.3' in out['summary'] and '{{' not in out['summary'] and selected==['E1']

@pytest.mark.parametrize('text',['A 99 percent improvement occurred.','{{F200}}','This caused lower turnover.','<script>alert()</script>','Read https://bad.example'])
def test_live_rejects_unsupported_model_claims(text):
    value=good_narrative();value['summary']['text']=text
    with pytest.raises(ValueError):live_ai.validate_and_render(value,[{'id':'F1','text':'Engagement is 67.3 points.','evidence_ids':['E1']}],{'E1'})

def test_live_unknown_evidence_is_rejected():
    with pytest.raises(ValueError):live_ai.validate_and_render(good_narrative('foreign'),[{'id':'F1','text':'x','evidence_ids':['E1']}],{'E1'})

def test_live_contract_changes_displayed_answer_and_is_tenant_accounted(actors,monkeypatch,db):
    for k,v in {'LIVE_AI':True,'AI_APPROVED':True,'OPENAI_KEY':'fictional-test-key','OPENAI_MODEL':'test-contract-model','INPUT_USD_PER_M':1.,'OUTPUT_USD_PER_M':2.,'AI_DAILY_REQUESTS':10000,'AI_DAILY_USD':100.}.items():monkeypatch.setattr(C,k,v)
    captured={}
    class Fake:
        def __init__(self,**kw):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            captured.update(json);p=__import__('json').loads(json['input']);f=p['facts'][0]
            payload=good_narrative(f['evidence_ids'][0]);payload['summary']['text']='What the evidence shows: {{F1}}'
            return httpx.Response(200,json={'id':'resp_provider_contract','status':'completed','output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':__import__('json').dumps(payload)}]}],
                'usage':{'input_tokens':400,'output_tokens':100}},request=httpx.Request('POST',url))
    mock_openai(monkeypatch, Fake().post)
    result=call(actors['analyst'],'/agent/ask',{'question':'Which team needs attention this quarter, and why?','context':CTX,'live':True})
    assert result['answer']['summary'].startswith('What the evidence shows:')
    assert result['provider']['mode']=='live_grounded_narrative'
    assert result['requires_human_approval'] and captured['store'] is False
    assert 'question' not in json.loads(captured['input'])
    assert result['provider']['response_id']=='resp_provider_contract'
    db.expire_all();b=db.scalar(select(TenantProviderBudget).where(TenantProviderBudget.org_id=='org_demo'))
    assert b and b.requests>=1 and b.input_tokens>=400

def test_real_egress_requires_current_model_specific_organization_authorization(db):
    user=actor(db);org=db.get(Organization,user.org_id);old=org.synthetic;org.synthetic=False
    ev=Evidence(org_id=user.org_id,team_ids=[],period='2026-Q3',metric='test',value={},definition='test',source='test',dataset_fingerprint='x'*64);db.add(ev);db.flush()
    with pytest.raises(HTTPException) as exc:live_ai.authorize_egress(db,user,[ev.id])
    assert exc.value.status_code==403
    org.synthetic=old;db.delete(ev);db.commit()

def test_embedding_identity_tracks_exact_artifact(monkeypatch,tmp_path):
    paths=[]
    for i in (1,2):
        p=tmp_path/str(i);p.mkdir();(p/'config.json').write_text(json.dumps({'revision':i}));paths.append(p)
    monkeypatch.setenv('EMBEDDING_PROVIDER','sentence-transformers');monkeypatch.setenv('EMBEDDING_MODEL_PATH',str(paths[0]));first=rag.embedding_name()
    monkeypatch.setenv('EMBEDDING_MODEL_PATH',str(paths[1]));second=rag.embedding_name()
    assert first!=second and len(first)<80
    assert len(rag.embedding_metadata()['model_artifact_sha256'])==64

def test_postgres_request_never_silently_runs_numpy(db,monkeypatch):
    monkeypatch.setenv('RETRIEVAL_VECTOR_BACKEND','pgvector')
    with pytest.raises(HTTPException) as exc:rag.retrieve(db,actor(db),'workload')
    assert exc.value.status_code==503

def test_retrieval_does_not_truncate_at_five_thousand_chunks(db,monkeypatch):
    monkeypatch.setenv('EMBEDDING_PROVIDER','hash');monkeypatch.setenv('RETRIEVAL_VECTOR_BACKEND','numpy')
    d=Document(id='v2_large_registry',org_id='org_demo',title='Large corpus acceptance fixture',body='ordinary nonmatching text\nrare zebra protocol',state='approved',roles=[],team_ids=[],content_hash='a'*64,owner_id=actor(db).id,synthetic_egress_ok=True)
    db.add(d);db.flush();v=rag.vectorize(['ordinary nonmatching text','rare zebra protocol'])[0:2]
    for i in range(5002):db.add(Chunk(id=f'v2_bulk_{i:06}',org_id='org_demo',document_id=d.id,position=i,content='rare zebra protocol' if i==5001 else 'ordinary nonmatching text',embedding=v[i==5001],embedding_model=rag.embedding_name()))
    db.commit();result=rag.retrieve(db,actor(db),'rare zebra protocol')
    assert result[0]['chunk_id']=='v2_bulk_005001' and result[0]['eligible_chunk_count']>5000
    db.delete(d);db.commit()

@pytest.mark.parametrize('scenario,sign',[('beneficial',-1),('null',0),('harmful',1)])
def test_trial_scenarios_compute_from_data(db,scenario,sign):
    req=ExperimentIn.model_validate(experiments.demo_payload(db,actor(db),scenario));r=experiments.calculate(req)
    assert r['synthetic'] and not r['validated_organizational_impact'] and r['treated_team_count']>=4
    lo,hi=r['confidence_interval_95']
    if sign<0:assert hi<0 and abs(r['effect']-(-1.2))<.3
    elif sign>0:assert lo>0
    else:assert lo<0<hi
    assert r['baseline_placebo'] is not None

def test_welch_formula_matches_scipy_reference():
    a=np.array([1.,3.,4.,6.,8.]);b=np.array([2.,2.,2.5,3.,5.,9.])
    effect,ci,se,p,df=experiments._welch(a,b);reference=stats.ttest_ind(a,b,equal_var=False)
    assert p==pytest.approx(reference.pvalue) and df==pytest.approx(reference.df)
    assert ci==pytest.approx(list(reference.confidence_interval()))

@pytest.mark.parametrize('change',['duplicate','missing','changed_assignment','no_baseline'])
def test_invalid_trial_panels_fail_closed(db,change):
    payload=experiments.demo_payload(db,actor(db))
    if change=='duplicate':payload['observations'].append(payload['observations'][0])
    elif change=='missing':payload['observations'].pop()
    elif change=='changed_assignment':payload['observations'][0]['treated']=not payload['observations'][0]['treated']
    else:payload['protocol']['intervention_start']=1
    with pytest.raises(HTTPException):experiments.calculate(ExperimentIn.model_validate(payload))

def reviewed_trial(actors):
    payload=actors['analyst'].get('/api/v1/experiments/template').json()
    record=call(actors['analyst'],'/experiments',payload)
    reviewed=call(actors['approver'],f'/experiments/{record["id"]}/review',{'approve':True,'note':'Independent synthetic design and calculation review completed.'})
    return reviewed

def test_trial_approval_and_tenant_boundaries(actors):
    payload=actors['analyst'].get('/api/v1/experiments/template').json();r=call(actors['analyst'],'/experiments',payload)
    call(actors['analyst'],f'/experiments/{r["id"]}/review',{'approve':True,'note':'Cannot self approve this trial.'},403)
    assert actors['care'].get('/api/v1/experiments/'+r['id']).status_code==404
    assert actors['manager'].get('/api/v1/experiments/'+r['id']).status_code==403
    call(actors['approver'],f'/experiments/{r["id"]}/review',{'approve':True,'note':'Independent synthetic trial review.'})
    call(actors['approver'],f'/experiments/{r["id"]}/review',{'approve':True,'note':'Cannot review an immutable result twice.'},409)

def test_finance_reconciliation_independent_review_and_no_double_counting(actors):
    trial=reviewed_trial(actors);payload=actors['analyst'].get('/api/v1/benefits/template/'+trial['id']).json()
    r=call(actors['analyst'],'/benefits',payload)
    assert r['result']['reported_net_cash_benefit_usd']=='17300.00'
    assert r['result']['reported_cash_roi_percent']=='258.21'
    assert r['result']['totals']['capacity_value']=='4800.00'
    assert not r['result']['verified_organizational_savings'] and r['result']['verified_synthetic_arithmetic']
    call(actors['analyst'],f'/benefits/{r["id"]}/review',{'approve':True,'note':'Cannot independently approve my own ledger.'},403)
    call(actors['approver'],f'/benefits/{r["id"]}/review',{'approve':True,'note':'Independent reviewer checked simulated ledger lines and costs.'})
    call(actors['analyst'],'/benefits',payload,409)
    assert not any(x['id']==r['id'] for x in actors['care'].get('/api/v1/benefits').json())

def test_ledger_fails_unreconciled_amount(actors):
    trial=reviewed_trial(actors);p=actors['analyst'].get('/api/v1/benefits/template/'+trial['id']).json();p['lines'][0]['booked_amount_usd']='99999'
    call(actors['analyst'],'/benefits',p,422)

def source_envelope(db):
    from app.ingestion import DIM_COLS,REQUIRED
    o=db.scalar(select(Observation).where(Observation.org_id=='org_demo',Observation.period=='2026-Q3').order_by(Observation.team_id))
    row={k:getattr(o,k) for k in REQUIRED if k not in DIM_COLS};dimensions={d.name:d.score for d in db.scalars(select(Dimension).where(Dimension.observation_id==o.id))}
    for k,name in DIM_COLS.items():row[k]=dimensions[name]
    row['absence_days']+=.1
    return {'schema_version':'1.0','data_classification':'synthetic','events':[{'event_id':'fixture-r1','source_revision':1,'row':row}],'next_cursor':'1'}

def test_connector_replay_corrections_and_atomic_checkpoint(actors,db,monkeypatch):
    envelope=source_envelope(db);monkeypatch.setattr(connectors,'fetch_events',lambda c:copy.deepcopy(envelope))
    c=call(actors['admin'],'/connectors',{'name':'Correction test source','kind':'simulator'})
    run=call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'replay-check-001'})
    duplicate=call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'replay-check-001'})
    assert run['id']==duplicate['id'] and run['report']['rejected']==0
    call(actors['analyst'],f'/connectors/runs/{run["id"]}/publish',status=403)
    published=call(actors['admin'],f'/connectors/runs/{run["id"]}/publish');assert published['status']=='published' and published['report']['updated']==1
    assert call(actors['admin'],f'/connectors/runs/{run["id"]}/publish')['id']==run['id']
    db.expire_all();assert db.get(Connector,c['id']).checkpoint=='1'
    revision=db.scalar(select(ObservationRevision).where(ObservationRevision.connector_run_id==run['id']))
    assert revision and 'dimensions' in revision.previous and 'themes' in revision.previous


def test_connector_rejects_invalid_rows_without_publishing(actors,db,monkeypatch):
    envelope=source_envelope(db);envelope['events'][0]['row']['responses']=100000
    monkeypatch.setattr(connectors,'fetch_events',lambda c:copy.deepcopy(envelope))
    c=call(actors['admin'],'/connectors',{'name':'Invalid row source','kind':'simulator'})
    run=call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'invalid-row-001'})
    assert run['report']['rejected']==1
    call(actors['admin'],f'/connectors/runs/{run["id"]}/publish',status=409)
    db.expire_all();assert db.get(Connector,c['id']).checkpoint==''


def test_connector_rejects_real_data_in_synthetic_tenant(actors,db,monkeypatch):
    envelope=source_envelope(db);envelope['data_classification']='real'
    monkeypatch.setattr(connectors,'fetch_events',lambda c:envelope)
    c=call(actors['admin'],'/connectors',{'name':'Classification boundary source','kind':'simulator'})
    call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'classification-001'},422)


def test_connector_publish_detects_concurrent_correction(actors,db,monkeypatch):
    envelope=source_envelope(db);monkeypatch.setattr(connectors,'fetch_events',lambda c:copy.deepcopy(envelope))
    c=call(actors['admin'],'/connectors',{'name':'Snapshot consistency source','kind':'simulator'})
    run=call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'concurrent-check-001'})
    row=envelope['events'][0]['row'];o=db.scalar(select(Observation).where(Observation.team_id==row['team_id'],Observation.period==row['period']));o.absence_days+=.2;db.commit()
    call(actors['admin'],f'/connectors/runs/{run["id"]}/publish',status=409)


def test_v2_routes_are_not_exposed_to_anonymous_users(admin):
    from fastapi.testclient import TestClient
    from app.main import app
    c=TestClient(app)
    for path in ('/deployment/status','/connectors','/experiments','/benefits'):
        assert c.get('/api/v1'+path).status_code==401

def test_connector_saved_page_is_hidden_after_team_scope_narrows(actors,db,monkeypatch):
    envelope=source_envelope(db);monkeypatch.setattr(connectors,'fetch_events',lambda c:copy.deepcopy(envelope))
    c=call(actors['admin'],'/connectors',{'name':'Scope regression source','kind':'simulator'})
    run=call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'scope-replay-key'})
    user=actor(db,'analyst');old=user.team_ids;row_team=run['rows'][0]['team_id']
    other=db.scalar(select(Team.id).where(Team.org_id==user.org_id,Team.id!=row_team));user.team_ids=[other];db.commit()
    try:
        assert not any(r['id']==run['id'] for r in actors['analyst'].get(f'/api/v1/connectors/{c["id"]}/runs').json())
        call(actors['analyst'],f'/connectors/{c["id"]}/pull',{'idempotency_key':'scope-replay-key'},403)
    finally:user.team_ids=old;db.commit()

def test_finance_document_role_restriction_is_enforced(actors,db):
    trial=reviewed_trial(actors);payload=actors['analyst'].get('/api/v1/benefits/template/'+trial['id']).json()
    doc=Document(org_id='org_demo',title='Restricted financial evidence',body='Private synthetic finance source restricted to the auditor role.',roles=['auditor'],team_ids=[],state='approved',owner_id='usr_admin',content_hash='a'*64)
    db.add(doc);db.commit();payload['lines'][0]['source_document_id']=doc.id
    call(actors['analyst'],'/benefits',payload,404)

def test_difference_in_differences_matches_team_change_reference(db):
    payload=experiments.demo_payload(db,actor(db),'beneficial');payload['protocol']['design']='difference_in_differences';req=ExperimentIn.model_validate(payload);result=experiments.calculate(req)
    by={}
    for r in req.observations:by.setdefault((r.team_id,r.treated),{'pre':[],'post':[]})['pre' if r.period<req.protocol.intervention_start else 'post'].append(r.outcome)
    groups={True:[],False:[]}
    for (_,assignment),values in by.items():groups[assignment].append(np.mean(values['post'])-np.mean(values['pre']))
    reference=stats.ttest_ind(groups[True],groups[False],equal_var=False).confidence_interval()
    assert result['effect']==pytest.approx(np.mean(groups[True])-np.mean(groups[False]))
    assert result['confidence_interval_95']==pytest.approx([reference.low,reference.high])

def test_successful_signins_do_not_exhaust_failed_password_allowance(db):
    from app.security import login
    from conftest import PASSWORD
    for _ in range(10):assert login(db,'admin@actionloop.local',PASSWORD,'acceptance-login-success').id=='usr_admin'
    for _ in range(8):
        with pytest.raises(HTTPException) as exc:login(db,'admin@actionloop.local','wrong-password','acceptance-login-failure')
        assert exc.value.status_code==401
    with pytest.raises(HTTPException) as exc:login(db,'admin@actionloop.local','wrong-password','acceptance-login-failure')
    assert exc.value.status_code==429

def test_report_download_rechecks_current_team_scope(actors,db):
    result=call(actors['admin'],'/operations/refresh?period=2026-Q2')
    assert actors['admin'].get('/api/v1/operations/jobs/'+result['id']+'/report').status_code==200
    user=actor(db);old=user.team_ids;user.team_ids=['org_demo_t000'];db.commit()
    try:assert actors['admin'].get('/api/v1/operations/jobs/'+result['id']+'/report').status_code==403
    finally:user.team_ids=old;db.commit()


def test_redeployment_preserves_real_data_mode_unless_explicitly_changed(tmp_path):
    import importlib.util, sys
    root=Path(__file__).resolve().parents[3]
    sys.path.insert(0,str(root/'scripts'))
    try:
        spec=importlib.util.spec_from_file_location('deployment_test',root/'scripts/deploy.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        config=tmp_path/'.env.production';config.write_text('ENVIRONMENT=production\nDATA_MODE=real\n')
        assert module.effective_data_mode(config)=='real'
        assert module.effective_data_mode(config,'synthetic')=='synthetic'
    finally:sys.path.pop(0)
