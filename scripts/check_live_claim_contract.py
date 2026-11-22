#!/usr/bin/env python3
"""Exercise the installed wording contract with fictional values; no API call.

Does not query the database, print secrets, or generate actions. Configuration
import creates the configured data directory only if it is absent.
"""
from __future__ import annotations
import copy,json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'services'/'api'));sys.path.insert(0,str(ROOT))
def main() -> int:
    results={}
    try:
        from app.live_ai import validate_and_render
        from app.live_claim_policy import VERSION,ClaimLanguageError
        from app.live_diagnostics import VERSION as DIAGNOSTICS_VERSION,classify_failure
        facts=[{'id':'F1','text':'Engagement is 67.3 points.','evidence_ids':['E1']}]
        base={'summary':{'text':'Review the evidence: {{F1}}','fact_ids':['F1']},
              'observations':[{'text':'{{F1}}','fact_ids':['F1']}],'possible_explanations':[],
              'uncertainties':[{'text':'Causation has not been proven.','fact_ids':['F1']}],
              'recommended_next_steps':[], 'selected_evidence_ids':['E1']}
        for title,text in (
            ('negated_proof_limitation','Causation has not been proven.'),
            ('negated_guarantee_limitation','Benefits are not guaranteed.'),
            ('negated_causal_proof_limitation','This is not causal proof.'),
        ):
            value=copy.deepcopy(base);value['uncertainties'][0]['text']=text
            out,selected=validate_and_render(value,facts,{'E1'})
            results[title]=out['uncertainties'][0]==text and selected==['E1']
        for title,text,code in (
            ('affirmative_claim_rejected','This caused an improvement.','EVIDENCE_CAUSAL_CLAIM_REJECTED'),
            ('mixed_disclaimer_rejected','Benefits are not guaranteed, but this caused the improvement.','EVIDENCE_CAUSAL_CLAIM_REJECTED'),
            ('token_in_disclaimer_rejected','Causation{{F1}} has not been proven.','EVIDENCE_CAUSAL_CLAIM_REJECTED'),
            ('invented_number_rejected','An improvement of 98 percent occurred.','EVIDENCE_UNVERIFIED_TEXT'),
            ('foreign_fact_rejected','{{F999}}','EVIDENCE_FACT_REFERENCE_INVALID'),
        ):
            value=copy.deepcopy(base);value['summary']['text']=text
            try:validate_and_render(value,facts,{'E1'});results[title]=False
            except ValueError as exc:
                info=classify_failure(exc,stage='evidence_contract');results[title]=info['code']==code
                if isinstance(exc,ClaimLanguageError):
                    results['content_free_location']=info.get('contract_field')=='summary' and 'text' not in info
        out,_=validate_and_render(base,facts,{'E1'})
        results['server_fact_rendered']='67.3' in out['summary'] and '{{' not in out['summary']
        results['server_qualification_retained']='causal validity was not established' in out['uncertainties'][-1]
        report={'status':'PASS' if all(results.values()) else 'FAIL','evidence_contract_version':VERSION,
                'diagnostics_version':DIAGNOSTICS_VERSION,'checks':{k:'PASS' if v else 'FAIL' for k,v in results.items()},
                'provider_call_made':False,'database_query_made':False,
                'scope':'Offline contract smoke tests, not live-model or production acceptance.'}
    except Exception as exc:
        report={'status':'FAIL','error_type':type(exc).__name__,'provider_call_made':False,
                'detail':'Installed modules could not complete the contract checks. No exception text or secrets are printed.',
                'completed_checks':{k:'PASS' if v else 'FAIL' for k,v in results.items()}}
    print(json.dumps(report,indent=2));return 0 if report['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
