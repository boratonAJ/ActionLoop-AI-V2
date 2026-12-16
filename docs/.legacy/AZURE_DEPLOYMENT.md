# Azure staging deployment

This deployment pack provisions a **synthetic staging** environment in Canada Central using Azure Container Apps, Azure Database for PostgreSQL Flexible Server, Azure Managed Redis, Key Vault, Azure Files, and Azure Container Registry. Live AI starts disabled. The hosted workspace uses fictional data and is intended for demonstration.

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

PostgreSQL and Redis are private to the virtual network. The web app is reachable over HTTPS and requires a workspace sign-in. The API and simulator have internal ingress only. The workflow runs with local analytics until a provider is configured.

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

## Azure Portal: infrastructure stage

Portal access does not imply that Azure CLI sign-in is permitted. If your tenant blocks CLI authentication, keep that policy in place and use your authorized Portal session.

The templates can be compiled locally without signing in to Azure:

```sh
az bicep install
az bicep build --file infrastructure/azure/main.bicep --outfile /tmp/actionloop-infrastructure.json
az bicep build --file infrastructure/azure/initialize.bicep --outfile /tmp/actionloop-initialize.json
az bicep build --file infrastructure/azure/apps.bicep --outfile /tmp/actionloop-apps.json
```

Compilation checks template syntax and types; it does not verify subscription permissions, resource-provider registration, supported API versions, regional quotas, preview availability, or Azure for Students offer eligibility.

The Consumption environment workload profile must not specify `minimumCount` or `maximumCount`; application replica limits are configured separately in the apps template. If Redis validation reports `CacheCapacityUnavailable`, retrying an unchanged template does not resolve the reported capacity shortage. Review an alternative SKU or region and its pricing before changing the deployment.

1. In Azure Portal, search for **Deploy a custom template**.
2. Select **Build your own template in the editor**, then **Load file**, and upload `actionloop-infrastructure.json`. Save the template.
3. Select the intended subscription, a dedicated resource group such as `rg-actionloop-staging`, and **Canada Central**. Do not select an unrelated application's resource group.
4. Keep `namePrefix` as `actionlp` and `location` as `canadacentral`. Enter a strong, independently generated PostgreSQL administrator password directly in the secure parameter field; retain it in your password manager, not chat or source control.
5. Select **Review + create** and inspect validation, the resource list, and applicable pricing. Resolve any offer, quota, API-version, or preview-feature errors before proceeding. Deploy only after approving the recurring charges.
6. Wait for the deployment to succeed, then retain its **Outputs** and review each resource's provisioning state.

**This is infrastructure only, not a running application.** Before deploying the other two templates, you still need to:

- Grant scoped image-pull and secret-read permissions to the runtime/bootstrap identities, and configure the environment identity's Azure Files permissions and mount.
- Build and push the Linux/AMD64 API and web images through an authorized registry workflow.
- Populate both Key Vaults with the generated runtime/bootstrap secrets, preserving the PostgreSQL administrator password chosen above.
- Deploy `actionloop-initialize.json` with the infrastructure outputs and image tag, start the job, and verify successful migrations and bootstrap.
- Deploy `actionloop-apps.json`, then verify HTTPS health, login, background jobs, and shared artifacts.

The Python orchestrator performs those steps only with authorized CLI authentication; it is not a Portal automation tool. A Portal-created deployment has no orchestrator-generated local secret state. Do not subsequently run `deploy` against it expecting automatic adoption: the CLI workflow refuses an existing `actionloop-infrastructure` deployment without matching local state, and differently named Portal deployments are not covered by that check. Complete the manually managed workflow without mixing credential ownership.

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

For browser sign-in, hosted workflow verification and optional OpenAI or Azure OpenAI settings, use the [hosted prototype guide](HOSTED_PROTOTYPE.md).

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
