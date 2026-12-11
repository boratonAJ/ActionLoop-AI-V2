> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Functional coverage and acceptance map

Status is about the implemented path, not an assertion that the entire supplied enterprise specification is complete. “Local verified” means the referenced automated checks exercised that capability in the native SQLite build. “Implemented, limited” identifies working behavior whose breadth or acceptance is narrower. “Supplied, unexecuted” means source/configuration exists but the dependency path was not run. See `VALIDATION.md` for exact counts and the browser transport limitation.

| Requirement area | Implementation | Status / evidence boundary |
|---|---|---|
| Preserve and consolidate previous repositories | Integration inventory/mapping guide | Not verified: old repositories absent |
| Product identity and landing page | Branded landing, header, footer, tagline and login | Browser rendering verified |
| Unified source/startup | One API, schema, frontend, native launcher and Compose | Native running app verified; clean-PC install outstanding |
| Multi-tenant and team authorization | Every principal scoped by tenant/team on backend | Local negative/positive permission tests |
| Executive dashboard | Eleven defined KPIs, comparisons, portfolio, coverage | Local calculations and rendering verified |
| Executive → unit → department → team | Shared filters and team diagnostics | Browser attention focus verified; full combinatorial filter coverage not claimed |
| Metric definitions and comparability | Registry, weights, denominators, periods, instruments | Formula and incompatible-instrument tests |
| Realistic synthetic dataset | Reproducible linked generator, controlled scenarios | All generated source counts and file checksums verified |
| Historical project dataset | No original files available | Not included; no 100% legacy coverage claim |
| Data-quality handling | Null preservation, row validation, suppression, lineage | Local import and calculation tests |
| CSV/XLSX ingest | Canonical contract, row-level report, atomic publish | Local integration tests |
| HRIS/survey/REST connectors | No live connector | Not implemented |
| Document parsing and registry | TXT/MD/PDF/DOCX parsing, draft/review/version/restore/delete | Core lifecycle tested; not every parser failure mode exhaustively tested |
| RAG authorization and citations | ACL before lexical hybrid retrieval, stable citations | Local lifecycle/authorization/adversarial tests |
| Semantic embeddings and pgvector | Optional local 384-d model; PostgreSQL vector migration/query | Supplied, unexecuted |
| Six specialist responsibilities | Modular deterministic orchestration trace | Seven intent paths verified; not six autonomous LLM agents |
| AI-controlled charts | Typed registry, shared context, authorized focus, reset | Browser attention and stale-context checks |
| Open-ended conversational generation | Not the default mode | Not implemented as unrestricted LLM chat |
| External OpenAI path | Strict evidence-ID selection, minimization, budgets | Fake-transport contract tests; no live call |
| Question A: team attention | Composite ranking and cited observations | API + browser verified |
| Question B: dimension/turnover links | Pearson/Spearman and ranked dimensions | API verified |
| Question C: engagement/productivity mismatch | Comparable changes and quadrant | API verified; general navigation rendered |
| Question D: employee concerns | Suppressed synthetic aggregate theme prevalence | API verified; not empirical NLP findings |
| Question E: intervention recommendation | Evidence-linked editable proposal | API + browser verified |
| Question F: intervention effects | Prespecified outcomes/evaluation records | API + browser verified; no causal validation |
| Question G: reviewed learning | Reviewed lessons only, evaluation provenance | API + browser verified |
| NLP annotation and evaluation | Independent submissions, third adjudication, grouped split and release gates | Workflow controls tested; no real gold-label/model performance evidence |
| Broad NLP model deployment/sentiment | No released inference service/sentiment model | Not implemented |
| Statistical workbench | Correlations, lag 0–4, team/quarter fixed effects | Calculation tests; no broad causal-inference claim |
| Hierarchical/mixed models and forecasts | Not implemented | No cosmetic or invented forecasts |
| Recommendation/execution | Costs, owner, dates, tasks, progress, fidelity, confirmation | Local complete lifecycle tested |
| Independent approvals | State/version checks and separation of proposer/reviewer | API + browser verified |
| Evaluation designs | Pre/post, DID, matched controls, interrupted time series | DID lifecycle tested; other designs require broader numerical acceptance |
| ROI | Seven cost components, defined benefit units, assumption scenarios | Formula/rejection tests; not attributable savings |
| Organizational learning | Evaluation-linked lessons, separate review, governed retrieval | API + browser verified |
| Privacy and responsible AI | Aggregate-only assistant, fixed-cell suppression, no employee scoring | Boundary tests; no formal privacy certification |
| Authentication and sessions | Argon2, short-lived JWT, rotating refresh families | Local tests; native-browser cookie acceptance outstanding |
| Audit/export | Tenant-scoped events, JSON/CSV exports | Local tests; audit is not externally immutable |
| Async jobs/artifacts | Local and Celery adapters, idempotent report records | Local path tested; distributed failures unverified |
| Backup and restore | SQLite archive, integrity/FK/hash/count checks, session revocation | Local recovery test passed; PostgreSQL restore not run |
| Accessibility/responsiveness | Labels, focus handling, keyboard affordances, data tables | Browser tablet/mobile overflow checked; no complete WCAG audit |
| Enterprise SSO/encryption/monitoring | Acceptance checklist and deployment boundary | Not implemented or certified |
| Test/documentation package | Source tests, screenshots, OpenAPI, operations/security/data docs | Included; exact evidence listed in validation report |

The policy is to leave unsupported features unavailable or explicitly limited rather than substitute fabricated metrics, disconnected mock screens, hidden permissive bypasses or false acceptance flags.
