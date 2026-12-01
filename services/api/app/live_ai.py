"""Grounded live explanations over calculated evidence; no model SQL or writes.

Numeric facts are rendered on the server, never copied from model arithmetic.
Qualitative model language remains an interpretation, not a validated causal claim.
"""
from __future__ import annotations
import hashlib, json, re, time
import httpx
from fastapi import HTTPException
from pydantic import Field
from sqlalchemy import select
from . import config as C
from .models import Organization, Observation, Evidence
from .schemas import Strict
from .provider import add_usage, enabled, openai_request, organization_enabled, output_text, reserve, usage_counts
from .live_diagnostics import log_failure, safe_id, LiveRequestFailure
from .live_claim_policy import APPROVED_LIMITATIONS, VERSION as CLAIM_POLICY_VERSION, validate_claim_language
from .security import entity, scope, audit
from .learning_support import method_facts, VERSION as READING_VERSION

TOKEN = re.compile(r'\{\{(F\d+)\}\}')
FRAMING = ('Key finding:', 'What the evidence shows:', 'Check the following:', 'Review the evidence:',
           'The finding is', 'For interpretation, review the calculated evidence:', 'The calculated observation is')
LIMITATIONS = ('These observations describe an association.',
               'This does not establish a causal relationship.',
               'This is an observed relationship, not causal attribution.', *APPROVED_LIMITATIONS)


def fact_only_text(text):
    normalized = ' '.join(text.split())
    if normalized.removesuffix('.').casefold() in {item.removesuffix('.').casefold() for item in LIMITATIONS}:
        return True
    token = TOKEN.search(normalized)
    return bool(token and token.end() == len(normalized)
                and normalized[:token.start()].strip() in ('', *FRAMING))


class Passage(Strict):
    text: str = Field(min_length=3, max_length=1800)
    fact_ids: list[str] = Field(min_length=1, max_length=20)

class LiveAnswer(Strict):
    summary: Passage
    observations: list[Passage] = Field(min_length=1,max_length=8)
    possible_explanations: list[Passage] = Field(max_length=4)
    uncertainties: list[Passage] = Field(min_length=1,max_length=4)
    recommended_next_steps: list[Passage] = Field(max_length=4)
    selected_evidence_ids: list[str] = Field(min_length=1,max_length=20)


def authorize_egress(db, user, evidence_ids):
    org=db.get(Organization,user.org_id)
    if not org: raise HTTPException(403,'Organization unavailable.')
    evs=[entity(db,Evidence,e,user) for e in evidence_ids]
    if not evs: raise HTTPException(409,'No authorized calculated evidence is available.')
    if not organization_enabled(org):
        if org.synthetic or C.AI_PROVIDER_MODE == 'mock':
            raise HTTPException(409, 'The model is not enabled for this workspace.')
        raise HTTPException(403,'This real-data organization has no current model-specific aggregate-egress authorization.')
    if org.synthetic:
        teams={t for e in evs for t in e.team_ids}
        # A real connector cannot publish into a synthetic tenant. Imported files
        # are separately labeled, and must have synthetic lineage for egress.
        for o in db.scalars(select(Observation).where(Observation.org_id==org.id,Observation.team_id.in_(teams))):
            kind=o.context.get('data_classification')
            if kind not in (None,'synthetic') or ('imported' in o.context and kind is None):
                raise HTTPException(409,'Evidence contains unclassified or non-synthetic imported observations.')
    return org, evs


def facts_for(answer,evs):
    """Facts are indivisible server-authored statements with explicit source IDs."""
    result=[]
    for field in ('summary','observations','possible_explanations','uncertainties','recommended_next_steps'):
        lines=[answer[field]] if isinstance(answer[field],str) else answer[field]
        for line in lines:
            if line: result.append({'id':f'F{len(result)+1}','category':field,'text':line,'evidence_ids':[e.id for e in evs]})
    return result


def validate_and_render(value,facts,evidence_ids):
    parsed=LiveAnswer.model_validate(value)
    byid={f['id']:f for f in facts};known=set(byid)
    guidance_ids={f['id'] for f in facts if f.get('category')=='untrusted_document_excerpt'}
    if len(set(parsed.selected_evidence_ids))!=len(parsed.selected_evidence_ids) or not set(parsed.selected_evidence_ids).issubset(evidence_ids):
        raise ValueError('Unknown or duplicate evidence reference')
    findings = {key for key, fact in byid.items() if fact.get('category', 'observations') in ('summary', 'observations')}
    sources = {source for key in findings for source in byid[key]['evidence_ids']}
    if not sources.intersection(parsed.selected_evidence_ids):
        raise ValueError('No calculated evidence selected')
    def render(p, field, index=None):
        used=set(TOKEN.findall(p.text))
        refs=set(p.fact_ids)
        if not refs.issubset(known) or not used.issubset(refs):raise ValueError('Invalid fact references')
        if used & guidance_ids or refs.issubset(guidance_ids):
            raise ValueError('Approved guidance must remain separate from analytical findings')
        remaining=TOKEN.sub('',p.text)
        if re.search(r'\d|[<>]|https?://|www\.',remaining):raise ValueError('Unverified numbers, markup or links')
        validate_claim_language(p.text, field=field, index=index)
        if '{{' in remaining or '}}' in remaining:raise ValueError('Malformed fact token')
        if not fact_only_text(p.text) or (used and used != refs):
            raise ValueError('Unapproved answer framing')
        if field in ('summary', 'observations') and not used <= findings:
            raise ValueError('Unapproved answer framing')
        for f in refs:
            if not set(byid[f]['evidence_ids']).intersection(parsed.selected_evidence_ids):raise ValueError('Uncited fact')
        return TOKEN.sub(lambda m:byid[m.group(1)]['text'],p.text)
    output={'summary':render(parsed.summary,'summary')}
    for field in ('observations','possible_explanations','uncertainties','recommended_next_steps'):
        output[field]=[render(p,field,index) for index,p in enumerate(getattr(parsed,field))]
    if not any(findings.intersection(TOKEN.findall(passage.text)) for passage in parsed.observations):
        raise ValueError('No calculated evidence selected')
    # Always append the deterministic qualification, regardless of model wording.
    output['uncertainties'].append('Model-assisted wording is an interpretation of cited evidence. Authorization and numerical facts were validated by the server; causal validity was not established by this response.')
    return output,parsed.selected_evidence_ids


def offline_answer(facts):
    first = facts[0]
    return {
        'summary': {'text': 'Key finding: {{' + first['id'] + '}}', 'fact_ids': [first['id']]},
        'observations': [{'text': '{{' + f['id'] + '}}', 'fact_ids': [f['id']]}
                         for f in [fact for fact in facts if fact['category'] == 'observations'][:3] or [first]],
        'possible_explanations': [],
        'uncertainties': [{'text': 'This does not establish a causal relationship.', 'fact_ids': [first['id']]}],
        'recommended_next_steps': [],
        'selected_evidence_ids': first['evidence_ids'],
    }


def explain(db, user, intent, answer, evidence_ids):
    if not enabled():
        raise HTTPException(409, 'The optional model is not configured.')
    if intent == 'learning':
        raise HTTPException(409, 'Reviewed lesson text is handled locally.')
    org, evs = authorize_egress(db, user, evidence_ids)
    facts = facts_for(answer, evs)
    methods = method_facts(intent)
    for method in methods:
        facts.append({'id': f'F{len(facts)+1}', **method})
    source_ids = list(dict.fromkeys([e.id for e in evs] + [method['evidence_ids'][0] for method in methods]))
    source_aliases = {source: f'S{index}' for index, source in enumerate(source_ids, 1)}
    aliased_facts = [{**fact, 'evidence_ids': [source_aliases[key] for key in fact['evidence_ids']]} for fact in facts]
    allowed_ids = set(source_aliases.values())
    instructions = (
        'Select and order useful evidence for a manager. Each passage must contain exactly one supplied fact token '
        'such as {{F1}} and the corresponding fact_ids. You may prepend one of these exact phrases: '
        + '; '.join(FRAMING) + '. Otherwise use the fact token by itself. '
        'For a limitation, you may instead use this exact sentence: These observations do not establish a causal effect. '
        'Include selected_evidence_ids for the sources you use, including calculated evidence. '
        'Use a calculated finding in observations. Method categories are public definitions. No web search was performed. '
        'No tools or actions are available. Return the requested JSON.'
    )
    # The provider sees the shape of the analysis, with no user-authored text,
    # document excerpts, organizational labels, numeric values or internal IDs.
    catalog = [{key: fact[key] for key in ('id', 'category', 'evidence_ids')} for fact in aliased_facts]
    payload = json.dumps({'intent': intent, 'facts': catalog, 'available_evidence_ids': list(source_aliases.values())})
    schema = LiveAnswer.model_json_schema()
    passage = schema['$defs']['Passage']['properties']
    tokens = ['{{' + fact['id'] + '}}' for fact in catalog]
    passage['text']['enum'] = [*LIMITATIONS, *tokens, *(f'{phrase} {token}' for phrase in FRAMING for token in tokens)]
    passage['fact_ids']['items']['enum'] = [fact['id'] for fact in catalog]
    schema['properties']['selected_evidence_ids']['items']['enum'] = list(source_aliases.values())
    request = {'model': C.model_id(), 'store': False, 'max_output_tokens': C.AI_MAX_OUTPUT_TOKENS,
               'instructions': instructions, 'input': payload, 'text': {'format': {
                   'type': 'json_schema', 'name': 'actionloop_grounded_answer',
                   'strict': True, 'schema': schema}}}
    mock = C.AI_PROVIDER_MODE == 'mock'
    reservation = None
    if not mock:
        audit(db, user, 'provider_egress_authorized', details={
            'classification': 'synthetic' if org.synthetic else 'approved_real_aggregates',
            'evidence_count': len(evs), 'document_count': 0, 'no_original_question': True})
        db.commit()
        reservation = reserve(len(json.dumps(request).encode()), C.AI_MAX_OUTPUT_TOKENS, user.org_id)
    started = time.perf_counter()
    stage, response, raw = 'request', None, None
    try:
        it = ot = 0
        if mock:
            value = offline_answer(aliased_facts)
        else:
            response = openai_request(request)
            stage = 'response_json'
            raw = response.json()
            stage = 'response_envelope'
            text = output_text(raw)
            stage = 'usage'
            it, ot = usage_counts(raw, C.AI_MAX_OUTPUT_TOKENS)
            add_usage(reservation, it, ot)
            stage = 'output_json'
            value = json.loads(text)
        stage = 'evidence_contract'
        rendered, selected = validate_and_render(value, aliased_facts, allowed_ids)
        rendered['uncertainties'] = list(dict.fromkeys([*rendered['uncertainties'], *answer['uncertainties']]))
        sources = {alias: source for source, alias in source_aliases.items()}
        selected = [sources[alias] for alias in selected]
        if not set(selected).intersection(e.id for e in evs):
            raise ValueError('No calculated evidence selected')
        metadata = {
            'mode': 'mock_grounded_narrative' if mock else 'live_grounded_narrative',
            'model': 'offline-fixture' if mock else C.model_id(),
            'response_id': safe_id(raw.get('id'), 'resp_') if raw else None,
            'evidence_contract_version': CLAIM_POLICY_VERSION, 'reading_reference_version': READING_VERSION,
            'selected_evidence_ids': selected, 'latency_ms': round((time.perf_counter()-started)*1000, 2),
            'input_tokens': it, 'output_tokens': ot,
            'estimated_usd': (it*C.INPUT_USD_PER_M+ot*C.OUTPUT_USD_PER_M)/1e6 if reservation else 0,
            'budget_reservation_usd': reservation.amount if reservation else 0,
            'payload_sha256': hashlib.sha256(payload.encode()).hexdigest(),
            'egress': 'Offline model fixture' if mock else 'Opaque fact and source references and analytical intent',
            'claim_validation': 'The server renders approved wording with the referenced facts.',
        }
        return rendered, metadata
    except (httpx.HTTPError, ValueError, TypeError, KeyError, RecursionError) as exc:
        info = log_failure(exc, stage=stage, response=response, raw=raw)
        raise LiveRequestFailure(info) from None
