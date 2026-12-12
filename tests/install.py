"""First install into running, isolated Moonraker and Klippy processes."""

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

import requests

from .stack import PROJECT, stack
from .updater import git


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("--venv-python", default=sys.executable)
    args = parser.parse_args()

    def bootstrap(root, env):
        source, bare = root/"source", root/"repo.git"
        for folder in ("scripts", "config", "lnpb", "setup"):
            shutil.copytree(PROJECT/folder, source/folder, ignore=shutil.ignore_patterns("__pycache__"))
        for name in (".gitignore", "requirements.txt"):
            shutil.copy(PROJECT/name, source)
        git(source, "init", "-q", "-b", "main")
        git(source, "add", ".")
        git(source, "-c", "user.email=fixture@localhost", "-c", "user.name=Fixture",
            "commit", "-qm", "Fixture")
        git(source, "tag", "v0.1.0-rc.1")
        git(root, "clone", "-q", "--bare", source, bare)
        target = root/"home/leave-no-print-behind"
        git(root, "clone", "-q", bare.as_uri(), target)
        result = subprocess.run([args.venv_python, "scripts/manage.py", "install"],
                                cwd=target, text=True, env=env, stdout=subprocess.PIPE)
        print(result.stdout[-700:], flush=True)
        result.check_returncode()
        assert "Update Manager registered" in result.stdout and "Setup: " in result.stdout

    with stack(args.lab.resolve(), bootstrap=bootstrap) as (api, data):
        assert not api.status()["automatic"]
        assert len(list((data/"lnpb").glob("backup-*"))) == 1
        assert "Build plate setup" in requests.get(api.base+"/server/lnpb/setup", timeout=5).text
        assert not api.trace()
        print("PASS default live-process simulation, discovery, venv, backups, both restarts, doctor and setup")


if __name__ == "__main__":
    main()
