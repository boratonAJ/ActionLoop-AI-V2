# ActionLoop AI — Azure for Students Deployment Guide

This guide is optional. The course demonstration uses the [native local launcher](../../README.md#run-locally). To start the Azure workflow, use **Run workflow** in GitHub Actions and choose the approved branch. PR merges and pushes leave deployment idle.

This guide walks you through deploying ActionLoop AI on **Azure for Students** using the included orchestration script. This is a **synthetic staging deployment** suitable for learning and demonstration purposes.

## Prerequisites

Before starting, ensure you have:

1. **Azure for Students Account** — with a valid subscription and free credits
2. **Azure CLI** — [install](https://learn.microsoft.com/cli/azure/install-azure-cli)
3. **Docker** — [install](https://docs.docker.com/get-docker/)
4. **Python 3** — typically pre-installed on macOS/Linux
5. **Git** — for version control
6. **Node.js/npm** — for frontend builds

Verify your setup:
```bash
az version
docker --version
python3 --version
npm --version
git --version
```

## Step 1: Prepare Your Azure Subscription

### 1.1 Sign in to Azure

```bash
az login
az account show
```

This opens your browser. Sign in with your **@outlook.com** or **@student.xxx.edu** Azure for Students account.

### 1.2 Verify Your Subscription

```bash
az account list --output table
```

Look for a subscription named **"Azure for Students"** or similar. Record the subscription ID.

### 1.3 Set Your Subscription

```bash
az account set --subscription "<YOUR_SUBSCRIPTION_ID>"
```

## Step 2: Clone the Repository

```bash
git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git
cd ActionLoop-AI-V2
```

## Step 3: Run the Azure Deployment Script

The deployment script handles all provisioning, including infrastructure, container images, secrets, and application startup.

### 3.1 Start Deployment

From the repository root, run:

```bash
python3 scripts/deploy_azure.py deploy
```

### 3.2 (Optional) Customize Parameters

By default, the script deploys to **Canada Central** in a resource group named **`rg-actionloop-staging`**. To customize:

```bash
python3 scripts/deploy_azure.py deploy \
  --subscription "<YOUR_SUBSCRIPTION_ID>" \
  --resource-group "rg-actionloop-student" \
  --location "eastus"
```

**Available regions** (check availability for your subscription):
- `eastus` — US East (often well-supported for Students)
- `canadacentral` — Canada Central (default)
- `westus2` — US West 2
- `uksouth` — UK South

### 3.3 Monitor Deployment

The script will:
1. Register required Azure resource providers
2. Create the resource group and infrastructure
3. Build and push container images to Azure Container Registry
4. Deploy the application services
5. Run database migrations and synthetic seed data
6. Verify health checks

**Initial deployment takes 10–15 minutes.** The script displays progress and waits for all services to reach a healthy state.

## Step 4: Access Your Deployment

Once deployment completes successfully, the script will output:

```
Deployment complete!
API Health: https://<your-domain>.azurecontainers.io/api/health
Web: https://<your-domain>.azurecontainers.io/

Demo credentials saved to: .local/azure-deployment-state-<hash>.json
```

### 4.1 Retrieve Credentials

Print your demo account passwords (run only on a trusted terminal):

```bash
python3 scripts/deploy_azure.py credentials \
  --resource-group "rg-actionloop-staging"
```

You'll see credentials for accounts like:
- `admin@actionloop.local`
- `analyst@actionloop.local`
- `approver@actionloop.local`

### 4.2 Sign In

Open your browser and visit the **Web URL** provided. Sign in using **admin@actionloop.local** and the printed password.

## Step 5: Explore ActionLoop

Once signed in:

1. **Choose a workspace**: Select **Meridian Works** (the default fictional demo organization).
2. **Dashboard**: View synthetic team data for 2026-Q3.
3. **Ask ActionLoop**: Try the analytical assistant (note: live AI is disabled in this staging deployment to avoid API charges).
4. **Create an intervention**: Draft a proposal, submit for approval, and track results.

See [`docs/DEMO_SCRIPT.md`](../guides/WORKLOAD_CASE.md) for a guided walkthrough.

## Step 6: Manage Your Deployment

### Check Status

```bash
python3 scripts/deploy_azure.py status \
  --resource-group "rg-actionloop-staging"
```

### View Application Logs

```bash
python3 scripts/deploy_azure.py logs \
  --resource-group "rg-actionloop-staging" \
  --app actionloop-api
```

Follow logs in real-time:

```bash
python3 scripts/deploy_azure.py logs \
  --resource-group "rg-actionloop-staging" \
  --app actionloop-api \
  --follow
```

### Redeploy After Code Changes

If you make changes to the code and want to redeploy:

```bash
git add .
git commit -m "Your changes here"
python3 scripts/deploy_azure.py deploy
```

The script will rebuild images and update services without resetting the database or demo credentials.

## Step 7: Clean Up (Optional)

When you're done or want to free credits:

```bash
az group delete --name "rg-actionloop-staging" --yes
```

**Warning**: This permanently deletes all resources and data. Keep the local deployment state (`.local/azure-deployment-state-*.json`) backed up if you plan to restore.

## Costs and Azure for Students

| Component | Approx. Cost (1 month) | Student Impact |
|-----------|------------------------|-----------------|
| Container Apps | $20–40 | Covered by free credits |
| PostgreSQL (Standard_B1ms) | $30–50 | Covered by free credits |
| Azure Managed Redis | $10–20 | Covered by free credits |
| Storage and logs | $5–10 | Minimal |
| **Total** | **~$65–120/month** | Likely covered; monitor usage |

**Budget alerts**: Set up an Azure budget alert to avoid overages.

```bash
# Check current usage in Azure Portal:
# Home > Cost Management + Billing > Cost alerts
```

## Troubleshooting

### "Subscription not found" or login issues
- Run `az logout` then `az login` again
- Verify you're using the correct Azure for Students account
- Check subscription ID: `az account list --output table`

### Docker or image build errors
- Ensure Docker daemon is running: `docker ps`
- Verify 50+ GB free disk space
- Try: `docker system prune` to clear cache

### Deployment timeout or provider registration delays
- Wait a few minutes; some providers take time to register
- Retry the deployment: `python3 scripts/deploy_azure.py deploy`

### Cannot retrieve credentials
- Verify the resource group name and local state file exists
- Check: `ls -la .local/azure-deployment-state-*.json`

### Live AI still appears enabled
- Live AI is intentionally disabled to prevent unexpected charges
- To enable (requires Azure OpenAI setup), edit `.env` and redeploy

## Next Steps

1. **Review the data model** — See `docs/PHASE_5_DEMO.md` for the fictional scenario.
2. **Understand the architecture** — Read [`docs/OPERATIONS.md`](../.legacy/OPERATIONS.md).
3. **Explore reporting** — Try the new management-reporting module from the main navigation.
4. **Share feedback** — Document your experience and suggestions.

## Support and References

- **Full deployment guide**: [`docs/AZURE_DEPLOYMENT.md`](../.legacy/AZURE_DEPLOYMENT.md)
- **Demo walkthrough**: [`docs/DEMO_SCRIPT.md`](../guides/WORKLOAD_CASE.md)
- **Architecture overview**: [`README.md`](README.md)
- **Microsoft references**: 
  - [Azure for Students](https://azure.microsoft.com/education/students)
  - [Azure Container Apps docs](https://learn.microsoft.com/azure/container-apps/)
  - [Azure CLI reference](https://learn.microsoft.com/cli/azure/)

---

**Synthetic data notice**: All organizations, teams, observations, and recorded actions in this deployment are fictional. No real employee data or organizational outcomes are present. This is a demonstration and learning environment.
