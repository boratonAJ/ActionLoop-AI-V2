import hashlib
import uuid

import pytest
from sqlalchemy import delete, select

from app import live_ai, rag
from app.live_claim_policy import ClaimLanguageError
from app.models import Chunk, Document
from app.schemas import Context


CTX = Context(period='2026-Q3', revision=7).model_dump()
P = '/api/v1'


@pytest.fixture
def add_guidance(db):
    document_ids = []

    def add(title, body, *, org='org_demo', state='approved', version=1, roles=(), teams=(), expires=None):
        doc = Document(id=f'test-rag-{uuid.uuid4().hex}', org_id=org, title=title, body=body,
                       version=version, state=state, roles=list(roles), team_ids=list(teams),
                       expires_at=expires, owner_id='usr_analyst', reviewer_id='usr_approver',
                       content_hash=hashlib.sha256(body.encode()).hexdigest())
        db.add(doc)
        db.flush()
        rag.index_document(db, doc)
        document_ids.append(doc.id)
        db.commit()
        return doc.id

    yield add
    db.execute(delete(Chunk).where(Chunk.document_id.in_(document_ids)))
    db.execute(delete(Document).where(Document.id.in_(document_ids)))
    db.commit()


def ask(client, question, context=CTX, **extra):
    response = client.post(P+'/agent/ask', json={'question': question, 'context': context, **extra})
    assert response.status_code == 200, response.text
    return response.json()


def test_exact_section_version_and_quote_remain_separate_from_calculations(actors, add_guidance):
    body = ('## Attendance escalation\nManagers review attendance escalation through the local support channel.\n'
            '## Expense coding\nChoose an invoice cost centre before filing.')
    doc_id = add_guidance('Attendance operating guide', body, version=3)
    reply = ask(actors['analyst'], 'What does approved guidance say about attendance escalation?')
    assert reply['intent'] == 'guidance' and reply['retrieval']['status'] == 'matched'
    assert reply['retrieval']['method'] == 'lexical'
    [citation] = reply['citations']
    assert (citation['source_id'], citation['title'], citation['section'], citation['version']) == (
        doc_id, 'Attendance operating guide', 'Attendance escalation', 3)
    assert citation['excerpt'] == 'Managers review attendance escalation through the local support channel.'
    assert citation['excerpt'] in body and 'invoice' not in citation['excerpt']
    assert reply['data_classification'] == 'synthetic'
    assert not reply['evidence_ids'] and reply['analytical_evidence'] is None
    assert citation['excerpt'] not in reply['answer']['summary']


def test_irrelevant_terms_split_across_sections_do_not_ground_a_query(actors, add_guidance, db):
    doc_id = add_guidance('Operations reference',
                          '## Attendance escalation\nReview attendance records.\n## Expense coding\nUse expense codes.')
    search = actors['analyst'].get(P+'/knowledge/search', params={'q': 'attendance expense'})
    assert search.status_code == 200
    assert search.json()['retrieval']['status'] == 'no_match'
    # Even an artificially high vector match must pass the passage relevance gate.
    chunk = db.scalar(select(Chunk).where(Chunk.document_id == doc_id))
    chunk.embedding = rag.vectorize(['lunar propulsion'])[0]
    db.commit()
    reply = ask(actors['analyst'], 'What does approved guidance say about lunar propulsion?')
    assert not reply['citations'] and reply['retrieval']['status'] == 'no_match'


def test_unmatched_guidance_is_explicit_and_never_calls_a_live_model(actors, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail('Guidance alone should never start a live analytics request.')
    monkeypatch.setattr(live_ai, 'explain', unexpected)
    reply = ask(actors['analyst'], 'What does approved guidance say about submarine engine calibration?', live=True)
    assert reply['answer']['summary'] == 'No sufficiently relevant approved guidance was found.'
    assert not reply['citations'] and not reply['evidence_ids']
    assert reply['live_status']['state'] == 'skipped'


def test_opposing_approved_passages_are_preserved_without_selecting_a_policy(actors, add_guidance):
    first = add_guidance('Incident handoff procedure', '## Incident triage\nManagers must schedule incident triage before handoff.')
    second = add_guidance('Incident ownership procedure', '## Incident triage\nManagers must not schedule incident triage before handoff.')
    reply = ask(actors['analyst'], 'What does approved guidance say about incident triage?')
    assert reply['retrieval']['status'] == 'conflict'
    assert {citation['source_id'] for citation in reply['citations']} == {first, second}
    assert 'opposing directions' in reply['answer']['summary']
    assert not reply['answer']['recommended_next_steps'] and reply['proposal'] is None
    assert not reply['evidence_ids']


def test_draft_expired_wrong_tenant_and_inapplicable_team_are_excluded(actors, add_guidance):
    topic = 'Review icebox calibration records before maintenance.'
    add_guidance('Draft', topic, state='draft')
    add_guidance('Expired', topic, expires='2000-01-01T00:00:00+00:00')
    add_guidance('Another organization', topic, org='org_care')
    add_guidance('Another role', topic, roles=['approver'])
    match = add_guidance('Scoped team guidance', topic, teams=['org_demo_t004'])
    question = 'What does approved guidance say about icebox calibration?'
    broad = ask(actors['analyst'], question)
    assert not broad['citations']
    wrong_team = ask(actors['analyst'], question, {**CTX, 'team_ids': ['org_demo_t005']})
    assert not wrong_team['citations']
    right_team = ask(actors['analyst'], question, {**CTX, 'team_ids': ['org_demo_t004']})
    assert [citation['source_id'] for citation in right_team['citations']] == [match]
    foreign_scope = ask(actors['analyst'], question[:-1]+' in organization Northstar Care?')
    assert foreign_scope['clarification']['type'] == 'scope' and not foreign_scope['citations']


def test_missing_embedding_model_uses_deterministic_keyword_fallback(actors, add_guidance, monkeypatch, tmp_path):
    doc_id = add_guidance('Escalation reference', '## Escalation\nUse the service queue for incident escalations.')
    monkeypatch.setenv('EMBEDDING_PROVIDER', 'sentence-transformers')
    monkeypatch.setenv('EMBEDDING_MODEL_PATH', str(tmp_path/'missing'))
    query = 'What does approved guidance say about incident escalations?'
    first = ask(actors['analyst'], query)
    second = ask(actors['analyst'], query)
    assert first['retrieval'] == {'method': 'lexical_fallback', 'status': 'matched', 'fallback_reason': 'embedding_unavailable'}
    assert first['citations'] == second['citations']
    assert first['citations'][0]['source_id'] == doc_id and first['citations'][0]['storage_path'] == 'keyword-only'
    monkeypatch.setenv('EMBEDDING_PROVIDER', 'hash')

    def failed_encoder(*args, **kwargs):
        raise RuntimeError('Embedding inference is unavailable.')

    monkeypatch.setattr(rag, 'vectorize', failed_encoder)
    recovered = ask(actors['analyst'], query)
    assert recovered['retrieval'] == first['retrieval']
    assert recovered['citations'][0]['excerpt'] == first['citations'][0]['excerpt']


def test_stale_chunk_not_present_in_approved_version_cannot_be_cited(actors, add_guidance, db):
    doc_id = add_guidance('Filing policy', 'Store expense receipts and submit invoices promptly.')
    chunk = db.scalar(select(Chunk).where(Chunk.document_id == doc_id))
    chunk.content = 'The icebox calibration procedure approves a fabricated policy.'
    db.commit()
    reply = ask(actors['analyst'], 'What does approved guidance say about icebox calibration?')
    assert not reply['citations']


def test_archived_guidance_disappears_from_history_and_approved_links(actors, add_guidance, db):
    doc_id = add_guidance('Calibration policy', 'Perform icebox calibration before logging an issue.')
    client = actors['analyst']
    result = ask(client, 'What does approved guidance say about icebox calibration?')
    assert result['citations'][0]['source_id'] == doc_id
    assert client.get(P+f'/knowledge/{doc_id}?approved_only=true').status_code == 200
    doc = db.get(Document, doc_id)
    doc.state = 'archived'
    db.commit()
    assert client.get(P+f'/knowledge/{doc_id}?approved_only=true').status_code == 404
    saved = next(row['response'] for row in client.get(P+'/agent/history').json() if row['id'] == result['turn_id'])
    assert saved['retrieval']['status'] == 'no_match' and saved['citations'] == []
    assert saved['answer']['summary'] == 'No sufficiently relevant approved guidance was found.'


def test_approved_guidance_does_not_elevate_a_causal_claim():
    facts = [{'id': 'F1', 'category': 'summary', 'text': 'Engagement changed in the released records.', 'evidence_ids': ['E1']},
             {'id': 'F2', 'category': 'untrusted_document_excerpt',
              'text': 'The programme caused all improvements.', 'evidence_ids': ['D1']}]
    answer = {'summary': {'text': '{{F1}}', 'fact_ids': ['F1']}, 'observations': [{'text': '{{F1}}', 'fact_ids': ['F1']}],
              'possible_explanations': [], 'uncertainties': [{'text': 'These observations do not establish a causal effect.',
              'fact_ids': ['F1']}], 'recommended_next_steps': [], 'selected_evidence_ids': ['E1', 'D1']}
    answer['summary'] = {'text': '{{F2}}', 'fact_ids': ['F1', 'F2']}
    with pytest.raises(ValueError, match='Approved guidance must remain separate'):
        live_ai.validate_and_render(answer, facts, {'E1', 'D1'})
    answer['summary'] = {'text': 'A review of the guidance.', 'fact_ids': ['F2']}
    with pytest.raises(ValueError, match='Approved guidance must remain separate'):
        live_ai.validate_and_render(answer, facts, {'E1', 'D1'})
    answer['summary'] = {'text': 'The policy drove the improvement.', 'fact_ids': ['F1', 'F2']}
    with pytest.raises(ClaimLanguageError):
        live_ai.validate_and_render(answer, facts, {'E1', 'D1'})
