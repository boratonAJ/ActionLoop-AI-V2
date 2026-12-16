# Optional Docker and hosting setup

The course demonstration runs locally through the [native launcher](../../README.md#run-locally). The same repository also supports Docker Compose on a suitable local machine, on-premises server, or hosted virtual machine. The validation workflow tests the stack separately from provider deployment workflows.

## Containerized local preview

Use Python 3.13, Docker Engine or Desktop, and Compose v2 with support for `env_file.format: raw`. First build needs access to the configured dependency and image registries. From the repository root:

```bash
python -m pip install -r services/api/requirements-core.txt
python scripts/deploy.py local
```

The launcher generates installation-specific settings, builds the stack, waits for PostgreSQL and Redis, and runs the migration and initializer with the generated account credentials. Open [the local sign-in page](http://localhost:8080/sign-in). Native and Compose previews use the same web port by default, so stop the native process before starting Compose. Keep the local credential and environment files private.

```bash
python scripts/deploy.py local --action status
python scripts/deploy.py local --action down
```

The down command preserves named volumes. See [target acceptance and recovery](../release-v2/DEPLOYMENT_AND_ACCEPTANCE.md) for container checks and the PostgreSQL backup and restore procedure.

The base Compose file and overlays are in [deployment/compose](../../deployment/compose/). For direct Compose commands, run from the repository root and pass `--project-directory .` to preserve the original project name and resolve paths relative to the repository:

```bash
docker compose --project-directory . -f deployment/compose/docker-compose.yml config --quiet
```

Include `-f deployment/compose/compose.resources.yml` for the optional resource overlay, or `-f deployment/compose/compose.production.yml` for production. Pass the corresponding `--env-file` when using a non-default configuration.

## Shared service on a suitable host

Use a maintained Docker-capable host, DNS for the service, persistent volumes, protected secrets, and backups. Set up network access for intended users and restrict administrative access. The production overlay uses a Caddy HTTPS edge and secure cookies. Keep internal application, database, and Redis ports private. Replace the reserved example name with your actual domain:

```bash
python scripts/deploy.py production --domain actionloop.example.org
```

Check DNS and certificate issuance, authentication, isolation, recovery, and retention on that host before inviting users. The templates describe a single-host topology. The course dataset and accounts remain fictional. Use a reviewed data and identity setup for organizational use. Live model access and semantic downloads are explicit optional configurations.

## Provider references

The provider-specific scripts, infrastructure and workflows remain available as references. Each cloud workflow uses `workflow_dispatch` and requires a deliberate invocation by an authorized operator.

- [AWS](AWS.md) and [AWS Learner Lab](AWS_LEARNER_LAB.md)
- [Azure](AZURE.md)
- [Oracle Cloud Infrastructure](OCI.md)
