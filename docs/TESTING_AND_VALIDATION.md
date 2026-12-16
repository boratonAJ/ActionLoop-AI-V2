# Testing and validation

Run tests from a disposable checkout or use dedicated synthetic accounts. End-to-end tests create and update demonstration records and may revoke sessions on their test accounts. Keep live AI off and use simulated email. First-time dependency installation and browser installation may need network access.

## Backend, scripts and web build

From the root in a Python 3.13 virtual environment:

```bash
python -m pip install -r services/api/requirements-core.txt -r services/api/requirements-test.txt
python -m pytest -q services/api/tests scripts/tests
```

From [apps/web](../apps/web/) with Node.js 22:

```bash
npm ci --ignore-scripts --no-audit --no-fund
node node_modules/esbuild/install.js
npm run typecheck
npm run build:production
```

## Native browser and API acceptance

Start a disposable local workspace using the [native launcher](../README.md#run-locally). For the browser suite install Firefox on Linux or Chromium on macOS and Windows through Playwright. Pass `--browser firefox` to the policy test on Linux, or run [the native CI harness](../scripts/ci_native.py) in a dedicated checkout with ports 8080 and 8090 available. That harness starts its own fixture.

```bash
python scripts/acceptance.py --gate api --base-url http://localhost:8080
python scripts/browser_test.py --base-url http://localhost:8080
python scripts/browser_test.py --platform-workspaces --base-url http://localhost:8080
python scripts/browser_policy_test.py --browser chromium --base-url http://localhost:8080
python scripts/platform_http_test.py --confirm-synthetic-writes
```

The standalone commands use the generated credentials for that installation. The [API acceptance and recovery guide](release-v2/DEPLOYMENT_AND_ACCEPTANCE.md) documents optional Docker, PostgreSQL, semantic retrieval, and provider checks.

## Data and benchmark

```bash
python scripts/maintenance.py verify-data
python scripts/evaluate_assistant.py --output artifacts/assistant-benchmark.json
```

The benchmark uses a temporary SQLite fixture and offline provider transport. The scenario manifest and independent reference calculations are stored with [the benchmark package](testing/phase-8/). Numeric evidence comes from assertions, structured reports, and exact commit references. Screenshots, the tour, and presentation slides are workflow illustrations.

See [the final report](../FINAL_SUBMISSION_REPORT.md) for the baseline and delivery rerun. [Historical verification](release-v2/VERIFICATION.md) covers an earlier snapshot. The [validation workflow](../.github/workflows/contracts.yml) keeps push, pull-request, and manual test triggers separate from cloud deployment.
