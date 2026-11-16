"""Check the Linux application account and cache permissions without network calls.

Intended for ActionLoop's API/worker image, not macOS host Python or the root-only
initialization/model-download services. Writes and removes one tiny temporary file
per configured cache directory; no database/model/application data is changed.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
from pathlib import Path
import tempfile
from typing import Any

CACHE_KEYS = ("XDG_CACHE_HOME", "HF_HOME", "TORCH_HOME", "TORCHINDUCTOR_CACHE_DIR")


def check_identity(expected_user: str, expected_uid: int, expected_gid: int,
                   expected_home: str) -> dict[str, Any]:
    report: dict[str, Any] = {"status": "FAIL", "scope": "Container identity and cache permissions only."}
    try:
        import pwd
        uid, gid = os.getuid(), os.getgid()
        report.update(uid=uid, gid=gid)
        account = pwd.getpwuid(uid)
        username = getpass.getuser()
        report.update(username=username, passwd_username=account.pw_name,
                      passwd_home=account.pw_dir, home=os.environ.get("HOME"))
        if uid != expected_uid or gid != expected_gid:
            raise RuntimeError(f"Expected UID:GID {expected_uid}:{expected_gid}, got {uid}:{gid}.")
        if account.pw_name != expected_user or username != expected_user:
            raise RuntimeError("Environment username and Linux account must match the expected application user.")
        if account.pw_dir != expected_home or os.environ.get("HOME") != expected_home:
            raise RuntimeError("HOME and the Linux account home must match the expected home directory.")
        if not Path(expected_home).is_dir():
            raise RuntimeError("Application home directory is missing.")
        report["cache_write_checks"] = {}
        for key in CACHE_KEYS:
            value = os.environ.get(key)
            if not value or not Path(value).is_absolute():
                raise RuntimeError(f"{key} must be set to an absolute cache path.")
            directory = Path(value)
            directory.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(prefix=".actionloop-write-check-", dir=directory) as handle:
                handle.write(b"cache permission check\n")
                handle.flush()
            report["cache_write_checks"][key] = "PASS"
        report["status"] = "PASS"
    except Exception as exc:
        report.update(error_type=type(exc).__name__, error=str(exc))
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-user", default="actionloop")
    parser.add_argument("--expected-uid", type=int, default=1000)
    parser.add_argument("--expected-gid", type=int, default=1000)
    parser.add_argument("--expected-home", default="/home/actionloop")
    args = parser.parse_args()
    report = check_identity(args.expected_user, args.expected_uid, args.expected_gid, args.expected_home)
    print(json.dumps(report, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
