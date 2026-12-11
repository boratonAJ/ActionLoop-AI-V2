# Automated Management Reporting, Accountability & Impact Evidence

ActionLoop AI turns the current authorized dashboard view into a reviewable management briefing, records its release and delivery history, and links it to the existing intervention and evaluation records. The module follows the application's observation, diagnosis, recommendation, approval, execution, evaluation and learning workflow. Sending or acknowledging a briefing does not advance an intervention or manufacture evidence of improved performance.

The new workspace is **Reporting** in the main navigation. It contains **Accountability**, **Reports & review**, **Schedules & triggers**, and **Email settings**. The existing dashboard, agent, intervention approvals, impact analysis, reviewed lessons and source ingestion remain the systems of record for their respective evidence.

## What a manager receives

Each report contains a frozen, tenant-scoped evidence bundle and a matching plain-text and HTML email preview:

- Organization, reporting quarter, evidence capture time and synthetic/organizational classification.
- Canonical dashboard KPIs, units, denominators, prior-period comparisons and data-quality limitations.
- Ranked team priorities and weak engagement dimensions, using the existing calculated analytics.
- Released aggregate feedback themes. Raw employee comments and individual workforce records are excluded.
- Intervention owners, dates, status, task completion, recorded implementation fidelity and the existence of completion evidence.
- Authorized evaluations, their source identifiers, observed changes and method limitations; approved lessons when available.
- An explicitly authored management note, source references and practical next steps.
- An authenticated link back to the report and the existing action/evaluation workflows.

The four report types are `insight`, `progress`, `outcome` and `executive`. They share the same evidence and security controls. An outcome report requires an existing eligible evaluation; an empty evaluation section cannot become a claimed outcome. Selecting a particular intervention narrows its workflow evidence within the selected reporting scope.

This module summarizes the existing intervention, its linked evaluations and approved lessons. The separate experiment-protocol and finance-review workspaces retain their own evidence, authorization and approval procedures. Their `Experiment` and `FinancialRecord` artifacts are not automatically attached or represented as finance-approved benefits in a management email. Review those artifacts in their dedicated workspaces when making a broader impact or savings claim.

An executive with broad access can prepare an organizational briefing. A team manager receives only reports whose entire evidence scope is within that manager's current grants. To send a team briefing, select that team's dashboard scope before choosing recipients. Selecting all authorized teams may exclude managers who can only access a subset.

## Evidence and accountability

| Evidence layer | What the application records | What the record establishes |
| --- | --- | --- |
| Communication preparation | Author, recipients, evidence snapshot, review, version and approved content hash | The content and audience that were reviewed |
| Transport | Queue entry, attempts, provider acceptance, verified delivery/bounce/complaint where supported | The known state of email transport |
| Human acknowledgment | Authenticated named recipient, timestamp and optional note | That the recipient explicitly acknowledged the report |
| Action execution | Existing intervention status, assigned tasks, progress, fidelity and completion evidence | The implementation records entered in the application |
| Observed outcomes | Existing baseline/follow-up and comparative evaluation results | The measured change under the recorded evaluation method |
| Impact and learning | Evaluation assumptions, uncertainty and separately reviewed lessons | The strength and limitations of the evidence; no automatic causal or financial certification |

Opening an email, loading a report link, clicking a button in the email or receiving a delivery callback never completes a task or approves an intervention. Acknowledgment is an explicit authenticated POST operation. This distinction also applies to synthetic demonstrations: a simulated delivery or synthetic evaluation remains clearly labeled.

The Accountability view displays communication counts, current action execution and evaluation availability separately. Business KPIs use the selected reporting quarter. Intervention states and overdue task counts reflect current workflow records and disclose their time basis. A report freezes the values visible when it is created; subsequent source ingestion or workflow updates appear in a newly generated report.

### Ask the dashboard agent

The integrated agent recognizes accountability questions such as **“Which management reports are awaiting acknowledgment, and what actions and outcomes are recorded?”** and **“Show overdue tasks and actions taken for this team.”** It uses the selected quarter and current released team scope, reports pending acknowledgment counts and report references, and presents communication, recorded action and evaluation counts in a structured table.

The response links to an authorized evidence record and directs the manager to the Reporting and intervention workspaces for decisions. It does not copy recipient names, email addresses, management notes or raw workflow text into agent evidence. Accountability responses use the local deterministic calculation even when live AI is requested. Asking a question cannot approve, send, acknowledge or complete anything. The existing team-attention, diagnosis and recommendation intents continue to operate through their original evidence controls.

## Review and release workflow

1. Select the reporting quarter and organizational/team filters. Open **Reporting** and choose **Create report**.
2. Choose the report type, registered recipients and optional intervention. Add management context if needed.
3. Inspect the email preview and evidence. Report creation captures the snapshot and creates a `draft`; it does not send mail.
4. A different authorized reviewer reviews the evidence, scope and recipients and approves the current version with a reason.
5. An authorized coordinator queues the approved version for immediate or future delivery. Each recipient receives a durable, unique outbox row.
6. The worker rechecks the author, independent reviewer, recipients, current grants, exact reviewed email addresses and approved content hash before each attempt.
7. The recipient signs in through the secure link, reviews the briefing and explicitly acknowledges it. Actions and progress are recorded through the existing intervention workspace.
8. Follow-up evaluations and approved lessons provide evidence for subsequent reports.

Reports move through `draft → approved → queued → processed`. `processed` means that no delivery row is awaiting processing; it is not a claim that every email was delivered. Inspect each recipient's delivery state. A report can be cancelled while delivery has not started; provider acceptance or an uncertain in-flight attempt cannot be recalled.

Drafts and approved reports can be revised by an authorized writer/coordinator. Any revision makes the editor the current author, invalidates the previous approval and requires another independent review. Queued, processed and cancelled reports are immutable. Generate a new report for revised evidence or changed recipients.

Mutation requests include `expected_version`. A stale version receives HTTP 409 rather than silently overwriting another user's decision. Creation accepts a UUID idempotency key: repeating an identical request returns the existing report, while reusing the key for different content is rejected.

### Roles

| Operation | Eligible role and relationship |
| --- | --- |
| View reports and email status | Existing supported reporting roles, within current tenant and full evidence scope |
| Create reports and schedules | Platform/org administrator, HR partner, team manager, people analyst or executive |
| Approve | Platform/org administrator, HR partner or approver; the reviewer must differ from the current author |
| Edit | An authorized writer who coordinates the report; revision invalidates review |
| Queue, cancel or authorize a permitted retry | Author, assigned reviewer or administrator, subject to current role/scope and report state |
| Acknowledge | A named recipient with current active access to the released report |
| Pause/resume a schedule | Its authorized owner or an administrator, with a matching version |

Role eligibility does not override tenant or team boundaries. A broad report author cannot confer their own access to a narrow-scope recipient.

## Privacy, authorization and integrity

Recipient input consists of registered user identifiers. The server resolves recipients from the current organization; arbitrary email addresses, raw HTML, executable expressions and SQL are not accepted in the report-creation DTO. The directory excludes inactive users and users who cannot access every selected team.

The composer calls the same canonical dashboard analytics as the existing UI. Small-cell suppression therefore occurs before aggregation. A scope containing only protected or absent data cannot produce an evidence email. Workflow/evaluation details for a suppressed target team are excluded from composition.

An evaluation can depend on teams beyond its target. Authorization includes the intervention's comparison plan, the result's actual comparison teams and data-selected matched controls. An ineligible evaluation is omitted from a general briefing with an omission count; an explicitly requested outcome report is rejected when its evaluation cannot be shared with all participants and recipients. Stored report scope includes every source team, and every subsequent read/export/send rechecks that scope.

The evidence snapshot, subject, management note, context, recipient-address mapping and report type participate in the SHA-256 report hash. Approval records the reviewed hash. Unauthorized content changes invalidate the dispatch check. The hash detects a mismatch with reviewed content; it is not a digital signature against a fully privileged database administrator.

Managers' notes and workflow text are escaped in email HTML. Subjects reject control characters to prevent header injection. The preview never executes user-supplied HTML. Email links contain a signed, expiring report-context token bound to recipient, tenant, report and snapshot hash; a separate authenticated application session and current permissions are still required. Loading a link is read-only. Expired links do not revoke ordinary authorized access through the Reporting workspace.

Report events and existing audit events record creation, revision, approval, queueing, cancellation, retries, delivery outcomes and acknowledgment. Raw provider payloads, arbitrary bounce reasons, credentials and full employee comments are not copied into the audit trail.

## Email transport and the separate settings file

The server reads email settings from **`config/email.env`**, independently of the application's AI/provider configuration. **`config/email.env.example`** documents deployment options. An alternate path can be supplied through `ACTIONLOOP_EMAIL_CONFIG_FILE`; process environment overrides file settings. Secret-file settings support deployment secret mounts.

The delivered configuration selects the **console** provider with **live delivery disabled**. This renders and records a simulated attempt without contacting a mailbox. Choose one live transport when preparing an authorized deployment:

| Provider | Purpose | Delivery evidence |
| --- | --- | --- |
| `console` | Safe local preview and automated verification | `simulated`; no delivery claim |
| `sendgrid` | Twilio SendGrid API | Acceptance plus signed event callbacks when configured |
| `ses` | Amazon Simple Email Service using AWS credentials/IAM | Acceptance plus configured SES events through authenticated SQS |
| `smtp` | The company's authorized SMTP server or relay | SMTP acceptance; final inbox delivery is unverified |
| `disabled` | Stop new delivery queueing | No sends |

Amazon SES and Twilio SendGrid are separate transports. Company SMTP is an explicit alternative, not a silent fallback. Before a live provider can send, the operator must enable live email, configure an appropriate sender and provider credentials/identity, and set the exact permitted recipient domains. Production application links and SMTP transport must use the supported secure configurations.

The browser's **Email settings** tab shows sanitized readiness and configuration information. It cannot edit credentials or reveal passwords, AWS secrets or SendGrid API keys. Local readiness is not a provider-authentication, DNS or delivery test.

Each queued delivery retains the provider selected when it was queued, so changing the default transport does not silently reroute existing messages. Set `EMAIL_LIVE_ENABLED=false` to block live provider calls, `EMAIL_WORKER_ENABLED=false` to pause all automated processing, or `EMAIL_PROVIDER=disabled` to disable delivery even when a queued row carries an earlier provider choice. Review the per-recipient ledger when changing an operational configuration.

See [EMAIL_CONFIGURATION.md](EMAIL_CONFIGURATION.md) for complete setting names, SendGrid, SES/IAM/SQS, company SMTP, secure deployment and provider-specific setup. Keep actual secrets out of source control and client assets. Do not enable live delivery merely to exercise the application.

### Delivery states and retry behavior

| State | Meaning and expected operator action |
| --- | --- |
| `queued` | Due now or at a future timestamp; the durable worker may claim it |
| `processing` | One worker has claimed the row and may be calling the provider |
| `simulated` | Console mode completed without sending an email |
| `accepted` | Provider accepted responsibility; final delivery is not established |
| `delivered` | Authenticated provider delivery event was recorded |
| `bounced` / `complained` | Authenticated negative delivery/complaint event; investigate the destination and sending policy |
| `failed` | A definite failure was recorded; retry policy depends on the adapter's classification |
| `blocked` | Current access, reviewed content or recipient address no longer permits dispatch |
| `unknown` | Acceptance could not be determined; investigate before any new attempt |
| `cancelled` | The pending release was cancelled before transmission could begin |

An atomic database claim prevents multiple workers from processing the same queued row. A unique `(report_id, recipient_id)` constraint prevents duplicate outbox entries. Definite transient failures use bounded exponential backoff and a configured attempt limit. Worker interruption after a claim is conservatively recorded as unknown after the lease expires. Unknown acceptance is not automatically retried and does not trigger a second provider; this avoids duplicating a message that may already have been accepted.

An authorized coordinator can explicitly retry a definitely failed/blocked row, or choose another ready provider for that attempt, after the current review and access checks pass. The reason and provider choice are audited. Changed reviewed recipient addresses require a fresh report and review. Repeated verified provider events are deduplicated. Open and click tracking are not treated as human acknowledgment.

## Scheduled preparation and event triggers

Schedules automate **draft preparation**. They do not grant standing approval and do not automatically send their drafts. Each occurrence requires a fresh independent review and an explicit release.

Calendar schedules support weekly, monthly and quarterly recurrence with an IANA timezone. The first run is an aware timestamp. The recurrence advances the local calendar and accounts for timezone transitions; month-end dates are clamped to the available day. Missed historical intervals are skipped to avoid a burst of old drafts after downtime. The team context remains the explicit saved scope. The schedule builder also provides a reporting-period strategy: `latest` (the default) selects the most recent observation quarter in that scope on each run; `selected` keeps the quarter selected when the schedule was created. Normal privacy/availability checks still apply to that quarter before any draft can be released.

| Event trigger | Selection and deduplication behavior |
| --- | --- |
| `attention` | Eligible teams with an attention score of at least 35 and engagement decline of at least 5 points; one occurrence per quarter and matching evidence signature |
| `overdue` | Incomplete tasks past their due date on approved/active interventions; one occurrence per task per day |
| `intervention_approved` | New approval audit events after schedule creation for interventions in the saved scope |
| `evaluation_completed` | New evaluation audit events after schedule creation; prepares an outcome report for the relevant intervention |

These are operational trigger rules, not causal or predictive thresholds. Existing privacy and scope rules still apply when the draft is generated. An invalid owner authorization pauses the schedule; unavailable scope, recipients or evidence produce a safe error code. Schedule runs have a unique occurrence key and deterministic report idempotency key so repeated processing does not create duplicate drafts.

Native mode and Celery use the same durable scheduler/outbox functions. Native application lifespan runs the polling loop when Redis is absent and the worker is enabled; test mode excludes the background loop. `EMAIL_POLL_INTERVAL_SECONDS` sets the native polling interval. Docker/Celery uses its reporting task on a 30-second beat schedule. `EMAIL_WORKER_ENABLED` disables automated processing in either mode; persisted schedules and outbox rows remain in the database.

## Implementation map

| Location | Responsibility |
| --- | --- |
| `apps/web/src/reporting.tsx` | Dashboard-integrated reporting, review, acknowledgment, schedule and status workspace |
| `services/api/app/reporting_api.py` | Authenticated reporting endpoints and verified SendGrid webhook ingress |
| `services/api/app/reporting_schemas.py` | Strict request validation, version commands, calendar and event schedule schemas |
| `services/api/app/reporting_models.py` | Reports, deliveries, events, acknowledgments, schedules and occurrence records |
| `services/api/app/reporting_service.py` | Authorized evidence composition, rendering, review state, access checks and secure links |
| `services/api/app/reporting_jobs.py` | Atomic outbox processing, retry/backoff, interrupted-attempt handling, schedule runs and SES receipt ingestion |
| `services/api/app/email_settings.py` | Independent server-side settings parser and safe status projection |
| `services/api/app/email_delivery.py` | Console, SendGrid, SES and SMTP adapters and signed callback verification |
| `config/email.env` and `config/email.env.example` | Safe runtime settings and documented deployment template |
| `services/api/tests/test_management_reporting.py` | Authorization, evidence, lifecycle, worker and schedule regressions |
| `services/api/tests/test_email_delivery.py` | Provider/configuration tests with fake transports and signature fixtures |
| `services/api/tests/test_email_receipts.py` | Authenticated callback binding, event replay, delivery ordering and trusted SQS regressions |
| `services/api/tests/test_reporting_agent.py` | Dashboard-agent accountability intent, released-scope checks and read-only evidence behavior |

The module is additive. It uses the existing `User`, organization/team grants, analytics, evidence, intervention, evaluation, lesson and audit records. It does not introduce a second identity service, duplicate source-data store or ungoverned AI writer. Email composition is deterministic from the authorized evidence bundle, making numeric statements reviewable against dashboard values. An AI-generated dashboard answer remains subject to the original agent and evidence controls.

## API reference

All paths below have prefix **`/api/v1/reporting`**. User endpoints require the existing authenticated bearer session. Context queries accept `period`, comma-separated `team_ids`, `department_id` and `unit_id` where shown. Empty team selection resolves to all currently authorized teams rather than global access.

| Method and path | Purpose |
| --- | --- |
| `GET /status` | Sanitized email provider/configuration status |
| `GET /recipients` | Eligible current recipients for a context |
| `GET /overview` | Separate communication, action and outcome counts for a context |
| `GET /reports` | Scoped report summaries; bounded `limit` |
| `POST /reports` | Capture a report draft; returns 201 |
| `GET /reports/{id}` | Summary, frozen snapshot, previews, deliveries, events, acknowledgments and current permissions |
| `PATCH /reports/{id}` | Revise editable subject/note; invalidate approval |
| `POST /reports/{id}/approve` | Independent approval of the expected version |
| `POST /reports/{id}/queue` | Queue the approved version, optionally with `send_at` |
| `POST /reports/{id}/cancel` | Cancel when transmission has not begun |
| `POST /reports/{id}/acknowledge` | Explicit acknowledgment by a named recipient |
| `GET /reports/{id}/export` | Authorized JSON evidence export |
| `POST /deliveries/{id}/retry` | Explicit safe retry/provider selection with reason and expected report version |
| `GET /link?token=…` | Resolve a signed context link for the authenticated named recipient |
| `GET /schedules` | Schedules visible to the owner or administrator within current scope |
| `POST /schedules` | Create a calendar/event draft schedule; returns 201 |
| `PATCH /schedules/{id}` | Versioned pause/resume |
| `POST /webhooks/sendgrid` | Bounded event payload requiring valid provider signature and fresh timestamp |

Example draft request:

```json
{
  "kind": "insight",
  "context": {"period": "2026-Q3", "team_ids": ["org_demo_t000"]},
  "recipient_ids": ["usr_manager"],
  "manager_note": "Review workload coverage and agree a named action owner.",
  "idempotency_key": "0f6ede4a-8945-46fa-a810-06bb15eb8c3e"
}
```

Use newly generated idempotency keys for new drafts. Commands such as approval and queueing supply the current `expected_version` and a meaningful `reason`. Acknowledgment supplies `expected_version` and optional `note`. The server, not a UI button's visibility, enforces permissions and state transitions. HTTP 401 means sign in again; 403 means insufficient current authority; 404 hides a nonexistent/other-tenant entity; 409 indicates a stale or incompatible state; 410 indicates an expired/invalid context link; 422 means invalid input or unavailable eligible evidence.

## Operating and validating the module

Use the existing setup/upgrade process and database migration tooling. Back up an existing installation before schema changes, keep its private runtime configuration, and apply the additive reporting migration. Do not replace a company's database with the supplied synthetic fixture. Email configuration is separate and should remain disabled/console until the operator has completed the desired provider setup.

For an offline demonstration, sign in as an author, narrow the context to an eligible team, create a draft, sign in separately as a reviewer, approve it, then queue it in console mode. Verify that the delivery reads **simulated**, sign in as its recipient and acknowledge the report. Check that intervention status, task completion and evaluation values did not change. The next actual action must be recorded through the normal workflow.

The regression suites create an isolated temporary database, use fictional recipients and fake provider clients, and never send real mail. From the repository root in the configured Python environment:

```bash
PYTHONPATH=services/api python -m pytest -q services/api/tests/test_management_reporting.py services/api/tests/test_email_delivery.py services/api/tests/test_email_receipts.py
PYTHONPATH=services/api python -m pytest -q services/api/tests
```

The tests exercise source/dashboard consistency, snapshot immutability, suppressed cells, actual comparator scope, tenant/role boundaries, independent approval, stale versions, safe rendering, concurrent dispatch claims, cancellation, access/address changes before send, authenticated expiring links, uncertain acceptance, bounded retries, explicit acknowledgment and deduplicated scheduled draft preparation. An isolated upgrade regression builds a populated pre-reporting schema, stamps the existing platform revision, applies the additive migration twice and checks every original table's row count and content hash. Provider and receipt tests cover settings validation, transport behavior, signed callbacks and event binding without network calls.

Operational monitoring should distinguish a growing queued backlog, repeated safe configuration errors, blocked authorization, definitive provider failure and unknown acceptance. Use report history and the provider's own transaction evidence to reconcile uncertainty. The application intentionally does not claim successful company-domain delivery, causal improvement or verified savings solely because its local tests pass.

### Verification record — 18 November 2026 (America/New_York)

The full API/application regression suite completed with **337 passed, 0 failed** in an isolated Python 3.12 environment. This includes **40 management-reporting cases**, **29 email provider/settings cases**, **21 provider receipt cases** and **3 dashboard-agent accountability cases**, together with the pre-existing application tests. The sole warning was a third-party Starlette/AnyIO deprecation notice, not a test failure.

The populated-schema migration test retained the content hashes and row counts of **all 38 existing domain tables**, including **1,344 observations and 44 interventions**, while adding the six reporting tables. Repeating the migration preserved those values and the database passed its foreign-key check.

Mail tests used console mode, fake transports and locally generated callback signatures. **No real email was sent.** Live provider credentials, sender-domain verification, real inbox delivery and an external PostgreSQL/Celery deployment were not exercised by these isolated tests; the separate deployment guide describes those operational configuration steps.
