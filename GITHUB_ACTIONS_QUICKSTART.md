# 🚀 GitHub Actions Azure Deployment - Quick Start

**Deploy ActionLoop AI to Azure for Students automatically via GitHub Actions**

---

## ⚡ 5-Minute Setup

### Step 1: Create Azure Federated Credentials (Recommended)

```bash
# Variables
SUBSCRIPTION_ID="6c2351bd-39c9-46fc-adcf-b28bbc593c9d"
REPO_OWNER="boratonAJ"
REPO_NAME="ActionLoop-AI-V2"

# 1. Create app registration
az ad app create --display-name "ActionLoop-GitHub-Actions"

# 2. Get App ID
APP_ID=$(az ad app list --filter "displayName eq 'ActionLoop-GitHub-Actions'" --query "[0].id" -o tsv)

# 3. Create service principal
az ad sp create --id $APP_ID

# 4. Get SP Object ID
SP_OBJECT_ID=$(az ad sp show --id $APP_ID --query id -o tsv)

# 5. Assign Contributor role
az role assignment create \
  --role "Contributor" \
  --assignee $SP_OBJECT_ID \
  --scope /subscriptions/$SUBSCRIPTION_ID

# 6. Create federated credential
az ad app federated-credential create \
  --id $APP_ID \
  --parameters '{
    "name": "github-actions-main",
    "issuer": "https://token.actions.githubusercontent.com",
    "subject": "repo:'$REPO_OWNER'/'$REPO_NAME':ref:refs/heads/main",
    "audiences": ["api://AzureADTokenExchange"]
  }'

# 7. Get Tenant ID
TENANT_ID=$(az account show --query tenantId -o tsv)

# 8. Display values to save
echo "✅ Setup complete! Save these values:"
echo "AZURE_CLIENT_ID: $APP_ID"
echo "AZURE_TENANT_ID: $TENANT_ID"
```

### Step 2: Add GitHub Secrets

1. Go to: **GitHub > Settings > Secrets and variables > Actions**
2. Click **New repository secret**
3. Add:
   - Name: `AZURE_CLIENT_ID`
   - Value: `<your-app-id>`
4. Click **Add secret**
5. Repeat for `AZURE_TENANT_ID`

---

## 🎯 Deploy Now

### Option A: Automatic (Push to Main)

```bash
# Make a change and push
git add .
git commit -m "Trigger deployment"
git push origin main

# Then go to GitHub > Actions to watch the deployment
```

### Option B: Manual (GitHub UI)

1. Go to: **GitHub > Actions**
2. Click: **"Deploy ActionLoop AI to Azure for Students"**
3. Click: **"Run workflow"**
4. Configure options (or use defaults)
5. Click: **"Run workflow"**
6. Watch logs in real-time

### Option C: Manual (CLI)

```bash
gh workflow run deploy-azure-student.yml --ref main
```

---

## 📊 Monitor Deployment

### In GitHub Actions

```
Actions tab > Deploy ActionLoop... > Watch logs
```

### In Azure Portal

```
https://portal.azure.com
> Resource Groups
> rg-actionloop-staging
```

### Via CLI

```bash
# Check status
python3 scripts/deploy_azure.py status --resource-group rg-actionloop-staging

# View logs
python3 scripts/deploy_azure.py logs --resource-group rg-actionloop-staging --app actionloop-api
```

---

## 🔐 Security Options

### Option 1: Federated Credentials (Recommended)
✅ No secrets stored  
✅ Automatic rotation  
✅ Most secure  
✅ See Step 1 above

### Option 2: Service Principal with Secrets
✅ Simpler setup  
✅ Uses stored credentials  
⚠️ Less secure than federated

```bash
# Create service principal
az ad sp create-for-rbac \
  --name "ActionLoop-GitHub-Actions" \
  --role "Contributor" \
  --scope /subscriptions/6c2351bd-39c9-46fc-adcf-b28bbc593c9d

# Then add AZURE_CREDENTIALS secret to GitHub with the JSON output
```

---

## 🎮 Workflow Options

### Manual Workflow Dispatch

When you run the workflow manually, you can customize:

```yaml
Inputs:
  resource_group:  rg-actionloop-staging (default)
  region:          canadacentral (default)
```

Change these before running to deploy to different locations.

---

## ✅ Deployment Workflow Steps

The GitHub Actions workflow:

1. ✅ Checks out code from main branch
2. ✅ Sets up Python and Azure CLI
3. ✅ Authenticates with Azure (using your secrets)
4. ✅ Verifies all prerequisites
5. ✅ Creates/verifies resource group
6. ✅ Validates Docker configuration
7. ✅ Runs the deployment script
8. ✅ Retrieves application URLs and credentials
9. ✅ Saves deployment summary
10. ✅ Shows success/failure notifications

---

## 📋 What Gets Deployed

✅ Complete ActionLoop AI application  
✅ FastAPI backend services  
✅ React frontend application  
✅ Database with seed data  
✅ AI/ML components  
✅ All microservices  
✅ Monitoring and logging  

---

## 🔗 Access Your App

After deployment completes:

```bash
# Get status and URL
python3 scripts/deploy_azure.py status --resource-group rg-actionloop-staging

# Get demo credentials
python3 scripts/deploy_azure.py credentials --resource-group rg-actionloop-staging
```

Then:
1. Open the URL in your browser
2. Sign in with: `admin@actionloop.local`
3. Use the password from credentials output

---

## 🧹 Clean Up

```bash
# Delete the resource group (all resources deleted)
az group delete --name rg-actionloop-staging --yes
```

---

## 🆘 Troubleshooting

### "Authentication failed"

**Check:**
```bash
# Verify secrets exist
gh secret list

# Verify app registration
az ad app list --filter "displayName eq 'ActionLoop-GitHub-Actions'"

# Verify service principal
az ad sp list --filter "displayName eq 'ActionLoop-GitHub-Actions'"
```

### "Deployment timeout"

**Wait:** Azure deployment takes 10-15 minutes. If it exceeds 30 minutes:
1. Check Azure Portal for resource status
2. Check workflow logs for errors
3. Manually check: `python3 scripts/deploy_azure.py status --resource-group rg-actionloop-staging`

### "Docker build failed"

**Check:**
1. All files are committed to GitHub
2. docker-compose.yml exists in root
3. Services can be pulled from registry

---

## 📚 Full Documentation

For complete setup details with security best practices:
👉 [`docs/GITHUB_ACTIONS_AZURE_SETUP.md`](docs/GITHUB_ACTIONS_AZURE_SETUP.md)

---

## 🎯 Next Steps

1. ✅ Set up Federated Credentials (see Step 1 above)
2. ✅ Add GitHub Secrets (see Step 2 above)
3. ✅ Trigger your first deployment (see Deploy Now section)
4. ✅ Monitor in GitHub Actions tab
5. ✅ Access your application
6. ✅ Share with team members

---

## 🔄 Workflow Triggers

Automatically deploys when:
- ✅ Code pushed to `main` branch
- ✅ Changes to services/, apps/, scripts/, infrastructure/, docker-compose.yml

Manual triggers:
- ✅ GitHub Actions UI (Run workflow)
- ✅ GitHub CLI (`gh workflow run`)

---

## 📖 Workflow File

Located at: `.github/workflows/deploy-azure-student.yml`

**Automatically:** Triggers on push to main  
**Manually:** GitHub UI or CLI  
**Features:**
- Pre-deployment validation
- Docker configuration check
- Deployment status monitoring
- Credentials retrieval
- Error notifications
- Deployment summary artifact

---

## 🚀 Summary

```
1. Create Azure credentials (5 minutes)
2. Add GitHub Secrets (2 minutes)
3. Push to main or manually trigger workflow (1 click)
4. Wait 10-15 minutes for deployment
5. Access your application
6. ✅ Done!
```

**Total Setup Time:** ~10 minutes  
**Deployment Time:** ~15 minutes  
**Total Time to Production:** ~25 minutes  

---

**Repository:** https://github.com/boratonAJ/ActionLoop-AI-V2  
**Workflow:** `.github/workflows/deploy-azure-student.yml`  
**Setup Guide:** `docs/GITHUB_ACTIONS_AZURE_SETUP.md`

🎉 **Ready to deploy to Azure for Students!**
