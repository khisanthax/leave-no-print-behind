"""First install into running, isolated Moonraker and Klippy processes."""

import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

import requests

from .stack import PROJECT, stack, wait
from .updater import git


def bootstrap(root, env, venv_python):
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
    result = subprocess.run([venv_python, "scripts/manage.py", "install"],
                            cwd=target, text=True, env=env, stdout=subprocess.PIPE)
    print(re.sub(r"//[\w-]+\.local", "//printer.local", result.stdout[-600:]), flush=True)
    result.check_returncode()
    assert "Update Manager registered" in result.stdout and "Setup: " in result.stdout
    return result.stdout


def lifecycle(api, data, env, venv_python):
    """Verify readiness failure, a repeated install and actual service removal."""
    root = data.parent
    checkout = root/"home/leave-no-print-behind"
    cfg = data/"config"

    def run(*command, failure=None):
        result = subprocess.run([venv_python, *command], cwd=checkout, env=env,
                                capture_output=True, text=True, timeout=180)
        if failure:
            assert result.returncode and failure in result.stderr, result.stderr
        elif result.returncode:
            raise AssertionError(result.stderr)
        return result

    def files():
        return {p.name: p.read_bytes() for p in cfg.iterdir() if p.is_file()}

    def detached():
        assert "leave_no_print_behind" not in api.get("/printer/objects/list")["objects"]
        assert "lnpb_setup" not in api.get("/server/info")["components"]
        assert "update_manager leave-no-print-behind" not in api.get("/server/config")["config"]
        assert not (root/"klipper/klippy/extras/leave_no_print_behind").is_symlink()
        assert not (root/"moonraker/moonraker/components/lnpb_setup.py").is_symlink()
        assert not api.trace()

    # Fail after both real services have restarted and passed their probes.
    # Retaining the existing working guard on rollback is essential here.
    before = files()
    assert b"automatic_profiles" not in before["lnpb.cfg"]
    injected = """
from scripts import manage
verify = manage.doctor
def fail(*args):
    verify(*args)
    raise ValueError("Injected failure after readiness")
manage.doctor = fail
manage.main()
"""
    failed = run("-c", injected, "install", failure="restored and verified")
    assert "Injected failure after readiness" in failed.stderr
    assert files() == before and not api.status()["automatic"]
    assert "Update Manager registered" in run("scripts/manage.py", "doctor").stdout
    print("PASS failed reinstall after both restarts restored existing activation and exact configs")

    run("scripts/manage.py", "install")
    run("scripts/manage.py", "uninstall", "--remove-extra")
    detached()
    after = files()
    assert after["lnpb.json"] == before["lnpb.json"] and after["lnpb.cfg"] == before["lnpb.cfg"]
    assert all(b"lnpb_setup" not in after.get(name, b"") for name in ("moonraker.conf", ".moonraker.conf.bkp"))
    print("PASS repeated install and verified running-service removal, retained profile and settings")

    # Model a pre-existing queue preparation routine on the detached printer.
    moon = cfg/"moonraker.conf"
    moon.write_text(moon.read_text().replace("[job_queue]", "[job_queue]\njob_transition_gcode: M104 S55"))
    api.post("/server/restart")
    def queue():
        return api.get("/server/config")["config"]["job_queue"]["job_transition_gcode"]
    wait(lambda: queue() == "M104 S55" and api.get("/server/info")["klippy_state"] == "ready")
    after = files()
    run("scripts/manage.py", "install", failure="--disable-queue-preamble")
    assert files() == after and queue() == "M104 S55"

    # A missing setup sheet lets Moonraker start but prevents the component
    # from loading. Exercise a real activation failure with consent to disable
    # the routine, then verify the original routine is back in the live service.
    (checkout/"setup/plate.html").unlink()
    failed = run("scripts/manage.py", "install", "--disable-queue-preamble", failure="restored and verified")
    assert "setup page is unavailable" in failed.stderr, failed.stderr
    detached()
    assert files() == after and queue() == "M104 S55"
    print("PASS preamble consent and automatic rollback of missing setup page restored the running queue routine")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("--venv-python", default=sys.executable)
    args = parser.parse_args()

    environment = {}
    def first_install(root, env):
        environment.update(env)
        output = bootstrap(root, env, args.venv_python)
        assert re.search(r"Direct Moonraker fallback: http://127\.0\.0\.1:\d+/server/lnpb/setup\?direct=1", output)

    with stack(args.lab.resolve(), bootstrap=first_install) as (api, data):
        assert not api.status()["automatic"]
        assert len(list((data/"lnpb").glob("backup-*"))) == 1
        assert "Build plate setup" in requests.get(api.base+"/server/lnpb/setup", timeout=5).text
        assert not api.trace()
        print("PASS default live-process simulation, discovery, venv, backups, both restarts, doctor and setup")
        lifecycle(api, data, environment, args.venv_python)


if __name__ == "__main__":
    main()
