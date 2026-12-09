# Management reporting verification

Verified on **18 November 2026**, using the user's America/New_York date context. Machine-generated test timestamps may use UTC.

## Results

| Check | Result | Meaning |
| --- | --- | --- |
| Complete API/application regression suite | **337 passed; 0 failed** | Existing application behavior and new reporting/provider/accountability paths passed in an isolated environment |
| Management reporting cases | **40 passed** | Access, evidence, review lifecycle, concurrency, delivery queue, schedules, links and migration |
| Email provider/settings cases | **29 passed** | Local configuration, credential redaction, SendGrid/SES/SMTP adapter behavior and disabled-mode guard |
| Provider receipt cases | **21 passed** | Signed callback verification, event correlation/replay, recipient/message binding, SES queue processing and evidence semantics |
| Assistant accountability cases | **3 passed** | Scoped local answers, suppression, retained authorization, private-field exclusion and no reporting mutations |
| Existing application cases | **244 passed** | The remainder of the original API/application regression suite |
| TypeScript checking | **Passed** | Strict compilation of the existing and new frontend source |
| Production frontend build | **Passed** | Locally served React runtime and reporting assets rebuilt from pinned dependencies |
| Compiled UI + real API DOM integration | **12 checks passed** | Actual React controls used against FastAPI TestClient through local pipes |
| Synthetic source integrity | **Passed** | 15 CSV files, 30,505 rows and their SHA-256 manifest reconciled |
| OpenAPI documentation | **Regenerated** | 83 paths, including 15 distinct reporting paths with their HTTP operations |
| Deployment configuration syntax | **Passed** | Compose YAML parsed and AWS deployment shell syntax checked; services were not launched |

The complete Python suite ran in 67.87 seconds on Python 3.12. The single warning is an existing Starlette/AnyIO deprecation notice. See [pytest-results.xml](pytest-results.xml), [pytest-output.txt](pytest-output.txt) and [reporting-dom-results.json](reporting-dom-results.json) for machine-generated evidence.

## Database preservation

The migration regression builds a populated schema containing only the pre-reporting tables, stamps `0002_live_platform`, upgrades to `0003_management_reporting`, and repeats the upgrade. It compares row counts and content hashes for **all 38 existing domain tables**, including **1,344 observations and 44 interventions**. Those values remain unchanged, six reporting tables are added, and the database passes its foreign-key integrity check.

This is a reproducible isolated migration test. It does not claim to have migrated or inspected the user's running installation or an external production database.

## Behavior verified

The API tests cover authentication, tenant/team scope, complete recipient access, small-cell suppression, fixed snapshot parity with dashboard KPIs, and the actual comparison teams used by evaluations. Tests also verify independent approval, invalidated approval after an edit, stale-version conflicts, tampered-content rejection, stable idempotency after author changes, concurrent identical creation and single-worker delivery claims.

Delivery tests separate provider acceptance, authenticated delivery events, simulation, failure, unknown acceptance and manager acknowledgment. Definite retryable failures use bounded backoff. Unknown acceptance never triggers automatic retries or provider fallback. The worker rechecks current author/reviewer/recipient authority and exact reviewed addresses immediately before dispatch. Disabled mode blocks stored/manual provider overrides.

Scheduling tests verify draft-only preparation, occurrence deduplication, latest versus selected-quarter policies and eventual handling of overdue batches beyond ten tasks. Signed report links require an independently authenticated authorized recipient, and GET requests never acknowledge or approve reports. Repeated acknowledgment remains idempotent and does not change intervention, task or evaluation records.

## UI integration method

The UI check executed the **actual compiled production React application** in jsdom 26.1.0. A local pipe bridge forwarded requests to a real FastAPI TestClient backed by an isolated migrated and seeded database. Test accounts were generated for that isolated fixture; they are not distributed.

The 12 checks exercised login and scoped Reporting navigation; redacted provider status; report creation and editing; frozen source evidence inspection; an independent reviewer account; explicit coordinator queue confirmation and simulated worker delivery; schedule creation/pause/resume and draft-only generation; authenticated manager report-link handling; explicit acknowledgment; unchanged action/outcome counts; rendered delivery/audit evidence; and an assistant accountability question that opens Reporting.

The checks recorded **zero JavaScript/React errors and no server 5xx responses**. The existing assistant sidebar's initial range value was adjusted to a valid step so form validation no longer blocked the composer.

The portable harness is delivered under [`scripts/testing/`](../../../scripts/testing/README.md). It was rerun successfully from a different working directory. Install its pinned jsdom dependency with `npm --prefix scripts/testing ci --ignore-scripts`, then run `node scripts/testing/reporting_dom_verify.cjs` using a Python environment with the application's core requirements. `ACTIONLOOP_TEST_PYTHON` selects that interpreter and `ACTIONLOOP_TEST_OUTPUT` selects the sanitized result directory. The bridge creates and removes its own temporary database and never uses installation credentials.

## Practical limits

- **No real email was sent.** Provider tests use fake HTTP/SMTP/AWS clients, console mode and locally generated callback signatures. Application settings ship with live delivery disabled.
- **No native browser acceptance is claimed.** Chromium could not launch because the environment denied a required Unix socket. jsdom verifies controls and request behavior; it does not verify native rendering, responsive layout, cookies, CSP, CORS or email-client HTML rendering.
- **No external deployment was executed.** Docker, PostgreSQL/pgvector, Redis/Celery, cloud IAM, sender DNS and company SMTP were not exercised here. Compose syntax and shell checks are narrower than deployment acceptance.
- **No organizational outcome is certified.** The supplied dataset and workflows are fictional. A report or acknowledgment does not demonstrate execution, causation or savings. Standalone experiment and finance-review artifacts retain their separate workspaces and are not automatically attached to these reports.

Before an authorized live rollout, run the normal application/browser acceptance checks on the target host, configure the chosen provider, and validate one explicitly approved recipient and reviewed report. Follow [the upgrade guide](../../MANAGEMENT_REPORTING_UPGRADE.md) and [the email guide](../../EMAIL_CONFIGURATION.md).
