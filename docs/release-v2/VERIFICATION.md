# ActionLoop AI v2 — observed verification report

**Release:** 2.0.0-rc1 · **Status:** tested release candidate, not production certification.  
**Evidence date:** November 14, 2026 (America/New_York); test artifacts use November 15 UTC.  
**Basis:** the original delivered v1 ZIP, retained source specification, the upgraded repository, actual executed tests and the artifacts identified below.

## Executive result

The upgrade preserves the delivered application and baseline synthetic dataset, implements new live-provider, source, retrieval, trial, finance and deployment paths, and passes the executed local regression and workflow checks. It is a full source distribution with a compiled native-preview frontend, not a mockup or a patch that needs the old source folder to run.

Synthetic observations exercise actual persistence, calculations, approval services, versioned source publication and reconciliation. There is no purchased feature tier or activation key in this distribution. Authentication, privacy suppression, independent approval, provider spending controls and synthetic labeling remain functional safeguards. A synthetic fixture is not relabeled as genuine employer evidence.

**Not all deployment and organizational acceptance criteria are met.** Actual OpenAI behavior, an installed semantic model, PostgreSQL/pgvector, Docker, clean Windows/macOS, production frontend build, hosted HTTPS and native browser policy acceptance were not completed here. None is reported as passed. The report does not guarantee security, suitability, market demand or customer financial outcomes.

## Executed acceptance evidence

| Check | Observed result | Evidence / interpretation |
|---|---|---|
| Backend unit, integration, authorization and regression suite | **72 passed**, zero failures/errors | `artifacts/upgrade-tests.xml`; includes the original 33 tests and added upgrade tests. Final run: 16.33 seconds in the build environment. |
| Original React decision workflow | **13 checks passed** | `artifacts/browser-results.json`: actual compiled UI and actual backend over an isolated HTTP bridge, not native browser network enforcement. |
| New React workspaces | **8 checks passed** | `artifacts/platform-browser-results.json`: trial submission/review, finance reconciliation/review, source publication and responsive layouts. Three introductory checks overlap the original suite; do not advertise 21 distinct checks. |
| New source/trial/finance HTTP workflows | **6 checks passed** | `artifacts/platform-http-acceptance.json`: real HTTP to running API and source service; 60-row page, next revision, idempotency, separate review, cost reconciliation, retained dashboard availability. |
| Existing-database upgrade | **Passed** | `artifacts/v1-to-v2-migration.json`: actual v1-created SQLite database upgraded to v2; row hashes unchanged across 31 existing application tables, seven new tables added, repeat migration idempotent, no foreign-key violations. |
| Baseline source integrity | **Passed** | `artifacts/source-integrity.json`: all 15 original baseline CSV files and 30,505 rows retained, checksums reconciled. This means the dataset in the delivered v1 package, not the unavailable earlier project corpus. |
| Native recovery | **Passed** | `artifacts/native-recovery.json`: stopped-writer SQLite snapshot, checksum verification, isolated restore, 39 tables including migration metadata, zero foreign-key violations, restored sessions revoked. Sensitive backup is not distributed. |
| API target smoke | **Passed** | `artifacts/target-acceptance.json`: actual authentication, database connection, authorized dashboard and anonymous denial. It is not a full API security certification. |
| Native-preview TypeScript/JS build | **Passed** | `artifacts/frontend-build.txt`: existing offline builder using the installed TypeScript toolchain. This is not the new networked production dependency build. |
| OpenAPI generation | **Passed** | `docs/api/openapi.json`: 66 documented API paths generated from upgraded code. Endpoint count is not functional acceptance by itself. |
| Fresh extracted distribution | **Passed on Linux with preinstalled dependencies** | `artifacts/fresh-extracted-smoke.json`: new credentials, empty-database migration and seeding, actual HTTP login/dashboard and compiled landing page. No database or credentials copied from the development instance. Not a clean dependency-download or desktop-platform acceptance. |

The final backend suite additionally covers report-download scope revalidation and preservation of an existing real-data deployment mode on redeploy. The original UI/HTTP runs predate these final narrowly scoped fixes; their affected service logic is covered by the final backend run.

## What the new tests establish

**LLM contract:** a mocked Responses API result changes the visible answer; authorized fact placeholders resolve to backend values; unknown citations, unsupported numbers, HTML/URLs and specified unsupported causal wording are rejected; explicit provider failures and budgets are exercised. This does not measure a real model's hallucination rate, latency or reliability. Free-text qualitative claims still require scrutiny; schema validation is not a truth guarantee.

**Retrieval:** independent embedding/storage configuration and model fingerprints are tested, with mismatch refusal and authorization/lifecycle coverage. A lexical hashed-vector result is never labeled a semantic-quality pass. Actual model weights, semantic relevance benchmarks, PostgreSQL score parity, filtered HNSW recall and query plans remain target checks.

**Sources:** actual authenticated fictional source HTTP traffic passes through staged validation and explicit publication; retries, correction versions, checkpoints, stale-write protection and narrowed team scope are tested. The supplied HTTPS connector accepts the canonical aggregate contract. It is not an accepted Workday, Qualtrics, NICE, Genesys or other vendor connector.

**Trials:** known-benefit, null and harmful fixtures exercise a multi-team estimator, uncertainty, placebo and sensitivity outputs. Randomized follow-up and common-start difference-in-differences estimates are checked against numerical reference calculations. These balanced-panel estimators do not establish the validity of customer assignment, parallel-trends assumptions, causal identification or every possible trial design. Synthetic results always retain the organizational-attribution disclaimer.

**Finance:** decimal reconciliation to cents, distinct cash/cost/avoidance/capacity categories, duplicate prevention, source access and independent review are exercised. The fictional demonstration ledger reports $24,000 cash benefit and $6,700 intervention costs; its $17,300 net cash and approximately 258.21% scenario cash ROI are test arithmetic, not customer savings. $4,800 capacity value is excluded from cash ROI. These figures must not appear as proven commercial outcomes.

## Independent target gates not accepted

| Gate | Status and reason | Supplied path to evidence |
|---|---|---|
| Live external LLM | **Not run**: no user API key/model access; no billable provider call | Secure configuration wizard; `acceptance.py --gate live --allow-paid-live`; adversarial and evidence checks described in the runbook |
| Actual semantic embeddings | **Not run**: no model weights/dependency execution | Immutable-revision model installer, model fingerprint, reindex utility, separate semantic acceptance |
| PostgreSQL vector search | **Not run**: no PostgreSQL service/driver execution here | Actual storage-path assertions, score/relevance comparisons, query-plan and restore requirements |
| Docker orchestration | **Not run**: Docker CLI/daemon absent | Compose and HTTPS overlay; explicit initialize service; real report-worker test and recovery tools |
| Clean Windows and macOS | **Not run**: build host is Linux with preinstalled dependencies | Native launcher, upgrade importer and CI matrix; architecture-specific desktop acceptance required |
| Native browser policies | **Blocked**: Chromium navigation returned `ERR_BLOCKED_BY_ADMINISTRATOR` | `artifacts/native-browser-policy.json`; dedicated non-intercepted cookie/origin/session runner; this environmental block was not bypassed |
| Hosted HTTPS | **Not run**: no host/domain/TLS deployment available | Caddy edge configuration, secure-cookie configuration, trust-proxy settings and target runbook |
| Production frontend dependency build | **Not run**: network package installation unavailable | Pinned npm manifest and production builder/CI; clean dependency resolution, lockfile, licenses and vulnerability review remain release work |
| Real source systems | **Not run**: no vendor authorization, mapping or credentials | Operator-registered canonical HTTPS adapter and documented contract; accept each vendor mapping separately |
| Organizational causal effects / verified savings | **Not established by synthetic fixtures** | Protocol, real evidence and independent statistical/finance review remain necessary; the software does not silently upgrade these flags |

The target runner writes `passed`, `failed` or `blocked` rather than treating missing dependencies as successes. Its API/live/retrieval/container checks are smoke tests; the full acceptance runbook includes reliability, adversarial, recovery and quality criteria beyond one successful request.

## Environment and distribution boundaries

Executed on Linux x86_64 with Python 3.13.5, Node.js 22.16.0, SQLite and installed dependencies. Browser UI checks use the inherited offline native React runtime. The new production build is separately configured to replace that runtime with a stable npm dependency build; its clean build/typecheck/browser acceptance has not run. Package installation from a clean internet-connected machine has not been verified here.

The package includes no plaintext credentials, API keys, local database, private backup, model weights, virtual environment or node_modules. A local setup generates unique credentials and secrets. First installation needs dependency-download access. Live API use requires an account, supported model, current prices and configured spending limits. Semantic installation needs a model download. A hosted deployment requires a server, domain and valid TLS connectivity; no cloud resources were provisioned by this build.

Enterprise SSO, high availability, managed object-storage integration, formal load/service-level targets, external penetration testing and vendor-specific connectors are not represented as completed enterprise features. Existing annotation/gold-label requirements still apply; no independent human labels or organizational NLP metrics were invented.

The retained baseline documentation describes v1; current `docs/release-v2/` documents govern upgraded behavior. The supplied CI workflows define additional execution, not evidence that a remote CI run occurred.

## Release decision

**Suitable for:** local synthetic product evaluation and a controlled deployment attempt using the included runbook, with observed and pending gates visible.  
**Not accepted as:** a universally validated production deployment or proof of employer causal impact, cost savings, external-system compatibility or market demand.

Before a public customer pilot, run and review the target-specific acceptance, restore, credential/security and data-governance checks on the exact release and environment. There is no honest substitute for that execution in a downloadable ZIP.
