# ActionLoop AI — Hybrid Assistant Upgrade Verification

Release: **hybrid-assistant-1**  
Verification date: **2026-11-16**  
Source basis: exact delivered v2 RC1 archive plus the CPU, container-identity, live-provider diagnostic and live-claim-contract patches.

## Implemented scope

The existing Ask ActionLoop orchestrator now preserves its deterministic local answer and evidence. A valid optional live answer is shown with that local reference. A controlled live-provider or evidence-contract failure returns the valid local answer with an explicit failed/blocked status; rejected wording is withheld. There is no automatic extra provider request. Unsupported/no-evidence live requests are skipped without an external call.

Safe per-user/per-organization attempt events are stored in the existing audit table. The status panel retrieves saved attempts on toggle, with the last failure retained after later success. This does not retrofit historical logs or claim external service health. Ordinary chat history and audit retention are separate.

The existing document viewer/retrieval path is reused. An additive context-specific learning panel supplies 15 terms, formulas, denominator/interpretation notes, approved document references and curated primary-source readings. The authenticated Markdown guide contains no private data and is generated from the same definition registry. No runtime web-search capability has been added.

No database migration, dependency upgrade, CPU/identity change, new data model, or replacement application is included.

## Executed results

| Check | Actual result | Scope |
|---|---|---|
| Backend suite | **218 passed in 45.19 seconds** | Actual FastAPI routes and persisted disposable SQLite; external providers mocked. |
| New hybrid backend tests | **35 added** | Included in the 218 total, not additional. |
| New UI/application checks | **10 passed** | Actual compiled React and actual loopback API, using explicitly isolated transport. |
| Existing connected user journey | **13 checks passed** | Same isolated transport; retains proposal, independent approval, execution, evaluation and reviewed learning. Some checks overlap with other suites. |
| Installed hybrid checker | **12 passed** | Runtime source checksums, routes, response schema, diagnostics, retained claim guard and UI markers; no provider/database call. |
| Existing wording checker | **11 passed** | Compatible live-claims-2 and live-diagnostics-2; no provider/database call. |
| Installer acceptance | **8 passed** | Real file operations against temporary baseline application copies. |
| TypeScript compilation / bundled frontend build | **Passed** | Installed TypeScript 5.8.3 and Node 22.16.0; not the separately pinned production npm dependency build. |
| Python compilation / diff whitespace checks | **Passed** | Changed runtime and checker sources. |
| Native browser navigation | **Blocked** | Chromium returned `net::ERR_BLOCKED_BY_ADMINISTRATOR`; native cookies/CORS/navigation are not established. |

These results are not 218 live-model trials and do not establish production readiness.

## Backend coverage

The new tests exercise retained local evidence on live success, causal-claim rejection, invented numbers, foreign fact references, provider authentication failure, timeout and method-only output rejection. They check that local chart/proposal contracts remain intact, method references are distinguished from calculated evidence, approved documents remain authorized, and private/rejected text is not retained in the status record.

Persistence checks include a new client session, clearing ordinary chat history, later success, bounded status listing, per-user and cross-tenant isolation, and retained historic errors. Status reads and local-only questions perform zero provider attempts. Revoked-document history is filtered, including withholding a successful stored live answer that contains a now-ineligible supporting document. Invalid period, authorization failures and outer rate limiting retain their ordinary failure behavior.

Fifteen existing test assertions were updated to the new **HTTP 200 + local answer + explicit non-success live_status** contract. They still assert rejection/error codes and no intervention creation. Lower-level schema, numeric-reference, unauthorized access and causal-language rejection checks were not disabled.

## UI test limitations

The browser suite renders the real compiled application and calls the real test backend, but its explicitly labeled isolated mode replaces browser fetch with an HTTP bridge. It therefore does not prove native cookie storage, CORS, TLS, navigation, or file-download policy. The guide control rendered and the authenticated download endpoint was tested; a native browser download was not validated here.

The fixture made exactly two mocked provider attempts: one rejected causal sentence and one valid response. Screenshots are from that synthetic mocked-provider session, not evidence of actual OpenAI availability or quality. The existing full workflow runner then completed its 13 checks in local mode.

## Installer coverage

Eight checks passed: nonmutating dry-run; installation of every payload file; preservation of configuration/Docker/data sentinel files; idempotent reapplication; byte-for-byte rollback; rejection of unrecognized source edits before writes; rejection of a damaged payload before writes; and synchronization of the previously observed old-diagnostics/new-claims combination.

The installer uses only the Python standard library. It verifies payload checksums, creates backups, and writes the matched frontend and backend together. It does not modify `.env`, Dockerfiles, Compose, dependency lists, credentials, models or databases. New code is loaded only after rebuilding/recreating API **and web**.

## Not executed here

No paid/live OpenAI request, Docker build, PostgreSQL audit-persistence execution, clean Mac/Windows setup, production dependency build, hosted HTTPS deployment, native browser policy acceptance or finance/causal organizational validation was performed. SQLite persistence tests do not establish PostgreSQL acceptance. The target deployment must run the supplied offline checker and user workflow.

The previous CPU-only/runtime-identity fixes are preserved, not newly revalidated. This feature also does not remediate any previously reported dependency-security or production-readiness gaps.

## Important behavior and research limits

A successful live interpretation and the local reference use the same evidence; they are not independent corroboration. The model receives bounded method references, not authority to invent URLs or calculate unsupported numerical claims. Public readings explain methods, not organizational effects. Existing lexical wording validation remains a limited guard rather than a comprehensive causal-validity or truth test.

A provider response may still be rejected. This upgrade makes that rejection understandable and preserves the useful local answer, rather than removing the check or presenting a failure as a live success. External requests can incur charges even when the response fails local validation. Opening the checkbox/status panel and downloading the reading guide do not call OpenAI.

Existing events such as `live_f85a60475a22498c` cannot be reconstructed from a pasted message. New saved status starts with attempts made after installation.

## Included raw evidence

See `docs/testing/hybrid-assistant/` in the payload for backend output, UI results, original workflow output, installer results and offline-check reports. The `screenshots/` directory at package root contains synthetic test-session screenshots labeled as such.
