> **Retained v1 reference.** This file describes the original delivered release. For upgraded behavior, installation and acceptance, use `release-v2/` and the root `START_HERE.md`. Its historical test counts and limitations are not the current release status.

# Verification report — ActionLoop AI local demonstration

**Build date:** 14 November 2026. **Disposition:** native synthetic-demonstration path verified within the boundaries below; not a certified production release or verified migration of the prior application.

## Executed results

| Check | Result | Evidence |
|---|---|---|
| API/domain/security/recovery suite | **33 passed**, 0 failures, 0 errors, 0 skipped | `artifacts/pytest.xml`, `pytest-output.txt` |
| Strict TypeScript compilation and static bundle build | **Passed** | `artifacts/frontend-build.txt` |
| Actual compiled React browser journey | **13 checks passed**, no captured browser exceptions | `artifacts/browser-results.json`, screenshots |
| Fresh SQLite/Alembic baseline migration | **Passed** | `artifacts/native-smoke.json`, `migration-output.json` |
| Repeated migration and seed | **Passed**; source counts unchanged | same |
| Database integrity/foreign keys | **Passed**, zero foreign-key violations | same; backup test |
| HTTP application/asset/API delivery | **6 routes returned 200** with correct content types | `artifacts/native-smoke.json` |
| Bundled CSV source reconciliation | **15 files, 30,505 rows**, all SHA-256 values/counts matched | `artifacts/data-integrity.json` |
| Native backup and isolated restore | **Passed** within API/recovery suite; table counts, file hashes, foreign keys and session revocation checked | `test_recovery_provider.py` |
| Optional provider output contract | **Passed with fake in-process HTTP transport**; no external call | same |

The API suite ran in 14.05 seconds on this build environment. That is a test-suite duration, not an application latency or performance service-level claim. Fresh migration/seed/idempotence checks took 7.98 seconds in the existing dependency environment; this excludes first-time installation/downloads.

## Browser journey actually exercised

1. Branded landing page renders.
2. Authenticated dashboard and persistent assistant render.
3. All seven workspaces navigate without React exceptions or API alerts.
4. Natural-language attention question filters the dashboard and opens team diagnosis.
5. Source evidence opens from the assistant citation.
6. Stale assistant output cannot overwrite newer user filters.
7. Editable evidence-linked proposal persists as an unapproved draft.
8. Backend rejects proposer self-review through the browser.
9. A separate authorized account reviews and approves the same versioned proposal.
10. Task confirmation, fidelity check-in and completion evidence are recorded before evaluation.
11. Evaluation uses persisted baseline/follow-up data and discloses attribution limits.
12. A separate reviewer approves the evaluation-linked lesson for governed reuse.
13. Tablet and mobile layouts have no document-level horizontal overflow.

### Browser evidence boundary

The sandbox's managed Chromium policy blocked native URL navigation. The test did not alter or bypass that policy. It mounted the **actual compiled React application and local CSS/runtime** in an isolated rendering context, with a Python HTTP bridge to the **actual running FastAPI server/database**. The UI, charts, forms, authorization errors and persisted transitions are real; the transport is test infrastructure.

This verifies rendering and connected UI/API workflows but **does not verify** native browser navigation, cookie storage, SameSite/CORS enforcement, CSP module-loading behavior or service composition through Nginx. Direct HTTP delivery of the compiled assets was tested separately. The supplied browser script supports ordinary navigation on the user's PC; rerun it without `--isolated-transport`. Screenshots reflect a disposable installation after test-created workflow records and may therefore differ from pristine fixture portfolio counts.

## API coverage

Tests exercise persisted fixture counts; security headers; missing/forged tokens; cookie-auth origin defenses; login rate limiting; refresh rotation/reuse; tenant and team restrictions; exact weighted KPI denominators; suppression before rollups; calendar comparisons; incompatible instruments; all seven bounded assistant intents/citations; injection and unsupported-request abstention; disabled live calls; strict chart schemas; lagged associations; fixed-effects intervals; document draft/approval/ACL/version/restore/delete; the full intervention-to-reviewed-lesson lifecycle; ROI units/costs; every-row ingestion accounting/atomic publication; XLSX formula rejection; upload size/contract rejection; genuine annotation separation; scoped audited exports; idempotent local report jobs; missing-original-source disclosures; source checksums; SQLite recovery; and malformed provider outputs.

These are functional/regression assertions, not comprehensive penetration testing, proof of privacy against every adversary, statistical validation of intervention effectiveness, or a full model-quality benchmark.

## Not executed or not accepted

The build did not execute Docker/Compose, PostgreSQL/pgvector, Redis, Celery worker/scheduler, Nginx, optional sentence-transformers, real OpenAI calls, a clean Windows/macOS dependency install, CI on a hosted runner, public TLS deployment, enterprise SSO/MFA, organization-specific source connectors or a PostgreSQL restore. No external request budget was spent.

No independently reviewed gold labels were supplied or fabricated. There are no accepted organizational NLP performance metrics, causal impact claims, verified savings, sponsor approvals or production-security acceptance. The previous repository and original historical data were absent, so old-feature preservation and full historical-row coverage cannot be verified.

## Reproduce and inspect

Run the commands in `OPERATIONS.md` using a disposable synthetic installation. The raw test files and generated OpenAPI schema are included. `runtime-versions.json` records the tested Python/library versions; the React runtime's vendored origin and exact version are documented in operations and its MIT notices. Do not infer a current vulnerability audit from dependency pinning.
