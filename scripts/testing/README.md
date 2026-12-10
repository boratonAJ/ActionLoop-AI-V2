# ActionLoop AI 2.2.0 verification

This directory contains repeatable, isolated acceptance harnesses for the
compiled application and its actual API. The current growth release reruns the
established reporting and lifecycle journeys and adds growth measurement,
protocol, implementation, evaluation and learning coverage.

## Current 2.2.0 verification results

These are the recorded results for the current release. Counts describe separate
test layers and must not be added together as if they were independent business
outcomes.

| Layer | Current result | Recorded evidence |
|---|---|---|
| API and script regression suite | **484 passed: 475 API tests and 9 script tests**; zero failures, errors or skips | [JUnit results](../../docs/testing/growth-release/api-and-script-results.xml) |
| Growth functional DOM/API | **12 workflows passed**, using **358 actual API calls** through the private TestClient bridge | [Growth DOM results](../../docs/testing/growth-release/dom/growth-dom-results.json) |
| Management reporting functional DOM/API | **12 workflows passed** | [Reporting DOM results](../../docs/testing/growth-release/reporting-dom/reporting-dom-results.json) |
| Established lifecycle/onboarding functional DOM/API | **12 workflows passed** | [Lifecycle DOM results](../../docs/testing/growth-release/lifecycle-dom/final-release-dom-results.json) |
| Assistant trust benchmark | **95 of 95 scenarios completed successfully**; all recorded intent, clarification, numerical, scope, source and unsupported-claim checks passed; no paid requests | [Assistant benchmark](../../docs/testing/growth-release/assistant-benchmark.json) |
| Actual loopback HTTP | **10 checks passed**, including source correction, session handling, independent trial/finance review and API restart | [HTTP results](../../docs/testing/growth-release/http/final-release-http-results.json) |
| Fresh source-archive native launcher | **7 checks passed**, including clean stop and restart with preserved data and configuration | [Native-launcher results](../../docs/testing/growth-release/native-launcher-results.json) |
| Native Chromium journey | **Blocked; not executed** | [Browser blocker and cleanup record](../../docs/testing/growth-release/browser/growth-browser-results.json) |

The current native-browser blocker is an installed `/usr/bin/chromium` launcher
whose `/usr/lib/chromium/chromium` executable is missing. Normal Playwright
installation was also blocked by the environment gateway. Browser preparation
and cleanup completed, but no native-browser check or screenshot is claimed as
passed. Functional DOM results are separate evidence, not a substitute for
native rendering or browser-policy checks.

The native-launcher check explicitly reused the installed Python environment
through a symlink inside a disposable extraction and passed `--skip-install`.
It is **not a first-time network dependency-installation test**. Windows,
Docker/PostgreSQL deployment, a real Redis/Celery worker stack, production load
and recovery, live external AI, and live SMTP/SendGrid/SES delivery were not
executed by this acceptance set. Synthetic calculation and workflow tests do
not demonstrate employee growth, causal organizational impact or realized
savings.

### API/script suite and assistant benchmark

With the core and test requirements installed in the selected environment, run
from the release root:

```bash
.venv/bin/python -m pytest services/api/tests scripts/tests -q \
  --junitxml=docs/testing/growth-release/api-and-script-results.xml

.venv/bin/python scripts/evaluate_assistant.py \
  --output docs/testing/growth-release/assistant-benchmark.json
```

The benchmark uses a fresh fictional database, real in-process FastAPI handling
and controlled HTTPX model-response fixtures. Its 95 scenarios cover routing,
ambiguity, follow-ups, numerical and source fidelity, scope changes, permission
boundaries, missing data, prompt injection, retrieval, unsupported claims and
provider failure. It does not make paid model calls.

## Growth functional DOM acceptance

`growth_dom_verify.cjs` mounts the shipped compiled React interface in jsdom and
drives its controls against the real FastAPI application through the isolated
private bridge. Its current 12 checks include:

- Rendering all eight established workspaces and the added Growth experience.
- Native units, valid counts, source lineage and saved measurement evidence.
- Exact selected measure, waves and chart-team binding in assistant questions
  and follow-up questions.
- Versioned items/composites, independent definition review and self-review
  rejection.
- Dated waves, real multipart CSV staging, JSON validation, protected-cell
  previews and independently published XLSX corrections.
- The complete growth protocol, native practical target, assignment, power and
  coverage limitations, decision rubric and separate approval.
- Corroborated application records with meaningful denominators and sources.
- Multi-team estimation from released registered measurements, native effects,
  team-level uncertainty or explicit withholding, and source provenance.
- Standard direct-growth intervention evaluation, inconclusive follow-up and
  independently approved measurement-gap learning with a next action.
- Preservation of the five established intervention outcomes and the editor's
  ability to copy an approved growth protocol into a valid draft.

Run after installing the jsdom test dependency and ensuring that the compiled
frontend reflects the current source:

```bash
ACTIONLOOP_TEST_PYTHON="$PWD/.venv/bin/python" \
ACTIONLOOP_TEST_OUTPUT="$PWD/docs/testing/growth-release/dom" \
node scripts/testing/growth_dom_verify.cjs
```

The latest recorded run made 358 actual API calls. That number records the
integration work performed by this journey; it is not a count of independent
test cases or real employee interactions. Retained HTML snapshots are
functional DOM records, not native-browser screenshots or layout acceptance.

## Native growth browser journey

`growth_browser_verify.py` is the separate Playwright journey for a capable host.
It starts actual loopback Uvicorn, uses native navigation, fetch and cookies,
drives the compiled Growth and established workspaces, and includes a narrow
viewport check. It creates a disposable fictional database and generated
accounts. API fixture preparation is identified separately from checks driven
through the visible UI; sign-in forms are excluded from screenshots.

On a host with an installed executable Chromium binary, run:

```bash
.venv/bin/python scripts/testing/growth_browser_verify.py \
  --api-python "$PWD/.venv/bin/python" \
  --chromium /path/to/chromium \
  --output docs/testing/growth-release/browser
```

Replace `/path/to/chromium` with the actual executable, not a wrapper pointing
to a missing binary. The recorded run for this release remains **blocked**, as
described above. This command documents how to close that verification gap; it
is not a claim that native-browser acceptance succeeded here.

## Fresh source-archive native launcher

`growth_archive_verify.py` creates a new source ZIP, checks its CRC and every
extracted file's SHA-256, and excludes installation credentials, private
configuration, databases, caches, dependency directories and optional local
model weights. The extracted source receives only a temporary symlink to the
explicitly selected installed `.venv`.

The check invokes the shipped `scripts/run_local.py --skip-install
--no-simulator` on an unused loopback port. It verifies 2.2.0 health, generated
unique credentials, exact compiled assets, the 60-team bootstrap, growth
definitions and waves, creation and independent publication of a new native
measure, precise assistant/frozen-evidence values, and independent management
report approval without email delivery. It then stops cleanly and restarts the
same extracted installation through the shipped launcher.

The recorded restart preserves credentials, configuration, the newly published
measure and lineage, frozen evidence, the approved report, and all **1,344
original observations and 13,440 dimensions** with identical complete-row
hashes. The database remains at the single shipped migration head with a valid
SQLite integrity check and no foreign-key violations. Both launcher shutdowns
returned exit code zero. Working private configuration remains unchanged and
the disposable installation and generated credentials are removed.

Run from the release root with an existing installed environment:

```bash
.venv/bin/python scripts/testing/growth_archive_verify.py \
  --venv "$PWD/.venv" \
  --output docs/testing/growth-release/native-launcher-results.json
```

This script exercises POSIX process groups and a reused dependency environment.
It does not install dependencies over the network, test Windows, start a source
simulator, invoke external AI or send live email.

## Preserved lifecycle and loopback HTTP acceptance

The established `final_release_dom_verify.cjs` runs the actual
compiled React interface through login, all eight workspaces, assistant layout
controls, evidence and approved guidance, verified insights, intervention
proposal, independent approval, task completion, progress and concurrent-event
recording, evaluation, reviewed learning, final disposition, dataset onboarding,
independent publication, historical-data preservation and stale-answer rejection.
It uses the same private API bridge and synthetic isolation as the reporting
harness below. Multipart uploads are encoded only within that private pipe.

After installing the test dependency and building the frontend, run:

```bash
ACTIONLOOP_TEST_PYTHON="$PWD/.venv/bin/python" \
ACTIONLOOP_TEST_OUTPUT="$PWD/docs/testing/growth-release/lifecycle-dom" \
node scripts/testing/final_release_dom_verify.cjs
```

`final_release_http_verify.py` starts real Uvicorn and synthetic-source processes
on dynamically allocated loopback ports. It creates a temporary database, runs
the shipped migrations, verifies compiled-asset delivery and HTTP session
rotation, exercises source correction, independent trial/finance review, and
restarts the API to check persistence. All processes and temporary data are
removed after the check. Run it using the API environment:

```bash
.venv/bin/python scripts/testing/final_release_http_verify.py \
  --output docs/testing/growth-release/http
```

Both harnesses are repeatable and create fresh fictional accounts. They do not
use installation credentials or contact an external AI or mail provider.
HTTP assertions verify server behavior; jsdom assertions verify functional
React interactions. Neither establishes native-browser layout, browser cookie
policy, CORS/CSP enforcement, or real organizational outcomes. Use the native
Playwright journey on a host with an available Chromium binary for those browser
checks.

## Reporting acceptance

This harness mounts the actual compiled React application in jsdom and drives
its controls against the real FastAPI application through an in-process
`TestClient` and private JSON pipes. It needs no listening server or browser.

It verifies 12 workflows: authenticated navigation and scoped metrics; provider
configuration display; report creation; versioned editing with an unchanged
evidence snapshot; the source-evidence drawer; independent approval; confirmed
queueing and simulated worker delivery; schedule creation, pause/resume and
draft-only preparation; authenticated report links; explicit acknowledgment with
unchanged action/outcome counts; the audit timeline; and assistant accountability
answers that open Reporting.

## Prerequisites

- Node.js 20 or newer.
- The application's Python environment with
  `services/api/requirements-core.txt` and
  `services/api/requirements-test.txt` installed. Set `ACTIONLOOP_TEST_PYTHON`
  to that interpreter when `python3` is not the correct one.
- Current compiled frontend assets in `apps/web/dist`. The release includes
  these assets. After changing frontend source, run
  `npm --prefix apps/web run build:production` using the installed web build
  dependencies.

From the repository root, install the isolated test dependency:

```bash
npm --prefix scripts/testing ci --ignore-scripts
```

Run using the default `python3` interpreter:

```bash
node scripts/testing/reporting_dom_verify.cjs
```

To select an existing API virtual environment and retain the result in a chosen
directory, use:

```bash
ACTIONLOOP_TEST_PYTHON="$PWD/.venv/bin/python" \
ACTIONLOOP_TEST_OUTPUT="$PWD/docs/testing/growth-release/reporting-dom" \
node scripts/testing/reporting_dom_verify.cjs
```

The Python path is configurable; use your installation's actual environment.
For a future Windows DOM run, set the same environment variables before invoking
Node using the Python interpreter's Windows path. That is configuration
guidance, not a Windows acceptance result. The scripts derive the repository
location from their own directory, so the test does not depend on the shell's
working directory.

## Isolation and output

The Python bridge creates a new temporary SQLite database, applies the shipped
migrations, and generates fresh fictional accounts on every run. It disables
installation dotenv loading, removes inherited database/credential-file and
email settings, disables live AI and live mail, and explicitly requires console
delivery before processing a worker tick. The existing application database and
credentials are never used. No service is deployed and no real email is sent.

Credentials are kept in the private test process/pipe; they are never written to
the output or repository. The temporary database is removed when the bridge
closes normally. The reporting runner writes `reporting-dom-results.json` to
`ACTIONLOOP_TEST_OUTPUT`, or to a newly created system temporary results directory
when that variable is omitted, and prints that result path. A passing run exits
with code 0; a failed assertion exits with a nonzero code. The Growth and
lifecycle runners also retain labelled HTML DOM snapshots in their chosen
result directories; these are not browser-rendered screenshots.

Do not execute `reporting_test_bridge.py` by itself: its stdout is an internal
protocol for the runner and carries the generated login credentials privately.

## Scope of the evidence

A pass is **functional DOM and API integration evidence**. It is not evidence of
native browser rendering, responsive CSS, browser cookies, CORS, CSP, external
provider delivery, or real organizational impact. Continue to use the existing
Playwright browser scripts on a host that permits a native browser for those
separate checks. This harness makes no screenshots or browser-layout claims.

## Historical evidence

Earlier milestone evidence remains under `docs/testing/final-release`,
`docs/testing/management-reporting`, `docs/testing/hybrid-assistant` and the other
existing milestone directories. Those records describe their own earlier
source and environment checkpoints. In particular, earlier native installation
or browser records do not establish first-time installation or native-browser
acceptance for 2.2.0. Use `docs/testing/growth-release` and the current results
table above when reporting this release's executed checks and limitations.
