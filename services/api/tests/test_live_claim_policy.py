"""Offline regression tests. Provider requests are mocked, not real calls."""
from __future__ import annotations
import copy, json, logging, re
import httpx
import pytest
from sqlalchemy import func, select
from conftest import mock_openai
from app import config as C, live_ai
from app.live_claim_policy import APPROVED_LIMITATIONS, ClaimLanguageError, VERSION, validate_claim_language
from app.live_diagnostics import classify_failure
from app.models import Intervention
FACTS=[{'id':'F1','category':'summary','text':'Engagement is 67.3 points.','evidence_ids':['E1']},
       {'id':'F2','category':'uncertainties','text':'These observations do not establish a causal effect.','evidence_ids':['E1']}]
CTX={'period':'2026-Q3','team_ids':[],'department_id':None,'unit_id':None,'intervention_id':None,'revision':0}
def answer():
    return {'summary':{'text':'Review the evidence: {{F1}}','fact_ids':['F1']},
            'observations':[{'text':'{{F1}}','fact_ids':['F1']}], 'possible_explanations':[],
            'uncertainties':[{'text':'{{F2}}','fact_ids':['F2']}],
            'recommended_next_steps':[], 'selected_evidence_ids':['E1']}

def test_original_guard_reproduces_false_positives_without_customer_text():
    original=re.compile(r'\b(guaranteed|proven|verified savings|caused|causes|causal proof)\b',re.I)
    for text in ('Causation has not been proven.','This is not causal proof.','Benefits are not guaranteed.'):
        assert original.search(text)
        validate_claim_language(text,field='uncertainties',index=0)

@pytest.mark.parametrize('text',APPROVED_LIMITATIONS)
@pytest.mark.parametrize('field',['summary','uncertainties'])
def test_complete_approved_limitation_is_accepted(text,field):
    value=answer();passage=value[field] if field=='summary' else value[field][0];passage['text']=text
    out,selected=live_ai.validate_and_render(value,FACTS,{'E1'})
    assert text==(out[field] if field=='summary' else out[field][0]) and selected==['E1']
    assert 'causal validity was not established' in out['uncertainties'][-1]

@pytest.mark.parametrize('text',[
    ' CAUSATION    has not been PROVEN. ','Causation has not been proven',
    'Benefits are not\nguaranteed.','This is an observed relationship,\t not causal proof.',
])
def test_limited_case_whitespace_and_final_period_normalization(text):
    value=answer();value['uncertainties'][0]['text']=text
    live_ai.validate_and_render(value,FACTS,{'E1'})

@pytest.mark.parametrize('text',[
    'This caused lower absenteeism.','This causes lower turnover.',
    'The intervention is proven effective.','Results are guaranteed.',
    'These figures are verified savings.','This is causal proof.',
    'This is not causal proof. This caused lower turnover.',
    'Benefits are not guaranteed, but this caused the improvement.',
    'Causation has not been proven; the intervention caused the change.',
    'Not only is this proven, it is guaranteed.','No one doubts that this caused lower absence.',
    'This probably caused lower absence.','This may have caused the improvement.',
    'Causation has not been proven. The result is guaranteed.',
    'Causation{{F1}} has not been proven.','{{F1}} Causation has not been proven.',
    'This is not causal proof. {{F1}}','The result is verified\n savings.',
    'This is causal\tproof.','"Causation has not been proven" is wrong; it is proven.',
])
def test_no_blanket_negation_or_disclaimer_bypass(text):
    value=answer();value['summary']['text']=text
    with pytest.raises(ClaimLanguageError) as exc:live_ai.validate_and_render(value,FACTS,{'E1'})
    info=classify_failure(exc.value,stage='evidence_contract')
    assert info['code']=='EVIDENCE_CAUSAL_CLAIM_REJECTED' and info['contract_field']=='summary'
    assert info['evidence_contract_version']==VERSION and text not in json.dumps(info)

@pytest.mark.parametrize('mutation,error',[
    ('number','Unverified numbers'),('link','Unverified numbers'),('markup','Unverified numbers'),
    ('foreign_fact','Invalid fact references'),('foreign_source','Unknown or duplicate evidence'),
    ('duplicate_source','Unknown or duplicate evidence'),('uncited','Uncited fact'),('malformed','Malformed fact token'),
])
def test_other_contract_checks_still_fail_closed(mutation,error):
    value=answer();value['uncertainties'][0]['text']='Causation has not been proven.'
    facts=copy.deepcopy(FACTS)
    if mutation=='number':value['summary']['text']='An improvement of 98 percent occurred.'
    if mutation=='link':value['summary']['text']='Read https://example.invalid.'
    if mutation=='markup':value['summary']['text']='<b>Benefits are not guaranteed.</b>'
    if mutation=='foreign_fact':value['uncertainties'][0]['fact_ids']=['F999']
    if mutation=='foreign_source':value['selected_evidence_ids']=['foreign']
    if mutation=='duplicate_source':value['selected_evidence_ids']=['E1','E1']
    if mutation=='uncited':facts[1]['evidence_ids']=['E2']
    if mutation=='malformed':value['summary']['text']='Review {{broken}}.'
    with pytest.raises(ValueError,match=error):live_ai.validate_and_render(value,facts,{'E1','E2'})

def test_approved_limitation_does_not_excuse_claim_in_another_field():
    value=answer();value['uncertainties'][0]['text']='This is not causal proof.'
    value['observations'][0]['text']='This caused the improvement.'
    with pytest.raises(ClaimLanguageError) as caught:live_ai.validate_and_render(value,FACTS,{'E1'})
    report=classify_failure(caught.value,stage='evidence_contract')
    assert report['contract_field']=='observations' and report['contract_passage_index']==0
    assert report['contract_rule']=='cause_verb'

def test_safe_diagnostics_do_not_dump_exception_attributes():
    exc=ClaimLanguageError('uncertainties',0,'proof_word')
    exc.field='sk-private-employee-name';exc.rule=['private'];exc.index=True
    report=classify_failure(exc,stage='evidence_contract')
    assert report['contract_field']=='unknown' and report['contract_rule']=='unknown'
    assert 'contract_passage_index' not in report and 'private' not in json.dumps(report)

@pytest.mark.parametrize('scenario',['approved_limitation','affirmative_claim','invented_number','unknown_fact'])
def test_actual_ask_route_single_provider_call_with_safe_results(actors,monkeypatch,db,caplog,scenario):
    for k,v in {'LIVE_AI':True,'AI_APPROVED':True,'OPENAI_KEY':'sk-private-fixture','OPENAI_MODEL':'mock-model',
                'INPUT_USD_PER_M':1.,'OUTPUT_USD_PER_M':2.,'AI_DAILY_REQUESTS':10000,
                'AI_DAILY_USD':1000.,'AGENT_REQUESTS_PER_MINUTE':10000}.items():monkeypatch.setattr(C,k,v)
    requests=[];count=db.scalar(select(func.count()).select_from(Intervention))
    class Fake:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            requests.append(json);p=__import__('json').loads(json['input']);value=answer()
            value['selected_evidence_ids']=[p['facts'][0]['evidence_ids'][0]]
            value['uncertainties'][0]={'text':'Causation has not been proven.','fact_ids':['F1']}
            if scenario=='affirmative_claim':value['summary']['text']='This caused an improvement for PRIVATE-WORDING.'
            elif scenario=='invented_number':value['summary']['text']='A 98 percent improvement occurred.'
            elif scenario=='unknown_fact':value['summary']['text']='{{F999999}}'
            return httpx.Response(200,json={'id':'resp_claim_fixture','status':'completed',
                'output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':__import__('json').dumps(value)}]}],
                'usage':{'input_tokens':1258,'output_tokens':269}},
                headers={'x-request-id':'req_claim_fixture'},request=httpx.Request('POST',url))
    mock_openai(monkeypatch, Fake().post)
    with caplog.at_level(logging.WARNING,logger='actionloop.live_provider'):
        r=actors['analyst'].post('/api/v1/agent/ask',json={
            'question':'Which team needs attention this quarter, and why?','context':CTX,'live':True})
    assert len(requests)==1 and requests[0]['store'] is False
    assert 'These observations do not establish a causal effect.' in requests[0]['instructions']
    if scenario=='approved_limitation':
        assert r.status_code==200,r.text
        body=r.json()
        assert body['provider']['mode']=='live_grounded_narrative' and body['provider']['evidence_contract_version']==VERSION
        assert body['requires_human_approval'] is True
        assert body['answer']['uncertainties'][0]=='Causation has not been proven.'
        assert '{{' not in body['answer']['summary']
    else:
        code={'affirmative_claim':'EVIDENCE_CAUSAL_CLAIM_REJECTED','invented_number':'EVIDENCE_UNVERIFIED_TEXT',
              'unknown_fact':'EVIDENCE_FACT_REFERENCE_INVALID'}[scenario]
        assert r.status_code==200 and r.json()['live_status']['issue']['code']==code
        assert r.json()['live_status']['state']=='failed'
        assert r.json()['answer']==r.json()['local_answer']
        assert 'actionloop_live_failure' in caplog.text
    assert 'sk-private-fixture' not in r.text+caplog.text and 'PRIVATE-WORDING' not in r.text+caplog.text
    db.expire_all();assert db.scalar(select(func.count()).select_from(Intervention))==count
