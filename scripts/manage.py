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
PREAMBLE_WARNING = ("Existing queue preamble would be disabled. Move preparation into the print, "
                    "or use --disable-queue-preamble")
GUARD = "leave_no_print_behind"
UPDATER = "update_manager leave-no-print-behind"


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


def moon_config(path):
    """Read effective options, including Moonraker's ordered, nested includes."""
    parser = configparser.ConfigParser(interpolation=None)
    seen = set()

    def read(file):
        # Moonraker detects aliases by inode but resolves nested relative
        # includes from the selected path, even when it is a symlink.
        stat = file.stat()
        identity = (stat.st_dev, stat.st_ino)
        if identity in seen:
            raise ValueError(f"Repeated Moonraker include in {file.name}")
        seen.add(identity)
        lines = []
        indent = None
        for line in file.read_text(encoding="utf-8").expandtabs(4).splitlines():
            # Strip comments before unescaping literal markers in paths and values.
            line = re.split(r" +[#;]", line, maxsplit=1)[0]
            line = re.sub(r" \\([#;])", r" \1", line)
            stripped = line.lstrip()
            if not stripped or stripped.startswith(("#", ";")):
                continue
            depth = len(line) - len(stripped)
            if indent is not None and depth > indent:
                lines.append(line)
                continue
            indent = None if stripped.startswith("[") else depth
            include = re.match(r"\s*\[include ([^]]+)\]", line)
            if include is None:
                lines.append(line)
                continue
            parser.read_string("\n".join(lines))
            lines.clear()
            pattern = include[1].strip()
            if pattern.startswith("/"):
                pattern = Path(pattern).resolve()
                matches = sorted(pattern.parent.glob(pattern.name))
            else:
                matches = sorted(file.parent.glob(pattern))
            if not matches:
                raise ValueError(f"Missing Moonraker include in {file.name}")
            for child in matches:
                read(child)
        parser.read_string("\n".join(lines))

    read(path)
    return parser


def idle(sock, install, allow_preamble):
    info = rpc(sock, "server.info")
    if info["klippy_state"] == "ready":
        stats = rpc(sock, "printer.objects.query", {"objects": {"print_stats": ["state"]}})
        if stats["status"]["print_stats"]["state"] in ("printing", "paused"):
            raise ValueError("Finish or cancel the current job before changing activation")
    effective = rpc(sock, "server.config")["config"]["job_queue"]["job_transition_gcode"].strip()
    if install and effective and not allow_preamble:
        raise ValueError(PREAMBLE_WARNING)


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


def service_state(sock):
    """Capture what this installation can change, including a previous installation."""
    info = rpc(sock, "server.info")
    config = rpc(sock, "server.config")["config"]
    state = info["klippy_state"]
    guard = None
    if state == "ready" and GUARD in rpc(sock, "printer.objects.list")["objects"]:
        status = rpc(sock, "printer.objects.query", {"objects": {GUARD: None}})["status"][GUARD]
        guard = (status.get("version"), status.get("profile"), status.get("automatic"))
    updater = ("update_manager" in info["components"], config[UPDATER]) if UPDATER in config else None
    return {"state": state, "guard": guard, "setup": "lnpb_setup" in info["components"],
            "updater": updater, "queue": config["job_queue"]["job_transition_gcode"].strip()}


def restart(sock, restoring=False):
    # Moonraker reloads in-process. Wait for the replacement listener, even
    # if the original server is still responding after the restart request.
    previous = sock.stat().st_ctime_ns
    rpc(sock, "server.restart")

    def reconnected():
        if sock.stat().st_ctime_ns == previous:
            return False
        info = rpc(sock, "server.info")
        # A failed Klipper configuration can leave the printer in error.
        # It must be allowed to reload the restored config before it is ready.
        state = info["klippy_state"]
        return state == "ready" or (restoring and state in ("error", "shutdown"))

    wait_for(reconnected, "Moonraker")
    idle(sock, True, restoring)
    info = rpc(sock, "machine.system_info")["system_info"]
    service = info["instance_ids"]["klipper"]
    pid = rpc(sock, "printer.info")["process_id"]
    if service in info.get("available_services", []):
        rpc(sock, "machine.services.restart", {"service": service})
        wait_for(lambda: rpc(sock, "printer.info")["process_id"] != pid
                 and rpc(sock, "server.info")["klippy_state"] == "ready", "Klipper")
    else:
        # In-process RESTART retains its PID and, on reinstall, may already
        # have the extra loaded. Verify the replacement Klippy listener.
        uds = Path(rpc(sock, "server.config")["config"]["server"]["klippy_uds_address"])
        previous = uds.stat().st_ctime_ns
        rpc(sock, "printer.restart")
        wait_for(lambda: uds.stat().st_ctime_ns != previous
                 and rpc(sock, "server.info")["klippy_state"] == "ready", "Klipper")


def doctor(cfg, sock):
    check_queue(sock)
    content = (cfg/"moonraker.conf").read_text().splitlines()
    active = [s.strip() for s in content if s.strip() and not s.lstrip().startswith(("#", ";"))]
    if not active or active[-1] != "[include lnpb-queue.conf]":
        raise ValueError("Restore the queue guard as the last Moonraker include")
    info = rpc(sock, "server.info")
    print("Moonraker queue preamble is empty. Klipper state:", info["klippy_state"])
    print("Configured cameras:", ", ".join(cam["name"] for cam in rpc(sock, "server.webcams.list")["webcams"]))
    result = rpc(sock, "printer.objects.list")["objects"]
    if GUARD not in result or info["klippy_state"] != "ready":
        raise ValueError("Klipper guard is not ready")
    live = rpc(sock, "printer.objects.query", {"objects": {GUARD: None}})
    status = live["status"][GUARD]
    if status.get("version") != RELEASE:
        raise ValueError("Running Klipper guard differs from this checkout")
    if "[lnpb_setup]" in active and "lnpb_setup" not in info["components"]:
        raise ValueError("Moonraker setup page is unavailable. Inspect the component link and restart Moonraker")
    config = rpc(sock, "server.config")["config"]
    if "[include lnpb-update.conf]" in active:
        if "update_manager" not in info["components"] or UPDATER not in config:
            raise ValueError("Check Moonraker Update Manager registration")
        print("Update Manager registered")
    print("Klipper guard", RELEASE, "is loaded. Plate profile:", status["profile"])
    if "[lnpb_setup]" in active:
        print("\nNext, open plate setup in your browser.")
        host = socket.gethostname().split(".")[0] + ".local"
        print(f"Setup: http://{host}/server/lnpb/setup")
        server = config["server"]
        address = server["host"]
        if address in ("0.0.0.0", "::", "all"):
            address = host
        if ":" in address:
            address = f"[{address}]"
        print("Or open /server/lnpb/setup at your usual Mainsail address.")
        print(f"Direct Moonraker fallback: http://{address}:{server['port']}/server/lnpb/setup?direct=1")


def restore_file(path, content):
    if content is None:
        path.unlink(missing_ok=True)
        if os.path.lexists(path):
            raise OSError(f"Could not remove {path}")
    elif not path.exists() or path.read_bytes() != content:
        replace_file(path, content)
        if path.read_bytes() != content:
            raise OSError(f"Could not restore {path}")


def restore_link(path, target):
    if target is None:
        restore_file(path, None)
    else:
        if not path.is_symlink():
            path.symlink_to(target)
        if path.readlink() != target:
            raise OSError(f"Could not restore link {path}")


def restore_services(sock, before, system):
    # If the restart took Moonraker itself down, its API can't restart it.
    # Use only a previously reported active instance. Never request sudo.
    try:
        rpc(sock, "server.info")
    except (OSError, ValueError):
        service = system["instance_ids"].get("moonraker")
        active = system.get("service_state", {}).get(service, {}).get("active_state")
        if (system.get("provider") in ("systemd_cli", "systemd_dbus") and active == "active"
                and service and re.fullmatch(r"moonraker[-_a-zA-Z0-9@.]*", service)):
            subprocess.run(["systemctl", "--no-ask-password", "restart", service + ".service"],
                           check=True, timeout=30)
        wait_for(lambda: rpc(sock, "server.info"), "Moonraker recovery")
    # A failed Klipper service restart can leave no Klippy process to query.
    # Use the instance we saw while it was still connected.
    klipper = system["instance_ids"]["klipper"]
    if (klipper in system.get("available_services", [])
            and rpc(sock, "server.info")["klippy_state"] == "disconnected"):
        rpc(sock, "machine.services.restart", {"service": klipper})
        wait_for(lambda: rpc(sock, "server.info")["klippy_state"] == "ready", "Klipper recovery")
    idle(sock, False, True)
    try:
        restart(sock, restoring=True)
    except (OSError, KeyError, ValueError):
        # A rejected restart may have left both original services untouched.
        if service_state(sock) != before:
            raise
    if service_state(sock) != before:
        raise ValueError("Previous Klipper guard or Moonraker configuration did not recover")


class Installation:
    """Keep the undo record until activation and readiness have both succeeded."""

    def __init__(self, sock, fallback):
        self.sock = sock
        self.fallback = fallback
        self.files = {}
        self.links = {}
        self.worker_backup = None
        self.system = None
        self.before = None

    def prepare_worker(self, worker):
        # pip can change an existing environment even when it returns failure.
        # Keep a same-filesystem copy for recovery by rename.
        env = PROJECT/".venv"
        backup = Path(tempfile.mkdtemp(prefix=".lnpb-worker-", dir=PROJECT))
        try:
            if env.exists():
                shutil.copytree(env, backup/"previous", symlinks=True)
        except BaseException:
            shutil.rmtree(backup, ignore_errors=True)
            raise
        self.worker_backup = backup
        subprocess.run([sys.executable, "-m", "venv", str(env)], check=True)
        subprocess.run([worker, "-m", "pip", "install", "--disable-pip-version-check", "--quiet",
                        "-r", str(PROJECT/"requirements.txt")], check=True)

    def restore_worker(self):
        env = PROJECT/".venv"
        previous = self.worker_backup/"previous"
        failed = self.worker_backup/"failed"
        if env.exists() and not failed.exists():
            env.rename(failed)
        if previous.exists():
            previous.rename(env)

    def activate(self, cfg, fallback_content, install):
        self.system = rpc(self.sock, "machine.system_info")["system_info"]
        self.before = service_state(self.sock)
        # Moonraker may create or overwrite its fallback on either restart.
        self.files[self.fallback] = fallback_content
        if install:
            restart(self.sock)
            doctor(cfg, self.sock)
        else:
            restart(self.sock, restoring=True)
            expected = moon_config(cfg/"moonraker.conf")
            queue = expected.get("job_queue", "job_transition_gcode", fallback="").strip()
            if service_state(self.sock) != {"state": "ready", "guard": None, "setup": False,
                                            "updater": None, "queue": queue}:
                raise ValueError("Could not verify removal of LNPB")
            print("LNPB removed. Moonraker and Klipper are ready.")

    def recover(self):
        failures = []

        def attempt(action, *args):
            for retry in range(2):
                try:
                    action(*args)
                    return
                except Exception as exc:
                    if retry:
                        failures.append(str(exc))

        for path, original in reversed(self.files.items()):
            attempt(restore_file, path, original)
        for path, target in self.links.items():
            attempt(restore_link, path, target)
        if self.worker_backup:
            attempt(self.restore_worker)
        if self.before is not None and not failures:
            attempt(restore_services, self.sock, self.before, self.system)
            attempt(restore_file, self.fallback, self.files[self.fallback])
        return failures

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc is not None:
            failures = self.recover()
            if failures:
                if self.worker_backup:
                    failures.append(f"Worker backup directory {self.worker_backup}")
                raise ValueError(f"{exc}. Automatic rollback incomplete. Check services and backups. "
                                 + " / ".join(failures)) from exc
        if self.worker_backup:
            shutil.rmtree(self.worker_backup, ignore_errors=True)
        if exc is not None and self.before is not None:
            raise ValueError(f"{exc}. Previous configuration and services restored and verified") from exc


def manage(args):
    data, klipper = args.data.expanduser().resolve(), args.klipper.expanduser().resolve()
    cfg = data/"config"
    sock = data/"comms/moonraker.sock"
    if args.action == "doctor":
        return doctor(cfg, sock)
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
    fallback = cfg/".moonraker.conf.bkp"
    if fallback.is_symlink() or (fallback.exists() and not fallback.is_file()):
        raise ValueError("Expected a regular Moonraker fallback configuration")
    online = sock.exists()

    def preflight():
        if online:
            idle(sock, install, args.disable_queue_preamble)
        if not install:
            return
        original = moon_config(moon)
        if not args.disable_queue_preamble:
            for config in [original] + ([moon_config(fallback)] if fallback.exists() else []):
                if config.get("job_queue", "job_transition_gcode", fallback="").strip():
                    raise ValueError(PREAMBLE_WARNING)
        return original

    original = preflight()
    # A user-editable file holds Klipper options. The native queue guard has no
    # knobs and must match this release on every installation.
    worker = str(args.worker_python.expanduser().absolute()) if args.worker_python else str(PROJECT/".venv/bin/python")
    additions = {cfg/"lnpb.cfg": f"[leave_no_print_behind]\nworker_python: {worker}\n".encode(),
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
    dedicated = Path(worker).absolute() == PROJECT/".venv/bin/python" and not (PROJECT/".venv").is_symlink()
    if args.action == "update-manager" or (install and dedicated and not args.no_updater):
        if args.action == "update-manager" and START.encode() not in old[moon]:
            raise ValueError("Install LNPB in this printer instance first")
        if not dedicated:
            raise ValueError("Use the dedicated project .venv to enable managed dependency updates")
        output = cfg/"lnpb-update.conf"
        generated = update_config().encode()
        existing = output.read_bytes() if output.exists() else None
        if existing not in (None, generated, UPDATE_BASE + generated):
            raise ValueError("Existing lnpb-update.conf differs. Review it before replacement")
        if existing is None:
            additions[output] = generated if original.has_section("update_manager") else UPDATE_BASE + generated
        elif existing == generated and not original.has_section("update_manager"):
            # Older offline installs wrote the extension without its base.
            old[output], updated[output] = existing, UPDATE_BASE + generated
        if update_lines not in updated[moon]:
            updated[moon] = updated[moon].replace(START.encode(), update_lines+START.encode(), 1)
    elif not install:
        updated[moon] = updated[moon].replace(update_lines, b"").replace(setup_lines, b"")
    if fallback.exists():
        old[fallback] = fallback.read_bytes()
        if not install and b"[lnpb_setup]" in old[fallback] and b"# LNPB plate setup" not in old[fallback]:
            # Moonraker's flattened backup lost the original transition and
            # include markers. Regenerate it from the detached source.
            updated[fallback] = updated[moon]
        else:
            updated[fallback] = block(old[fallback].decode(), ["[include lnpb-queue.conf]"], install).encode()
        if not install:
            updated[fallback] = updated[fallback].replace(update_lines, b"").replace(setup_lines, b"")
    state = data/"lnpb"
    state.mkdir(mode=0o700, exist_ok=True)
    activate = online and not args.no_restart
    with Installation(sock, fallback) as transaction:
        backups = None
        for path in updated:
            if activate or updated[path] != old[path]:
                if backups is None:
                    backups = Path(tempfile.mkdtemp(prefix=time.strftime("backup-%Y%m%d-%H%M%S-"), dir=state))
                shutil.copy2(path, backups/path.name)
        if backups:
            print("Configuration backups:", backups, flush=True)
        if install:
            if args.action == "install" and not args.worker_python and dedicated:
                transaction.prepare_worker(worker)
            subprocess.run([worker, "-B", "-c", "import numpy; from PIL import Image; assert Image.Resampling.BILINEAR"],
                           check=True)
            # Included files can change during dependency setup without touching moonraker.conf.
            preflight()
            for path, body in additions.items():
                if path.is_symlink() and not path.exists():
                    raise ValueError(f"Cannot install over a broken link at {path}")
                if not path.exists():
                    transaction.files[path] = None
                    replace_file(path, body)
            for path, target in ((link, PROJECT/"lnpb"), (setup_link, PROJECT/"setup/lnpb_setup.py")):
                if not path.is_symlink():
                    path.symlink_to(target)
                    transaction.links[path] = None
        for path in updated:
            if path.read_bytes() != old[path]:
                raise ValueError("Configuration changed during installation")
            if updated[path] != old[path]:
                transaction.files[path] = old[path]
                replace_file(path, updated[path])
        if not install and args.remove_extra:
            for path in (link, setup_link):
                if path.is_symlink():
                    transaction.links[path] = path.readlink()
                    path.unlink()
        if activate:
            idle(sock, install, args.disable_queue_preamble)
            transaction.activate(cfg, old.get(fallback), install)
        else:
            print("Configuration prepared only. Restart Moonraker and Klipper while idle, then verify readiness.")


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
