"""Optional billed external calls with minimized fictional evidence only.

The external model selects *existing* statement IDs; it cannot introduce an
unchecked numerical claim, chart instruction, SQL query or business action.
"""
from __future__ import annotations
import json, time
from datetime import datetime, timezone
import httpx
from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from . import config as C
from .db import SessionLocal
from .models import ProviderBudget


def enabled():
    return bool(C.LIVE_AI and C.OPENAI_KEY and C.OPENAI_MODEL and C.INPUT_USD_PER_M>0 and C.OUTPUT_USD_PER_M>0)

def reserve(input_bytes,output_cap):
    if not enabled(): raise HTTPException(409,'Live AI is disabled or lacks explicit consent, model, key, pricing and budget configuration.')
    if input_bytes>24000: raise HTTPException(413,'Minimized model payload exceeds the allowed size.')
    # Deliberately conservative reservation, not a provider billing guarantee.
    amount=((input_bytes+4000)*C.INPUT_USD_PER_M+output_cap*C.OUTPUT_USD_PER_M)/1e6
    day=datetime.now(timezone.utc).date().isoformat()
    with SessionLocal() as db:
        if not db.get(ProviderBudget,day):
            db.add(ProviderBudget(id=day,requests=0,reserved_usd=0,input_tokens=0,output_tokens=0))
            try: db.commit()
            except IntegrityError: db.rollback()
        result=db.execute(update(ProviderBudget).where(ProviderBudget.id==day,ProviderBudget.requests<C.AI_DAILY_REQUESTS,
            ProviderBudget.reserved_usd+amount<=C.AI_DAILY_USD).values(requests=ProviderBudget.requests+1,reserved_usd=ProviderBudget.reserved_usd+amount))
        if result.rowcount!=1:
            db.rollback();raise HTTPException(429,'External model request or estimated daily budget cap reached.')
        db.commit()
    return day,amount

def select_evidence(intent:str,cards:list[dict]):
    # Cards contain only approved numeric summaries, anonymous aliases and enums.
    payload=json.dumps({'intent':intent,'cards':cards},ensure_ascii=True)
    schema={'type':'object','properties':{
      'selected_ids':{'type':'array','items':{'type':'string','enum':[c['id'] for c in cards]},'minItems':1,'maxItems':min(4,len(cards))},
      'caution':{'type':'string','enum':['associations_not_causation','insufficient_comparison','synthetic_only']}},
      'required':['selected_ids','caution'],'additionalProperties':False}
    day,reservation=reserve(len(payload.encode()),500)
    start=time.perf_counter()
    request={'model':C.OPENAI_MODEL,'store':False,'max_output_tokens':500,
      'instructions':'Select the most useful evidence cards for the analytical intent. These are fictional, authorized aggregate observations. Do not infer causal effects. Return only the requested schema. No tools or business actions are available.',
      'input':payload,'text':{'format':{'type':'json_schema','name':'evidence_selection','strict':True,'schema':schema}}}
    try:
        with httpx.Client(timeout=30,follow_redirects=False) as client:
            response=client.post('https://api.openai.com/v1/responses',headers={'Authorization':f'Bearer {C.OPENAI_KEY}'},json=request)
            response.raise_for_status()
            if len(response.content)>1_000_000: raise ValueError('oversized response')
            raw=response.json()
        content=''.join(item.get('text','') for out in raw.get('output',[]) for item in out.get('content',[]) if item.get('type')=='output_text')
        parsed=json.loads(content)
        if not isinstance(parsed,dict) or set(parsed)!={'selected_ids','caution'}:raise ValueError('invalid response shape')
        selected=parsed.get('selected_ids',[])
        if not isinstance(selected,list) or not selected or len(selected)>4 or not set(selected).issubset({c['id'] for c in cards}): raise ValueError('invalid selection')
        if parsed.get('caution') not in ['associations_not_causation','insufficient_comparison','synthetic_only']: raise ValueError('invalid caution')
        usage=raw.get('usage',{});it=int(usage.get('input_tokens',0));ot=int(usage.get('output_tokens',0))
        with SessionLocal() as db:
            db.execute(update(ProviderBudget).where(ProviderBudget.id==day).values(input_tokens=ProviderBudget.input_tokens+it,output_tokens=ProviderBudget.output_tokens+ot));db.commit()
        return {'selected_ids':selected,'caution':parsed['caution'],'model':C.OPENAI_MODEL,'latency_ms':round((time.perf_counter()-start)*1000),
            'input_tokens':it,'output_tokens':ot,'estimated_usd':(it*C.INPUT_USD_PER_M+ot*C.OUTPUT_USD_PER_M)/1e6,
            'budget_reservation_usd':reservation,'egress':'anonymous fictional aggregate evidence only; no original question, comments, documents or database access'}
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        raise HTTPException(502,'The external model did not return a valid grounded response. No action was executed; the conservative budget reservation is retained.')
