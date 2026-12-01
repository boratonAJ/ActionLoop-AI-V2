"""Content-free failure diagnostics for the existing live explanation path.

Do not log exception strings, provider messages, prompts, answers or keys.
Only allowlisted categories and narrowly validated provider identifiers leave
this module. No additional API calls or retries are made by diagnostics.
"""
from __future__ import annotations
import json
import logging
import re
import uuid
from typing import Any
import httpx
from pydantic import ValidationError
from . import config as C
from .live_claim_policy import ClaimLanguageError, PASSAGE_FIELDS, RULES, VERSION as CLAIM_POLICY_VERSION

VERSION = "live-diagnostics-3"
LOGGER = logging.getLogger("actionloop.live_provider")

# Values are deliberately developer-authored, not upstream error prose.
ADVICE = {
    "OPENAI_AUTHENTICATION_FAILED": "Check the server-side API key and its project permissions, then restart the API.",
    "OPENAI_ACCESS_DENIED": "Check API project permissions, model access and applicable access restrictions.",
    "OPENAI_MODEL_OR_ENDPOINT_NOT_FOUND": "Check the exact model ID and access for the API-key project.",
    "OPENAI_QUOTA_OR_BILLING": "Check API billing, credits and project or organization limits before retrying.",
    "OPENAI_RATE_LIMIT": "Follow the provider rate-limit guidance; do not repeatedly retry immediately.",
    "OPENAI_LIMIT_REACHED": "Check the provider error code and API project limits before retrying.",
    "OPENAI_SCHEMA_REJECTED": "Review the outgoing Structured Outputs schema against this model's supported schema subset.",
    "OPENAI_BAD_REQUEST": "Check model and request-parameter compatibility; this is not proof of a bad API key.",
    "OPENAI_SERVICE_ERROR": "The provider returned a server error; check service availability before a bounded retry.",
    "OPENAI_HTTP_ERROR": "Check the logged upstream HTTP status and safe error category.",
    "OPENAI_TIMEOUT": "Check connectivity and the configured request timeout before retrying.",
    "OPENAI_CONNECTION_ERROR": "Check outbound HTTPS, DNS, proxy and certificate configuration; keep certificate verification enabled.",
    "OPENAI_OUTPUT_LIMIT": "The response hit its output-token cap. Review AI_MAX_OUTPUT_TOKENS and the spending allowance before another request.",
    "OPENAI_INCOMPLETE_RESPONSE": "The provider did not complete its answer. Review the safe incomplete-reason field.",
    "OPENAI_REFUSAL": "The provider declined this response. Do not bypass the refusal or treat it as a completed answer.",
    "OPENAI_RESPONSE_TOO_LARGE": "The provider response exceeded the application's size limit.",
    "OPENAI_RESPONSE_JSON_INVALID": "The provider HTTP body was not valid JSON.",
    "OPENAI_RESPONSE_SHAPE_INVALID": "The provider response envelope did not match the expected structure.",
    "OPENAI_EMPTY_OUTPUT": "The completed provider response contained no usable text output.",
    "OPENAI_OUTPUT_JSON_INVALID": "The returned text was not valid JSON for the evidence contract.",
    "OPENAI_USAGE_INVALID": "The provider returned invalid usage accounting metadata.",
    "EVIDENCE_SCHEMA_INVALID": "The returned answer failed local field, length, or structure validation.",
    "EVIDENCE_SOURCE_REFERENCE_INVALID": "The model returned an unknown or duplicate evidence reference.",
    "EVIDENCE_FACT_REFERENCE_INVALID": "The model used a fact identifier that was unavailable or not declared for its passage.",
    "EVIDENCE_UNVERIFIED_TEXT": "The model inserted a number, markup or link outside a server-verified fact token.",
    "EVIDENCE_CAUSAL_CLAIM_REJECTED": "The wording rule rejected a causal or certainty expression outside server-authored facts. Inspect the safe contract field/rule; use observational wording or a supplied limitation, not an unsupported claim.",
    "EVIDENCE_UNAPPROVED_FRAMING": "The model returned wording outside the server-approved answer contract.",
    "EVIDENCE_FACT_TOKEN_INVALID": "The model returned a malformed fact placeholder.",
    "EVIDENCE_CALCULATED_EVIDENCE_MISSING": "The live answer selected only method references or documents, without any calculated evidence.",
    "EVIDENCE_UNCITED_FACT": "A passage referenced a fact without selecting its supporting evidence.",
    "LIVE_RESPONSE_INVALID": "The live answer could not be safely processed. Inspect the content-free server diagnostic.",
}
VALUE_CODES = {
    "Oversized response": "OPENAI_RESPONSE_TOO_LARGE",
    "Incomplete provider response": "OPENAI_INCOMPLETE_RESPONSE",
    "Invalid provider envelope": "OPENAI_RESPONSE_SHAPE_INVALID",
    "Provider refused response": "OPENAI_REFUSAL",
    "No provider output text": "OPENAI_EMPTY_OUTPUT",
    "Invalid provider output structure": "OPENAI_RESPONSE_SHAPE_INVALID",
    "Invalid usage": "OPENAI_USAGE_INVALID",
    "Unknown or duplicate evidence reference": "EVIDENCE_SOURCE_REFERENCE_INVALID",
    "Invalid fact references": "EVIDENCE_FACT_REFERENCE_INVALID",
    "Unverified numbers, markup or links": "EVIDENCE_UNVERIFIED_TEXT",
    "Unsupported definitive claim": "EVIDENCE_CAUSAL_CLAIM_REJECTED",
    "Unapproved answer framing": "EVIDENCE_UNAPPROVED_FRAMING",
    "Unsupported response encoding": "OPENAI_RESPONSE_SHAPE_INVALID",
    "Malformed fact token": "EVIDENCE_FACT_TOKEN_INVALID",
    "Uncited fact": "EVIDENCE_UNCITED_FACT",
    "No calculated evidence selected": "EVIDENCE_CALCULATED_EVIDENCE_MISSING",
}
QUOTA_CODES = {
    "insufficient_quota", "credit_balance_exhausted", "billing_not_active",
    "project_spend_limit_exceeded", "organization_spend_limit_exceeded",
    "organization_usage_limit_exceeded", "usage_limit_exceeded",
    "billing_hard_limit_reached", "billing_not_active_error",
}
ERROR_CODES = QUOTA_CODES | {
    "invalid_api_key", "model_not_found", "invalid_json_schema", "invalid_request_error",
    "rate_limit_exceeded", "slow_down", "unsupported_parameter", "unsupported_value",
    "missing_required_parameter", "server_error", "context_length_exceeded", "permission_denied",
}
ERROR_TYPES = {"invalid_request_error", "authentication_error", "permission_error", "insufficient_quota", "rate_limit_error", "server_error"}
STAGES = {"request", "response_json", "response_envelope", "output_json", "evidence_contract", "usage"}
FIELDS = {"summary", "observations", "possible_explanations", "uncertainties", "recommended_next_steps", "selected_evidence_ids", "text", "fact_ids"}
VALIDATION_TYPES = {"missing", "extra_forbidden", "too_short", "too_long", "string_too_short", "string_too_long", "string_type", "list_type", "model_type", "dict_type", "value_error"}


def safe_id(value: Any, prefix: str) -> str | None:
    key = C.model_key()
    if isinstance(value, str) and (not key or key not in value) and re.fullmatch(re.escape(prefix) + r"[A-Za-z0-9_-]{1,120}", value):
        return value
    return None


def _safe_provider_error(response: httpx.Response | None) -> dict:
    if response is None or response.status_code < 400:
        return {}
    try:
        if len(response.content) > 2_000_000:
            return {}
        body = response.json()
        err = body.get("error", {}) if isinstance(body, dict) else {}
        return err if isinstance(err, dict) else {}
    except (ValueError, TypeError, RecursionError, httpx.HTTPError):
        return {}


def classify_failure(exc: Exception, *, stage: str, response: httpx.Response | None = None,
                     raw: Any = None) -> dict:
    """Return a safe report; never include str(exc), upstream prose or payloads."""
    info = {"diagnostic_id": "live_" + uuid.uuid4().hex[:16], "diagnostic_version": VERSION,
            "stage": stage if stage in STAGES else "unknown"}
    if response is None and isinstance(exc, httpx.HTTPStatusError):
        response = exc.response
    http_status = response.status_code if response is not None else None
    if isinstance(http_status, int):
        info["upstream_http_status"] = http_status
    if response is not None:
        rid = safe_id(response.headers.get("x-request-id"), "req_")
        if rid:
            info["provider_request_id"] = rid
    err = _safe_provider_error(response)
    ec, et, ep = err.get("code"), err.get("type"), err.get("param")
    # Upstream fields are untrusted: accept known strings only.
    ec = ec if isinstance(ec, str) and ec in ERROR_CODES else None
    et = et if isinstance(et, str) and et in ERROR_TYPES else None
    if ec:
        info["provider_error_code"] = ec
    if et:
        info["provider_error_type"] = et
    if isinstance(ep, str) and (ep == "text.format.schema" or ep.startswith("text.format.schema.")):
        ep = "text.format.schema"
    if isinstance(ep, str) and ep in {"model", "text.format", "text.format.schema", "max_output_tokens", "reasoning.effort", "service_tier"}:
        info["provider_error_param"] = ep
    else:
        ep = None

    code = "LIVE_RESPONSE_INVALID"
    if isinstance(exc, httpx.TimeoutException):
        code = "OPENAI_TIMEOUT"
    elif isinstance(exc, httpx.HTTPStatusError):
        if http_status == 401:
            code = "OPENAI_AUTHENTICATION_FAILED"
        elif http_status == 403:
            code = "OPENAI_ACCESS_DENIED"
        elif http_status == 404:
            code = "OPENAI_MODEL_OR_ENDPOINT_NOT_FOUND"
        elif http_status == 429:
            if ec in QUOTA_CODES or et == "insufficient_quota":
                code = "OPENAI_QUOTA_OR_BILLING"
            elif ec in {"rate_limit_exceeded", "slow_down"} or et == "rate_limit_error":
                code = "OPENAI_RATE_LIMIT"
            else:
                code = "OPENAI_LIMIT_REACHED"
        elif http_status == 400:
            code = "OPENAI_SCHEMA_REJECTED" if ec == "invalid_json_schema" or ep == "text.format.schema" else "OPENAI_BAD_REQUEST"
        elif http_status is not None and http_status >= 500:
            code = "OPENAI_SERVICE_ERROR"
        else:
            code = "OPENAI_HTTP_ERROR"
    elif isinstance(exc, httpx.RequestError):
        code = "OPENAI_CONNECTION_ERROR"
    elif isinstance(exc, ValidationError):
        code = "EVIDENCE_SCHEMA_INVALID"
        errors = []
        for item in exc.errors(include_input=False, include_context=False, include_url=False)[:8]:
            loc = [x if isinstance(x, int) and not isinstance(x, bool) and 0 <= x <= 1000
                   else x if isinstance(x, str) and x in FIELDS else "field" for x in item.get("loc", ())]
            kind = item.get("type")
            errors.append({"field": loc, "type": kind if kind in VALIDATION_TYPES else "validation_error"})
        info["validation_errors"] = errors
    elif isinstance(exc, json.JSONDecodeError):
        code = "OPENAI_RESPONSE_JSON_INVALID" if stage == "response_json" else "OPENAI_OUTPUT_JSON_INVALID"
    elif isinstance(exc, ClaimLanguageError):
        code = "EVIDENCE_CAUSAL_CLAIM_REJECTED"
        info["evidence_contract_version"] = CLAIM_POLICY_VERSION
        info["contract_field"] = exc.field if isinstance(exc.field,str) and exc.field in PASSAGE_FIELDS else "unknown"
        info["contract_rule"] = exc.rule if isinstance(exc.rule,str) and exc.rule in RULES else "unknown"
        if type(exc.index) is int and 0 <= exc.index < 8:
            info["contract_passage_index"] = exc.index
    elif isinstance(exc, (ValueError, TypeError, KeyError)):
        code = VALUE_CODES.get(str(exc), "LIVE_RESPONSE_INVALID")

    if isinstance(raw, dict):
        response_id = safe_id(raw.get("id"), "resp_")
        if response_id:
            info["provider_response_id"] = response_id
        status = raw.get("status")
        if isinstance(status, str) and status in {"completed", "incomplete", "failed", "cancelled", "in_progress", "queued"}:
            info["provider_status"] = status
        details = raw.get("incomplete_details")
        reason = details.get("reason") if isinstance(details, dict) else None
        if isinstance(reason, str) and reason in {"max_output_tokens", "content_filter"}:
            info["incomplete_reason"] = reason
        if status == "incomplete":
            code = "OPENAI_OUTPUT_LIMIT" if reason == "max_output_tokens" else "OPENAI_INCOMPLETE_RESPONSE"
        usage = raw.get("usage")
        if isinstance(usage, dict):
            for field in ("input_tokens", "output_tokens"):
                val = usage.get(field)
                if isinstance(val, int) and not isinstance(val, bool) and 0 <= val <= 100_000_000:
                    info[field] = val
    info["code"] = code
    info["operator_action"] = ADVICE[code]
    return info


def log_failure(exc: Exception, **kwargs) -> dict:
    info = classify_failure(exc, **kwargs)
    LOGGER.warning("actionloop_live_failure %s", json.dumps(info, sort_keys=True))
    return info


def user_message(info: dict) -> str:
    return (f"Live AI could not complete this request [{info['code']}]. "
            f"{info['operator_action']} Reference: {info['diagnostic_id']}. "
            "No intervention was executed. Local analytics remains available.")


from fastapi import HTTPException


class LiveRequestFailure(HTTPException):
    """An HTTP-compatible failure with structured, content-free diagnostics."""
    def __init__(self, info: dict):
        self.live_issue = info
        super().__init__(status_code=502, detail=user_message(info))
