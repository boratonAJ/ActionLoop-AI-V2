"""Offline tests: provider behavior is mocked, never an external model call."""
from __future__ import annotations
import copy
import json
import logging
import httpx
import pytest
from conftest import mock_openai
from app import config as C, live_ai
from app.live_diagnostics import classify_failure, log_failure, user_message

CTX={'period':'2026-Q3','team_ids':[],'department_id':None,'unit_id':None,'intervention_id':None,'revision':0}

@pytest.mark.parametrize('status,code,kind,param,expected',[
    (401,'invalid_api_key','authentication_error',None,'OPENAI_AUTHENTICATION_FAILED'),
    (403,'permission_denied','permission_error',None,'OPENAI_ACCESS_DENIED'),
    (404,'model_not_found','invalid_request_error','model','OPENAI_MODEL_OR_ENDPOINT_NOT_FOUND'),
    (400,'invalid_json_schema','invalid_request_error','text.format.schema','OPENAI_SCHEMA_REJECTED'),
    (400,None,'invalid_request_error','text.format.schema.properties.summary','OPENAI_SCHEMA_REJECTED'),
    (400,'unsupported_parameter','invalid_request_error','reasoning.effort','OPENAI_BAD_REQUEST'),
    (429,'insufficient_quota','insufficient_quota',None,'OPENAI_QUOTA_OR_BILLING'),
    (429,'credit_balance_exhausted',None,None,'OPENAI_QUOTA_OR_BILLING'),
    (429,'project_spend_limit_exceeded',None,None,'OPENAI_QUOTA_OR_BILLING'),
    (429,'rate_limit_exceeded','rate_limit_error',None,'OPENAI_RATE_LIMIT'),
    (429,None,None,None,'OPENAI_LIMIT_REACHED'),
    (500,'server_error','server_error',None,'OPENAI_SERVICE_ERROR'),
])
def test_http_classification_redacts_provider_prose(status,code,kind,param,expected):
    r=httpx.Response(status,json={'error':{'code':code,'type':kind,'param':param,'message':'secret-request-and-key-sk-SENSITIVE'}},
                     headers={'x-request-id':'req_test123'},request=httpx.Request('POST','https://api.openai.com/v1/responses'))
    try:r.raise_for_status()
    except httpx.HTTPStatusError as exc:report=classify_failure(exc,stage='request',response=r)
    assert report['code']==expected
    assert report['provider_request_id']=='req_test123'
    assert 'SENSITIVE' not in json.dumps(report) and 'SENSITIVE' not in user_message(report)

@pytest.mark.parametrize('exc,expected',[
    (httpx.ReadTimeout('private-value'), 'OPENAI_TIMEOUT'),
    (httpx.ConnectError('private-value'), 'OPENAI_CONNECTION_ERROR'),
    (ValueError('Invalid fact references'),'EVIDENCE_FACT_REFERENCE_INVALID'),
    (ValueError('Unknown or duplicate evidence reference'),'EVIDENCE_SOURCE_REFERENCE_INVALID'),
    (ValueError('Unverified numbers, markup or links'),'EVIDENCE_UNVERIFIED_TEXT'),
    (ValueError('Uncited fact'),'EVIDENCE_UNCITED_FACT'),
    (ValueError('Unsupported definitive claim'),'EVIDENCE_CAUSAL_CLAIM_REJECTED'),
    (ValueError('Malformed fact token'),'EVIDENCE_FACT_TOKEN_INVALID'),
    (ValueError('Provider refused response'),'OPENAI_REFUSAL'),
    (ValueError('private-value'),'LIVE_RESPONSE_INVALID'),
])
def test_content_free_local_classification(exc,expected,caplog):
    with caplog.at_level(logging.WARNING,logger='actionloop.live_provider'):
        report=log_failure(exc,stage='evidence_contract')
    assert report['code']==expected
    assert 'private-value' not in caplog.text
    assert 'No intervention was executed' in user_message(report)


def test_incomplete_output_is_distinguished_from_invalid_evidence():
    report=classify_failure(ValueError('Incomplete provider response'),stage='response_envelope',raw={
        'id':'resp_example','status':'incomplete','incomplete_details':{'reason':'max_output_tokens'},
        'output':[{'type':'message','role':'assistant','content':[{'type':'output_text','text':'private-content'}]}],
        'usage':{'input_tokens':80,'output_tokens':3000}})
    assert report['code']=='OPENAI_OUTPUT_LIMIT' and report['output_tokens']==3000
    assert 'private-content' not in json.dumps(report)


def test_untrusted_metadata_is_not_logged():
    r=httpx.Response(400,json={'error':{'code':'sk-private','type':{'x':'private'},'param':['private'],'message':'private'}},
        headers={'x-request-id':'sk-private'},request=httpx.Request('POST','https://api.openai.com/v1/responses'))
    try:r.raise_for_status()
    except httpx.HTTPStatusError as exc:report=classify_failure(exc,stage='request',response=r)
    assert 'private' not in json.dumps(report)


def test_pydantic_error_omits_input_and_untrusted_field_names():
    from pydantic import ValidationError
    try:live_ai.LiveAnswer.model_validate({'private-extra-field':'sk-private-key'})
    except ValidationError as exc:report=classify_failure(exc,stage='evidence_contract')
    assert report['code']=='EVIDENCE_SCHEMA_INVALID'
    assert 'private' not in json.dumps(report)
    assert report['validation_errors']


def narrative(evidence):
    return {'summary':{'text':'Review the evidence: {{F1}}','fact_ids':['F1']},
       'observations':[{'text':'The finding is {{F1}}','fact_ids':['F1']}],
       'possible_explanations':[],
       'uncertainties':[{'text':'This is an observed relationship, not causal attribution.','fact_ids':['F1']}],
       'recommended_next_steps':[], 'selected_evidence_ids':[evidence]}

@pytest.mark.parametrize('scenario,expected',[
    ('401','OPENAI_AUTHENTICATION_FAILED'),
    ('schema','OPENAI_SCHEMA_REJECTED'),
    ('quota','OPENAI_QUOTA_OR_BILLING'),
    ('incomplete','OPENAI_OUTPUT_LIMIT'),
    ('refusal','OPENAI_REFUSAL'),
    ('invalid_evidence','EVIDENCE_SOURCE_REFERENCE_INVALID'),
    ('invented_number','EVIDENCE_UNVERIFIED_TEXT'),
    ('invalid_json','OPENAI_OUTPUT_JSON_INVALID'),
    ('empty','OPENAI_EMPTY_OUTPUT'),
    ('invalid_envelope','OPENAI_RESPONSE_SHAPE_INVALID'),
    ('timeout','OPENAI_TIMEOUT'),
])
def test_actual_route_has_safe_actionable_failure(actors,monkeypatch,caplog,scenario,expected):
    for k,v in {'LIVE_AI':True,'AI_APPROVED':True,'OPENAI_KEY':'sk-private-test-only','OPENAI_MODEL':'mock-model',
                'INPUT_USD_PER_M':1.,'OUTPUT_USD_PER_M':2.,'AI_DAILY_REQUESTS':10000,
                'AI_DAILY_USD':1000.,'AGENT_REQUESTS_PER_MINUTE':10000}.items():
        monkeypatch.setattr(C,k,v)
    class Fake:
        def __init__(self,**kwargs):pass
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            p=__import__('json').loads(json['input'])
            response_request=httpx.Request('POST',url)
            body={'id':'resp_fixture','status':'completed','output':[],'usage':{'input_tokens':100,'output_tokens':20}}
            status=200
            if scenario in ('401','schema','quota'):
                status={'401':401,'schema':400,'quota':429}[scenario]
                code={'401':'invalid_api_key','schema':'invalid_json_schema','quota':'insufficient_quota'}[scenario]
                body={'error':{'code':code,'message':'sk-private-test-only PRIVATE-PROVIDER-TEXT'}}
            elif scenario=='timeout':raise httpx.ReadTimeout('sk-private-test-only')
            elif scenario=='invalid_envelope':body=[]
            elif scenario=='incomplete':body.update(status='incomplete',incomplete_details={'reason':'max_output_tokens'})
            elif scenario=='refusal':body['output']=[{'type':'message','role':'assistant','content':[{'type':'refusal','refusal':'PRIVATE-PROVIDER-TEXT'}]}]
            elif scenario!='empty':
                text=narrative(p['facts'][0]['evidence_ids'][0])
                if scenario=='invalid_evidence':text['selected_evidence_ids']=['unavailable']
                if scenario=='invented_number':text['summary']['text']='There was a 999 percent improvement.'
                text=__import__('json').dumps(text)
                if scenario=='invalid_json':text='PRIVATE-PROVIDER-TEXT'
                body['output']=[{'type':'message','role':'assistant','content':[{'type':'output_text','text':text}]}]
            return httpx.Response(status,json=body,headers={'x-request-id':'req_fixture'},request=response_request)
    mock_openai(monkeypatch, Fake().post)
    with caplog.at_level(logging.WARNING,logger='actionloop.live_provider'):
        r=actors['analyst'].post('/api/v1/agent/ask',json={
            'question':'Which team needs attention this quarter, and why?','context':CTX,'live':True})
    assert r.status_code==200,r.text
    result=r.json(); assert result['live_status']['state']=='failed'
    assert result['live_status']['issue']['code']==expected
    assert result['answer']==result['local_answer']
    assert 'No intervention was executed' in result['live_status']['issue']['message']
    assert 'actionloop_live_failure' in caplog.text
    assert 'sk-private-test-only' not in r.text+caplog.text
    assert 'PRIVATE-PROVIDER-TEXT' not in r.text+caplog.text
