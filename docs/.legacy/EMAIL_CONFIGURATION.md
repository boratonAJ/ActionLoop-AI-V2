# Email settings and delivery operations

ActionLoop AI supports three independent delivery choices: **Twilio SendGrid**, **Amazon SES**, and an approved **company SMTP server**. The sender can be a company address with any of these providers once the organization has verified or authorized that address. SendGrid and Amazon SES are separate services; an AWS deployment can use either one.

The application ships with **preview mode**. Reports, approvals, accountability records and email previews can be exercised without transmitting any message. The `console` provider records a simulated receipt; it does not print the message body, recipient or credentials to logs.

## 1. The separate settings file

Use `config/email.env` for this module's server settings. The supplied file contains safe defaults and no secrets. `config/email.env.example` is the complete, reusable template. Neither frontend code nor report records store provider passwords or API keys.

```dotenv
EMAIL_PROVIDER=console
EMAIL_LIVE_ENABLED=false
EMAIL_FROM_ADDRESS=notifications@example.invalid
EMAIL_FROM_NAME=ActionLoop AI
EMAIL_REPLY_TO=
EMAIL_APP_BASE_URL=http://localhost:8080
EMAIL_ALLOWED_RECIPIENT_DOMAINS=
EMAIL_REPORT_LINK_HOURS=168
EMAIL_WORKER_ENABLED=true
EMAIL_POLL_INTERVAL_SECONDS=30
EMAIL_TIMEOUT_SECONDS=20
EMAIL_MAX_ATTEMPTS=3
```

Supported providers are `disabled`, `console`, `sendgrid`, `ses`, and `smtp`. To change the location, set `ACTIONLOOP_EMAIL_CONFIG_FILE` to an absolute path or a path relative to the repository root. Process environment values take precedence over file values. Native mode reads file changes on subsequent delivery attempts; the file does not alter unrelated application or AI settings.

The supplied Docker setup uses **Docker Compose 2.30 or newer** and reads this private file into the API, worker and scheduler environments using `env_file` with `format: raw`. This preserves literal dollar signs and avoids requiring the container UID to read the host's private file. Keep values unquoted and on one line in this shared template; use mounted `_FILE` secrets for multiline values. Recreate those containers after changing file values; `docker compose restart` alone retains their old environment. The source simulator does not receive the email settings. See [Docker's env_file reference](https://docs.docker.com/reference/compose-file/services/#env_file).

Other deployments can mount the configuration file read-only at a service-readable path and set `ACTIONLOOP_EMAIL_CONFIG_FILE`. API and worker must use the same settings. Any `_FILE` path must exist inside the container and be readable by its service account; the host file path alone is not a secret mount. The existing AWS release script preserves the private email file under its deployment state directory across releases.

Keep `config/email.env` private and out of source control after entering credentials. Use file permissions appropriate to the service account. The settings reader supports `_FILE` variants for secrets, including `EMAIL_SENDGRID_API_KEY_FILE`, `EMAIL_SMTP_PASSWORD_FILE`, and the three `EMAIL_AWS_*_FILE` credential fields. Relative secret-file paths are resolved from the email settings file's directory. Production deployments should mount secrets or use the AWS credential chain instead of committing plaintext credentials.

For a hosted deployment, `EMAIL_APP_BASE_URL` must be the HTTPS application origin. Local loopback HTTP is accepted for development. Email report links still require sign-in, current recipient authorization and a valid report context; they are not bearer login credentials. The application origin must not contain a query, fragment, username, password, or path.

`EMAIL_ALLOWED_RECIPIENT_DOMAINS` is a mandatory exact-domain allowlist for live sends, for example `company.com,subsidiary.company.com`. Wildcards are rejected and subdomains are not implicitly included. The reporting module additionally resolves recipients to active authorized application users. The domain list does not replace tenant/team authorization.

## 2. Twilio SendGrid

Use the SendGrid **Mail Send v3 API**. Authenticate the company sender domain, then create a server-side API key with only the required mail-send permission. Configure the following values in the private file:

```dotenv
EMAIL_PROVIDER=sendgrid
EMAIL_LIVE_ENABLED=true
EMAIL_FROM_ADDRESS=actionloop@your-company.com
EMAIL_FROM_NAME=ActionLoop AI
EMAIL_REPLY_TO=people-operations@your-company.com
EMAIL_APP_BASE_URL=https://actionloop.your-company.com
EMAIL_ALLOWED_RECIPIENT_DOMAINS=your-company.com
EMAIL_SENDGRID_API_KEY_FILE=/run/secrets/actionloop_sendgrid_key
```

Replace the example domains and secret path with the approved organization configuration. Coordinate sender authentication and DNS changes with your IT team. See SendGrid's [domain authentication guide](https://www.twilio.com/docs/sendgrid/ui/account-and-settings/how-to-set-up-domain-authentication) and [Mail Send API reference](https://www.twilio.com/docs/sendgrid/api-reference/mail-send/mail-send).

The adapter submits one approved recipient per request. It sends plain-text and HTML versions, disables click/open tracking, and attaches only opaque report/delivery IDs to provider custom arguments. Report content and recipient addresses are not placed in custom metadata.

### Confirmed delivery and bounce events

Configure a SendGrid Event Webhook at `https://your-app.example/api/v1/reporting/webhooks/sendgrid` (substitute the deployed application domain). Enable **Signature Verification**, obtain the public verification key, and set:

```dotenv
EMAIL_SENDGRID_WEBHOOK_PUBLIC_KEY=<the-provider-public-verification-key>
EMAIL_WEBHOOK_MAX_AGE_SECONDS=300
```

Alternatively use `EMAIL_SENDGRID_WEBHOOK_PUBLIC_KEY_FILE` for a mounted PEM/public-key file. Event verification uses the original raw request bytes, ECDSA P-256/SHA-256, the provider timestamp, and a bounded freshness window. A signature-valid event is correlated to the stored delivery before status can change; event IDs are deduplicated by the reporting service. Configure delivery, bounce, dropped, deferred and spam-report events as needed. Do not use an unsigned webhook. See [SendGrid webhook security](https://www.twilio.com/docs/sendgrid/for-developers/tracking-events/getting-started-event-webhook-security-features).

Provider acceptance (`202`) is recorded as **accepted**, not delivered. Delivery is recorded only after a verified event. An email opening, link inspection, or delivery webhook never records that the manager acknowledged the report or completed an action.

## 3. Amazon SES

The adapter uses Amazon SES API v2 through `boto3`, with SDK send retries disabled. Configure the sender identity in the chosen AWS region and grant the runtime only the SES sending permissions it needs. Prefer an instance/container IAM role, workload identity, or an approved local AWS profile.

```dotenv
EMAIL_PROVIDER=ses
EMAIL_LIVE_ENABLED=true
EMAIL_FROM_ADDRESS=actionloop@your-company.com
EMAIL_REPLY_TO=people-operations@your-company.com
EMAIL_APP_BASE_URL=https://actionloop.your-company.com
EMAIL_ALLOWED_RECIPIENT_DOMAINS=your-company.com
EMAIL_AWS_REGION=us-east-1
EMAIL_SES_CONFIGURATION_SET=actionloop-management-reports
```

The usual AWS SDK credential chain applies when no module-specific credentials are provided. For an approved local development account, optional `EMAIL_AWS_ACCESS_KEY_ID`, `EMAIL_AWS_SECRET_ACCESS_KEY`, and `EMAIL_AWS_SESSION_TOKEN` fields (or their `_FILE` forms) are available. Do not put AWS secrets into the frontend, Docker image, report snapshot, or repository.

New SES accounts may remain in a region-specific sandbox, where recipient verification and sending limits apply. Verify account status before a controlled pilot; the application cannot remove these restrictions. Consult the [SES production-access guide](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html). The [SES SendEmail response](https://docs.aws.amazon.com/ses/latest/APIReference-V2/API_SendEmail.html) represents acceptance and does not by itself establish delivery.

### SES delivery events through a restricted queue

For authenticated event collection, configure an SES configuration-set event destination to an SNS topic, subscribe an SQS queue, and restrict the queue policy to that exact topic. Give the reporting worker only the SQS receive/delete/get-attributes permissions needed for that queue. Set:

```dotenv
EMAIL_SES_EVENT_QUEUE_URL=https://sqs.us-east-1.amazonaws.com/123456789012/actionloop-ses-events
EMAIL_SES_EVENT_TOPIC_ARN=arn:aws:sns:us-east-1:123456789012:actionloop-ses-events
```

Replace both identifiers with your own resources. For SNS-wrapped notifications the module checks the configured topic ARN; the queue itself must restrict publishers. Do not accept arbitrary public JSON as an SES receipt. Only SES events containing the known opaque delivery ID and matching provider message ID may update the delivery. Original email addresses, raw feedback, and analytical evidence are not required in event tags. Review the application operations guide for polling, failure handling and retention.

### Scoped IAM policy example

The following is an implementation template, not an instruction to grant access to the placeholder account. Substitute your account, region, verified sender identity, configuration set and queue. Attach it to the application worker's AWS role, not to a browser user. It permits the SES API operation used by the adapter and reads only the designated receipt queue; it does not create AWS resources or publish arbitrary messages.

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "SendReviewedActionLoopReports",
      "Effect": "Allow",
      "Action": "ses:SendEmail",
      "Resource": [
        "arn:aws:ses:us-east-1:123456789012:identity/your-company.com",
        "arn:aws:ses:us-east-1:123456789012:configuration-set/actionloop-management-reports"
      ],
      "Condition": {
        "StringEquals": {
          "ses:FromAddress": "actionloop@your-company.com"
        }
      }
    },
    {
      "Sid": "ReadOnlyTheManagementReceiptQueue",
      "Effect": "Allow",
      "Action": ["sqs:ReceiveMessage", "sqs:DeleteMessage", "sqs:GetQueueAttributes"],
      "Resource": "arn:aws:sqs:us-east-1:123456789012:actionloop-ses-events"
    }
  ]
}
```

The **queue's resource policy** separately authorizes the trusted SNS publisher. Merge this scoped statement with required existing administration permissions:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AcceptOnlyTheActionLoopSnsTopic",
      "Effect": "Allow",
      "Principal": {"Service": "sns.amazonaws.com"},
      "Action": "sqs:SendMessage",
      "Resource": "arn:aws:sqs:us-east-1:123456789012:actionloop-ses-events",
      "Condition": {
        "ArnEquals": {
          "aws:SourceArn": "arn:aws:sns:us-east-1:123456789012:actionloop-ses-events"
        },
        "StringEquals": {"aws:SourceAccount": "123456789012"}
      }
    }
  ]
}
```

Also authorize `ses.amazonaws.com` to publish to the **standard SNS topic**, constrained to your exact account and SES configuration-set ARN. Follow AWS's [SES event destination instructions](https://docs.aws.amazon.com/ses/latest/dg/event-publishing-add-event-destination-sns.html) for that topic policy. Do not grant the runtime `ses:*`, `sqs:*`, `sns:Publish`, or unrestricted resources to bypass a configuration problem. If you use a customer-managed KMS key for the queue, add only the required key permissions on that exact key after review. See [SES identity policies](https://docs.aws.amazon.com/ses/latest/dg/control-user-access.html) and [SNS-to-SQS policy examples](https://docs.aws.amazon.com/sns/latest/dg/sns-access-policy-use-cases.html).

## 4. Sending through the company server

Ask your IT team for the approved SMTP relay hostname, TLS mode, port, allowed sender, authentication mechanism and network restrictions. The application supports authenticated SMTP with a username/password and company-authorized relays that use network-level authorization. It does not implement an OAuth flow for a mailbox provider; use an approved relay if your provider disallows SMTP username/password authentication.

```dotenv
EMAIL_PROVIDER=smtp
EMAIL_LIVE_ENABLED=true
EMAIL_FROM_ADDRESS=actionloop@your-company.com
EMAIL_REPLY_TO=people-operations@your-company.com
EMAIL_APP_BASE_URL=https://actionloop.your-company.com
EMAIL_ALLOWED_RECIPIENT_DOMAINS=your-company.com
EMAIL_SMTP_HOST=smtp.your-company.com
EMAIL_SMTP_PORT=587
EMAIL_SMTP_SECURITY=starttls
EMAIL_SMTP_USERNAME=actionloop-mailer
EMAIL_SMTP_PASSWORD_FILE=/run/secrets/actionloop_smtp_password
```

Use `EMAIL_SMTP_SECURITY=ssl` with the port specified by IT when implicit TLS is required. Certificate/hostname checks remain enabled. TLS negotiation failure does not fall back to plaintext. The only plaintext exception is an explicit local-loopback test server in local/test mode using `EMAIL_SMTP_ALLOW_LOCAL_PLAINTEXT=true`; never use it for remote delivery. See the standard-library [SMTP documentation](https://docs.python.org/3/library/smtplib.html).

An SMTP success means the relay accepted the message. This adapter does not claim final inbox delivery or parse unauthenticated delivery-status notifications. Manager acknowledgment must be recorded in the signed-in application. A company-branded `From` address must be authorized by the relay; changing the address in a config file does not grant permission to send as someone else.

## 5. Alternatives, failures and duplicate prevention

Configure more than one provider if the organization needs an alternative, but select the provider explicitly for each authorized delivery attempt. There is **no automatic failover** following an ambiguous send result: the original provider might already have accepted the report.

| Receipt | Meaning | Operational response |
|---|---|---|
| `simulated` | Preview path only; no external send | Review the rendered email and workflow |
| `accepted` | Provider/SMTP relay accepted one submission | Wait for a trusted receipt or manager response |
| `failed`, retryable | Definite non-acceptance, such as connection establishment failure or rate limiting | Durable worker may retry within configured limits |
| `failed`, permanent | Configuration, authentication, recipient or payload rejection | Correct configuration and explicitly requeue after review |
| `unknown` | Timeout or response ambiguity after possible submission | Reconcile provider activity; do not blindly resend or switch provider |

Delivery status, manager acknowledgment, approved action, actual completion, observed outcome and attributed impact remain separate records. A delivery receipt is not evidence that an intervention worked.

Signed SendGrid payloads outside `EMAIL_WEBHOOK_MAX_AGE_SECONDS` are rejected even if an earlier delivery attempt failed. A late event must be reconciled against provider activity; do not resend the original email merely because its event could not be ingested. The default five-minute window can be configured within the implemented 60–900 second bound.

## 6. Validation performed and your live acceptance checks

Provider tests use fake HTTP, SMTP and AWS clients; webhook tests sign/verify payloads locally. No live SendGrid, SES or company SMTP messages were sent during implementation. The configuration-status endpoint performs local checks and does not prove DNS, credentials, IAM, relay permissions or final deliverability.

After organization configuration, use an explicitly approved pilot recipient and a reviewed report. Confirm the selected provider, exact recipient, sender, evidence scope and rendered content before authorizing the first live delivery. Verify the provider receipt, manager sign-in/acknowledgment, retry handling and bounce suppression. Keep TLS/DNS/IT acceptance and provider logs alongside the application audit record. See [management reporting](MANAGEMENT_REPORTING.md) for the application workflow and reporting acceptance tests.
