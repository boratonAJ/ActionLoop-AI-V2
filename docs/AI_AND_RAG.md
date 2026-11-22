> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# AI, retrieval and dashboard contracts

## Default behavior is explicit

The default Ask ActionLoop assistant is a deterministic, bounded analytical orchestrator. It recognizes seven question families and calls authorized analytical services. It is not a general-purpose language model and will abstain on unsupported requests. Six logical responsibilities are recorded in the response trace: routing/context, metrics/performance, feedback, knowledge retrieval, intervention planning, and evaluation/explanation.

| Question family | Actual calculation/behavior |
|---|---|
| Team attention | Weighted deterioration/persistence/operational/dimension ranking, adjusted for response coverage |
| Dimension–turnover association | Eligible team-quarter Pearson/Spearman associations; optional lag and explicit limitations |
| Engagement/productivity mismatch | Comparable quarter-over-quarter changes, eligible team list and quadrant display |
| Employee concerns | Released simulated theme counts, prevalence and period-aware trends |
| Intervention recommendation | Editable mechanism, owner, cost categories and evaluation plan linked to calculated evidence |
| Intervention impact | Recorded intervention/evaluation data; observation versus incremental-estimate distinctions |
| Previous learning | Only reviewed lessons in the authorized scope; seeded reviews remain fictional |

Exact period tokens such as `2026-Q3` and known business-unit/department names can refine context. This is not unrestricted entity extraction, multilingual language understanding or a measured general-intent accuracy claim. Current-quarter values are never hardcoded from the reference screenshot. Retrospective proposal defaults are explicitly labeled and editable; they are not a claim that an intervention was implemented in the past.

## Validated response and frontend actions

The `AgentResponse` Pydantic contract contains intent, authorized context, a narrative object, evidence IDs, document citations, proposal, specialist trace, mode, latency and a visualization plan. Input schemas reject extra fields and cap lists/text. Team IDs are checked against server-side scope. The visualization plan uses approved chart/metric enums. Frontend charts are known components; executable JavaScript is never accepted from the agent.

The frontend's context revision prevents a slow response from overwriting more recent filter choices. It supports cancellation, reset and restoring the previous view. The returned plan can focus team diagnosis, association, theme or evaluation views. All seven families are exercised by the API suite; the browser journey exercises attention-driven chart changes and the approval loop.

## Optional OpenAI integration

No provider credentials are packaged. No external request was made during verification. Enable only with an approved fictional-data boundary, a selected model that supports the Responses structured-output contract, and the correct current model prices. Both consent flags are required, alongside a model, key and nonzero price configuration:

```dotenv
ENABLE_LIVE_AI=true
APPROVE_SYNTHETIC_EGRESS=true
OPENAI_API_KEY=<your-server-side-key>
OPENAI_MODEL=<approved-model-id>
AI_DAILY_REQUESTS=10
AI_DAILY_USD=1.00
AI_INPUT_USD_PER_MILLION=<current-input-price>
AI_OUTPUT_USD_PER_MILLION=<current-output-price>
```

Restart the API after configuration changes. The sidebar live toggle is disabled until configuration is valid. This configuration is permission for only the local demonstration flow; it does not authorize organizational data use.

The server sends an intent enum and small anonymous fictional aggregate cards. It does **not** send the original question, team names/identifiers, raw comments, private document bodies, credentials or database access. It calls the OpenAI Responses endpoint with `store=false`, strict JSON output, no model tools and a 500-token output cap. The output may select only existing card IDs and a predefined uncertainty statement. The trusted backend still owns calculations, narrative, charts and actions. Selection is exposed in the trace; this is a deliberately limited LLM integration, **not a full generative RAG conversation system**.

A persistent atomic daily reservation enforces request and estimated-cost caps. Reservations remain after failures. This is a conservative application limit, not a guarantee of the provider's final bill; configure provider-side limits too. Malformed output fails closed. Contract tests replace the HTTP transport and verify minimized input and invalid-output rejection; they are not evidence of live model quality, latency or pricing.

## Retrieval pipeline

TXT/Markdown, text-based PDF and DOCX can be parsed into draft documents. There are explicit file, expanded-archive, page and extracted-text limits. Scanned PDFs are not OCR'd. A separate authorized reviewer approves a document before it can be retrieved. The registry stores versions, parent links, reviewer, roles, teams, timestamps, expiry and source hash. Draft/rejected/archived/expired or unauthorized documents are excluded before ranking. Deletion removes chunks; version restoration only reactivates previously reviewed content.

Documents are chunked at approximately 1,100 characters with 120-character overlap. The native default uses BM25-style keyword relevance plus 384-dimensional normalized hashed lexical vectors and reciprocal-rank fusion. A hash vector is **not** a trained semantic embedding. SQLite compares stored numeric vectors; the PostgreSQL path uses a native `vector(384)` column and cosine distance. The migration includes an HNSW index, although this implementation's authorized candidate reranking is not a demonstrated large-corpus ANN benchmark.

Citations include source/chunk IDs, title, version, excerpt and hash. Retrieval content is displayed as untrusted source text. It is not executed and is not passed into the default model as instructions. A finite candidate limit is part of the local implementation; large-corpus search and retrieval-quality benchmarks remain acceptance work.

### Optional local semantic model

Install `services/api/requirements-semantic.txt` in the same runtime, separately obtain and approve a local sentence-transformer model with 384-dimensional output, and set:

```dotenv
EMBEDDING_PROVIDER=sentence-transformers
EMBEDDING_MODEL_PATH=<absolute-local-model-directory>
```

Runtime model downloading and remote custom code are disabled. The package contains no model weights. Back up, stop writers and reindex each tenant with the same runtime/environment:

```powershell
.venv\Scripts\python scripts/reindex_knowledge.py --organization org_demo --confirm
```

Do the same for `org_care` and `org_factory`. Reindex when changing models, even if output dimensions stay the same. Docker requires adding the optional requirements to the image and mounting the model directory; the default image does not contain the model. Semantic-model loading and PostgreSQL retrieval were not executed in this environment.

## Feedback model release boundary

The 4,689 comments are new fictional examples. Real reviewers must independently label them. Identity separation does not establish independence if one person uses both accounts. A third person adjudicates. Training requires at least 80 adjudicated examples, multiple classes and ten distinct text groups. TF-IDF is fitted on training only, with group-disjoint normalized-exact-text splits. Macro F1, class recall, class coverage and separate review govern release. These thresholds are demonstration settings, not validated organizational standards.

No labels, confusion matrix, accuracy score or model artifact is fabricated at startup. The workbench starts at `MODEL_UNAVAILABLE`. Theme aggregates used on the dashboard are simulated source data, not model predictions. Sentiment annotation exists; a released sentiment classifier, semantic paraphrase-leakage controls and a production inference/monitoring pipeline do not.
