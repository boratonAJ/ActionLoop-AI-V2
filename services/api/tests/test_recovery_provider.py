"""Recovery, source reconciliation and external-provider contract tests.

The provider is replaced by an in-process fake transport: no external request
or paid token usage occurs in these tests.
"""
import importlib.util, json, sqlite3, types
from pathlib import Path
import pytest
import httpx
from fastapi import HTTPException
from app import provider
from app.db import engine

ROOT=Path(__file__).resolve().parents[3]
spec=importlib.util.spec_from_file_location('actionloop_maintenance', ROOT/'scripts/maintenance.py')
maintenance=importlib.util.module_from_spec(spec);spec.loader.exec_module(maintenance)

def test_all_bundled_source_files_reconcile():
    report=maintenance.verify_data(ROOT)
    assert report['total_rows']==30505 and len(report['files'])==15
    assert not report['historical_project_data_included']

def test_database_backup_restore_and_session_revocation(database,tmp_path):
    data=tmp_path/'source';data.mkdir()
    with sqlite3.connect(engine.url.database) as src, sqlite3.connect(data/'actionloop.db') as dst:src.backup(dst)
    (data/'reports').mkdir();(data/'reports/report.json').write_text('{"synthetic":true}')
    (data/'models').mkdir();(data/'models/test-metadata.json').write_text('{"synthetic_test_only":true}')
    # Plaintext secrets must not be picked up by archive recursion.
    (data/'credentials.json').write_text('{"password":"not-for-backup"}')
    (data/'.env').write_text('SECRET=not-for-backup')
    archive=tmp_path/'backup.zip'
    backup=maintenance.create_backup(data,archive)
    verified=maintenance.verify_backup(archive)
    assert backup['database']==verified['database'] and verified['files']==3
    restored=maintenance.restore_backup(archive,tmp_path/'restored',True)
    assert restored['sessions_revoked']
    check=maintenance.database_check(tmp_path/'restored/actionloop.db')
    assert check['table_counts']==backup['database']['table_counts']
    with sqlite3.connect(tmp_path/'restored/actionloop.db') as db:
        assert db.execute('SELECT count(*) FROM sessions WHERE revoked=0').fetchone()[0]==0
    with pytest.raises(ValueError):maintenance.restore_backup(archive,tmp_path/'restored',True)
    with pytest.raises(ValueError):maintenance.restore_backup(archive,tmp_path/'other',False)

def _fake_provider(monkeypatch, response):
    for key,value in {'LIVE_AI':True,'AI_APPROVED':True,'OPENAI_KEY':'fictional-key-for-local-test',
        'OPENAI_MODEL':'fictional-test-model','INPUT_USD_PER_M':1.,'OUTPUT_USD_PER_M':2.,'AI_DAILY_REQUESTS':100,'AI_DAILY_USD':10}.items():
        monkeypatch.setattr(provider.C,key,value)
    recorded={}
    class FakeClient:
        def __init__(self,**kw):assert kw['follow_redirects'] is False
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def post(self,url,headers,json):
            recorded.update(url=url,body=json)
            return httpx.Response(200,json={'output':[{'content':[{'type':'output_text','text':__import__('json').dumps(response)}]}],
                'usage':{'input_tokens':30,'output_tokens':12}},request=httpx.Request('POST',url))
    monkeypatch.setattr(provider,'httpx',types.SimpleNamespace(Client=FakeClient,HTTPError=httpx.HTTPError))
    return recorded

def test_opt_in_provider_contract_is_minimized_and_grounded(database,monkeypatch):
    recorded=_fake_provider(monkeypatch,{'selected_ids':['C1'],'caution':'associations_not_causation'})
    report=provider.select_evidence('attention',[{'id':'C1','anonymous_team':'Team 1','engagement':65}])
    assert report['selected_ids']==['C1'] and report['input_tokens']==30
    body=recorded['body'];assert body['store'] is False and body['text']['format']['strict'] is True
    assert 'question' not in body['input'] and 'credentials' not in body['input'] and 'tools' not in body
    assert body['max_output_tokens']==500

@pytest.mark.parametrize('bad',[{'selected_ids':['invented'],'caution':'synthetic_only'},['not an object'],
    {'selected_ids':['C1'],'caution':'synthetic_only','sql':'SELECT * FROM users'}])
def test_invalid_external_model_output_fails_closed(database,monkeypatch,bad):
    _fake_provider(monkeypatch,bad)
    with pytest.raises(HTTPException) as exc:provider.select_evidence('attention',[{'id':'C1','engagement':65}])
    assert exc.value.status_code==502
