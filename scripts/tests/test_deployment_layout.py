import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
COMPOSE = ROOT / "deployment" / "compose"


class DeploymentLayoutTests(unittest.TestCase):
    def test_deploy_uses_rooted_compose_files_for_each_target(self):
        spec = importlib.util.spec_from_file_location("actionloop_deploy", ROOT / "scripts/deploy.py")
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        deploy = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(deploy)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            for target, env_name in (("local", ".env"), ("production", ".env.production")):
                with self.subTest(target=target):
                    (root / env_name).touch()
                    with patch.object(deploy, "ROOT", root), \
                            patch.object(deploy, "run") as run, \
                            patch.object(sys, "argv", ["deploy.py", target, "--action", "status"]):
                        deploy.main()
                    command = run.call_args_list[-1].args[0]
                    self.assertIn(root, command)
                    self.assertIn(root / "deployment/compose/docker-compose.yml", command)
                    if target == "production":
                        self.assertIn(root / "deployment/compose/compose.production.yml", command)
                    self.assertEqual(command[-1], "ps")

    @unittest.skipUnless(os.name != "nt" and shutil.which("sh"), "POSIX shell is unavailable")
    def test_native_shortcut_works_outside_repository(self):
        with tempfile.TemporaryDirectory() as directory:
            fake_python = Path(directory) / "python3"
            fake_python.write_text('#!/bin/sh\nprintf "%s\\n" "$PWD" "$@"\n')
            fake_python.chmod(0o755)
            env = dict(os.environ, PATH=directory + os.pathsep + os.environ.get("PATH", ""))
            result = subprocess.run(
                ["sh", str(ROOT / "scripts/startup/start-actionloop.sh"), "--port", "8185"],
                cwd=directory, env=env, text=True, capture_output=True, check=True,
            )
        self.assertEqual(result.stdout.splitlines(), [str(ROOT), "scripts/run_local.py", "--port", "8185"])

    @unittest.skipUnless(shutil.which("docker"), "Docker CLI is unavailable")
    def test_compose_paths_and_project_name_remain_rooted_at_repository(self):
        version = subprocess.run(["docker", "compose", "version"], capture_output=True)
        if version.returncode:
            self.skipTest("Docker Compose is unavailable")
        with tempfile.TemporaryDirectory() as directory:
            env_file = Path(directory) / "empty.env"
            env_file.touch()
            for overlay in (None, "compose.production.yml", "compose.resources.yml", "compose.aws.yml"):
                with self.subTest(overlay=overlay):
                    command = [
                        "docker", "compose", "--project-directory", str(ROOT),
                        "--env-file", str(env_file), "-f", str(COMPOSE / "docker-compose.yml"),
                    ]
                    if overlay:
                        command += ["-f", str(COMPOSE / overlay)]
                    result = subprocess.run(
                        command + ["config", "--no-interpolate", "--no-env-resolution", "--format", "json"],
                        cwd=directory, text=True, capture_output=True, check=True,
                    )
                    config = json.loads(result.stdout)
                    project_name = re.sub(r"^[^a-z0-9]+", "", re.sub(r"[^a-z0-9_-]", "", ROOT.name.lower()))
                    self.assertEqual(config["name"], project_name)
                    self.assertEqual(Path(config["services"]["api"]["build"]["context"]), ROOT)
                    mounts = config["services"]["api"]["volumes"]
                    self.assertIn(str(ROOT / "models"), [mount.get("source") for mount in mounts])
                    self.assertEqual(Path(config["secrets"]["demo_credentials"]["file"]), ROOT / ".local/credentials.json")


if __name__ == "__main__":
    unittest.main()
