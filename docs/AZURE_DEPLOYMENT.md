# Azure staging deployment

This deployment pack provisions a **synthetic staging** environment in Canada Central using Azure Container Apps, Azure Database for PostgreSQL Flexible Server, Azure Managed Redis, Key Vault, Azure Files, and Azure Container Registry. It does not configure OpenAI or external connectors, and it is not production acceptance.

## What gets deployed

| Component | Purpose |
| --- | --- |
| `actionloop-web` | Public HTTPS frontend and same-origin API proxy |
| `actionloop-api` | Internal API |
| `source-simulator` | Internal synthetic source API |
| `actionloop-worker`, `actionloop-scheduler` | Background jobs |
| `actionloop-initialize` | Manual Container Apps Job for migrations, database permissions, and synthetic bootstrap |
| PostgreSQL Flexible Server | Private database, with `vector` and `pgcrypto` extensions enabled |
| Azure Managed Redis | Private TLS endpoint for Celery |
| Azure Files | Shared `/app/.local` artifacts |
| Key Vaults | Separate runtime and bootstrap secrets |
| ACR and Log Analytics | Private-image authentication and Container Apps logs |

PostgreSQL and Redis are private to the virtual network. The web app is publicly reachable; the API and simulator have internal ingress only. The API's live-AI switch is off, and no provider API keys are created or required.

The Azure Files share uses the Container Apps environment's system identity for SMB authentication. Microsoft currently documents managed-identity SMB mounts as a preview feature; verify its availability and support for the target region before provisioning.

## Prerequisites and permissions

- An Azure subscription with `Microsoft.App`, `Microsoft.Cache`, `Microsoft.ContainerRegistry`, `Microsoft.DBforPostgreSQL`, `Microsoft.KeyVault`, `Microsoft.ManagedIdentity`, `Microsoft.Network`, `Microsoft.OperationalInsights`, and `Microsoft.Storage` resource providers available.
- Azure CLI, with permission to register those providers.
- Permission to create the listed resources and role assignments. This generally requires `Contributor` plus `Role Based Access Control Administrator` or `User Access Administrator` at the deployment scope. The script grants the signed-in principal scoped `AcrPush` and Key Vault secret-management roles.
- Azure directory permission for the CLI to resolve the signed-in principal ID. If this isn't available (for example, in some service-principal setups), provide `--deployer-object-id`.
- Docker running locally, Node.js/npm, Git, and Python 3.
- Region quota and availability for PostgreSQL Flexible Server `Standard_B1ms` and Azure Managed Redis `Balanced_B0`. Azure SKU availability can vary by subscription and region.

The script installs/updates the Azure CLI Bicep and Container Apps tooling, registers required providers, and builds Linux/AMD64 images locally. The initial resource deployment can take several minutes.

## Deploy

Sign in and select the intended subscription:

```sh
az login
az account set --subscription "<subscription-id>"
az account show
```

Start the deployment from the repository root:

```sh
python scripts/deploy_azure.py deploy
```

Optional parameters:

```sh
python scripts/deploy_azure.py deploy \
  --subscription "<subscription-id>" \
  --deployer-object-id "<object-id-if-needed>" \
  --resource-group "rg-actionloop-staging" \
  --location "canadacentral"
```

The orchestrator creates the resource group, deploys infrastructure, grants managed identities access to Key Vault/ACR/Azure Files, builds and pushes images, writes generated secrets to Key Vault, runs the initialization job, deploys the applications, and checks `/api/health`.

The generated passwords, JWT key, and simulator token are stored locally in a scope-specific `.local/azure-deployment-state-<hash>.json` file with mode `0600`. Keep this file private and backed up: repeat deployments use it to preserve the database and login credentials. Do not commit it, share it, or delete it while the Azure deployment is in use. Azure Key Vault holds the runtime and bootstrap copies of the required secrets. If the state is missing while the infrastructure deployment still exists, the script stops rather than rotate secrets and lock out the database.

## Operations

```sh
python scripts/deploy_azure.py status --resource-group rg-actionloop-staging
python scripts/deploy_azure.py logs --resource-group rg-actionloop-staging --app actionloop-api
python scripts/deploy_azure.py logs --resource-group rg-actionloop-staging --app actionloop-api --follow
```

Print the generated synthetic demo-account passwords only when needed and only to a trusted local terminal:

```sh
python scripts/deploy_azure.py credentials --resource-group rg-actionloop-staging
```

The command prints the credential JSON to standard output. Treat the output as a password file. The accounts and all seeded organization data are fictional.

Application logs can contain user-entered content. Review them locally and don't share them publicly.

To redeploy after a code change, run the `deploy` command again from the same checkout and machine. It reuses the saved local state and creates a new image tag. There is no automated database rollback; review Container Apps revisions and retain a tested database backup before schema changes.

## Cost, cleanup, and limitations

PostgreSQL, Azure Managed Redis, Azure Files, Log Analytics ingestion/retention, Container Apps consumption, ACR storage, private endpoints, and outbound networking can incur charges. Check current regional pricing before deploying; the Redis and PostgreSQL instances are not merely local emulators and may continue to incur cost while idle.

To tear down this isolated staging resource group:

```sh
az group delete --name rg-actionloop-staging --yes
```

Confirm the deletion has completed before removing the local deployment state. Key Vault soft-delete and purge-protection policies may retain deleted vaults during their recovery period.

This is a staging topology and has not been through production acceptance, disaster-recovery testing, load testing, or a full regional quota review. Do not place real employee data or production credentials in it. Review Azure resource availability, network policy, access assignments, backups, monitoring, and application security before any production use.

## Microsoft references

- [Azure Container Apps Azure Files mounts](https://learn.microsoft.com/azure/container-apps/storage-mounts-azure-files)
- [Managed identity image pulls from ACR](https://learn.microsoft.com/azure/container-apps/managed-identity-image-pull)
- [Azure Managed Redis private link](https://learn.microsoft.com/azure/redis/private-link)
