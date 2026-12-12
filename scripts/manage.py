#!/usr/bin/env python3
"""Install this extra in an existing Linux printer instance or remove its activation."""

import argparse
import configparser
import contextlib
import fcntl
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT))
from lnpb import RELEASE  # noqa: E402
from lnpb.cameras import check_queue, rpc  # noqa: E402 - also run from an uninstalled checkout

START = "# BEGIN Leave No Print Behind"
END = "# END Leave No Print Behind"
UPDATE_LINES = "# LNPB Update Manager\n[include lnpb-update.conf]\n"
SETUP_LINES = "# LNPB plate setup\n[lnpb_setup]\n"
UPDATE_BASE = b"[update_manager]\nenable_system_updates: False\n"


def replace_file(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            if path.exists():
                os.fchmod(stream.fileno(), path.stat().st_mode & 0o777)
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def block(text, lines, install, printer=False):
    nl = "\r\n" if "\r\n" in text else "\n"
    body = nl.join([START] + lines + [END]) + nl
    if START in text or END in text:
        if text.count(START) != 1 or text.count(END) != 1 or body not in text:
            raise ValueError("Managed include block has changed. Inspect it before continuing")
        if install and not printer and text.split(body, 1)[1].strip():
            raise ValueError("The Moonraker queue guard must be the last include")
        return text if install else text.replace(body, "")
    if not install:
        return text
    if any(line in text for line in lines):
        raise ValueError("A requested include already exists outside the managed block")
    index = text.find("#*# <") if printer else -1
    index = len(text) if index == -1 else index
    prefix = text[:index]
    if prefix and not prefix.endswith("\n"):
        prefix += nl
    return prefix + body + text[index:]


def update_config(project=PROJECT):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(project), *args], text=True).strip()
    if Path(git("rev-parse", "--show-toplevel")).resolve() != project.resolve():
        raise ValueError("Update Manager needs a standalone checkout")
    origin = git("remote", "get-url", "origin")
    if (not origin or any(c.isspace() for c in origin)
            or re.search(r"://[^/]*@", origin)):
        raise ValueError("Use a Git origin without inline credentials or whitespace")
    branch = git("symbolic-ref", "--short", "HEAD")
    return (f"[update_manager leave-no-print-behind]\ntype: git_repo\nchannel: dev\n"
            f"path: {project}\norigin: {origin}\nprimary_branch: {branch}\n"
            f"virtualenv: {project}/.venv\nrequirements: requirements.txt\n"
            "is_system_service: False\n")


def discover(args):
    if not args.data:
        matches = [d for d in Path.home().glob("*_data")
                   if (d/"config/moonraker.conf").is_file() and (d/"config/printer.cfg").is_file()]
        if len(matches) != 1:
            raise ValueError("Choose the printer instance with --data PATH")
        args.data = matches[0]
    sock = args.data.expanduser()/"comms/moonraker.sock"
    if not args.klipper:
        args.klipper = Path("~/klipper")
        if sock.exists() and rpc(sock, "server.info")["klippy_state"] == "ready":
            info = rpc(sock, "printer.info")
            args.klipper = Path(info["klipper_path"])
            if Path(info["config_file"]).resolve() != (args.data.expanduser()/"config/printer.cfg").resolve():
                raise ValueError("Active printer configuration differs from the selected printer.cfg")


def idle(sock, install, allow_preamble):
    info = rpc(sock, "server.info")
    if info["klippy_state"] == "ready":
        stats = rpc(sock, "printer.objects.query", {"objects": {"print_stats": ["state"]}})
        if stats["status"]["print_stats"]["state"] in ("printing", "paused"):
            raise ValueError("Finish or cancel the current job before changing activation")
    effective = rpc(sock, "server.config")["config"]["job_queue"]["job_transition_gcode"].strip()
    if install and effective and not allow_preamble:
        raise ValueError("Existing queue preamble would be disabled. Move preparation into the print, or use --disable-queue-preamble")


def wait_for(probe, description):
    until = time.monotonic() + 45
    while time.monotonic() < until:
        time.sleep(.25)
        try:
            if probe():
                return
        except (OSError, ValueError, KeyError):
            pass
    raise ValueError(description + " did not become ready. Inspect service logs and configuration backups")


def restart(sock):
    # Moonraker reloads in-process. Wait for the replacement listener, even
    # if the original server is still responding after the restart request.
    previous = sock.stat().st_ctime_ns
    rpc(sock, "server.restart")
    wait_for(lambda: sock.stat().st_ctime_ns != previous and
             rpc(sock, "server.info")["klippy_state"] == "ready", "Moonraker")
    idle(sock, True, False)
    info = rpc(sock, "machine.system_info")["system_info"]
    service = info["instance_ids"]["klipper"]
    pid = rpc(sock, "printer.info")["process_id"]
    if service in info.get("available_services", []):
        rpc(sock, "machine.services.restart", {"service": service})
        wait_for(lambda: rpc(sock, "printer.info")["process_id"] != pid
                 and rpc(sock, "server.info")["klippy_state"] == "ready", "Klipper")
    else:
        rpc(sock, "printer.restart")
        wait_for(lambda: rpc(sock, "server.info")["klippy_state"] == "ready"
                 and "leave_no_print_behind" in rpc(sock, "printer.objects.list")["objects"], "Klipper")


def manage(args):
    data, klipper = args.data.expanduser().resolve(), args.klipper.expanduser().resolve()
    cfg = data/"config"
    sock = data/"comms/moonraker.sock"
    if args.action == "doctor":
        check_queue(sock)
        content = (cfg/"moonraker.conf").read_text().splitlines()
        active = [s.strip() for s in content if s.strip() and not s.lstrip().startswith(("#", ";"))]
        if not active or active[-1] != "[include lnpb-queue.conf]":
            raise ValueError("Restore the queue guard as the last Moonraker include")
        info = rpc(sock, "server.info")
        print("Moonraker queue preamble is empty. Klipper state:", info["klippy_state"])
        print("Configured cameras:", ", ".join(cam["name"] for cam in rpc(sock, "server.webcams.list")["webcams"]))
        result = rpc(sock, "printer.objects.list")["objects"]
        if "leave_no_print_behind" not in result or info["klippy_state"] != "ready":
            raise ValueError("Klipper guard is not ready")
        live = rpc(sock, "printer.objects.query", {"objects": {"leave_no_print_behind": None}})
        status = live["status"]["leave_no_print_behind"]
        if status.get("version") != RELEASE:
            raise ValueError("Running Klipper guard differs from this checkout")
        if "[lnpb_setup]" in active and "lnpb_setup" not in info["components"]:
            raise ValueError("Moonraker setup page is unavailable. Inspect the component link and restart Moonraker")
        if "[include lnpb-update.conf]" in active:
            if ("update_manager" not in info["components"] or
                    "update_manager leave-no-print-behind" not in rpc(sock, "server.config")["config"]):
                raise ValueError("Check Moonraker Update Manager registration")
            print("Update Manager registered")
        print("Klipper guard", RELEASE, "is loaded. Plate profile:", status["profile"])
        if "[lnpb_setup]" in active:
            print(f"Setup: http://{socket.gethostname()}.local/server/lnpb/setup")
            print("Or open /server/lnpb/setup at your usual Mainsail address.")
        return
    install = args.action in ("install", "update-manager")
    extras = klipper/"klippy/extras"
    link = extras/"leave_no_print_behind"
    if not (extras/"virtual_sdcard.py").is_file():
        raise ValueError("Expected an existing Klipper source checkout")
    if os.path.lexists(link) and (not link.is_symlink() or link.resolve() != PROJECT/"lnpb"):
        raise ValueError("An unrelated extra owns the requested link")
    components = args.moonraker.expanduser().resolve()/"moonraker/components"
    setup_link = components/"lnpb_setup.py"
    if not (components/"application.py").is_file():
        raise ValueError("Select the Moonraker source checkout with --moonraker PATH")
    if os.path.lexists(setup_link) and (not setup_link.is_symlink()
                                      or setup_link.resolve() != PROJECT/"setup/lnpb_setup.py"):
        raise ValueError("An unrelated Moonraker component owns the setup link")
    printer, moon = cfg/"printer.cfg", cfg/"moonraker.conf"
    if any(path.is_symlink() or not path.is_file() for path in (printer, moon)):
        raise ValueError("Expected regular printer.cfg and moonraker.conf in the selected instance")
    # A user-editable file holds Klipper options. The native queue guard has no
    # knobs and must match this release on every installation.
    worker = str(args.worker_python.expanduser().absolute()) if args.worker_python else str(PROJECT/".venv/bin/python")
    additions = {cfg/"lnpb.cfg": f"[leave_no_print_behind]\nworker_python: {worker}\nautomatic_profiles:\n".encode(),
                 cfg/"lnpb.json": (PROJECT/"config/lnpb.json").read_bytes(),
                 cfg/"lnpb-queue.conf": (PROJECT/"config/lnpb-queue.conf").read_bytes()}
    if install and (cfg/"lnpb.cfg").exists():
        options = configparser.ConfigParser(interpolation=None)
        options.read(cfg/"lnpb.cfg")
        if options.sections() != ["leave_no_print_behind"]:
            raise ValueError("lnpb.cfg must contain the leave_no_print_behind section")
        worker = os.path.expanduser(options.get("leave_no_print_behind", "worker_python", fallback=worker))
    if install and (cfg/"lnpb-queue.conf").exists() and (cfg/"lnpb-queue.conf").read_bytes() != additions[cfg/"lnpb-queue.conf"]:
        raise ValueError("Existing queue guard differs. Review it before installation")
    old = {path: path.read_bytes() for path in (printer, moon)}
    updated = {printer: block(old[printer].decode(), ["[include lnpb.cfg]"], install, True).encode(),
               moon: block(old[moon].decode(), ["[include lnpb-queue.conf]"], install).encode()}
    newline = b"\r\n" if b"\r\n" in old[moon] else b"\n"
    update_lines = UPDATE_LINES.encode().replace(b"\n", newline)
    setup_lines = SETUP_LINES.encode().replace(b"\n", newline)
    if install and setup_lines not in updated[moon]:
        updated[moon] = updated[moon].replace(START.encode(), setup_lines+START.encode(), 1)
    dedicated = Path(worker).absolute() == PROJECT/".venv/bin/python"
    if args.action == "update-manager" or (install and dedicated and not args.no_updater):
        if args.action == "update-manager" and START.encode() not in old[moon]:
            raise ValueError("Install LNPB in this printer instance first")
        if not dedicated:
            raise ValueError("Use the dedicated project .venv to enable managed dependency updates")
        output = cfg/"lnpb-update.conf"
        additions[output] = update_config().encode()
        if not output.exists() and sock.exists() and "update_manager" not in rpc(sock, "server.info")["components"]:
            additions[output] = UPDATE_BASE + additions[output]
        if output.exists() and output.read_bytes() == UPDATE_BASE + additions[output]:
            additions[output] = output.read_bytes()
        if output.exists() and output.read_bytes() != additions[output]:
            raise ValueError("Existing lnpb-update.conf differs. Review it before replacement")
        if update_lines not in updated[moon]:
            updated[moon] = updated[moon].replace(START.encode(), update_lines+START.encode(), 1)
    elif not install:
        updated[moon] = updated[moon].replace(update_lines, b"").replace(setup_lines, b"")
    fallback = cfg/".moonraker.conf.bkp"
    if fallback.exists():
        if fallback.is_symlink() or not fallback.is_file():
            raise ValueError("Expected a regular Moonraker fallback configuration")
        old[fallback] = fallback.read_bytes()
        updated[fallback] = block(old[fallback].decode(), ["[include lnpb-queue.conf]"], install).encode()
        if not install:
            updated[fallback] = updated[fallback].replace(update_lines, b"").replace(setup_lines, b"")
    state = data/"lnpb"
    state.mkdir(mode=0o700, exist_ok=True)
    if sock.exists():
        idle(sock, install, args.disable_queue_preamble)
    if install:
        if args.action == "install" and not args.worker_python and worker == str(PROJECT/".venv/bin/python"):
            subprocess.run([sys.executable, "-m", "venv", str(PROJECT/".venv")], check=True)
            subprocess.run([worker, "-m", "pip", "install", "-r", str(PROJECT/"requirements.txt")], check=True)
        subprocess.run([worker, "-c", "import numpy; from PIL import Image; assert Image.Resampling.BILINEAR"], check=True)
        if sock.exists():
            idle(sock, True, args.disable_queue_preamble)
    with contextlib.ExitStack() as rollback:
        backups = None
        for path in updated:
            if updated[path] != old[path]:
                if backups is None:
                    backups = Path(tempfile.mkdtemp(prefix=time.strftime("backup-%Y%m%d-%H%M%S-"), dir=state))
                shutil.copy2(path, backups/path.name)
        if install:
            for path, body in additions.items():
                if not path.exists():
                    replace_file(path, body)
                    rollback.callback(path.unlink, missing_ok=True)
            if not link.is_symlink():
                link.symlink_to(PROJECT/"lnpb", target_is_directory=True)
                rollback.callback(link.unlink, missing_ok=True)
            if not setup_link.is_symlink():
                setup_link.symlink_to(PROJECT/"setup/lnpb_setup.py")
                rollback.callback(setup_link.unlink, missing_ok=True)
        for path in updated:
            if updated[path] != old[path]:
                if path.read_bytes() != old[path]:
                    raise ValueError("Configuration changed during installation")
                replace_file(path, updated[path])
                rollback.callback(replace_file, path, old[path])
        if not install and args.remove_extra and link.is_symlink():
            link.unlink()
        if not install and args.remove_extra and setup_link.is_symlink():
            setup_link.unlink()
        rollback.pop_all()
        if backups:
            print("Configuration backups:", backups)
    if install and not args.no_restart and sock.exists():
        idle(sock, True, args.disable_queue_preamble)
        restart(sock)
        manage(argparse.Namespace(**dict(vars(args), action="doctor")))
    else:
        print("Configuration prepared. Restart Moonraker and Klipper while idle, then verify readiness.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["install", "doctor", "update-manager", "uninstall"])
    parser.add_argument("--klipper", type=Path)
    parser.add_argument("--moonraker", type=Path, default=Path("~/moonraker"))
    parser.add_argument("--data", type=Path)
    parser.add_argument("--no-restart", action="store_true", help="Stage configuration only")
    parser.add_argument("--no-updater", action="store_true", help="Skip updater setup for a detached checkout")
    parser.add_argument("--worker-python", type=Path, help="Existing worker environment with the required libraries")
    parser.add_argument("--disable-queue-preamble", action="store_true",
                        help="Acknowledge suppression of an existing Moonraker queue transition")
    parser.add_argument("--remove-extra", action="store_true",
                        help="On uninstall, remove the shared extra link after the last instance is retired")
    args = parser.parse_args()
    try:
        discover(args)
        # Serialize installers across printer instances sharing a Klipper checkout.
        with contextlib.ExitStack() as stack:
            if args.action != "doctor":
                fd = os.open(args.klipper.expanduser()/"klippy/extras", os.O_RDONLY)
                stack.callback(os.close, fd)
                fcntl.flock(fd, fcntl.LOCK_EX)
            manage(args)
    except (OSError, KeyError, ValueError, configparser.Error, subprocess.CalledProcessError) as exc:
        sys.exit("LNPB: " + str(exc))


if __name__ == "__main__":
    main()
