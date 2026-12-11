"""Rehearse the operator's bundled-clone, default install, updater and uninstall."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bundle", type=Path)
    parser.add_argument("--venv-python", default=sys.executable)
    args = parser.parse_args()
    with tempfile.TemporaryDirectory(prefix="lnpb-bundle-") as tmp:
        base = Path(tmp)
        checkout, mirror = base/"checkout", base/"origin.git"
        def run(*cmd):
            return subprocess.check_output(list(map(str, cmd)), cwd=base, text=True)
        run("git", "clone", "-q", "--branch", "main", args.bundle.resolve(), checkout)
        assert run("git", "-C", checkout, "describe", "--tags", "--exact-match").strip() == "v0.1.0-rc.1"
        run("git", "clone", "-q", "--bare", checkout, mirror)
        run("git", "-C", checkout, "remote", "set-url", "origin", mirror.as_uri())
        extras = base/"klipper/klippy/extras"
        extras.mkdir(parents=True)
        (extras/"virtual_sdcard.py").touch()
        cfg = base/"data/config"
        cfg.mkdir(parents=True)
        printer, moon = cfg/"printer.cfg", cfg/"moonraker.conf"
        printer.write_text("[printer]\n")
        moon.write_text("[server]\n")
        def manage(action, *more):
            run(args.venv_python, checkout/"scripts/manage.py", action, "--klipper", base/"klipper",
                "--data", base/"data", *more)
        manage("install")
        assert (extras/"leave_no_print_behind").resolve() == checkout/"lnpb"
        assert "automatic_profiles:\n" in (cfg/"lnpb.cfg").read_text()
        run(checkout/".venv/bin/python", "-c", "import numpy; from PIL import Image")
        manage("update-manager")
        manage("update-manager")
        current = moon.read_text()
        assert current.count("[include lnpb-update.conf]") == 1
        assert current.index("[include lnpb-update.conf]") < current.index("[include lnpb-queue.conf]")
        assert f"origin: {mirror.as_uri()}" in (cfg/"lnpb-update.conf").read_text()
        manage("uninstall", "--remove-extra")
        assert printer.read_text() == "[printer]\n" and moon.read_text() == "[server]\n"
        assert not (extras/"leave_no_print_behind").is_symlink()
        print("PASS final bundle clone, isolated default worker installation, managed updater activation and uninstall")


if __name__ == "__main__":
    main()
