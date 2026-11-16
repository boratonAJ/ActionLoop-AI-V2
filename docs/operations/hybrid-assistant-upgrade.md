# ActionLoop AI — Hybrid Assistant Upgrade

Release: **hybrid-assistant-1**  
Basis: delivered v2 RC1 application plus the existing live-diagnostics and live-claim-contract corrections.  
This is an in-place feature upgrade, not a second application or a replacement database.

## What changes

The live checkbox now selects **live interpretation plus the existing local analysis**. It does not replace the numerical analysis with model calculations.

1. The backend calculates an authorized local answer and evidence once.
2. With live mode selected, it makes at most one provider attempt for that question, using the existing approved/minimized evidence path and budgets.
3. A valid live answer is shown alongside an expandable, initially open **Local analytical reference — same evidence** section.
4. A failed live response is withheld. The local answer, citations, proposal and dashboard instructions remain available, with an explicit failure notice. This is not presented as a successful live answer.
5. Safe diagnostic fields are saved in the existing audit store, scoped by organization and user. Opening or toggling the checkbox displays the saved status without making a paid request.
6. An answer-specific learning panel explains terms, denominators, units, calculations and interpretation limits. It links to existing approved documents and a curated source index. A complete Markdown reading companion is available offline.

The two explanations are based on the same evidence; they are **not independent corroboration**. The existing causal-wording, evidence-reference, numerical-token, authorization, privacy and human-approval checks remain in place. An unsupported causal sentence can still be rejected. This upgrade preserves the useful local answer instead of discarding it.

## Saved-error behavior

The panel shows the most recent attempt, the most recent accepted live answer, the most recent failure, and up to 20 recent live attempts. A later success does not silently erase an older error; it labels the error historical. Times are recorded on the server and displayed in the browser's locale.

Stored diagnostic fields include a fixed error code, a diagnostic reference, timestamp, safe field/rule location where available, provider request/response IDs where supplied, bounded token counts, and a fixed troubleshooting explanation. They do **not** include the user's question, raw rejected model text, API keys, authorization headers or employee data. Normal chat history continues to use its existing authorized storage separately.

Saved diagnostic events survive toggling and new login sessions because they are database records, not transient component state. The status endpoint reads only the requesting user's events in their current organization. Existing authorized audit administrators retain their existing audit access. Clearing conversation history does not delete audit events. Audit retention remains subject to the installation's existing audit retention/administration; the 20-item UI limit is not a deletion policy.

Only attempts made **after this upgrade** are captured by the new history feature. It cannot reconstruct a prior event such as `live_f85a60475a22498c` from a pasted error, and it does not import unassociated Docker log entries. Client connectivity failures that never reach the application, authentication failures before the agent runs, and outer request-rate rejections are not claimed as provider attempts.

## Reading and research support

**Calculated evidence:** the original authorized snapshots and dashboard calculations, with the original period, scope and source IDs.

**Approved knowledge:** the existing governed document registry and retrieval path, including document title/version and the existing viewer. The upgrade does not duplicate ingestion or create an unrestricted knowledge database.

**Method readings:** 15 curated terms covering engagement, participation, absenteeism, turnover, productivity, percentage-point change, attention scores, Pearson/Spearman association, theme prevalence, confidence intervals, difference-in-differences, observed versus attributable impact, ROI, and implementation fidelity. Definitions for application KPIs come directly from the existing metric registry. The guide explicitly notes where a registry denominator requires upstream verification rather than assuming the code verifies its meaning.

External references include SciPy's Pearson/Spearman documentation, the NIST statistical handbook, and Callaway/Sant'Anna's difference-in-differences guidance. URLs were checked on 2026-11-16. The model cannot invent a reading URL: links come from the server's curated registry and the frontend allows only the registered HTTPS hosts. Public definitions may be supplied to the live model as separately labeled method references, not as organization-specific evidence. A method-only answer without selected calculated evidence is rejected.

The application performs **no live web research** in this feature. The definitions and downloadable guide work without an internet connection. Opening external references requires internet access and is a normal browser navigation; no user question is inserted into their URLs. A reading explains a method; it does not validate the organization's data, prove causation or verify financial savings.

## Install on your Mac

### A. Stop edits to the files, but do not delete data

Use your existing `ActionLoop_AI` folder containing `docker-compose.yml`. The installer modifies code/assets only; application services do not need to be stopped until recreation. Avoid concurrent source edits/builds during installation.

Save `ActionLoop_AI_Hybrid_Assistant_Upgrade.zip` in Downloads. From your existing application folder:

```bash
PATCH_DIR="$(mktemp -d)"
unzip -q "$HOME/Downloads/ActionLoop_AI_Hybrid_Assistant_Upgrade.zip" -d "$PATCH_DIR"
python3 "$PATCH_DIR/install_hybrid_upgrade.py" --target "$PWD" --dry-run
python3 "$PATCH_DIR/install_hybrid_upgrade.py" --target "$PWD"
```

Keep `PATCH_DIR` or the extracted package for rollback. This installer needs only Python's standard library, not your application's virtual environment.

The installer validates package checksums, checks the target, detects unrecognized source edits, backs up replaced files under `.patch-backups/hybrid-<timestamp>/`, and installs the matching backend and compiled UI files together. If it reports unknown local edits, nothing is modified. Review those edits first; `--allow-local-changes` explicitly permits backup-and-overwrite after review. Do not merely edit a version label.

The installer does not change `.env`, API keys, passwords, Dockerfiles, Compose configuration, database files, data sources, model weights, CPU settings or container accounts. No database migration, reset or embedding reindex is required.

Do not unzip only one Python module into your application. This feature spans the API, orchestrator, diagnostics, UI and supporting modules. Do not reapply older live-diagnostics or claim-contract archives afterward; they would replace parts of this upgrade.

### B. Rebuild API AND web

With the existing database/Redis services running:

```bash
docker compose --env-file .env build api web
docker compose --env-file .env up -d --no-deps --force-recreate api web
```

Both images matter: the API serves new response fields and history routes; web serves the changed checkbox, history panel and explanation layout. The API image also retains compiled assets for the native serving path.

With your existing resource overlay, use these instead:

```bash
docker compose --env-file .env -f docker-compose.yml -f compose.resources.yml build api web
docker compose --env-file .env -f docker-compose.yml -f compose.resources.yml up -d --no-deps --force-recreate api web
```

This patch does not change worker/scheduler business behavior. Rebuilding their images is not required for the new interactive routes. At your next full coordinated deployment, rebuild the existing full stack normally so every service uses the same release source.

Do not run `docker compose down -v`; no volume deletion is involved. The CPU-only PyTorch and container-identity fixes are preserved because neither Dockerfile nor dependency files are replaced.

### C. Verify the installed files without a paid request

```bash
docker compose --env-file .env exec api python /app/scripts/check_hybrid_assistant.py
```

Expected version combination:

```json
{
  "status": "PASS",
  "versions": {
    "hybrid": "hybrid-assistant-1",
    "diagnostics": "live-diagnostics-2",
    "claims": "live-claims-2",
    "readings": "analytics-reading-1"
  },
  "provider_call_made": false,
  "database_query_made": false
}
```

The report also checks source-file checksums, registered endpoints, answer fields, rejection of an affirmative causal claim, safe error transport, curated references, and compiled frontend markers. It does not prove live provider success, PostgreSQL execution, native browser policy or production acceptance. Build tools can regenerate compiled JavaScript, so runtime source files are checksum-verified while compiled assets are checked for the required feature markers.

The earlier wording checker remains available:

```bash
docker compose --env-file .env exec api python /app/scripts/check_live_claim_contract.py
```

### D. Refresh and exercise the workflow

Reload the browser; use a hard reload if an older UI remains cached. Sign in, select the intended period and authorized team scope, and open Ask ActionLoop.

- Select **Use live evidence-grounded AI explanations**. Saved status opens. Merely selecting it makes no provider request.
- Ask **Which team needs attention this quarter, and why?** A submission in live mode can incur provider charges even if the answer later fails application validation.
- On success, inspect **Live interpretation** and **Local analytical reference — same evidence**. Compare the numerical statements to **Evidence 1**.
- On a failure, inspect the saved code/reference and confirm that the local answer and chart focus remain available. Turn the checkbox off/on; the saved failure should reappear without a retry.
- Expand **Terms, calculations & supporting readings**. Open a term, inspect its formula/denominator, open an approved document, and download the reading companion.
- Refresh or sign out/in. Saved error status should remain available for the same account. Sign in as a different account; the prior user's history must not appear.

A former error cannot be expected to appear before the first new attempt. The status panel distinguishes configured capability, past accepted results and current selection; it does not promise that an external service is currently available.

## Native local installation

Apply the same installer to the native application folder. Stop the running native server and relaunch with the existing launcher, for example:

```bash
python3.13 scripts/run_local.py
```

The compiled UI is supplied. No new Python or JavaScript dependency is introduced by this patch. Use your virtual environment's Python for checks:

```bash
.venv/bin/python scripts/check_hybrid_assistant.py
```

## Hosted installation

Apply the patch to the checked-out source for the release, then use the same production configuration that created your containers:

```bash
docker compose --env-file .env.production -f docker-compose.yml -f compose.production.yml build api web
docker compose --env-file .env.production -f docker-compose.yml -f compose.production.yml up -d --no-deps --force-recreate api web
```

Include `-f compose.resources.yml` when used by that deployment. Use a maintenance window. The existing production frontend build may rebuild its own runtime dependencies; this patch does not replace that dependency review or establish that target build as passed. Retain the original release's backup, security, TLS and rollback acceptance requirements.

## API contract for custom clients

`POST /api/v1/agent/ask` retains its existing `live` request flag and adds:

- `local_answer`: the deterministic analytical answer before provider wording.
- `live_status`: `off`, `success`, `failed`, `blocked` or `skipped`, plus a safe issue where applicable.
- `learning_support`: context-specific terms, reference metadata, approved document references and guide path.

A recoverable provider/contract failure now returns **HTTP 200 with a valid local analytical answer and an explicit non-success `live_status`**. Custom clients must not infer live success from HTTP 200 alone. Check `live_status.state == "success"` and `provider.mode == "live_grounded_narrative"`. A rejected provider answer is not returned, and `provider.mode` is `local_fallback` for controlled failures. The local chart and proposal contracts remain intact.

Authorization failures, invalid scope/period, unavailable local data calculations and outer API rate limits are not disguised as successful hybrid answers. The lower-level provider helper still raises a typed HTTP-compatible error; the orchestrator catches only the supported recoverable failures.

`GET /api/v1/agent/live-status` requires normal authentication, takes no user/tenant override, and makes no external request. `GET /api/v1/agent/learning-guide` returns an authenticated Markdown download. Responses inherit the API's no-store headers.

## Test commands

Backend suite, in an environment with the existing test dependencies:

```bash
PYTHONPATH=services/api .venv/bin/python -m pytest -q services/api/tests
```

Windows PowerShell can set `$env:PYTHONPATH="services/api"` before running `.venv\Scripts\python.exe -m pytest -q services/api/tests`.

The new browser acceptance runner creates a disposable fictional database, replaces the provider with an explicit in-process fixture, and never reads your API key or real application database:

```bash
.venv/bin/python scripts/test_hybrid_browser.py
```

It requires the existing Playwright test dependency and installed Chromium browser. On a machine with a system Chromium, use `--chromium /path/to/chromium`. The optional `--run-workflow-regression` also runs the existing intervention journey on the same disposable installation. The explicit `--isolated-transport` mode is only a rendering/application fallback for restricted environments and is **not** native browser-policy evidence.

## Rollback

Use the printed backup path:

```bash
python3 "$PATCH_DIR/install_hybrid_upgrade.py" --target "$PWD" --restore-from "/absolute/path/to/ActionLoop_AI/.patch-backups/hybrid-TIMESTAMP"
```

Rebuild/recreate API and web with the same Compose files afterward. Rollback restores old files and removes only newly installed patch files. Audit events written during use remain in the existing database; code rollback does not erase those events or any application data.

## Limits of this upgrade

This is a tested code/UI feature upgrade, not new production acceptance. No live OpenAI request, Docker build, Mac/Windows installation, PostgreSQL persistence test or hosted HTTPS/browser-policy test was completed in the authoring environment. External services and target deployment still require testing. The lexical claim guard is not a full natural-language truth or causal-validity checker. The application continues to require evidence, authorized data access and human intervention approval.
