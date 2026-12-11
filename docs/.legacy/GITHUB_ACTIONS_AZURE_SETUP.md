# GitHub Actions Azure Deployment Setup Guide

This guide explains how to set up GitHub Actions to automatically deploy ActionLoop AI to Azure for Students.

## Prerequisites

✅ GitHub repository: https://github.com/boratonAJ/ActionLoop-AI-V2  
✅ Azure for Students subscription: `6c2351bd-39c9-46fc-adcf-b28bbc593c9d`  
✅ Azure CLI installed locally  

---

## Step 1: Decide Authentication Method

You have two options for authenticating GitHub Actions with Azure:

### Option A: Federated Credentials (Recommended - Most Secure)

Federated credentials use OpenID Connect (OIDC) and don't require storing secrets.

**Benefits:**
- ✅ No long-lived credentials stored
- ✅ More secure
- ✅ Automatic credential rotation
- ✅ Industry best practice

**Setup:**
See "Option A Setup" section below.

### Option B: Service Principal with Secrets

Uses a service principal stored as GitHub secrets.

**Benefits:**
- ✅ Simpler immediate setup
- ✅ Works with Azure AD

**Setup:**
See "Option B Setup" section below.

---

## Option A: Federated Credentials Setup (RECOMMENDED)

### Step 1a: Create an Azure App Registration

```bash
# Set variables
SUBSCRIPTION_ID="6c2351bd-39c9-46fc-adcf-b28bbc593c9d"
REPO_OWNER="boratonAJ"
REPO_NAME="ActionLoop-AI-V2"

# Create app registration
az ad app create --display-name "ActionLoop-GitHub-Actions"

# Get the app ID (save this)
APP_ID=$(az ad app list --filter "displayName eq 'ActionLoop-GitHub-Actions'" --query "[0].id" -o tsv)
echo "App ID: $APP_ID"
```

### Step 1b: Create Service Principal

```bash
# Create service principal
az ad sp create --id $APP_ID

# Get the object ID
SP_OBJECT_ID=$(az ad sp show --id $APP_ID --query id -o tsv)
echo "Service Principal Object ID: $SP_OBJECT_ID"
```

### Step 1c: Assign Role to Service Principal

```bash
# Assign Contributor role to the subscription
az role assignment create \
  --role "Contributor" \
  --assignee $SP_OBJECT_ID \
  --scope /subscriptions/$SUBSCRIPTION_ID
```

### Step 1d: Configure Federated Credentials

```bash
# Get your GitHub org/repo info
GITHUB_ORG="boratonAJ"
GITHUB_REPO="ActionLoop-AI-V2"
GITHUB_BRANCH="main"

# Create federated credential for main branch
az ad app federated-credential create \
  --id $APP_ID \
  --parameters '{
    "name": "github-actions-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:'$GITHUB_ORG'/'$GITHUB_REPO':ref:refs/heads/'$GITHUB_BRANCH'",
    "audiences": ["api://AzureADTokenExchange"]
  }'

echo "✅ Federated credential created"
```

### Step 1e: Get Application ID and Tenant ID

```bash
# Get Application ID (Client ID)
CLIENT_ID=$APP_ID
echo "Client ID: $CLIENT_ID"

# Get Tenant ID
TENANT_ID=$(az account show --query tenantId -o tsv)
echo "Tenant ID: $TENANT_ID"
```

### Step 1f: Add GitHub Secrets

Go to: **GitHub Repository Settings > Secrets and variables > Actions > New repository secret**

Add these secrets:

```
AZURE_CLIENT_ID: <your-app-id-from-step-1a>
AZURE_TENANT_ID: <your-tenant-id-from-step-1e>
```

**Example:**
```
AZURE_CLIENT_ID: 12345678-1234-1234-1234-123456789012
AZURE_TENANT_ID: 87654321-4321-4321-4321-210987654321
```

---

## Option B: Service Principal with Secrets Setup

### Step 2a: Create Service Principal

```bash
SUBSCRIPTION_ID="6c2351bd-39c9-46fc-adcf-b28bbc593c9d"

az ad sp create-for-rbac \
  --name "ActionLoop-GitHub-Actions" \
  --role "Contributor" \
  --scope /subscriptions/$SUBSCRIPTION_ID
```

**Output will look like:**
```json
{
  "appId": "12345678-...",
  "displayName": "ActionLoop-GitHub-Actions",
  "password": "abcdefg...",
  "tenant": "87654321-..."
}
```

### Step 2b: Create GitHub Secret

Go to: **GitHub Repository Settings > Secrets and variables > Actions > New repository secret**

Create secret named `AZURE_CREDENTIALS`:

```
{
  "clientId": "<appId>",
  "clientSecret": "<password>",
  "subscriptionId": "6c2351bd-39c9-46fc-adcf-b28bbc593c9d",
  "tenantId": "<tenant>"
}
```

---

## Step 3: Verify Workflow File

The workflow file is located at:
```
.github/workflows/deploy-azure-student.yml
```

✅ Automatically triggers on push to `main` branch  
✅ Manual trigger available via GitHub UI  
✅ Includes all necessary pre-deployment checks  

---

## Step 4: Enable GitHub Actions

1. Go to your GitHub repository
2. Click on **Settings**
3. Click on **Actions > General**
4. Under "Actions permissions", ensure "Allow all actions" is selected
5. Click **Save**

---

## Step 5: Trigger Deployment

### Option A: Automatic (on code push)

Simply push to main:
```bash
git add .
git commit -m "Trigger deployment"
git push origin main
```

### Option B: Manual (GitHub UI)

1. Go to **Actions** tab
2. Click **"Deploy ActionLoop AI to Azure for Students"**
3. Click **"Run workflow"**
4. Configure options:
   - Resource Group: `rg-actionloop-staging` (or custom)
   - Region: `canadacentral` (or custom)
5. Click **"Run workflow"**

### Option C: Manual (GitHub CLI)

```bash
gh workflow run deploy-azure-student.yml \
  --ref main \
  -f resource_group=rg-actionloop-staging \
  -f region=canadacentral
```

---

## Step 6: Monitor Deployment

### In GitHub UI

1. Go to **Actions** tab
2. Click on the running workflow
3. Watch the logs in real-time

### In Azure Portal

1. Go to https://portal.azure.com
2. Search for resource groups
3. Find `rg-actionloop-staging`
4. Click on it to see resources

### Via Azure CLI

```bash
# Check resource group
az group show --name rg-actionloop-staging

# List resources
az resource list --resource-group rg-actionloop-staging

# Check container app status
az containerapp show --name actionloop-api --resource-group rg-actionloop-staging
```

---

## Step 7: Access Your Application

After deployment completes:

```bash
# Get application URL
python3 scripts/deploy_azure.py status --resource-group rg-actionloop-staging

# Get demo credentials
python3 scripts/deploy_azure.py credentials --resource-group rg-actionloop-staging
```

Then:
1. Open the URL in your browser
2. Sign in with `admin@actionloop.local`
3. Use the password from the credentials output

---

## Troubleshooting

### "Authentication failed"

**Solution:**
1. Verify secrets are set correctly in GitHub Settings
2. For Federated Credentials:
   - Verify `AZURE_CLIENT_ID` and `AZURE_TENANT_ID` are correct
   - Ensure federated credential is configured with correct repo/branch
3. For Service Principal:
   - Verify `AZURE_CREDENTIALS` JSON is properly formatted
   - Ensure service principal has Contributor role

### "Resource group already exists"

**Solution:** This is normal - the workflow checks and reuses existing resource group. No action needed.

### "Deployment timeout"

**Solution:**
1. Azure resources can take 10-15 minutes to deploy
2. Wait for the workflow to complete
3. Check Azure Portal for resource status
4. If still failing after 30 minutes, check Azure service health

### "Docker or build errors"

**Solution:**
1. Ensure all required files are committed to GitHub
2. Verify docker-compose.yml is valid
3. Check Docker image size
4. Review workflow logs for specific errors

---

## Workflow Trigger Rules

The workflow automatically triggers when:
- ✅ Code pushed to `main` branch
- ✅ Changes to: services/, apps/, scripts/, infrastructure/, docker-compose.yml, or .github/workflows/deploy-azure-student.yml

Manual trigger:
- ✅ Anytime via GitHub Actions UI
- ✅ Or via GitHub CLI

---

## Disabling Auto-Deploy

If you want to disable automatic deployment:

**Option 1:** Remove the `on: push` trigger from the workflow file and keep only `workflow_dispatch`

**Option 2:** Temporarily disable the workflow:
1. Go to **Actions** tab
2. Click on the workflow
3. Click **...** menu
4. Click **Disable workflow**

---

## Security Best Practices

✅ Use Federated Credentials instead of storing secrets  
✅ Regularly rotate service principal credentials  
✅ Limit resource access with specific roles  
✅ Use separate resource groups for dev/staging/prod  
✅ Monitor deployment logs for errors  
✅ Enable audit logging in Azure  

---

## Workflow Files

| File | Purpose |
|------|---------|
| `.github/workflows/deploy-azure-student.yml` | Azure for Students deployment |
| `.github/workflows/deploy-aws.yml` | AWS deployment (existing) |
| `.github/workflows/contracts.yml` | Contract testing (existing) |

---

## Useful Commands

```bash
# View workflow run
gh run view <run-id>

# View workflow run logs
gh run view <run-id> --log

# List all workflow runs
gh run list --workflow deploy-azure-student.yml

# Cancel a running workflow
gh run cancel <run-id>

# Rerun a workflow
gh run rerun <run-id>
```

---

## Support & References

📖 GitHub Actions Azure Login: https://github.com/azure/login  
📖 Azure AD App Registration: https://docs.microsoft.com/azure/active-directory/develop/app-objects-and-service-principals  
📖 Federated Credentials: https://docs.microsoft.com/azure/active-directory/workload-identities/workload-identity-federation  
📖 Workflow Syntax: https://docs.github.com/actions/using-workflows/workflow-syntax-for-github-actions  

---

**Next:** Set up your secrets and trigger your first deployment! 🚀
