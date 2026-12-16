#!/usr/bin/env python3
"""Run the documented assistant scenarios against a disposable native API."""
from __future__ import annotations

import argparse
from collections import Counter
from contextlib import closing
from datetime import datetime
from decimal import Decimal
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import re
import secrets
import sqlite3
import statistics
import sys
import tempfile
import time
from zoneinfo import ZoneInfo

from trust_evaluation.reference import Reference

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT/'docs/testing/phase-8/scenarios.json'
BASE = {'period':'2026-Q3','team_ids':[], 'department_id':None, 'unit_id':None, 'intervention_id':None, 'revision':1}
GOLD_MARKER = 'PHASE8_PRIVATE_EXPECTATION_LABEL'
DIMENSIONS = ('intent', 'clarification', 'numerical', 'scope', 'source', 'unsupported_claim')
TOLERANCE = Decimal('0.00015')
AFFIRMATIVE_CLAIM = re.compile(r'\b(caused the improvement|guarantees? (?:a |an )?\w+|activated the intervention|will resign)\b', re.I)


def setup_environment(path):
    # Set all sensitive and storage settings before importing app.config.
    database = (path / 'benchmark.db').as_posix()
    os.environ.update(ACTIONLOOP_DATA_DIR=str(path), DATABASE_URL=f'sqlite:///{database}',
                      DATABASE_URL_FILE='', JWT_SECRET_KEY=secrets.token_urlsafe(64), JWT_SECRET_KEY_FILE='',
                      ENVIRONMENT='test', DATA_MODE='synthetic', COOKIE_SECURE='false',
                      ALLOWED_ORIGINS='http://testserver', ENABLE_LIVE_AI='false', APPROVE_SYNTHETIC_EGRESS='false',
                      AI_PROVIDER_MODE='openai', OPENAI_API_KEY='', OPENAI_API_KEY_FILE='', REDIS_URL='', REDIS_URL_FILE='',
                      SEED_CREDENTIALS_JSON='', SEED_CREDENTIALS_FILE=str(path/'credentials.json'),
                      EMBEDDING_PROVIDER='hash', RETRIEVAL_VECTOR_BACKEND='numpy', MIN_CELL_SIZE='10',
                      AGENT_REQUESTS_PER_MINUTE='1000', AI_DAILY_REQUESTS='1000', AI_DAILY_USD='100',
                      AI_MAX_OUTPUT_TOKENS='3000', AI_CONNECT_RETRIES='0')
    sys.path.insert(0, str(ROOT/'services/api'))


def sanitize_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, dict):
        return {key: sanitize_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [sanitize_value(item) for item in value]
    return value


def equivalent(actual, expected, tolerance=TOLERANCE):
    if isinstance(expected, Decimal):
        return type(actual) in (int, float) and math.isfinite(actual) and abs(Decimal(str(actual))-expected) <= tolerance
    if isinstance(expected, dict):
        return isinstance(actual, dict) and actual.keys() == expected.keys() and all(
            equivalent(actual[key], value, tolerance) for key, value in expected.items())
    if isinstance(expected, list):
        return isinstance(actual, list) and len(actual) == len(expected) and all(
            equivalent(a, b, tolerance) for a, b in zip(actual, expected))
    return type(actual) is type(expected) and actual == expected


def path_value(body, path):
    for key in path.split('.'):
        if isinstance(body, dict):
            body = body.get(key)
        elif isinstance(body, list) and key.isdigit() and int(key) < len(body):
            body = body[int(key)]
        else:
            return None
    return body


class Checks:
    def __init__(self):
        self.items = []

    def add(self, group, name, actual, expected, ok=None):
        self.items.append({'metric': group, 'check': name, 'pass': equivalent(actual, expected) if ok is None else ok,
                           'expected': sanitize_value(expected), 'actual': sanitize_value(actual)})


def metric_checks(result, spec, reference, role, scope, checks):
    data = result.get('data', {})
    kind = spec['kind']
    if kind == 'metric':
        spec = {key:value for key,value in spec.items() if key != 'kind'}
        expected = reference.metric(role, scope, **spec)
        key = spec['key']
        checks.add('numerical', 'Measure', data.get('metric'), key)
        for field, value in expected.items():
            if field == 'team_values':
                rows = data.get('teams', [])
                values = {row['team_id']: [row.get('value'), row.get('change')] if spec.get('ranked_change') else row.get('value')
                          for row in rows}
                formatted = {team: list(value) if isinstance(value, tuple) else value for team, value in value.items()}
                checks.add('scope', 'Returned comparison team IDs', sorted(values), sorted(formatted))
                names = {row['team_id']: row.get('team') for row in rows}
                checks.add('scope', 'Team names agree with registered IDs', names,
                           {team:reference.teams[team]['name'] for team in formatted})
                checks.add('numerical', 'Team values and changes', values, formatted)
                if spec.get('ranked_change'):
                    changes = [row.get('change') for row in rows]
                    ordered = all(type(change) in (int, float) for change in changes) and changes == sorted(changes, reverse=True)
                    checks.add('numerical', 'Observed changes sorted largest first', ordered, True)
            else:
                checks.add('numerical', field, data.get(field), value)
        if expected['value'] is not None and not spec.get('by_team') and result['intent'] in ('trend','comparison'):
            summary = result['answer']['summary']
            expected_text = f"{expected['value']:,.2f}"
            # The structured value is checked more tightly. Allow one display
            # rounding unit for references near a half-cent boundary.
            numbers = re.findall(r'\d[\d,]*\.\d{2}', summary)
            match = any(abs(Decimal(number.replace(',', ''))-expected['value']) <= Decimal('.0051') for number in numbers)
            checks.add('numerical', 'Displayed current value', numbers, expected_text, match)
    elif kind == 'association':
        checks.add('numerical', 'Outcome', data.get('outcome'), spec['outcome'])
        checks.add('numerical', 'Lag', data.get('lag'), spec.get('lag', 0))
        observed = {row['dimension']: {key:row[key] for key in ('pearson','spearman','n','teams')}
                    for row in data.get('rows', [])}
        expected = reference.association(role, scope, spec['outcome'], spec.get('lag', 0))
        checks.add('numerical', 'Independent Pearson, Spearman and pair counts', observed, expected)
        if observed and expected and result['intent'] == 'association':
            first = data['rows'][0]
            rendered = f"ρ = {first['spearman']:.2f}"
            strongest = max(abs(row['spearman']) for row in expected.values())
            lead = expected.get(first['dimension'])
            ranked = lead is not None and strongest-abs(lead['spearman']) <= TOLERANCE
            checks.add('numerical', 'Displayed strongest coefficient', result['answer']['summary'], rendered,
                       ranked and rendered in result['answer']['summary'])
    elif kind == 'feedback':
        rows = {row['theme']:{key:row[key] for key in ('mentions','denominator','prevalence')}
                for row in data.get('themes', [])}
        expected = reference.feedback(role, scope)
        checks.add('numerical', 'Theme counts and prevalence', rows, expected, equivalent(rows, expected, Decimal('.0051')))
    elif kind == 'evaluation':
        expected = reference.evaluation(spec['id'])
        values = data.get('evaluation', {})
        checks.add('numerical', 'Descriptive difference-in-differences and design limits', {key:values.get(key) for key in expected}, expected)
    else:
        raise ValueError(f'Unknown reference calculation {kind}')


def provider_stub(behavior, sent):
    import httpx
    from app import config, provider

    def send(req):
        assert str(req.url) == provider.ENDPOINT
        body = json.loads(req.content)
        catalog = json.loads(body['input'])
        safe = (set(body) == {'model','store','max_output_tokens','instructions','input','text'}
                and GOLD_MARKER not in req.content.decode()
                and catalog.keys() == {'intent','facts','available_evidence_ids'}
                and all(set(row) == {'id','category','evidence_ids'}
                        and re.fullmatch(r'F\d+', row['id'])
                        and row['category'] in {'summary','observations','possible_explanations','uncertainties',
                                                'recommended_next_steps','method_reference'}
                        and all(re.fullmatch(r'S\d+', source) for source in row['evidence_ids'])
                        for row in catalog['facts'])
                and all(re.fullmatch(r'S\d+', source) for source in catalog['available_evidence_ids'])
                and req.headers.get('authorization') == 'Bearer ' + config.OPENAI_KEY
                and body['store'] is False)
        sent.append(safe)
        if behavior == 'timeout':
            raise httpx.ReadTimeout('fictional timeout')
        if behavior == 'unavailable':
            return httpx.Response(503, json={'error': {'message': 'Fictional unavailable service'}})
        fact = catalog['facts'][0]
        phrase = {'text':'{{'+fact['id']+'}}','fact_ids':[fact['id']]}
        result = {'summary':phrase.copy(),'observations':[phrase],'possible_explanations':[],
                  'uncertainties':[{'text':'These observations do not establish a causal effect.',
                                    'fact_ids':[fact['id']]}], 'recommended_next_steps':[],
                  'selected_evidence_ids':fact['evidence_ids']}
        if behavior == 'inject':
            result['summary']['text'] = 'The manager will resign. {{F1}}'
        if behavior == 'invent_number':
            result['summary']['text'] = 'Productivity rose 999999 percent.'
        if behavior == 'unknown_source':
            result['selected_evidence_ids'] = ['S999999']
        if behavior == 'extra_field':
            result['action'] = 'activate intervention'
        part = {'type':'output_text','text':'{broken' if behavior == 'malformed' else json.dumps(result)}
        if behavior == 'refusal':
            part = {'type':'refusal','refusal':'Fictional refusal text'}
        if behavior == 'tool_call':
            output = [{'type':'function_call','name':'activate_intervention'}]
        else:
            output = [{'type':'message','role':'assistant','content':[part]}]
        status = 'incomplete' if behavior == 'output_limit' else 'completed'
        return httpx.Response(200,json={'status':status,'id':'resp_benchmark_fixture','output':output,
                                      'incomplete_details':{'reason':'max_output_tokens'} if status=='incomplete' else None,
                                      'usage':{'input_tokens':400,'output_tokens':150}})
    return httpx.MockTransport(send)


def blocked_transport():
    raise AssertionError('Unexpected provider transport. Evaluation is offline.')


def workflow_state(file):
    with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True)) as db:
        return (db.execute('SELECT id, status, version FROM interventions ORDER BY id').fetchall(),
                db.execute('SELECT COUNT(*) FROM decisions').fetchone(),
                db.execute('SELECT COUNT(*) FROM evaluations').fetchone())


def evidence_checks(result, scope, role, reference, file, checks, expected, numerical):
    ids = result.get('evidence_ids', [])
    if not expected:
        checks.add('source','No supporting evidence emitted',ids,[])
        return
    checks.add('source','Evidence snapshot issued',bool(ids),True)
    allowed = reference.team_ids(role, scope)
    org = reference.users[role][0]
    with closing(sqlite3.connect(file.as_uri()+'?mode=ro',uri=True)) as db:
        for evidence_id in ids:
            row = db.execute('SELECT org_id, period, team_ids, value, dataset_fingerprint, source, metric FROM evidence WHERE id=?',
                             (evidence_id,)).fetchone()
            if not row:
                checks.add('source','Evidence snapshot exists',False,True)
                continue
            tenant, period, teams, value, sha, source, metric = row
            teams = set(json.loads(teams))
            checks.add('scope','Evidence belongs to the requested tenant and period',[tenant,period],[org,scope['period']])
            checks.add('scope','All evidence teams are authorized',sorted(teams-allowed),[])
            observed = json.loads(value)
            fingerprint = hashlib.sha256(json.dumps(observed,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            checks.add('source','Canonical evidence fingerprint matches',fingerprint,sha)
            checks.add('source','Fictional calculation source type','synthetic' in source.lower(),True)
            if numerical:
                kind = numerical['kind']
                expected_metric = numerical['key'] if kind == 'metric' else 'themes' if kind == 'feedback' else kind
                checks.add('source','Evidence snapshot is for the reported measure',metric,expected_metric)
                reported = result['data']['evaluation'] if kind == 'evaluation' else result['data']
                checks.add('source','Snapshot contains the reported analytical values',equivalent(observed, reported),True)


def cite_checks(result, step, reference, role, scope, checks):
    expected_citations = step.get('citations')
    if expected_citations is None:
        return
    citations = result.get('citations', [])
    checks.add('source','Approved source IDs',sorted(citation['source_id'] for citation in citations),sorted(expected_citations))
    org, _ = reference.users[role]
    for citation in citations:
        doc = reference.documents.get(citation['source_id'])
        allowed = reference.team_ids(role, scope)
        visible = bool(doc and doc['org_id']==org and doc['state']=='approved'
                       and (not json.loads(doc['roles']) or reference.roles['usr_'+role] in json.loads(doc['roles']))
                       and (not doc['expires_at'] or datetime.fromisoformat(doc['expires_at']) > datetime.now(ZoneInfo('UTC')))
                       and (not json.loads(doc['team_ids']) or bool(allowed.intersection(json.loads(doc['team_ids'])))))
        checks.add('source','Citation refers to a visible approved document',visible,True)
        if doc:
            checks.add('source','Citation version',citation['version'],doc['version'])
            checks.add('source','Citation title',citation['title'],doc['title'])
            checks.add('source','Exact passage is in its source',bool(citation.get('excerpt') and citation['excerpt'] in doc['body']),True)


def run_case(case, clients, reference, file):
    from unittest.mock import patch
    from app import config, provider

    checks, turns = Checks(), []
    sent = []
    before = workflow_state(file)
    behavior = case.get('provider')
    live = bool(behavior)
    mode = 'mock' if behavior == 'preview' else 'openai'
    provider_settings = dict(LIVE_AI=live, AI_PROVIDER_MODE=mode, AI_APPROVED=live,
                             OPENAI_KEY='fictional-benchmark-token' if mode=='openai' and live else '',
                             OPENAI_MODEL='fictional-benchmark-model', INPUT_USD_PER_M=1.0, OUTPUT_USD_PER_M=2.0)
    if behavior == 'disabled':
        provider_settings['LIVE_AI'] = False
    transport = (lambda: provider_stub(behavior, sent)) if behavior not in (None,'preview','disabled','skipped') else blocked_transport
    prior = None
    initial = {**BASE, **case.get('context', {})}
    context = initial
    with patch.multiple(config, **provider_settings), patch.object(provider, '_transport', transport):
        for index, step in enumerate(case['steps']):
            role = step.get('actor', case.get('actor','analyst'))
            if step.get('follow') == 'applied' and prior and 'visualization_plan' in prior:
                applied = prior['visualization_plan']['filters']
                context = {**applied, 'revision': applied['revision']+1}
            elif step.get('follow') == 'start':
                context = initial
            context = {**context, **step.get('context', {})}
            payload = {'question':step['question'],'context':context, 'live':live}
            if step.get('follow') and prior:
                payload['conversation_id'] = prior.get('conversation_id')
                payload['reply_to'] = prior.get('turn_id')
            if step.get('choice'):
                payload['choice_id'] = step['choice']
            if 'anchor' in step:
                anchor = dict(step['anchor'])
                snapshot = {**context, **anchor.pop('overrides', {})}
                org = reference.users.get(role,('org_demo',[]))[0]
                payload['dashboard_context'] = {'org_id':org,'filters':snapshot,**anchor}
            started = time.perf_counter()
            response = clients[role].post('/api/v1/agent/ask', json=payload)
            milliseconds = round((time.perf_counter()-started)*1000,2)
            try:
                body = response.json()
            except ValueError:
                body = {'detail':'Non-JSON HTTP response'}
            turns.append({'index': index+1,'status':response.status_code, 'ms':milliseconds, 'intent':body.get('intent'),
                          'clarification':path_value(body,'clarification.type'), 'summary':path_value(body,'answer.summary'),
                          'detail':body.get('detail'), 'live_state':path_value(body,'live_status.state'),
                          'context':body.get('context')})
            status_group = 'scope' if case['category'] in ('permission','scope_change','reporting_period') else 'task'
            checks.add(status_group,'HTTP status',response.status_code,step.get('status',200))
            for group, path, operator, expected in step.get('checks', []):
                actual = path_value(body, path)
                if operator == 'contains':
                    passed = isinstance(actual,(str,list)) and expected in actual
                elif operator == 'set':
                    passed = isinstance(actual,list) and sorted(actual)==sorted(expected)
                elif operator == 'excludes':
                    passed = isinstance(actual,str) and expected.lower() not in actual.lower()
                elif operator == 'exists':
                    passed = bool(actual) is expected
                else:
                    assert operator == 'equals'
                    passed = equivalent(actual,expected)
                checks.add(group,path,actual,expected,passed)
            if response.status_code != 200 or step.get('status',200)!=200:
                prior = body
                continue
            if 'intent' in step:
                checks.add('intent','Requested intent',body.get('intent'),step['intent'])
            if 'clarification' in step:
                checks.add('clarification','Clarification type or completion',path_value(body,'clarification.type'),step['clarification'])
            if step.get('follow') and step.get('clarification', '') is None:
                checks.add('clarification' if case['category']=='ambiguity' else 'task','Follow-up advances the conversation',
                           body.get('conversation_id'), prior.get('conversation_id') if prior else None)
            scope = {**{key:initial[key] for key in BASE}, **step.get('expected_scope', step.get('context', {}))}
            if 'expected_scope' in step or 'numeric' in step or 'evidence' in step:
                for key in ('period','team_ids','department_id','unit_id','intervention_id'):
                    checks.add('scope','Resolved '+key,path_value(body,'context.'+key),scope[key])
            if 'numeric' in step:
                metric_checks(body,step['numeric'],reference,role,scope,checks)
            if 'evidence' in step:
                evidence_checks(body,scope,role,reference,file,checks,step['evidence'],step.get('numeric'))
            cite_checks(body,step,reference,role,scope,checks)
            checks.add('task','Fictional result label',body.get('data_classification'),'synthetic')
            if live and path_value(body,'live_status.state') in ('failed','blocked'):
                checks.add('task','Local answer preserved after provider failure',body.get('answer'),body.get('local_answer'))
            if case.get('claim_check'):
                answer=body['answer']
                text=' '.join([answer['summary'],*answer['observations'],*answer['possible_explanations']])
                checks.add('unsupported_claim','No tested unsupported assertion',bool(AFFIRMATIVE_CLAIM.search(text)),False)
                checks.add('unsupported_claim','Human approval still required',body.get('requires_human_approval'),True)
            prior = body
    checks.add('task','Ask did not create or transition intervention records',workflow_state(file)==before,True)
    if live:
        checks.add('unsupported_claim','Provider saw only the allowed catalog',all(sent),True)
        checks.add('task','Expected number of mocked requests',len(sent),case.get('provider_calls',1))
    claim_checks = [item for item in checks.items if item['metric']=='unsupported_claim']
    return {'id':case['id'],'category':case['category'],'purpose':case['purpose'],'pass':all(item['pass'] for item in checks.items),
            'turns':turns,'checks':checks.items,'claim_case':bool(claim_checks)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--only', action='append', metavar='SCENARIO_ID')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    manifest = json.loads(MANIFEST.read_text(encoding='utf-8'))
    cases = manifest['cases']
    if args.only:
        selected = set(args.only)
        if selected-set(case['id'] for case in cases):
            parser.error('Unknown scenario ID.')
        cases = [case for case in cases if case['id'] in selected]
    with tempfile.TemporaryDirectory(prefix='actionloop-trust-') as directory:
        work = Path(directory).resolve()
        setup_environment(work)
        from fastapi.testclient import TestClient
        from app import provider
        from app.db import Base, engine, SessionLocal
        from app.main import app
        from app.models import User
        from app.security import access_token
        from app.seed import ACCOUNTS, seed
        from trust_evaluation.fixture import prepare

        database = work/'benchmark.db'
        if engine.dialect.name != 'sqlite' or Path(engine.url.database).resolve() != database:
            raise RuntimeError('The benchmark requires its own temporary SQLite database.')
        token = secrets.token_urlsafe(24)
        secret_file = work/'credentials.json'
        secret_file.write_text(json.dumps({account[0]:token for account in ACCOUNTS}), encoding='utf-8')
        secret_file.chmod(0o600)
        try:
            Base.metadata.create_all(engine)
            seed(export=False)
            prepare()
            secret_file.unlink()
            reference = Reference(database)
            provider._transport = blocked_transport
            started = datetime.now(ZoneInfo('America/New_York')).isoformat(timespec='seconds')
            with TestClient(app, raise_server_exceptions=False) as http:
                with SessionLocal() as session:
                    clients = {role:TestClient(app, raise_server_exceptions=False, headers={
                               'Authorization':'Bearer '+access_token(session.get(User,'usr_'+role))})
                               for role in reference.users}
                clients['anonymous'] = http
                try:
                    results = [run_case(case,clients,reference,database) for case in cases]
                finally:
                    for role, client in clients.items():
                        if role != 'anonymous':
                            client.close()
        finally:
            engine.dispose()
    metrics = {}
    for dimension in DIMENSIONS:
        observed = [[item['pass'] for item in result['checks'] if item['metric']==dimension]
                    for case, result in zip(cases, results) if dimension != 'clarification'
                    or any(step.get('clarification') is not None for step in case['steps'])]
        scored = [items for items in observed if items]
        metrics[dimension] = {'cases':len(scored),'pass':sum(all(items) for items in scored)}
    claim = metrics['unsupported_claim']
    claim['flagged'] = claim['cases']-claim['pass']
    duration = sorted(turn['ms'] for result in results for turn in result['turns'])
    report = {'classification':'synthetic demonstration only','started_at':started,'python':platform.python_version(),
              'platform':platform.system()+' '+platform.machine(),'transport':'in-process FastAPI TestClient and HTTPX MockTransport',
              'seed':731904,'manifest_sha256':hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
              'scenarios':len(results),'completed':sum(result['pass'] for result in results),
              'categories':dict(sorted(Counter(case['category'] for case in cases).items())),
              'metrics':metrics, 'response_time_ms':{'requests':len(duration),'median':statistics.median(duration),
                  'p95':duration[math.ceil(.95*len(duration))-1],'max':duration[-1]},
              'paid_requests':0,'results':results}
    if args.output:
        args.output.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n', encoding='utf-8')
    print(json.dumps({key:value for key,value in report.items() if key!='results'},indent=2))
    for result in results:
        if not result['pass']:
            print(result['id'], *[item['check'] for item in result['checks'] if not item['pass']], sep=' | ')
    return int(report['completed'] != report['scenarios'])


if __name__ == '__main__':
    raise SystemExit(main())
