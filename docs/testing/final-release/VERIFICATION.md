# ActionLoop AI 2.1.0 — current verification

Date: December 2, 2026 (America/New_York). Verification used isolated fictional databases and newly generated test accounts. The original attachment and retrieved final ZIP were not edited. No live external AI request or email was sent.

## Executed checks

| Layer | Result | Evidence |
|---|---|---|
| Original final baseline | 337 backend tests passed; 12 reporting DOM/API checks passed | `baseline-pytest-output.txt`; original baseline evidence retained separately |
| Merged backend | **424 passed**, 0 failures, one existing Starlette/AnyIO deprecation | `pytest-results.xml`, `pytest-output.txt` |
| Deployment/native-import helpers | **9 passed**, including preservation of database, credentials, email configuration and refusal of initialized/linked targets | `script-tests.txt` |
| Test discovery from release root | **433 collected** (424 API + 9 helpers) | `test-discovery.txt` |
| Compiled React reporting + real API | **12 passed**, including exact saved snapshot and SHA-256 fingerprint | `reporting-dom-results.json` |
| Compiled React lifecycle/onboarding + real API | **12 passed**, 0 React exceptions | `lifecycle-onboarding-dom-results.json` |
| Actual HTTP services | **10 passed** against Uvicorn and source simulator; 60 source rows exercised | `http-results.json` |
| Fresh archive/native launcher | **5 passed**; fresh virtual environment, dependency install, migrations, seeded data and version 2.1.0 HTTP service | `native-launcher-results.json` |
| Assistant trust benchmark | **95/95 scenarios**, 112 requests, 0 paid requests | `assistant-benchmark.json` |
| Database branch migrations | Fresh install and both historical branches pass; repeating upgrade is unchanged | `migration-results.xml`, `exact-source-migrations.json` |
| API contract continuity | All **96** baseline operations preserved; **105** total | `api-compatibility.json` |
| TypeScript and frontend build | Strict typecheck and production build passed on final source | `frontend-merge-audit.json` |
| Targeted frontend rendering | Negative trial bounds, placebo effect/CI/p-value, baseline-slope diagnostics passed | `frontend-contract-checks.json` |

The final drawer repair was followed by a rebuilt frontend and a new 12-check reporting run with exact API-payload/fingerprint assertions. The full lifecycle run predates only that additive drawer repair and offline-runtime alignment; the separately verified final native installation serves the repaired compiled bundle. The backend's final run has no failed tests. The existing warning concerns a deprecated AnyIO alias used by Starlette's test client.

## What the complete workflow actually exercised

The compiled React tests drive the landing page, login, all eight workspaces, dashboard context, assistant resizing, evidence and approved guidance, verified insight creation, linked proposal creation, independent approval, launch, task confirmation, progress, concurrent-event recording, completion evidence, evaluation, independent lesson review and final disposition. The onboarding flow uses a real multipart upload, mapped fields, privacy declarations, validation, rejection of author self-publication, independent publication and both historical/new dashboard observations. The supplied sample's 2034-Q3 period is registered through the actual governance UI first.

The separate reporting run checks frozen report evidence, versioned edits, exact supporting snapshot/fingerprint, separate approval, explicit queueing, console delivery, draft-only schedule creation, report links, explicit acknowledgment, audit history and locally calculated accountability. Acknowledgment does not create a task completion or an outcome.

HTTP verification uses real local sockets, Uvicorn and the synthetic source process. It checks asset delivery, anonymous access denial, authentication, HttpOnly cookie issuance, refresh rotation, origin rejection at the server, source-page correction/idempotency, independently reviewed trials, finance reconciliation/no double counting, and an API restart that retains corrected records and reporting availability. These server checks do not certify browser-enforced cookie/CORS/CSP behavior.

## Existing-data preservation evidence

Databases created using the actual original reporting and competition source trees were upgraded with the merged code. The reporting source's 44 old domain tables and the competition source's 40 old domain tables retain every original column/row hash. Both finish with 46 domain tables and the single head `0005_unified_release`, clean foreign keys and an unchanged repeated upgrade. Original reporting fixtures include frozen approvals, queued/simulated deliveries, acknowledgment, schedule/run records and a genuinely approved intervention that launches after migration without invented new fields. Competition fixtures include verified insight and onboarding records.

This proves the exercised fixture migrations. It does not claim that a separately running private production database was inspected or migrated.

## Reproduce

From the release root, after installing the core and test requirements:

```sh
python -m pytest services/api/tests scripts/tests -q
python scripts/evaluate_assistant.py --output artifacts/assistant-benchmark.json
python scripts/testing/final_release_http_verify.py --output artifacts/final-http
python scripts/maintenance.py verify-data
python scripts/verify_release.py
```

Install UI test dependencies with `npm --prefix scripts/testing ci --ignore-scripts`. The `scripts/testing/README.md` gives both compiled-React harness commands and how to select the Python interpreter. Typecheck/build use `npm --prefix apps/web run typecheck` and `npm --prefix apps/web run build:production` after `npm --prefix apps/web ci --ignore-scripts --no-audit --no-fund`.

Run the release integrity check before changing source or building; regeneration legitimately changes content hashes. All test accounts/state live in disposable directories. Do not invoke the private reporting bridge as a user-facing command: it is a test-runner protocol.

## Environment limits

An executable native browser was unavailable. The normal Playwright browser installation was attempted and blocked by the permitted network gateway; no alternate route was used. Functional React checks therefore run in jsdom against the real FastAPI app. Native rendering, screenshots, responsive layout and browser policy acceptance remain unverified here. Supplied native browser scripts were statically aligned with the final modules and passed Python syntax checks; they still need actual execution on a browser-enabled host.

Docker was unavailable. PostgreSQL/pgvector, Redis/Celery, container networking, cloud deployment, production HTTPS, Windows/macOS first installation, semantic embedding inference and real OpenAI/Azure/SendGrid/SES/SMTP execution are not certified by these local tests. The provider tests use explicit mocks. Historical phase logs are retained as historical evidence, not substituted for current execution. The application remains a synthetic capstone demonstration, with no claim of organizational validation or attributable business impact.
