#!/usr/bin/env python3
"""Show safe live-provider configuration. No network request or DB query."""
from __future__ import annotations
import json
import re
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT / 'services' / 'api'))
sys.path.insert(0,str(ROOT))  # Docker keeps the app package at /app/app.

def main() -> int:
    try:
        from app import config as C
        from app.provider import enabled
        try:
            from app.live_diagnostics import VERSION
        except ImportError:
            VERSION='not-installed'
        model=C.model_id()
        key=C.model_key()
        safe_model=model if isinstance(model,str) and re.fullmatch(r'[A-Za-z0-9._:-]{1,150}',model) and not model.startswith('sk-') and (not key or key not in model) else '[unset-or-redacted]'
        print(json.dumps({
            'diagnostics_version':VERSION,
            'live_mode_configured':bool(enabled()),
            'live_opt_in':C.LIVE_AI,
            'provider_mode':C.AI_PROVIDER_MODE if C.AI_PROVIDER_MODE in (*C.EXTERNAL_AI_MODES,'mock') else 'invalid',
            'synthetic_egress_approved':C.AI_APPROVED,
            'connect_retries':C.AI_CONNECT_RETRIES,
            'api_key_present':bool(key),
            'model':safe_model,
            'input_price_configured':C.INPUT_USD_PER_M>0,
            'output_price_configured':C.OUTPUT_USD_PER_M>0,
            'daily_requests':C.AI_DAILY_REQUESTS,
            'daily_budget_usd':C.AI_DAILY_USD,
            'max_output_tokens':C.AI_MAX_OUTPUT_TOKENS,
            'timeout_seconds':C.AI_TIMEOUT_SECONDS,
            'provider_call_made':False,
            'scope':'Configuration only; not key, model, billing, network or evidence-contract acceptance.'
        },indent=2))
        return 0 if enabled() else 2
    except Exception:
        print(json.dumps({'status':'CONFIGURATION_ERROR','provider_call_made':False,'detail':'Configuration could not load. Inspect the server configuration privately; no exception content is printed.'},indent=2))
        return 2
if __name__=='__main__':
    raise SystemExit(main())
