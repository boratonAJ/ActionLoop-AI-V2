"""Per-user live-attempt history, using the existing tenant-scoped audit store.

Only allowlisted, content-free diagnostics are retained. No prompts, provider
prose, credentials, evidence values or account-wide health claims belong here.
Reading status never contacts a provider or reserves a request budget.
"""
from __future__ import annotations
import uuid
from sqlalchemy import select
from . import config as C
from .models import Audit, Organization, now
from .provider import enabled, organization_enabled
from .live_diagnostics import ADVICE, FIELDS, STAGES, VERSION as DIAGNOSTICS_VERSION, safe_id
from .live_claim_policy import RULES, VERSION as CLAIM_POLICY_VERSION

VERSION = 'hybrid-assistant-1'
ACTIONS = {
    'success': 'agent_live_success', 'failed': 'agent_live_failed',
    'blocked': 'agent_live_blocked', 'skipped': 'agent_live_skipped',
}
LOCAL_ADVICE = {
    'LIVE_NOT_CONFIGURED': 'Live mode is not fully configured. The local calculated answer is available; no provider call was made.',
    'LIVE_ALLOWANCE_REACHED': 'A configured live-request or spending allowance was reached. The local calculated answer is available.',
    'LIVE_PAYLOAD_LIMIT': 'The minimized evidence payload exceeds the configured provider boundary. The local calculated answer is available.',
    'LIVE_NO_ELIGIBLE_EVIDENCE': 'No eligible calculated evidence is available for this question. No provider call was made.',
    'LIVE_PREFLIGHT_BLOCKED': 'Live eligibility checks did not pass. Review the server configuration and evidence classification; the local calculated answer is available.',
}


def safe_issue(raw: dict | None) -> dict:
    """Do not persist arbitrary error text, even if an upstream caller supplies it."""
    raw = raw if isinstance(raw, dict) else {}
    code = raw.get('code')
    if not isinstance(code, str) or code not in ADVICE.keys() | LOCAL_ADVICE.keys():
        code = 'LIVE_RESPONSE_INVALID'
    issue = {
        'code': code,
        'diagnostic_id': safe_id(raw.get('diagnostic_id'), 'live_') or 'live_' + uuid.uuid4().hex[:16],
        'operator_action': (LOCAL_ADVICE | ADVICE)[code],
    }
    for field, choices in {
        'stage': STAGES | {'preflight', 'eligibility'},
        'contract_field': FIELDS | {'unknown'},
        'contract_rule': RULES | {'unknown'},
        'provider_status': {'completed', 'incomplete', 'failed', 'cancelled', 'in_progress', 'queued'},
        'diagnostic_version': {'live-diagnostics-1', 'live-diagnostics-2', DIAGNOSTICS_VERSION},
        'evidence_contract_version': {'live-claims-2', 'live-claims-3', CLAIM_POLICY_VERSION},
    }.items():
        value = raw.get(field)
        if isinstance(value, str) and value in choices:
            issue[field] = value
    for field, prefix in [('provider_request_id', 'req_'), ('provider_response_id', 'resp_')]:
        value = safe_id(raw.get(field), prefix)
        if value:
            issue[field] = value
    for field, maximum in [('upstream_http_status', 599), ('input_tokens', 100_000_000),
                           ('output_tokens', 100_000_000), ('contract_passage_index', 7)]:
        value = raw.get(field)
        if type(value) is int and 0 <= value <= maximum:
            issue[field] = value
    # These details are fixed local prose; never use an upstream message.
    issue['message'] = (f"Live AI could not complete this request [{code}]. "
                        f"{issue['operator_action']} Reference: {issue['diagnostic_id']}. "
                        'No intervention was executed. The local analytical answer is retained.')
    return issue


def preflight_issue(status_code: int) -> dict:
    code = {409: 'LIVE_PREFLIGHT_BLOCKED', 413: 'LIVE_PAYLOAD_LIMIT',
            429: 'LIVE_ALLOWANCE_REACHED'}.get(status_code, 'LIVE_RESPONSE_INVALID')
    if status_code == 409 and not enabled():
        code = 'LIVE_NOT_CONFIGURED'
    return safe_issue({'code': code, 'stage': 'preflight'})


def record_attempt(db, user, state: str, *, issue=None, metadata=None) -> dict:
    if state not in ACTIONS:
        raise ValueError('Unsupported live-attempt state')
    when = now()
    details = {'version': VERSION, 'state': state, 'checked_at': when,
               'no_action_executed': True,
               'issue': safe_issue(issue) if issue is not None else None}
    if state == 'success':
        details['model_mode'] = C.AI_PROVIDER_MODE
        # Provider ID is useful for troubleshooting but does not contain answer text.
        rid = safe_id((metadata or {}).get('response_id'), 'resp_')
        if rid:
            details['provider_response_id'] = rid
    db.add(Audit(org_id=user.org_id, actor_id=user.id, action=ACTIONS[state], details=details,
                 created_at=when))
    # Durable before the client receives the response; shared across browser sessions.
    # The orchestrator committed calculations before calling the live path.
    db.commit()
    return details


def read_status(db, user) -> dict:
    base = select(Audit).where(Audit.org_id == user.org_id, Audit.actor_id == user.id,
                              Audit.action.in_(tuple(ACTIONS.values())))
    ordered = base.order_by(Audit.created_at.desc(), Audit.id.desc())

    def public(row):
        if row is None:
            return None
        raw = row.details or {}
        state = next((k for k, v in ACTIONS.items() if v == row.action), 'failed')
        result = {'id': row.id, 'state': state, 'checked_at': row.created_at,
                  'no_action_executed': True,
                  'issue': safe_issue(raw['issue']) if isinstance(raw.get('issue'), dict) else None}
        if raw.get('model_mode') in (*C.EXTERNAL_AI_MODES, 'mock'):
            result['model_mode'] = raw['model_mode']
        rid = safe_id(raw.get('provider_response_id'), 'resp_')
        if rid:
            result['provider_response_id'] = rid
        return result

    attempts = [public(r) for r in db.scalars(ordered.limit(20))]
    failure = db.scalar(ordered.where(Audit.action.in_([ACTIONS['failed'], ACTIONS['blocked']])).limit(1))
    success = db.scalar(ordered.where(Audit.action == ACTIONS['success']).limit(1))
    return {'version': VERSION, 'configured': organization_enabled(db.get(Organization, user.org_id)), 'model_mode': C.AI_PROVIDER_MODE,
            'last_attempt': attempts[0] if attempts else None,
            'last_failure': public(failure), 'last_success': public(success), 'attempts': attempts,
            'provider_call_made': False,
            'scope': 'Your account in this organization only. Historical results, not a live availability probe.',
            'retention': 'Content-free events use the existing audit store and its retention policy. Clearing conversation history does not delete audit events.'}
