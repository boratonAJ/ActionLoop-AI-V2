"""Provision and deploy the synthetic staging stack to Azure Container Apps."""
from __future__ import annotations

import argparse
import ast
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import tempfile
import time
from urllib.parse import quote
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
AZURE_DIR = ROOT / 'infrastructure' / 'azure'
INFRA_DEPLOYMENT = 'actionloop-infrastructure'
APPS_DEPLOYMENT = 'actionloop-apps'
INIT_DEPLOYMENT = 'actionloop-initialize'
DEFAULT_REGION = 'canadacentral'
APP_PREFIX = 'actionloop'


class DeployError(RuntimeError):
    pass


def run(command, *, cwd=ROOT, check=True, stream=False):
    options = {'cwd': cwd, 'text': True}
    if not stream:
        options['capture_output'] = True
    result = subprocess.run([str(part) for part in command], **options)
    if check and result.returncode:
        detail = '' if result.stderr is None else result.stderr.strip()[-3000:]
        message = f'Command failed: {Path(command[0]).name} (exit {result.returncode}).'
        if detail:
            message += f'\n{detail}'
        raise DeployError(message)
    return result


def run_json(command):
    result = run(command)
    try:
        return json.loads(result.stdout)
    except json.JSONDecodeError as exc:
        raise DeployError(f'Expected JSON output from {Path(command[0]).name}.') from exc


def write_private_json(value):
    handle = tempfile.NamedTemporaryFile(
        mode='w',
        encoding='utf-8',
        prefix='actionloop-azure-',
        suffix='.json',
        delete=False,
    )
    try:
        os.chmod(handle.name, 0o600)
        json.dump(value, handle)
        handle.flush()
    finally:
        handle.close()
    return Path(handle.name)


def deploy_template(resource_group, deployment_name, template, parameters):
    parameter_file = write_private_json({
        '$schema': 'https://schema.management.azure.com/schemas/2019-04-01/deploymentParameters.json#',
        'contentVersion': '1.0.0.0',
        'parameters': {key: {'value': value} for key, value in parameters.items()},
    })
    try:
        result = run_json([
            'az', 'deployment', 'group', 'create',
            '--resource-group', resource_group,
            '--name', deployment_name,
            '--template-file', str(AZURE_DIR / template),
            '--parameters', f'@{parameter_file}',
            '--query', 'properties.outputs',
            '--output', 'json',
            '--only-show-errors',
        ])
    finally:
        parameter_file.unlink(missing_ok=True)
    if not isinstance(result, dict):
        raise DeployError(f'No deployment outputs were returned for {deployment_name}.')
    if any(not isinstance(item, dict) or 'value' not in item for item in result.values()):
        raise DeployError(f'Deployment {deployment_name} returned malformed outputs.')
    return {name: item['value'] for name, item in result.items()}


def state_path(subscription_id, resource_group):
    scope_hash = hashlib.sha256(
        f'{subscription_id.lower()}/{resource_group.lower()}'.encode()
    ).hexdigest()[:12]
    return ROOT / '.local' / f'azure-deployment-state-{scope_hash}.json'


def save_state(path, state):
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    data = json.dumps(state, indent=2).encode('utf-8')
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(descriptor, 'wb') as stream:
        stream.write(data)


def load_state(path):
    if path.exists():
        try:
            os.chmod(path, 0o600)
        except OSError as exc:
            raise DeployError(f'Cannot restrict permissions on local Azure state file {path}.') from exc
        try:
            state = json.loads(path.read_text(encoding='utf-8'))
        except (OSError, json.JSONDecodeError) as exc:
            raise DeployError(f'Cannot read private deployment state at {path}.') from exc
        if not isinstance(state, dict):
            raise DeployError('Azure deployment state must be a JSON object.')
        required = {
            'postgres_admin_password',
            'postgres_app_password',
            'jwt_secret',
            'source_simulator_token',
            'seed_credentials',
        }
        missing = required.difference(state)
        if missing:
            raise DeployError('Local Azure deployment state is incomplete; do not delete it before recovery.')
        expected_accounts = set(synthetic_account_emails())
        credentials = state['seed_credentials']
        secret_names = required - {'seed_credentials'}
        if (
            any(not isinstance(state[name], str) or not state[name] for name in secret_names)
            or not isinstance(credentials, dict)
            or set(credentials) != expected_accounts
            or any(not isinstance(password, str) or not password for password in credentials.values())
        ):
            raise DeployError(
                'Synthetic accounts changed since the Azure state was created. Back up the state, '
                'then regenerate credentials only if resetting the staging database.'
            )
        return state
    state = {
        'postgres_admin_password': generate_postgres_password(),
        'postgres_app_password': generate_postgres_password(),
        'jwt_secret': secrets.token_urlsafe(64),
        'source_simulator_token': secrets.token_urlsafe(32),
        'seed_credentials': generate_seed_credentials(),
    }
    save_state(path, state)
    return state


def generate_postgres_password():
    characters = [
        secrets.choice('abcdefghijklmnopqrstuvwxyz'),
        secrets.choice('ABCDEFGHIJKLMNOPQRSTUVWXYZ'),
        secrets.choice('0123456789'),
        '!',
        *secrets.token_urlsafe(44),
    ]
    secrets.SystemRandom().shuffle(characters)
    return ''.join(characters)


def synthetic_account_emails():
    source = (ROOT / 'services' / 'api' / 'app' / 'seed.py').read_text(encoding='utf-8')
    module = ast.parse(source)
    accounts_node = next(
        (
            node.value
            for node in module.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == 'ACCOUNTS' for target in node.targets)
        ),
        None,
    )
    if not isinstance(accounts_node, ast.List) or not accounts_node.elts:
        raise DeployError('Could not locate the synthetic account list in app.seed.')
    emails = []
    for account in accounts_node.elts:
        if not isinstance(account, ast.Tuple) or not account.elts:
            raise DeployError('Synthetic account entries in app.seed must be tuples.')
        email = account.elts[0]
        if not isinstance(email, ast.Constant) or not isinstance(email.value, str):
            raise DeployError('Synthetic account email addresses must be string literals.')
        emails.append(email.value)
    if len(set(emails)) != len(emails):
        raise DeployError('Synthetic account email addresses must be unique.')
    return emails


def generate_seed_credentials():
    return {
        email: secrets.token_urlsafe(24)
        for email in synthetic_account_emails()
    }


def set_secret(vault_name, name, value):
    secret_file = tempfile.NamedTemporaryFile(
        mode='w',
        encoding='utf-8',
        prefix='actionloop-secret-',
        delete=False,
    )
    try:
        os.chmod(secret_file.name, 0o600)
        secret_file.write(value)
        secret_file.flush()
    finally:
        secret_file.close()
    try:
        run([
            'az', 'keyvault', 'secret', 'set',
            '--vault-name', vault_name,
            '--name', name,
            '--file', secret_file.name,
            '--output', 'none',
            '--only-show-errors',
        ])
    finally:
        Path(secret_file.name).unlink(missing_ok=True)


def get_secret(vault_name, name):
    result = run([
        'az', 'keyvault', 'secret', 'show',
        '--vault-name', vault_name,
        '--name', name,
        '--query', 'value',
        '--output', 'tsv',
        '--only-show-errors',
    ], check=False)
    if result.returncode:
        detail = result.stderr.strip()[-2000:] if result.stderr else ''
        message = f'Unable to read secret {name!r} from Key Vault {vault_name!r}.'
        if detail:
            message += f'\n{detail}'
        raise DeployError(message)
    return result.stdout.rstrip('\r\n')


def assign_role(scope, principal_id, role, principal_type='ServicePrincipal'):
    command = [
        'az', 'role', 'assignment', 'create',
        '--assignee-object-id', principal_id,
    ]
    if principal_type:
        command.extend(['--assignee-principal-type', principal_type])
    command.extend([
        '--role', role,
        '--scope', scope,
        '--output', 'none',
        '--only-show-errors',
    ])
    result = run(command, check=False)
    if result.returncode and 'RoleAssignmentExists' not in result.stderr:
        detail = result.stderr.strip()[-3000:]
        raise DeployError(f'Unable to assign Azure role {role!r} to {principal_id!r}.\n{detail}')


def signed_in_principal(override=None):
    identity = run_json(['az', 'account', 'show', '--query', 'user', '--output', 'json'])
    if not isinstance(identity, dict):
        raise DeployError('Azure CLI did not return the signed-in principal details.')
    principal_type = {
        'user': 'User',
        'servicePrincipal': 'ServicePrincipal',
        'managedIdentity': 'ServicePrincipal',
    }.get(identity.get('type'))
    if override:
        return override, principal_type
    name = identity.get('name')
    if identity.get('type') == 'user':
        command = ['az', 'ad', 'signed-in-user', 'show', '--query', 'id', '--output', 'tsv']
    elif identity.get('type') in ('servicePrincipal', 'managedIdentity') and name:
        command = ['az', 'ad', 'sp', 'show', '--id', name, '--query', 'id', '--output', 'tsv']
    else:
        raise DeployError('Cannot identify the signed-in Azure principal; pass --deployer-object-id.')
    principal_id = run(command).stdout.strip()
    if not principal_id:
        raise DeployError('Azure CLI returned an empty signed-in principal ID.')
    return principal_id, principal_type


def check_build_tools():
    missing = [tool for tool in ('npm', 'node', 'docker', 'git') if not shutil.which(tool)]
    if missing:
        raise DeployError(f'Install the required deployment tools: {", ".join(missing)}.')
    run(['docker', 'info', '--format', '{{.ServerVersion}}'])


def prepare_cli(subscription, *, provision=False):
    if not shutil.which('az'):
        raise DeployError('Install Azure CLI, sign in with `az login`, then rerun this command.')
    if subscription:
        run(['az', 'account', 'set', '--subscription', subscription, '--only-show-errors'])
    subscription_id = run([
        'az', 'account', 'show',
        '--query', 'id',
        '--output', 'tsv',
        '--only-show-errors',
    ]).stdout.strip()
    extensions = run_json(['az', 'extension', 'list', '--output', 'json'])
    if provision or not any(extension.get('name') == 'containerapp' for extension in extensions):
        run(['az', 'extension', 'add', '--name', 'containerapp', '--upgrade', '--only-show-errors'])
    if not provision:
        return subscription_id
    run(['az', 'bicep', 'install', '--only-show-errors'])
    for provider in (
        'Microsoft.App',
        'Microsoft.Cache',
        'Microsoft.ContainerRegistry',
        'Microsoft.DBforPostgreSQL',
        'Microsoft.KeyVault',
        'Microsoft.ManagedIdentity',
        'Microsoft.Network',
        'Microsoft.OperationalInsights',
        'Microsoft.Storage',
    ):
        run(['az', 'provider', 'register', '--namespace', provider, '--only-show-errors'])
    deadline = time.monotonic() + 900
    pending = set((
        'Microsoft.App',
        'Microsoft.Cache',
        'Microsoft.ContainerRegistry',
        'Microsoft.DBforPostgreSQL',
        'Microsoft.KeyVault',
        'Microsoft.ManagedIdentity',
        'Microsoft.Network',
        'Microsoft.OperationalInsights',
        'Microsoft.Storage',
    ))
    while pending and time.monotonic() < deadline:
        for provider in tuple(pending):
            state = run([
                'az', 'provider', 'show',
                '--namespace', provider,
                '--query', 'registrationState',
                '--output', 'tsv',
                '--only-show-errors',
            ]).stdout.strip()
            if state == 'Registered':
                pending.remove(provider)
        if pending:
            time.sleep(10)
    if pending:
        raise DeployError(f'Azure resource providers did not register in time: {", ".join(sorted(pending))}.')
    return subscription_id


def build_and_push(registry_name, registry_login_server, tag):
    web = ROOT / 'apps' / 'web'
    run([
        'npm', 'install', '--no-audit', '--no-fund', '--no-package-lock',
    ], cwd=web, stream=True)
    run(['npm', 'run', 'build:production'], cwd=web, stream=True)
    run(['npm', 'run', 'typecheck'], cwd=web, stream=True)
    run(['az', 'acr', 'login', '--name', registry_name, '--only-show-errors'])
    api_image = f'{registry_login_server}/actionloop-api:{tag}'
    web_image = f'{registry_login_server}/actionloop-web:{tag}'
    run(['docker', 'build', '--platform', 'linux/amd64', '--file', 'services/api/Dockerfile', '--tag', api_image, '.'], stream=True)
    run(['docker', 'build', '--platform', 'linux/amd64', '--file', 'infrastructure/nginx/Dockerfile.azure', '--tag', web_image, '.'], stream=True)
    run(['docker', 'push', api_image], stream=True)
    run(['docker', 'push', web_image], stream=True)


def image_tag():
    revision = run(['git', 'rev-parse', '--short=12', 'HEAD']).stdout.strip()
    timestamp = datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')
    return f'r{revision}{timestamp}{secrets.token_hex(2)}'


def setup_file_share(resource_group, outputs):
    storage_name = outputs['storageAccountName']
    environment_name = outputs['containerEnvironmentName']
    assign_role(
        f"/subscriptions/{outputs['subscriptionId']}"
        f"/resourceGroups/{resource_group}/providers/Microsoft.Storage/storageAccounts/{storage_name}",
        outputs['containerEnvironmentPrincipalId'],
        'Storage File Data SMB MI Admin',
    )
    wait_for_role_assignments()
    run([
        'az', 'storage', 'account', 'update',
        '--resource-group', resource_group,
        '--name', storage_name,
        '--enable-smb-oauth', 'true',
        '--only-show-errors',
        '--output', 'none',
    ])
    run([
        'az', 'containerapp', 'env', 'storage', 'set',
        '--access-mode', 'ReadWrite',
        '--storage-type', 'AzureFile',
        '--azure-file-account-name', storage_name,
        '--azure-file-identity', 'system',
        '--azure-file-share-name', outputs['storageShareName'],
        '--storage-name', 'appdata',
        '--name', environment_name,
        '--resource-group', resource_group,
        '--only-show-errors',
        '--output', 'none',
    ])


def key_vault_and_registry_roles(
    resource_group,
    outputs,
    deployer_principal_id,
    deployer_principal_type,
):
    subscription_id = outputs['subscriptionId']
    vaults = {
        outputs['keyVaultRuntimeName']: outputs['runtimeIdentityPrincipalId'],
        outputs['keyVaultBootstrapName']: outputs['bootstrapIdentityPrincipalId'],
    }
    for vault_name, principal_id in vaults.items():
        scope = (
            f'/subscriptions/{subscription_id}/resourceGroups/{resource_group}'
            f'/providers/Microsoft.KeyVault/vaults/{vault_name}'
        )
        assign_role(scope, principal_id, 'Key Vault Secrets User')
        assign_role(
            scope,
            deployer_principal_id,
            'Key Vault Secrets Officer',
            deployer_principal_type,
        )
    run([
        'az', 'acr', 'config', 'authentication-as-arm', 'update',
        '--registry', outputs['registryName'],
        '--resource-group', resource_group,
        '--status', 'enabled',
        '--only-show-errors',
    ])
    registry_scope = (
        f'/subscriptions/{subscription_id}/resourceGroups/{resource_group}'
        f"/providers/Microsoft.ContainerRegistry/registries/{outputs['registryName']}"
    )
    assign_role(registry_scope, outputs['runtimeIdentityPrincipalId'], 'AcrPull')
    assign_role(registry_scope, deployer_principal_id, 'AcrPush', deployer_principal_type)


def wait_for_role_assignments():
    time.sleep(30)


def save_cloud_secrets(outputs, state):
    admin_password = state['postgres_admin_password']
    runtime_password = state['postgres_app_password']
    host = outputs['postgresHost']
    admin_login = 'actionloopadmin'
    owner_url = (
        f'postgresql+psycopg://{admin_login}:{quote(admin_password, safe="")}@{host}:5432/'
        'actionloop?sslmode=require'
    )
    runtime_url = (
        f'postgresql+psycopg://actionloop_runtime:{quote(runtime_password, safe="")}@{host}:5432/'
        'actionloop?sslmode=require'
    )
    subscription_id = outputs['subscriptionId']
    redis_database_id = (
        f'/subscriptions/{subscription_id}/resourceGroups/{outputs["resourceGroup"]}'
        f"/providers/Microsoft.Cache/redisEnterprise/{outputs['redisName']}/databases/default"
    )
    keys = run_json([
        'az', 'rest',
        '--method', 'post',
        '--url', f'https://management.azure.com{redis_database_id}/listKeys?api-version=2025-07-01',
        '--output', 'json',
        '--only-show-errors',
    ])
    redis_password = keys.get('primaryKey') if isinstance(keys, dict) else None
    if not isinstance(redis_password, str) or not redis_password:
        raise DeployError('Azure Managed Redis did not return a primary access key.')
    redis_url = f'rediss://default:{quote(redis_password, safe="")}@{outputs["redisHost"]}:10000/0'

    runtime_secrets = {
        'database-url': runtime_url,
        'jwt-secret': state['jwt_secret'],
        'redis-url': redis_url,
        'source-simulator-token': state['source_simulator_token'],
    }
    bootstrap_secrets = {
        'database-owner-url': owner_url,
        'jwt-secret': state['jwt_secret'],
        'redis-url': redis_url,
        'postgres-app-password': runtime_password,
        'seed-credentials-json': json.dumps(state['seed_credentials'], separators=(',', ':')),
    }
    for name, value in runtime_secrets.items():
        set_secret(outputs['keyVaultRuntimeName'], name, value)
    for name, value in bootstrap_secrets.items():
        set_secret(outputs['keyVaultBootstrapName'], name, value)


def wait_for_initialize(resource_group, job_name, timeout_seconds=900):
    run([
        'az', 'containerapp', 'job', 'start',
        '--name', job_name,
        '--resource-group', resource_group,
        '--only-show-errors',
        '--output', 'none',
    ])
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        executions = run_json([
            'az', 'containerapp', 'job', 'execution', 'list',
            '--name', job_name,
            '--resource-group', resource_group,
            '--output', 'json',
            '--only-show-errors',
        ])
        if not isinstance(executions, list):
            raise DeployError('Azure CLI returned a malformed Container Apps Job execution list.')
        if executions:
            latest = max(
                executions,
                key=lambda execution: execution.get('properties', {}).get('startTime', ''),
            )
            status = latest.get('properties', {}).get('status', '')
            if status in ('Succeeded', 'Completed'):
                return
            if status in ('Failed', 'Stopped', 'Canceled'):
                raise DeployError(
                    'The database initialization job failed. Inspect its Container Apps execution logs.'
                )
        time.sleep(10)
    raise DeployError('Timed out waiting for the database initialization job.')


def wait_for_health(url, timeout_seconds=600):
    deadline = time.monotonic() + timeout_seconds
    while time.monotonic() < deadline:
        try:
            with urlopen(url, timeout=8) as response:
                body = json.loads(response.read())
                if response.status == 200 and isinstance(body, dict) and body.get('status') == 'ok':
                    return
        except (HTTPError, URLError, TimeoutError, OSError, json.JSONDecodeError):
            time.sleep(8)
    raise DeployError(f'Application health check did not pass at {url}.')


def deploy(args):
    check_build_tools()
    subscription_id = prepare_cli(args.subscription, provision=True)
    deployer_id, deployer_type = signed_in_principal(args.deployer_object_id)
    state_file = state_path(subscription_id, args.resource_group)
    if not state_file.exists():
        existing_deployment = run([
            'az', 'deployment', 'group', 'show',
            '--resource-group', args.resource_group,
            '--name', INFRA_DEPLOYMENT,
            '--output', 'none',
            '--only-show-errors',
        ], check=False)
        if existing_deployment.returncode == 0:
            raise DeployError(
                f'Existing Azure infrastructure was found but local secret state is missing: {state_file}. '
                'Restore the original state file before redeploying.'
            )
    state = load_state(state_file)
    run(['az', 'group', 'create', '--name', args.resource_group, '--location', args.location, '--only-show-errors', '--output', 'none'])
    outputs = deploy_template(
        args.resource_group,
        INFRA_DEPLOYMENT,
        'main.bicep',
        {
            'namePrefix': args.name_prefix,
            'location': args.location,
            'postgresAdminLogin': 'actionloopadmin',
            'postgresAdminPassword': state['postgres_admin_password'],
        },
    )
    required_outputs = {
        'registryName',
        'registryLoginServer',
        'storageAccountName',
        'storageShareName',
        'keyVaultRuntimeName',
        'keyVaultBootstrapName',
        'keyVaultRuntimeUri',
        'keyVaultBootstrapUri',
        'runtimeIdentityId',
        'runtimeIdentityPrincipalId',
        'bootstrapIdentityId',
        'bootstrapIdentityPrincipalId',
        'containerEnvironmentName',
        'containerEnvironmentPrincipalId',
        'containerEnvironmentDefaultDomain',
        'acaSubnetCidr',
        'postgresHost',
        'redisName',
        'redisHost',
    }
    if not required_outputs.issubset(outputs):
        missing = sorted(required_outputs.difference(outputs))
        raise DeployError(f'Infrastructure deployment omitted required outputs: {", ".join(missing)}.')
    outputs['resourceGroup'] = args.resource_group
    outputs['subscriptionId'] = subscription_id
    key_vault_and_registry_roles(args.resource_group, outputs, deployer_id, deployer_type)
    setup_file_share(args.resource_group, outputs)

    tag = image_tag()
    build_and_push(outputs['registryName'], outputs['registryLoginServer'], tag)
    web_fqdn = f'{APP_PREFIX}-web.{outputs["containerEnvironmentDefaultDomain"]}'
    save_cloud_secrets(outputs, state)

    shared_parameters = {
        'location': args.location,
        'containerEnvironmentName': outputs['containerEnvironmentName'],
        'registryLoginServer': outputs['registryLoginServer'],
        'imageTag': tag,
        'webFqdn': web_fqdn,
        'runtimeIdentityId': outputs['runtimeIdentityId'],
    }
    deploy_template(
        args.resource_group,
        INIT_DEPLOYMENT,
        'initialize.bicep',
        {
            **shared_parameters,
            'jobName': 'actionloop-initialize',
            'bootstrapIdentityId': outputs['bootstrapIdentityId'],
            'bootstrapVaultUri': outputs['keyVaultBootstrapUri'],
        },
    )
    wait_for_initialize(args.resource_group, 'actionloop-initialize')
    deploy_template(
        args.resource_group,
        APPS_DEPLOYMENT,
        'apps.bicep',
        {
            **shared_parameters,
            'appPrefix': APP_PREFIX,
            'acaSubnetCidr': outputs['acaSubnetCidr'],
            'runtimeVaultUri': outputs['keyVaultRuntimeUri'],
        },
    )
    app_info = run_json([
        'az', 'containerapp', 'show',
        '--name', f'{APP_PREFIX}-web',
        '--resource-group', args.resource_group,
        '--query', 'properties.configuration.ingress.fqdn',
        '--output', 'json',
        '--only-show-errors',
    ])
    actual_fqdn = app_info if isinstance(app_info, str) else ''
    if actual_fqdn != web_fqdn:
        raise DeployError('The deployed web hostname differs from the HTTPS origin configured in the API.')
    app_url = f'https://{actual_fqdn}'
    wait_for_health(f'{app_url}/api/health')
    print(f'Azure staging deployment is healthy: {app_url}')
    print(f'Initial demo credentials are stored in Key Vault {outputs["keyVaultBootstrapName"]}.')
    print('Run `python scripts/deploy_azure.py credentials --resource-group <resource-group>` to view them locally.')
    print('Live AI and external connectors remain disabled.')


def deployment_outputs(resource_group):
    result = run_json([
        'az', 'deployment', 'group', 'show',
        '--resource-group', resource_group,
        '--name', INFRA_DEPLOYMENT,
        '--query', 'properties.outputs',
        '--output', 'json',
        '--only-show-errors',
    ])
    if not isinstance(result, dict):
        raise DeployError('No infrastructure deployment outputs were found.')
    if any(not isinstance(item, dict) or 'value' not in item for item in result.values()):
        raise DeployError('Infrastructure deployment returned malformed outputs.')
    return {name: item['value'] for name, item in result.items()}


def credentials(args):
    prepare_cli(args.subscription)
    outputs = deployment_outputs(args.resource_group)
    value = get_secret(outputs['keyVaultBootstrapName'], 'seed-credentials-json')
    print(value)


def status(args):
    prepare_cli(args.subscription)
    run([
        'az', 'containerapp', 'list',
        '--resource-group', args.resource_group,
        '--query', '[].{name:name,state:properties.provisioningState,revision:properties.latestRevisionName}',
        '--output', 'table',
        '--only-show-errors',
    ], stream=True)


def logs(args):
    command = [
        'az', 'containerapp', 'logs', 'show',
        '--name', args.app,
        '--resource-group', args.resource_group,
        '--tail', str(args.tail),
        '--only-show-errors',
    ]
    if args.follow:
        command.append('--follow')
    prepare_cli(args.subscription)
    run(command, stream=True)


def parser():
    result = argparse.ArgumentParser(description=__doc__)
    subparsers = result.add_subparsers(dest='command', required=True)
    deploy_parser = subparsers.add_parser('deploy', help='Provision Azure resources and deploy the staging app.')
    deploy_parser.add_argument('--resource-group', default='rg-actionloop-staging')
    deploy_parser.add_argument('--location', default=DEFAULT_REGION)
    deploy_parser.add_argument('--name-prefix', default='actionlp')
    deploy_parser.add_argument('--subscription')
    deploy_parser.add_argument('--deployer-object-id')
    deploy_parser.set_defaults(handler=deploy)

    for name, handler in (('status', status), ('credentials', credentials)):
        command_parser = subparsers.add_parser(name)
        command_parser.add_argument('--resource-group', default='rg-actionloop-staging')
        command_parser.add_argument('--subscription')
        command_parser.set_defaults(handler=handler)

    logs_parser = subparsers.add_parser('logs', help='Read one Container App log stream.')
    logs_parser.add_argument('--resource-group', default='rg-actionloop-staging')
    logs_parser.add_argument('--subscription')
    logs_parser.add_argument('--app', default=f'{APP_PREFIX}-api')
    logs_parser.add_argument('--tail', type=int, default=100)
    logs_parser.add_argument('--follow', action='store_true')
    logs_parser.set_defaults(handler=logs)
    return result


def main():
    args = parser().parse_args()
    try:
        args.handler(args)
    except (DeployError, OSError, ValueError) as exc:
        raise SystemExit(f'Azure deployment failed: {exc}') from exc


if __name__ == '__main__':
    main()
