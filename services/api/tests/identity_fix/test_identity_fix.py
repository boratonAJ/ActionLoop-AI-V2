"""Offline regression checks. Run: python -m unittest discover -s tests/identity_fix -v"""
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[4]
spec = importlib.util.spec_from_file_location("container_identity", ROOT / "scripts/check_container_identity.py")
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


@unittest.skipUnless(os.name == "posix", "Container identity requires POSIX account APIs")
class IdentityChecks(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.home = self.temp.name
        self.env = {"USER": "actionloop", "LOGNAME": "actionloop", "HOME": self.home}
        for i, key in enumerate(module.CACHE_KEYS):
            self.env[key] = str(Path(self.home) / f"cache-{i}")
        self.account = types.SimpleNamespace(pw_name="actionloop", pw_dir=self.home)
        for target, kwargs in [
            ("os.getuid", {"return_value": 1000}),
            ("os.getgid", {"return_value": 1000}),
            ("pwd.getpwuid", {"return_value": self.account}),
        ]:
            p = patch(target, **kwargs)
            p.start(); self.addCleanup(p.stop)
        p = patch.dict(os.environ, self.env)
        p.start(); self.addCleanup(p.stop)

    def run_check(self):
        return module.check_identity("actionloop", 1000, 1000, self.home)

    def test_valid_identity_and_cache_writes(self):
        result = self.run_check()
        self.assertEqual(result["status"], "PASS", result)
        self.assertEqual(len(result["cache_write_checks"]), 4)
        self.assertFalse(list(Path(self.home).rglob(".actionloop-write-check-*")))

    def test_env_does_not_replace_real_account(self):
        with patch("pwd.getpwuid", side_effect=KeyError("UID has no account")):
            self.assertEqual(self.run_check()["status"], "FAIL")

    def test_wrong_uid_is_rejected(self):
        with patch("os.getuid", return_value=0):
            self.assertEqual(self.run_check()["status"], "FAIL")

    def test_wrong_username_is_rejected(self):
        with patch.dict(os.environ, {"LOGNAME": "root"}):
            self.assertEqual(self.run_check()["status"], "FAIL")

    def test_wrong_home_is_rejected(self):
        with patch.dict(os.environ, {"HOME": "/root"}):
            self.assertEqual(self.run_check()["status"], "FAIL")

    def test_relative_cache_is_rejected(self):
        with patch.dict(os.environ, {"HF_HOME": "relative/cache"}):
            self.assertEqual(self.run_check()["status"], "FAIL")

    def test_unwritable_cache_is_rejected(self):
        with patch.object(module.tempfile, "NamedTemporaryFile", side_effect=PermissionError("denied")):
            self.assertEqual(self.run_check()["status"], "FAIL")


class DockerfileChecks(unittest.TestCase):
    def setUp(self):
        self.text = (ROOT / "services/api/Dockerfile").read_text()

    def test_checks_follow_non_root_user(self):
        user = self.text.index("\nUSER 1000:1000")
        for marker in ("RUN python /app/scripts/check_container_identity.py", "python /app/scripts/check_compute_runtime.py"):
            self.assertGreater(self.text.index(marker), user)

    def test_cpu_pinning_and_dependency_check_preserved(self):
        self.assertIn("--index-url https://download.pytorch.org/whl/cpu", self.text)
        self.assertIn("-c requirements-torch-cpu.txt", self.text)
        self.assertIn("RUN python -m pip check", self.text)
        self.assertNotIn("|| true", self.text.replace("# Keep this check strict. Never hide compatibility errors with '|| true'.", ""))

    def test_user_creation_matches_compose_numeric_identity(self):
        self.assertIn("groupadd --gid 1000 actionloop", self.text)
        self.assertIn("useradd --uid 1000 --gid 1000", self.text)
        self.assertIn("--home-dir /home/actionloop", self.text)
        self.assertIn("USER 1000:1000", self.text)

    @unittest.skipUnless(os.name == "posix", "Dockerfile RUN requires a POSIX shell")
    def test_shell_run_instructions_parse(self):
        logical = self.text.replace("\\\n", " ")
        for line in logical.splitlines():
            if line.startswith("RUN "):
                result = subprocess.run(["/bin/sh", "-n", "-c", line[4:]], capture_output=True, text=True)
                self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
