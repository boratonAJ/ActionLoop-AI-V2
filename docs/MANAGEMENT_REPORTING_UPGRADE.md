# Management reporting update: installation and upgrade

This update adds **Automated Management Reporting, Accountability & Impact Evidence** to the supplied ActionLoop AI working prototype. It extends the existing React/TypeScript frontend, FastAPI service, authorization rules, analytics, intervention/evaluation records and job infrastructure.

The complete application is included, along with its compiled frontend, synthetic reference data and optional local embedding model. Machine-specific virtual environments, installed Node dependencies, runtime databases and private credentials are excluded from the distribution. The launcher creates an environment appropriate to the installation machine. Existing installations retain their own data and secrets.

## Start a fresh local installation

1. Extract the application to a writable folder.
2. Install Python 3.11 or newer. The existing Windows launcher selects Python 3.13; the automated verification for this update ran on Python 3.12.
3. Run the existing launcher:

```sh
python3 scripts/run_local.py
```

On Windows, use `Start-ActionLoop.cmd` or `py -3.13 scripts/run_local.py`.

The launcher installs pinned dependencies, creates unique local credentials, applies all Alembic migrations, initializes the fictional demonstration data if needed, and serves the included frontend at `http://localhost:8080`. Node is needed only to edit/rebuild the frontend, not to run the compiled application.

4. Sign in using the credentials generated in `credentials.local.txt`.
5. Open **Reporting** in the main navigation. The default configuration is preview-only: `EMAIL_PROVIDER=console` and `EMAIL_LIVE_ENABLED=false`.

## Upgrade an existing native installation

Use the application directory that contains the current `.local/actionloop.db`. A separately extracted copy has its own database; launching that copy does not automatically transfer the current installation's state.

1. Stop the application and its background writers.
2. Retain the original application package and take a native database/artifact backup with a unique filename:

```sh
python3 scripts/maintenance.py backup --file backups/before-management-reporting.zip
python3 scripts/maintenance.py verify-backup --file backups/before-management-reporting.zip
```

The existing backup command excludes plaintext secrets. Retain the current private configuration, credential files and source-system settings separately under the installation's normal access controls.

3. Copy the updated source, compiled frontend, dependency files, scripts, documentation and migration into the existing application directory. Preserve `.local/`, `.env`, `.env.connectors`, installation credential files and any configured `config/email.env`. Copy the new `config/email.env.example`; create `config/email.env` from it only if that private settings file does not already exist. Do not replace existing private settings with a sample file.
4. Run `python3 scripts/run_local.py` without `--skip-install` on the first upgraded launch. The core requirements now include `requirements-email.txt`, so the launcher's changed-requirements check installs the new mail dependencies. Setup retains existing credentials and data; Alembic applies the additive reporting migration before the API starts.
5. Verify that the existing organization, interventions and reports are visible. Open Reporting and complete the preview walkthrough below.

### Database change

Revision `0003_management_reporting` follows `0002_live_platform` and creates these tables:

| Table | Purpose |
| --- | --- |
| `management_reports` | Frozen evidence, recipient mapping, author/reviewer, content hash and review state |
| `report_deliveries` | Per-recipient durable outbox and provider status |
| `report_events` | Reporting audit trail and deduplicated authenticated provider events |
| `report_acknowledgments` | Explicit signed-in recipient acknowledgments |
| `reporting_schedules` | Calendar/event draft preparation settings |
| `reporting_schedule_runs` | Occurrence keys preventing duplicate drafts |

The migration does not alter or reseed existing domain records. Its regression test preserved the row counts and content hashes of all 38 existing domain tables, including 1,344 observation records and 44 interventions, through an upgrade and a repeated `upgrade head`.

After new reporting data exist, returning to the old application should retain those tables until a planned rollback decision is made. Running the reporting migration's downgrade deletes the new reporting records. Use a verified backup when a full restoration is required; do not downgrade as a routine application restart.

## Docker installation or upgrade

Use Docker Compose 2.30 or newer. The email configuration uses the supported `env_file` raw format so literal credential values are not interpolated. See the [Docker configuration reference](https://docs.docker.com/reference/compose-file/services/#env_file).

Run the existing deployment entry point to prepare configuration, rebuild the changed API image, run migrations and start services:

```sh
python3 scripts/deploy.py local
```

The alternative fresh-install commands remain `python3 scripts/setup.py` and `docker compose up --build`. Existing deployments should use the deployment entry point so initialization runs for the new revision. Retain persistent volumes; native SQLite and Docker PostgreSQL are separate installations.

Only the API, reporting worker and scheduler receive the private email settings. The file is not copied into an image or exposed in browser assets. Recreate those services after editing environment-file values; a simple container restart retains the old environment. For a private settings change after schema installation:

```sh
docker compose up -d --force-recreate api worker scheduler
```

For hosted HTTPS deployments, retain the project's existing production setup and use the correct Compose files/environment when recreating services. Configure a reachable HTTPS `EMAIL_APP_BASE_URL`, authorized sender identity and approved recipients before live sending. When using secret-file settings, mount the secret at the path visible inside each service. The AWS release script preserves its private email file across release directories.

Docker, PostgreSQL/Celery execution and cloud deployment were not run in this update environment. YAML/shell syntax checks do not replace a deployment acceptance check on the target machine.

## Preview walkthrough

1. Sign in as an analyst or administrator. Select **2026-Q3** and a team that the intended manager can access. A report covering all teams cannot be sent to a manager authorized for only a subset.
2. Open **Reporting → Create report**. Choose an insight or progress briefing, select the registered manager and optionally select an intervention. Add a concise request or operational note.
3. Review the frozen KPI snapshot, source references, action records, evaluation limitations and email preview. Creation does not send anything.
4. Sign in separately as an authorized approver. Open the same report and approve it with a review reason. The current author cannot approve their own version.
5. As the author, assigned reviewer or an administrator, queue the reviewed report immediately or for a future time. In console mode, the worker records `simulated`; no external mailbox is contacted.
6. Sign in as the selected manager, open the report and explicitly acknowledge it. Acknowledgment does not complete tasks or change evaluations.
7. Return to **Accountability** to inspect communication, execution and outcome counts separately. Use the existing Interventions workspace to record actual tasks, progress and execution evidence, then evaluate and review lessons through the existing workflow.
8. Create a recurring schedule if required. Weekly, monthly, quarterly and event triggers prepare drafts; they do not grant recurring permission to send. Each draft needs fresh independent approval and release.

The persistent assistant accepts: **“Which reports are awaiting acknowledgment, and what actions or outcomes are recorded?”** It calculates an authorized local answer, supplies traceable aggregate evidence and opens the reporting dashboard. This read operation cannot release, send or acknowledge a report.

## Choose an email transport

The dedicated settings file is **`config/email.env`**. The full annotated template is **`config/email.env.example`**. Provider credentials belong in that private server configuration, process secrets or mounted `_FILE` secrets.

| Setting | Delivery path |
| --- | --- |
| `EMAIL_PROVIDER=console` | Local preview; no email transmission |
| `EMAIL_PROVIDER=sendgrid` | Twilio SendGrid Mail Send API |
| `EMAIL_PROVIDER=ses` | Amazon SES API v2 with IAM/default SDK credential chain preferred |
| `EMAIL_PROVIDER=smtp` | Approved company SMTP server or relay with TLS |
| `EMAIL_PROVIDER=disabled` | Global no-send control, including queued/manual provider overrides |

SendGrid and Amazon SES are independent providers. A company-branded sender can be used with either provider or through company SMTP after the corresponding domain/sender authorization. The SMTP adapter supports username/password authentication or an authorized relay; it does not implement Microsoft/Google mailbox OAuth.

Live sending also requires `EMAIL_LIVE_ENABLED=true`, an approved sender, a valid application origin and an exact `EMAIL_ALLOWED_RECIPIENT_DOMAINS` allowlist. Recipients remain registered, active application users with access to the entire report evidence scope. Demo addresses ending in `actionloop.local` are local account examples; provision the organization's actual accounts and scopes for live use.

See [EMAIL_CONFIGURATION.md](EMAIL_CONFIGURATION.md) for provider-specific settings, SendGrid signed receipts, the SES/SNS/SQS path, IAM examples, corporate SMTP and recovery from unknown acceptance. Configuring the application does not verify the organization's DNS, credentials, provider limits or mailbox delivery; conduct a controlled provider test using an explicitly authorized recipient.

## Rebuild or inspect the implementation

The frontend source lives in `apps/web/src/`. For development, install the lockfile's dependencies and create the production runtime bundle:

```sh
cd apps/web
npm ci
npm run typecheck
npm run build:production
```

The reporting API, schemas, models, composition service and worker are separate `reporting_*` modules under `services/api/app/`. `email_settings.py` and `email_delivery.py` own configuration and transport. The database migration is under `services/api/migrations/versions/`.

Run API regression tests from the repository root using an environment with the supplied core and test requirements installed:

```sh
python -m pip install -r services/api/requirements-core.txt -r services/api/requirements-test.txt
PYTHONPATH=services/api python -m pytest services/api/tests -q
```

On PowerShell, set `$env:PYTHONPATH="services/api"` before the pytest command. The test fixture uses an isolated fictional database and fake/console mail transports. Do not run a verification script against a live production database or provider.

The [module guide](MANAGEMENT_REPORTING.md) describes the API contract, evidence semantics, authorization, schedules, retries and known scope. The [verification record](testing/management-reporting/VERIFICATION.md) distinguishes automated results from external deployment checks still required.
