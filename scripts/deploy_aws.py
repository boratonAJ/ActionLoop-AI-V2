"""Deploy a GitHub-built private demo bundle through authorized AWS CLI sessions."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shlex
import subprocess
import tempfile
import time
from pathlib import Path


class DeployError(RuntimeError):
    pass


def aws_json(region: str, *arguments: str) -> dict:
    result = subprocess.run(
        ['aws', '--region', region, '--no-cli-pager', *arguments, '--output', 'json'],
        check=True, capture_output=True, text=True,
    )
    value = json.loads(result.stdout)
    if not isinstance(value, dict):
        raise DeployError('AWS returned an unexpected response shape.')
    return value


def stack_outputs(region: str, account_id: str, stack_name: str) -> dict[str, str]:
    if not re.fullmatch(r'[0-9]{12}', account_id):
        raise DeployError('Expected AWS account ID must contain 12 digits.')
    identity = aws_json(region, 'sts', 'get-caller-identity')
    if identity.get('Account') != account_id:
        raise DeployError('Authenticated AWS account does not match the approved account.')
    response = aws_json(region, 'cloudformation', 'describe-stacks', '--stack-name', stack_name)
    stacks = response.get('Stacks', [])
    if len(stacks) != 1 or stacks[0].get('StackStatus') not in ('CREATE_COMPLETE', 'UPDATE_COMPLETE'):
        raise DeployError('The infrastructure stack is not ready for deployment.')
    outputs = {item['OutputKey']: item['OutputValue'] for item in stacks[0].get('Outputs', [])}
    required = ('InstanceId', 'ReleaseBucketName', 'GitHubDeployRoleArn', 'AccountId', 'Region')
    if any(not outputs.get(key) for key in required):
        raise DeployError('Required ActionLoop infrastructure outputs are missing.')
    if outputs['AccountId'] != account_id or outputs['Region'] != region:
        raise DeployError('Infrastructure outputs do not match the approved account and region.')
    return outputs


def remote_commands(bucket: str, key: str, digest: str, revision: str) -> str:
    if not re.fullmatch(r'[0-9a-f]{64}', digest) or not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise DeployError('Invalid release digest or commit.')
    source = shlex.quote(f's3://{bucket}/{key}')
    return '\n'.join([
        'set -eu',
        'umask 077',
        'work=$(mktemp -d)',
        'trap \'rm -f "$work/bundle.tar.gz" "$work/images.tar.gz" "$work/source.tar.gz"; rm -rf "$work/source"; rmdir "$work"\' EXIT',
        f'aws s3 cp {source} "$work/bundle.tar.gz" --only-show-errors',
        f'printf \'%s  %s\\n\' {digest} "$work/bundle.tar.gz" | sha256sum --check -',
        'tar -xzf "$work/bundle.tar.gz" -C "$work"',
        'mkdir "$work/source"',
        'tar -xzf "$work/source.tar.gz" -C "$work/source"',
        'rm "$work/source.tar.gz"',
        f'bash "$work/source/infrastructure/aws/deploy.sh" "$work" {revision}',
    ])


def wait_for_command(region: str, instance_id: str, command_id: str, timeout: int = 1800) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            result = aws_json(
                region, 'ssm', 'get-command-invocation',
                '--command-id', command_id, '--instance-id', instance_id,
            )
        except subprocess.CalledProcessError as error:
            # Run Command can return before the invocation record has propagated.
            if 'InvocationDoesNotExist' not in (error.stderr or ''):
                raise
            time.sleep(5)
            continue
        status = result.get('Status')
        if status == 'Success':
            return
        if status not in ('Pending', 'InProgress', 'Delayed'):
            raise DeployError(
                f'SSM deployment ended with status {status!r}. Inspect command {command_id} '
                'privately in Systems Manager; no application logs are copied to GitHub.'
            )
        time.sleep(10)
    raise DeployError(
        f'Timed out waiting for command {command_id}. It may still be running; '
        'inspect it in Systems Manager before retrying.'
    )


def deploy(region: str, account_id: str, stack_name: str, bundle: Path, revision: str) -> None:
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise DeployError('Release revision must be a full lowercase Git commit hash.')
    outputs = stack_outputs(region, account_id, stack_name)
    with bundle.open('rb') as stream:
        digest = hashlib.file_digest(stream, 'sha256').hexdigest()
    # A content-addressed key prevents a later release from replacing this payload.
    key = f'releases/{revision}/{digest}.tar.gz'
    subprocess.run([
        'aws', '--region', region, '--no-cli-pager', 's3', 'cp', str(bundle),
        f's3://{outputs["ReleaseBucketName"]}/{key}', '--only-show-errors',
    ], check=True)
    script = remote_commands(outputs['ReleaseBucketName'], key, digest, revision)
    with tempfile.TemporaryDirectory(prefix='actionloop-ssm-') as directory:
        parameters = Path(directory) / 'parameters.json'
        parameters.write_text(json.dumps({'commands': [script], 'executionTimeout': ['1800']}))
        parameters.chmod(0o600)
        command = aws_json(
            region, 'ssm', 'send-command', '--document-name', 'AWS-RunShellScript',
            '--instance-ids', outputs['InstanceId'], '--timeout-seconds', '120',
            '--parameters', f'file://{parameters}',
            '--comment', f'ActionLoop private demo {revision[:12]}',
        )
    command_id = command['Command']['CommandId']
    print(f'SSM deployment command: {command_id}', flush=True)
    wait_for_command(region, outputs['InstanceId'], command_id)
    print('Remote deployment and localhost health check succeeded. Browser acceptance is still required.')


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['deploy', 'status', 'connect'])
    parser.add_argument('--region', default='us-east-1')
    parser.add_argument('--account-id', required=True)
    parser.add_argument('--stack-name', default='actionloop-demo')
    parser.add_argument('--bundle', type=Path)
    parser.add_argument('--revision')
    args = parser.parse_args()
    if args.action == 'deploy':
        if not args.bundle or not args.revision:
            parser.error('deploy requires --bundle and --revision.')
        deploy(args.region, args.account_id, args.stack_name, args.bundle, args.revision)
        return
    outputs = stack_outputs(args.region, args.account_id, args.stack_name)
    if args.action == 'status':
        print(json.dumps(outputs, indent=2))
        return
    subprocess.run([
        'aws', '--region', args.region, '--no-cli-pager', 'ssm', 'start-session',
        '--target', outputs['InstanceId'],
        '--document-name', 'AWS-StartPortForwardingSession',
        '--parameters', json.dumps({'portNumber': ['8080'], 'localPortNumber': ['8080']}),
    ], check=True)


if __name__ == '__main__':
    try:
        main()
    except subprocess.CalledProcessError as error:
        detail = error.stderr.strip() if error.stderr else str(error)
        raise SystemExit(f'AWS command failed: {detail}') from error
    except (DeployError, FileNotFoundError) as error:
        raise SystemExit(f'AWS deployment failed: {error}') from error
