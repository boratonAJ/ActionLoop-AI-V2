# Hosted ActionLoop prototype

Use the HTTPS address from the hosting provider. Open `/sign-in` in a current browser, then enter the account issued for that deployment. Use separate Analyst and Approver accounts in separate browser profiles to exercise independent approval. A new host generates its own passwords and starts with fictional data. Keep those passwords in the hosting vault or share them directly with authorized reviewers.

## Host the complete workflow

Run the web app, FastAPI, PostgreSQL, Redis and background jobs on an approved host. The HTTPS web address serves the interface and proxies the API on the same origin. Keep the database, Redis and internal API on a private network. Give the deployment its own persistent data and backup configuration.

- On Azure, use the Container Apps deployment and its HTTPS address. [Azure deployment guide](AZURE_DEPLOYMENT.md)
- On an existing Linux server with a domain, use the production deployment and HTTPS edge. [Linux hosting and HTTPS](../deployment/NATIVE.md#6-host-on-a-linux-server-with-https)

For a small review group, an Ubuntu virtual server with 2 CPU cores and 4 GB of memory is a starting size to verify under load. OVHcloud VPS-1 is one option. Check the billing term, renewal price, and availability for your region before ordering. Reuse a domain you control for the HTTPS hostname. [OVHcloud VPS plans](https://us.ovhcloud.com/vps/)

On the server, deploy with `python3 scripts/deploy.py production --domain app.YOUR-DOMAIN.com`. This starts the fictional workspace with local analysis and the default retrieval configuration. Enable optional model services after confirming the shared workflow and checking server capacity.

An AWS Academy Learner Lab can cover a scheduled rehearsal if the course allows a suitable EC2 instance and inbound HTTPS. Check the lab’s **Readme**, credit balance, session timer, and end date. Use the [existing EC2 deployment steps](../deployment/AWS_LEARNER_LAB.md). Ending the lab stops EC2, so use a separately authorized, always-on host for a link reviewers need outside that session. [AWS Academy Learner Lab guide](https://d1.awsstatic.com/AWS%20Academy%20Learner%20Lab%20Educator%20Guide.pdf)

## Connect an optional AI provider

The workspace can use local analysis as soon as it is hosted. A hosting administrator can connect a provider through the host’s secret manager and runtime settings. This requires a service reload. The same process works for replacing a key.

| Hosting setting | OpenAI | Classroom Azure OpenAI |
| --- | --- | --- |
| `AI_PROVIDER_MODE` | `openai` | `azure` |
| Secret assigned to the API service | `OPENAI_API_KEY` | `GW_AZURE_OPENAI_KEY` |
| Model selection | `OPENAI_MODEL` | `GW_AZURE_OPENAI_DEPLOYMENT` |
| Resource selection | Uses the OpenAI service | Set `GW_AZURE_OPENAI_RESOURCE` to your assigned sandbox name |

Set `ENABLE_LIVE_AI=true` to enable the provider. For this fictional prototype, set `APPROVE_SYNTHETIC_EGRESS=true` after approving use of the external provider. Set positive values for `AI_INPUT_USD_PER_MILLION`, `AI_OUTPUT_USD_PER_MILLION`, `AI_DAILY_REQUESTS` and `AI_DAILY_USD`. These are local allowance settings. The provider applies its own billing and quota. Start with a single daily request for the first test. Classroom Azure requires a fictional installation and a fictional workspace.

On Azure Portal, open the runtime **Key Vault → Secrets** and create a secret for the selected API key. In **Container Apps → actionloop-api → Secrets**, add a Key Vault reference using the existing runtime identity. In the API container’s environment settings, assign the provider’s key variable to that secret and enter the other settings from the table. Deploy the updated API revision. For key rotation, use the latest-version Key Vault URI and add a new version of the existing secret. A full redeployment of the baseline template restores its local-mode defaults. [Manage Container Apps secrets](https://learn.microsoft.com/en-us/azure/container-apps/manage-secrets)

On the Linux hosting path, save these settings privately in the server environment used by the production stack. Recreate the `api` service after configuration changes. Keep secrets out of the source checkout and keep the original database and artifact volumes attached. [Linux deployment settings](../deployment/NATIVE.md#6-host-on-a-linux-server-with-https)

## Verify from a second computer

1. Open the hosted `/sign-in` page and sign in with the hosted Analyst account. Open **Dashboard**, choose **2026-Q3**, and ask **“What factors are associated with performance?”** Confirm **Operational quality** when prompted. Open the matching chart and review the evidence scope, coverage and limitations.
2. In separate Analyst and Approver profiles, open the same record using **Share the intervention**. Submit it in the Analyst profile and watch the Approver profile change to **Begin independent review**. Open workflow views refresh within about ten seconds while visible and refresh when you return to the tab. Continue through approval, delivery and evaluation, checking the shared timeline in both profiles. [Full workflow](PHASE_9_JUDGE_WALKTHROUGH.md)
3. After a provider is configured, an administrator can check **Governance → Operations → AI connection**. In Ask ActionLoop, turn on **Live AI** and ask **“What changed in engagement in 2026-Q3?”** once. A new answer headed **AI-assisted evidence presentation** confirms that the provider result passed validation. If the model attempt fails, inspect the saved status and continue with the calculated answer.
