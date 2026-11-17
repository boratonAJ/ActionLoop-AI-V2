import importlib.util
import hashlib
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('deploy_aws', Path(__file__).parents[1] / 'deploy_aws.py')
assert SPEC is not None and SPEC.loader is not None
aws = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(aws)


class AwsDeploymentTests(unittest.TestCase):
    def test_account_mismatch_stops_before_stack_lookup(self):
        with patch.object(aws, 'aws_json', return_value={'Account': '222222222222'}) as request:
            with self.assertRaisesRegex(aws.DeployError, 'does not match'):
                aws.stack_outputs('us-east-1', '111111111111', 'actionloop-demo')
            self.assertEqual(request.call_count, 1)

    def test_cross_region_stack_is_rejected(self):
        outputs = {
            'InstanceId': 'i-demo', 'ReleaseBucketName': 'demo-bucket',
            'GitHubDeployRoleArn': 'arn:aws:iam::111111111111:role/demo',
            'AccountId': '111111111111', 'Region': 'us-west-2',
        }
        response = {'Stacks': [{'StackStatus': 'CREATE_COMPLETE', 'Outputs': [
            {'OutputKey': key, 'OutputValue': value} for key, value in outputs.items()
        ]}]}
        with patch.object(aws, 'aws_json', side_effect=[{'Account': '111111111111'}, response]):
            with self.assertRaisesRegex(aws.DeployError, 'account and region'):
                aws.stack_outputs('us-east-1', '111111111111', 'actionloop-demo')

    def test_remote_script_checks_digest_before_extracting_and_executing(self):
        script = aws.remote_commands('demo-bucket', 'releases/demo.tar.gz', 'a' * 64, 'b' * 40)
        self.assertLess(script.index('sha256sum --check'), script.index('tar -xzf'))
        self.assertLess(script.index('tar -xzf'), script.index('bash "$work/source/'))
        with self.assertRaises(aws.DeployError):
            aws.remote_commands('bucket', 'key', 'a' * 64, 'bad; command')

    def test_deploy_uploads_and_waits_for_the_exact_checksum_and_target(self):
        outputs = {'InstanceId': 'i-demo', 'ReleaseBucketName': 'demo-bucket'}
        revision = 'b' * 40
        captured = {}

        def send_command(region, *arguments):
            parameter_uri = arguments[arguments.index('--parameters') + 1]
            captured.update(json.loads(Path(parameter_uri.removeprefix('file://')).read_text()))
            self.assertIn('i-demo', arguments)
            return {'Command': {'CommandId': 'command-demo'}}

        with tempfile.TemporaryDirectory() as directory:
            bundle = Path(directory) / 'bundle.tar.gz'
            bundle.write_bytes(b'test bundle')
            digest = hashlib.sha256(bundle.read_bytes()).hexdigest()
            with patch.object(aws, 'stack_outputs', return_value=outputs), \
                    patch.object(aws.subprocess, 'run') as upload, \
                    patch.object(aws, 'aws_json', side_effect=send_command), \
                    patch.object(aws, 'wait_for_command') as wait:
                aws.deploy('us-east-1', '111111111111', 'actionloop-demo', bundle, revision)
                self.assertIn(
                    f's3://demo-bucket/releases/{revision}/{digest}.tar.gz', upload.call_args.args[0],
                )
                self.assertIn(digest, captured['commands'][0])
                wait.assert_called_once_with('us-east-1', 'i-demo', 'command-demo')

    def test_invocation_propagation_is_retried_but_other_aws_errors_surface(self):
        missing = subprocess.CalledProcessError(1, ['aws'], stderr='InvocationDoesNotExist')
        with patch.object(aws, 'aws_json', side_effect=[missing, {'Status': 'Success'}]), \
                patch.object(aws.time, 'sleep'):
            aws.wait_for_command('us-east-1', 'i-demo', 'command')
        denied = subprocess.CalledProcessError(1, ['aws'], stderr='AccessDenied')
        with patch.object(aws, 'aws_json', side_effect=denied):
            with self.assertRaises(subprocess.CalledProcessError):
                aws.wait_for_command('us-east-1', 'i-demo', 'command')

    def test_failed_or_timed_out_deployments_are_not_reported_as_success(self):
        with patch.object(aws, 'aws_json', return_value={'Status': 'Failed'}):
            with self.assertRaisesRegex(aws.DeployError, 'Failed'):
                aws.wait_for_command('us-east-1', 'i-demo', 'command')
        with self.assertRaisesRegex(aws.DeployError, 'may still be running'):
            aws.wait_for_command('us-east-1', 'i-demo', 'command', timeout=0)


if __name__ == '__main__':
    unittest.main()
