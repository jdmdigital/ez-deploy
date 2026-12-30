"""Exercise setup's read-only plan and refusal paths without any AWS access."""
import os
import pathlib
import shutil
import subprocess
import tempfile
import unittest

SETUP = pathlib.Path(__file__).resolve().parents[1] / 'setup' / 'setup.sh'
ACCOUNT = '123456789012'
NODE = 'mi-0123456789abcdef0'

# Strict allowlist: a write, SSM command or unexpected call fails the test.
FAKE_AWS = '''#!/usr/bin/env python3
import os, sys
with open(os.environ['CALLS'], 'a') as f:
    print(' '.join(sys.argv[1:3]), file=f)
command = tuple(sys.argv[1:3])
if command == ('sts', 'get-caller-identity'):
    print('123456789012')
elif command == ('ssm', 'describe-instance-information'):
    if os.environ.get('FAIL_SSM'):
        print('An error occurred (AccessDeniedException) when calling the DescribeInstanceInformation operation: User: arn:aws:iam::123456789012:role/fake denied by a service control policy: arn:aws:organizations::123456789012:policy/fake', file=sys.stderr)
        sys.exit(1)
    print(os.environ.get('NODES', ''), end='')
elif command == ('lightsail', 'get-instances'):
    print('test-site\trunning')
elif command == ('s3api', 'list-buckets'):
    if os.environ.get('FAIL_READ'):
        print('AccessDenied', file=sys.stderr)
        sys.exit(1)
elif command == ('iam', 'get-role'):
    if os.environ.get('FOREIGN_ROLE'):
        print('{"Statement":[{"Condition":{"StringEquals":{"token.actions.githubusercontent.com:repository_id":"999"}}}]}')
    else:
        print('NoSuchEntity', file=sys.stderr)
        sys.exit(1)
elif command == ('ssm', 'describe-document'):
    print('InvalidDocument', file=sys.stderr)
    sys.exit(1)
elif command == ('iam', 'list-open-id-connect-providers'):
    pass
else:
    print('UNEXPECTED AWS CALL', file=sys.stderr)
    sys.exit(99)
'''


class SetupPlan(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = pathlib.Path(temp.name)
        shutil.copyfile(SETUP, self.root / 'setup.sh')
        aws = self.root / 'aws'
        aws.write_text(FAKE_AWS)
        aws.chmod(0o755)
        self.calls = self.root / 'calls'
        self.env = {**os.environ, 'PATH': f'{self.root}:{os.environ["PATH"]}', 'CALLS': str(self.calls)}
        for key in ('NODES', 'FOREIGN_ROLE', 'FAIL_READ', 'FAIL_SSM'):
            self.env.pop(key, None)

    def run_setup(self, *args, account='', node='', answer='no\n'):
        (self.root / 'settings.env').write_text(
            f'REPO=test/site\nREPO_ID=12\nOWNER_ID=34\nACTOR_ID=56\nAWS_REGION=us-east-1\n'
            f'AWS_ACCOUNT={account}\nMANAGED_NODE={node}\nSITE_HOST=example.com\nPAGES="/ /wp-login.php"\n'
            'WP_FOLDER=\nTHEME=\nRELOAD=\n')
        self.calls.write_text('')
        done = subprocess.run(['bash', str(self.root / 'setup.sh'), *args], input=answer,
                              capture_output=True, text=True, env=self.env)
        allowed = {'sts get-caller-identity', 'ssm describe-instance-information', 'lightsail get-instances',
                   's3api list-buckets', 'iam get-role', 'ssm describe-document', 'iam list-open-id-connect-providers'}
        self.assertTrue(set(self.calls.read_text().splitlines()) <= allowed, done.stderr)
        return done

    def test_plan_is_read_only(self):
        self.env['NODES'] = NODE + '\texample.com\tOnline'
        result = self.run_setup('plan')
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(ACCOUNT, result.stdout)
        self.assertIn(NODE, result.stdout)
        self.assertIn('test-site', result.stdout)
        self.assertIn('Nothing was created', result.stdout)
        self.assertIn('$0.04', result.stdout)

    def test_plan_distinguishes_denied_reads_from_missing_resources(self):
        self.env['FAIL_READ'] = '1'
        result = self.run_setup('plan')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('unknown (read failed', result.stdout)

    def test_plan_reports_operation_region_and_exception_without_raw_private_arns(self):
        self.env['FAIL_SSM'] = '1'
        result = self.run_setup('plan')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Managed nodes: unknown', result.stdout)
        self.assertIn('ssm:DescribeInstanceInformation in us-east-1: AccessDeniedException', result.stderr)
        self.assertIn('organization SCP', result.stderr)
        self.assertNotIn('arn:aws:iam', result.stderr)
        self.assertNotIn('arn:aws:organizations', result.stderr)

    def test_wrong_account_stops_before_inventory(self):
        result = self.run_setup(account='999999999999')
        self.assertNotEqual(result.returncode, 0)
        self.assertEqual(self.calls.read_text().splitlines(), ['sts get-caller-identity'])

    def test_wrong_or_unconfirmed_node_stops(self):
        self.env['NODES'] = NODE + '\texample.com\tOnline'
        result = self.run_setup(account=ACCOUNT, node='mi-00000000000000000')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('set MANAGED_NODE', result.stderr)

    def test_declining_confirmation_stops_before_writes(self):
        result = self.run_setup(account=ACCOUNT)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('Nothing was changed', result.stderr)

    def test_foreign_role_stops_before_writes(self):
        self.env['NODES'] = NODE + '\texample.com\tOnline'
        self.env['FOREIGN_ROLE'] = '1'
        result = self.run_setup(account=ACCOUNT, node=NODE)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not for this repository', result.stderr)

    def test_offline_node_stops(self):
        self.env['NODES'] = NODE + '\texample.com\tConnectionLost'
        result = self.run_setup(account=ACCOUNT, node=NODE)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('not online', result.stderr)


if __name__ == '__main__':
    unittest.main()
