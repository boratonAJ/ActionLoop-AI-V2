"""Offline tests of CPU installer control flow; these do not execute Docker/pip."""
from __future__ import annotations

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
DOCKERFILE = ROOT / 'services/api/Dockerfile'


def instructions():
    commands = []
    buffer = ''
    for raw in DOCKERFILE.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith('#'):
            continue
        if line.endswith('\\'):
            buffer += line[:-1] + ' '
        else:
            commands.append(buffer + line)
            buffer = ''
    return commands


class InstallerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.semantic = next(x[4:] for x in instructions() if x.startswith('RUN set -eu;'))

    def run_installer(self, enabled: str, fail_pattern: str = ''):
        if os.name != 'posix':
            self.skipTest('Dockerfile installer requires a POSIX shell')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            spy = path / 'python'
            spy.write_text('#!/bin/sh\nprintf "%s\\n" "$*" >> "$SPY_LOG"\n'
                           'if [ -n "$FAIL_PATTERN" ]; then\n'
                           '  case "$*" in *"$FAIL_PATTERN"*) exit 19 ;; esac\nfi\nexit 0\n')
            spy.chmod(0o755)
            env = dict(os.environ, PATH=str(path) + os.pathsep + os.environ['PATH'],
                       INSTALL_SEMANTIC=enabled, SPY_LOG=str(path/'calls.txt'), FAIL_PATTERN=fail_pattern)
            result = subprocess.run(['/bin/sh','-c',self.semantic],env=env,text=True,capture_output=True)
            log = (path/'calls.txt').read_text() if (path/'calls.txt').exists() else ''
            return result, log.splitlines()

    @unittest.skipUnless(os.name == 'posix', 'Dockerfile RUN requires a POSIX shell')
    def test_shell_syntax(self):
        for instruction in instructions():
            if instruction.startswith('RUN '):
                self.assertEqual(subprocess.run(['/bin/sh','-n','-c',instruction[4:]],capture_output=True).returncode,0)

    def test_semantic_enabled_uses_cpu_index_and_combined_constraints(self):
        result, calls = self.run_installer('true')
        self.assertEqual(result.returncode,0,result.stderr)
        self.assertEqual(len(calls),2)
        self.assertIn('--index-url https://download.pytorch.org/whl/cpu',calls[0])
        self.assertIn('--only-binary=:all:',calls[0])
        self.assertIn('-r requirements.txt -r requirements-semantic.txt -c requirements-torch-cpu.txt',calls[1])

    def test_semantic_disabled_does_not_install_torch(self):
        result,calls = self.run_installer('false')
        self.assertEqual(result.returncode,0)
        self.assertEqual(calls,[])

    def test_invalid_mode_is_rejected(self):
        result,calls = self.run_installer('automatic')
        self.assertEqual(result.returncode,2)
        self.assertEqual(calls,[])

    def test_cpu_wheel_failure_stops_before_semantic_install(self):
        result,calls = self.run_installer('true','--index-url')
        self.assertEqual(result.returncode,19)
        self.assertEqual(len(calls),1)

    def test_semantic_failure_is_not_swallowed(self):
        result,calls = self.run_installer('true','-c requirements-torch-cpu.txt')
        self.assertEqual(result.returncode,19)
        self.assertEqual(len(calls),2)

    def test_strict_pip_check_preserved(self):
        self.assertIn('RUN python -m pip check',instructions())
        self.assertFalse(any('|| true' in x for x in instructions()))

    def test_no_hardcoded_target_platform(self):
        self.assertEqual(instructions()[0],'FROM python:3.13-slim')
        self.assertNotIn('linux/amd64',instructions()[0])

    def test_constraint_exactly_pins_cpu_flavor(self):
        values=[x.strip() for x in (ROOT/'services/api/requirements-torch-cpu.txt').read_text().splitlines() if x.strip() and not x.startswith('#')]
        self.assertEqual(values,['torch==2.10.0+cpu'])

    def test_docker_runs_post_install_runtime_check(self):
        self.assertTrue(any('--require-cpu' in x and '--check-semantic-import' in x for x in instructions()))

    def test_current_non_root_user_and_proxy_command_preserved(self):
        self.assertIn('USER 1000:1000',instructions())
        cmd=json.loads(next(x[4:] for x in instructions() if x.startswith('CMD ')))
        self.assertIn('${FORWARDED_ALLOW_IPS:-}',cmd[2])
        self.assertIn('app.main:app',cmd[2])

    def test_no_cuda_install_requested(self):
        semantic=self.semantic.lower()
        self.assertNotIn('cu130',semantic)
        self.assertNotIn('cuda',semantic)
        self.assertNotIn('--no-deps',semantic)

    def test_overlay_does_not_force_platform_or_database_change(self):
        text=(ROOT/'deployment/compose/compose.resources.yml').read_text()
        self.assertNotIn('platform:',text)
        self.assertNotIn('DATABASE_URL',text)
        self.assertIn('ACTIONLOOP_CPU_THREADS:-2',text)
        self.assertIn('ACTIONLOOP_WORKER_CONCURRENCY:-2',text)


if __name__=='__main__':
    unittest.main(verbosity=2)
