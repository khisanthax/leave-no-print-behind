"""Prove updater discovery, Git fast-forward and rollback using a local bare origin."""

import argparse
import shutil
import subprocess
import tempfile
from pathlib import Path

from scripts.manage import update_config

from .stack import PROJECT, stack


def git(repo, *args):
    return subprocess.check_output(["git", "-C", str(repo), *args], text=True).strip()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    lab = parser.parse_args().lab.resolve()
    with tempfile.TemporaryDirectory(prefix="lnpb-update-") as tmp:
        root = Path(tmp)
        src, checkout, bare = root/"source", root/"checkout", root/"origin.git"
        src.mkdir()
        shutil.copytree(PROJECT/"lnpb", src/"lnpb", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(PROJECT/"requirements.txt", src)
        (src/".gitignore").write_text(".venv/\n")
        git(src, "init", "-q", "-b", "main")
        git(src, "config", "user.name", "LNPB fixture")
        git(src, "config", "user.email", "fixture@localhost")
        git(src, "add", ".")
        git(src, "commit", "-qm", "Fixture base")
        git(src, "tag", "v0.1.0-rc.1")
        git(root, "clone", "-q", "--bare", str(src), str(bare))
        git(root, "clone", "-q", bare.as_uri(), str(checkout))
        (checkout/".venv").symlink_to(lab/"moon-env")
        old = git(checkout, "rev-parse", "HEAD")
        extra = "[update_manager]\nenable_system_updates: False\nenable_auto_refresh: False\n" + update_config(checkout)
        with stack(lab, moon_extra=extra) as (api, _):
            def refresh():
                return api.post("/machine/update/refresh", json={"name": "leave-no-print-behind"})["version_info"]["leave-no-print-behind"]
            before = refresh()
            assert before["is_valid"] and before["current_hash"] == old, before
            (src/"CHANGELOG.md").write_text("Fixture update\n")
            git(src, "add", ".")
            git(src, "commit", "-qm", "Fixture update")
            git(src, "tag", "v0.1.0-rc.2")
            git(src, "push", "-q", str(bare), "main", "--tags")
            new = git(src, "rev-parse", "HEAD")
            check = refresh()
            assert check["remote_hash"] == new and check["current_hash"] == old, check
            api.post("/machine/update/client", json={"name": "leave-no-print-behind"})
            assert git(checkout, "rev-parse", "HEAD") == new
            api.post("/machine/update/rollback", json={"name": "leave-no-print-behind"})
            assert git(checkout, "rev-parse", "HEAD") == old
            print("PASS real Moonraker Update Manager discovery, refresh, update and rollback against a local Git origin")


if __name__ == "__main__":
    main()
