# Hosted ActionLoop prototype

Use the HTTPS address from the hosting provider. Open `/sign-in` in a current browser, then enter the account issued for that deployment. Use separate Analyst and Approver accounts in separate browser profiles to exercise independent approval. A new host generates its own passwords and starts with fictional data. Keep those passwords in the hosting vault or share them directly with authorized reviewers.

## Host the complete workflow

Run the web app, FastAPI, PostgreSQL, Redis and background jobs on an approved host. The HTTPS web address serves the interface and proxies the API on the same origin. Keep the database, Redis and internal API on a private network. Give the deployment its own persistent data and backup configuration.

- On Azure, use the Container Apps deployment and its HTTPS address. [Azure deployment guide](AZURE_DEPLOYMENT.md)
- On an existing Linux server with a domain, use the production deployment and HTTPS edge. [Linux hosting and HTTPS](../START_HERE.md#6-host-on-a-linux-server-with-https)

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

On the Linux hosting path, save these settings privately in the server environment used by the production stack. Recreate the `api` service after configuration changes. Keep secrets out of the source checkout and keep the original database and artifact volumes attached. [Linux deployment settings](../START_HERE.md#6-host-on-a-linux-server-with-https)

## Verify from a second computer

1. Open the hosted `/sign-in` page and sign in with the hosted Analyst account. Open **Dashboard**, choose **2026-Q3**, and ask **“What factors are associated with performance?”** Confirm **Operational quality** when prompted. Open the matching chart and review the evidence scope, coverage and limitations.
2. In separate Analyst and Approver profiles, follow the pilot from verified evidence to approval, delivery and evaluation. Refresh after each sign-in and confirm that the intervention and timeline persist. [Full workflow](PHASE_9_JUDGE_WALKTHROUGH.md)
3. After a provider is configured, an administrator can check **Governance → Operations → AI connection**. In Ask ActionLoop, turn on **Live AI** and ask **“What changed in engagement in 2026-Q3?”** once. A new answer headed **AI-assisted evidence presentation** confirms that the provider result passed validation. If the model attempt fails, inspect the saved status and continue with the calculated answer.
