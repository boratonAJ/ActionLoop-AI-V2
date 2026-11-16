#!/usr/bin/env python3
"""Read-only, unpaid installation checks. No provider request or database query."""
from __future__ import annotations
import hashlib,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services'/'api'))

def main():
    checks={};versions={};mismatches=[]
    try:
        from app.live_state import VERSION as HYBRID_VERSION,safe_issue
        from app.live_diagnostics import VERSION as DIAGNOSTIC_VERSION,LiveRequestFailure,classify_failure
        from app.live_claim_policy import VERSION as CLAIM_VERSION,ClaimLanguageError,validate_claim_language
        from app.learning_support import VERSION as READING_VERSION,INTENT_TERMS,SOURCES,support_for,guide_markdown
        from app.schemas import AgentResponse
        from app.main import app
        versions={'hybrid':HYBRID_VERSION,'diagnostics':DIAGNOSTIC_VERSION,'claims':CLAIM_VERSION,'readings':READING_VERSION}
        checks['compatible_versions']=versions=={'hybrid':'hybrid-assistant-1','diagnostics':'live-diagnostics-2','claims':'live-claims-2','readings':'analytics-reading-1'}
        checks['additive_answer_contract']={'local_answer','live_status','learning_support'}.issubset(AgentResponse.model_fields)
        paths={r.path for r in app.routes}
        checks['status_and_reading_routes']={'/api/v1/agent/live-status','/api/v1/agent/learning-guide'}.issubset(paths)
        checks['safe_error_fields_only']='PRIVATE-VALUE' not in json.dumps(safe_issue({'code':'EVIDENCE_CAUSAL_CLAIM_REJECTED','message':'PRIVATE-VALUE','operator_action':'PRIVATE-VALUE','question':'PRIVATE-VALUE'}))
        try:
            validate_claim_language('This caused an improvement.',field='summary')
            checks['affirmative_claim_still_rejected']=False
        except ClaimLanguageError as exc:
            info=classify_failure(exc,stage='evidence_contract')
            checks['affirmative_claim_still_rejected']=info['code']=='EVIDENCE_CAUSAL_CLAIM_REJECTED'
            failure=LiveRequestFailure(info)
            checks['structured_error_transport']=failure.live_issue['contract_field']=='summary' and failure.status_code==502
        validate_claim_language('These observations do not establish a causal effect.',field='uncertainties')
        checks['approved_limitation_accepted']=True
        checks['contextual_terms_have_references']=all(support_for(i)['terms'] and all(set(t['reference_ids']).issubset(SOURCES) for t in support_for(i)['terms']) for i in INTENT_TERMS)
        checks['offline_reading_document']='## Source index' in guide_markdown()
        checks['compiled_ui_present']=all((ROOT/p).is_file() for p in ['apps/web/dist/assets/agent_support.js','apps/web/dist/assets/main.js'])
        if checks['compiled_ui_present']:
            checks['compiled_ui_has_feature']='LiveStatusPanel' in (ROOT/'apps/web/dist/assets/main.js').read_text() and 'local-reference' in (ROOT/'apps/web/dist/assets/main.js').read_text()
        manifest=ROOT/'scripts/hybrid_installed_files.json'
        if manifest.is_file():
            rows=json.loads(manifest.read_text())['files']
            for row in rows:
                path=ROOT/row['path']
                if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=row['sha256']:
                    mismatches.append(row['path'])
            checks['installed_source_checksums']=not mismatches
        else:checks['installed_source_checksums']=False
        report={'status':'PASS' if all(checks.values()) else 'FAIL','versions':versions,
                'checks':{k:'PASS' if v else 'FAIL' for k,v in checks.items()},'mismatched_files':mismatches,
                'provider_call_made':False,'database_query_made':False,
                'scope':'Installed-source and contract smoke checks only; not live OpenAI, browser-policy, database-persistence or production acceptance.'}
    except Exception as exc:
        report={'status':'FAIL','error_type':type(exc).__name__,'versions':versions,
            'checks':{k:'PASS' if v else 'FAIL' for k,v in checks.items()},
            'provider_call_made':False,'database_query_made':False,
            'detail':'Installed modules could not complete the check; no exception prose or credentials are printed.'}
    print(json.dumps(report,indent=2));return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
