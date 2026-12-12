"""Exercise real Moonraker and Klippy using a Linux-process MCU without GPIO."""

import argparse
import contextlib
import io
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import requests

from .scenes import QUADS, scene

PROJECT = Path(__file__).resolve().parents[1]
PAYLOAD = "M104 S120\nM140 S45\nG28\nPROBE\nG1 X4 Y3 Z2 F600\n"


def wait(fn, timeout=14):
    until = time.monotonic() + timeout
    last = None
    while time.monotonic() < until:
        try:
            last = fn()
            if last:
                return last
        except (requests.RequestException, KeyError, FileNotFoundError) as exc:
            last = str(exc)
        time.sleep(.10)
    raise AssertionError(f"Timed out waiting for {fn}. Last observation {last!r}")


class Camera(BaseHTTPRequestHandler):
    item = "empty"
    side_item = None
    mode = "live"
    counter = 0
    fail_next = 0
    fail_count = 0
    fault_lock = threading.Lock()
    size = (480, 360)

    def render(self, side, frame):
        return scene(angle="side" if side else "top",
                     item=(self.side_item or self.item) if side else self.item,
                     frame=4 if self.mode == "frozen" else frame, size=self.size)

    def do_GET(self):
        inspection = re.search(r"[?&]lnpb=[a-f0-9]{32}(?:&|$)", self.path)
        with self.fault_lock:
            if inspection and self.fail_next > 0:
                type(self).fail_next -= 1
                type(self).fail_count += 1
                self.send_error(503)
                return
            if inspection:
                type(self).counter += 1
            frame = self.counter
        if self.mode == "offline":
            self.send_error(503)
            return
        if self.mode == "slow":
            time.sleep(2.6)
        image = self.render(self.path.startswith("/side"), frame)
        buf = io.BytesIO()
        image.save(buf, format="JPEG", quality=95)
        self.send_response(200)
        mono, wall = time.monotonic(), time.time()
        self.send_header("Content-Type", "image/jpeg")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("X-UStreamer-Online", "true")
        self.send_header("X-UStreamer-Grab-Begin-Timestamp", str(mono-(12 if self.mode == "stale" else 0.02)))
        self.send_header("X-UStreamer-Send-Timestamp", str(mono))
        self.send_header("X-Timestamp", str(wall))
        self.end_headers()
        try:
            if self.mode == "trickle":
                for _ in range(30):
                    self.wfile.write(b"x")
                    self.wfile.flush()
                    time.sleep(.5)
                return
            self.wfile.write(buf.getvalue())
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, *args):
        pass


@contextlib.contextmanager
def stack(lab, moon_extra="", browser=False, bootstrap=None, camera=Camera, solo=False):
    camera.fail_next = camera.fail_count = 0
    # Refuse to use a device or a service path supplied by a caller. All sockets,
    # PTYs, copied extras, configs and databases belong to this invocation.
    with tempfile.TemporaryDirectory(prefix="lnpb-") as tmp, contextlib.ExitStack() as cleanup:
        root = Path(tmp)
        data = root/"data"
        cfg = data/"config"
        gcode = data/"gcodes"
        for d in (cfg, gcode/"sub", data/"comms", data/"logs", root/"home"):
            d.mkdir(parents=True, exist_ok=True)
        ksrc, msrc = lab/"klipper", root/"moonraker"
        shutil.copytree(lab/"moonraker/moonraker", msrc/"moonraker", ignore=shutil.ignore_patterns("__pycache__"))
        for folder in ("scripts", "docs"):
            (msrc/folder).symlink_to(lab/"moonraker"/folder)
        kcopy = root/"klipper"
        shutil.copytree(ksrc/"klippy", kcopy/"klippy", ignore=shutil.ignore_patterns("__pycache__"))
        for d in ("src", "lib", "scripts", "config", "docs"):
            (kcopy/d).symlink_to(ksrc/d)
        shutil.copy(PROJECT/"tests/lnpb_sim.py", kcopy/"klippy/kinematics")
        shutil.copy(PROJECT/"tests/lnpb_trace.py", kcopy/"klippy/extras")
        server = ThreadingHTTPServer(("127.0.0.1", 0), camera)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        cleanup.callback(server.server_close)
        cleanup.callback(server.shutdown)
        camera_port = server.server_port
        camera_base = f"http://127.0.0.1:{camera_port}" if browser else ""
        with socket.socket() as spare:
            spare.bind(("127.0.0.1", 0))
            port = spare.getsockname()[1]
        ksocket = data/"comms/klippy.sock"
        worker_python = lab/"moon-env/bin/python"
        (cfg/"printer.cfg").write_text(f"""
[mcu]
serial: {root}/mcu
[printer]
kinematics: lnpb_sim
max_velocity: 100
max_accel: 1000
[virtual_sdcard]
path: {gcode}
[pause_resume]
[stepper_enable]
[display_status]
{"[idle_timeout]" if browser else ""}
{"timeout: 3" if browser else ""}
[respond]
[force_move]
enable_force_move: True
[gcode_macro PAUSE]
rename_existing: BASE_PAUSE
gcode:
    BASE_PAUSE
[gcode_macro CANCEL_PRINT]
rename_existing: BASE_CANCEL_PRINT
gcode:
    G1 X27
    BASE_CANCEL_PRINT
[gcode_macro RESUME]
rename_existing: BASE_RESUME
gcode:
    G1 X28
    BASE_RESUME
[gcode_macro LAB_FAIL]
gcode:
    {{action_raise_error("Synthetic print failure")}}
[gcode_macro PRINT_START]
gcode:
    M104 S109
[gcode_macro PRINT_END]
gcode:
    G1 X0 Y0 Z0 F1200
    M400
[lnpb_trace]
""")
        profiles = {"default": {"cameras": {"Bed": {"corners": QUADS["top"]},
                                             "Side": {"corners": QUADS["side"]}}}}
        (cfg/"lnpb.json").write_text(json.dumps({"version": 1, "profiles": profiles}))
        side = "" if solo else f"""[webcam Side]
stream_url: {camera_base}/side
snapshot_url: {camera_base}/side
service: mjpegstreamer-adaptive
target_fps: 1"""
        (cfg/"moonraker.conf").write_text(f"""
[server]
host: 127.0.0.1
port: {port}
klippy_uds_address: {ksocket}
[machine]
provider: none
validate_service: False
validate_config: False
[authorization]
trusted_clients:
    127.0.0.1
cors_domains:
    http://127.0.0.1:*
[octoprint_compat]
[webcam Bed]
stream_url: {camera_base}/top
snapshot_url: {camera_base}/top
service: mjpegstreamer-adaptive
target_fps: 1
{side}
[job_queue]
automatic_transition: True
job_transition_gcode: M104 S251
{moon_extra}
""")
        manage = [worker_python, PROJECT/"scripts/manage.py"]
        paths = ["--data", data, "--klipper", kcopy, "--moonraker", msrc]
        if bootstrap:
            moon = cfg/"moonraker.conf"
            moon.write_text(moon.read_text().replace("job_transition_gcode: M104 S251", ""))
            (cfg/"lnpb.json").unlink()
            (root/"home/printer_data").symlink_to(data)
            (root/"home/moonraker").symlink_to(msrc)
        else:
            subprocess.run([*manage, "install", *paths, "--worker-python", worker_python, "--disable-queue-preamble"],
                           check=True, stdout=subprocess.DEVNULL)
            options = cfg/"lnpb.cfg"
            # Deliberately carry a legacy name-only grant in upgrade tests.
            profile = "" if browser else "automatic_profiles: default\n"
            options.write_text(options.read_text() + profile
                               + f"capture_completed: True\nwebcam_origin: http://127.0.0.1:{camera_port}\n")
        for name in ("sub/first plate.gcode", "next.gcode", "other.gcode"):
            (gcode/name).write_text(PAYLOAD + ("PRINT_END\n" if browser else ""))
        env = dict(os.environ, HOME=str(root/"home"), PYTHONDONTWRITEBYTECODE="1",
                   OPENBLAS_NUM_THREADS="1")
        def start(name, args, cwd):
            stream = cleanup.enter_context((root/(name+".log")).open("ab"))
            proc = subprocess.Popen(list(map(str, args)), cwd=cwd, env=env,
                                    stdin=subprocess.DEVNULL, stdout=stream, stderr=stream)
            def stop():
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(3)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        proc.wait()
            cleanup.callback(stop)
            return proc
        mcu = ksrc/"out/klipper.elf"
        if ("CONFIG_MACH_LINUX=y" not in (ksrc/".config").read_text()
                or json.loads((ksrc/"out/klipper.dict").read_text())["config"]["MCU"] != "linux"):
            raise ValueError("Build the Linux-process test MCU first")
        margs = [mcu, "-I", root/"mcu"]
        mproc = start("mcu", margs, root)
        wait(lambda: (root/"mcu").exists())
        kargs = [lab/"env/bin/python", kcopy/"klippy/klippy.py", cfg/"printer.cfg",
                 "-I", root/"gcode.pty", "-a", ksocket, "-l", root/"klippy.log"]
        kproc = start("klippy-stdout", kargs, kcopy)
        service_python = lab/"moonraker-env/bin/python"
        start("moonraker", [service_python if service_python.exists() else worker_python,
                            "-m", "moonraker", "-d", data, "-n"], msrc)
        api = API(port)
        def crash_and_reboot(expected="ready"):
            nonlocal kproc, mproc
            kproc.kill()
            kproc.wait()
            mproc.kill()
            mproc.wait()
            mproc = start("mcu", margs, root)
            wait(lambda: (root/"mcu").exists())
            kproc = start("klippy-stdout", kargs, kcopy)
            wait(lambda: api.get("/server/info")["klippy_state"] == expected, 30)
        api.crash_and_reboot = crash_and_reboot
        try:
            wait(lambda: api.get("/server/info")["klippy_state"] == "ready", 40)
            if bootstrap:
                bootstrap(root, env)
            subprocess.run([*manage, "doctor", *paths], check=True, stdout=subprocess.DEVNULL)
            yield api, data
        except BaseException:
            for name in ("klippy.log", "moonraker.log", "klippy-stdout.log"):
                path = root/name
                if path.exists():
                    shutil.copy(path, lab/("last-" + name))
            raise


class API:
    def __init__(self, port):
        self.base = f"http://127.0.0.1:{port}"

    def call(self, method, path, **kwargs):
        r = requests.request(method, self.base+path, timeout=8, **kwargs)
        if not r.ok:
            raise requests.HTTPError(f"{r.status_code} {r.text[:500]}")
        if not r.content:
            return None
        data = r.json()
        return data.get("result", data)

    def get(self, path):
        return self.call("GET", path)

    def post(self, path, **kwargs):
        return self.call("POST", path, **kwargs)

    def gcode(self, script):
        return self.post("/printer/gcode/script", json={"script": script})

    def status(self, obj="leave_no_print_behind"):
        return self.get("/printer/objects/query?"+obj)["status"][obj]

    def held(self, text=""):
        state = self.status()
        return state if state["state"] == "held" and text.lower() in state["message"].lower() else None

    def trace(self):
        return self.status("lnpb_trace")["commands"]

    def job(self, name="sub/first plate.gcode"):
        return self.post("/printer/print/start", json={"filename": name})

    def expect_error(self, fn):
        try:
            fn()
        except requests.HTTPError:
            return
        raise AssertionError("Expected request to be refused")

    def confirm(self):
        ticket = self.status()["job"]
        self.gcode("LNPB_OVERRIDE JOB="+ticket)
        command = re.search(r"LNPB_CONFIRM JOB=[a-f0-9]+ CODE=[a-f0-9]+",
                            self.status()["message"])[0]
        self.gcode(command)
        return command

    def park(self):
        self.gcode("M400\nG28\nM400")
        self.wait_settled()

    def wait_settled(self):
        def settled():
            head = self.status("toolhead")
            return head["estimated_print_time"] - head["print_time"] >= .55
        wait(settled)


def exercise(api, data):
    assert not api.get("/server/config")["config"]["job_queue"]["job_transition_gcode"]
    assert len(api.get("/server/webcams/list")["webcams"]) == 2
    api.expect_error(lambda: api.gcode("PRINT_START"))
    api.gcode("LNPB_CAMERAS")
    wait(lambda: "Side (enabled)" in api.status()["message"])
    api.job()
    wait(lambda: api.held("No reference"))
    api.post("/printer/print/resume")
    api.expect_error(lambda: api.job("other.gcode"))
    assert api.trace() == []
    api.post("/printer/print/cancel")
    api.post("/printer/print/cancel")
    api.post("/printer/print/resume")
    api.gcode("M23 next.gcode")
    api.post("/printer/print/pause")
    api.post("/printer/print/cancel")
    assert api.trace() == []
    print("PASS cold start, concurrent replacement, native resume/cancel macro isolation", flush=True)

    api.gcode("G28")
    time.sleep(.8)
    api.gcode("LNPB_SAVE_PARK CONFIRM=PARKED")
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    wait(lambda: (data/"lnpb/reference-default.npz").is_file())
    assert not api.status()["automatic"]  # Legacy profile names are not authority.
    api.gcode("LNPB_QUALIFY CONFIRM=PILOT_APPROVED REVISION=" + api.status()["capture"])
    original_trace = api.trace()
    Camera.item = "matching"
    api.job()
    wait(lambda: api.held())
    assert api.status("print_stats")["state"] == "paused"
    assert api.status("virtual_sdcard")["file_path"] is None
    assert api.trace() == original_trace
    print("PASS calibrated multi-camera hold with zero file-command dispatch", flush=True)
    Camera.item = "empty"
    api.gcode("LNPB_RECHECK")
    wait(lambda: api.status("print_stats")["state"] == "complete")
    assert api.trace()[len(original_trace):] == PAYLOAD.splitlines()
    print("PASS clear recheck releases the original native file exactly once", flush=True)

    api.park()
    api.gcode("LNPB_PREVIEW")
    wait(lambda: (data/"config/lnpb-preview.jpg").exists())
    api.gcode("LNPB_COMPLETED")
    wait(lambda: (data/"lnpb/completed-default.jpg").exists())
    Camera.side_item = "small"
    original_trace = api.trace()
    api.gcode("M23 next.gcode\nM24")
    wait(lambda: api.held("Side"))
    api.expect_error(lambda: api.gcode("M26 S0"))
    for mode, reason in (("offline", "Could not read"), ("frozen", "frozen"), ("stale", "stale")):
        Camera.mode = mode
        api.gcode("LNPB_RECHECK")
        wait(lambda: api.held(reason))
    Camera.mode, Camera.side_item = "live", None
    Camera.item = "changed_plate"
    api.gcode("LNPB_RECHECK")
    wait(lambda: api.held())
    ticket = api.status()["job"]
    api.gcode("LNPB_OVERRIDE JOB="+ticket)
    old = re.search(r"LNPB_CONFIRM JOB=[a-f0-9]+ CODE=[a-f0-9]+", api.status()["message"])[0]
    api.gcode("LNPB_KEEP JOB="+ticket)
    api.expect_error(lambda: api.gcode(old))
    assert api.trace() == original_trace
    used = api.confirm()
    wait(lambda: api.status("print_stats")["state"] == "complete")
    api.job("next.gcode")
    wait(lambda: api.held())
    api.wait_settled()
    api.gcode("LNPB_RECHECK")
    wait(lambda: api.held("Bed"))
    api.expect_error(lambda: api.gcode(used))
    api.gcode("LNPB_CANCEL")
    print("PASS preview, completed image, M23/M24, multi-view veto, lost camera, frozen/stale, one-job override", flush=True)

    api.park()
    baseline = api.trace()
    Camera.item = "large"
    with ThreadPoolExecutor(2) as pool:
        futures = [pool.submit(api.job, name) for name in ("other.gcode", "next.gcode")]
        accepted = sum(f.exception() is None for f in futures)
    assert accepted == 1
    held = wait(lambda: api.held())
    (data/"gcodes"/held["filename"]).write_text(PAYLOAD+"; revised\n")
    api.confirm()
    wait(lambda: api.held("changed"))
    api.gcode("LNPB_CANCEL")
    # Kill only the worker running under this fixture's fresh private data dir.
    Camera.mode = "slow"
    api.job()
    def worker_pid():
        for cmdline in Path("/proc").glob("[0-9]*/cmdline"):
            try:
                args = cmdline.read_bytes().split(b"\x00")
            except (FileNotFoundError, PermissionError, ProcessLookupError):
                continue
            if (b"lnpb.worker" in args and any(a.startswith(os.fsencode(data/"lnpb/capture-"))
                                                for a in args)):
                return int(cmdline.parent.name)
        return None
    os.kill(wait(worker_pid), signal.SIGKILL)
    wait(lambda: api.held("worker stopped"))
    Camera.mode = "live"
    api.gcode("LNPB_RECHECK")
    api.gcode("LNPB_CANCEL")
    time.sleep(1)
    assert api.trace() == baseline
    print("PASS simultaneous requests, file revision binding, killed worker, cancellation during capture", flush=True)

    for endpoint in ("/server/files/upload", "/api/files/local"):
        api.post(endpoint, data={"print": "true"}, files={"file": ("slicer.gcode", PAYLOAD)})
        wait(lambda: api.held())
        assert api.status()["filename"] == "slicer.gcode"
        wait(lambda: api.get("/api/job")["state"] == "Paused")
        api.post("/printer/print/cancel")
        wait(lambda: api.get("/api/job")["state"] != "Paused")
    api.post("/api/files/moonraker/gcodes/slicer.gcode", json={"command": "select", "print": True})
    wait(lambda: api.held())
    api.gcode("LNPB_CANCEL")
    assert api.trace() == baseline
    api.post("/server/job_queue/job", json={"filenames": ["next.gcode", "other.gcode"]})
    api.post("/server/job_queue/start")
    wait(lambda: api.held())
    jobs = api.get("/server/job_queue/status")["queued_jobs"]
    assert [j["filename"] for j in jobs] == ["other.gcode"]
    assert api.trace() == baseline and api.status()["filename"] == "next.gcode"
    Camera.item = "empty"
    api.gcode("LNPB_RECHECK")
    wait(lambda: not api.get("/server/job_queue/status")["queued_jobs"]
         and api.status("print_stats")["state"] == "complete" and len(api.trace()) > len(baseline)+5)
    assert not api.get("/server/job_queue/status")["queued_jobs"]
    assert api.trace()[len(baseline):] == PAYLOAD.splitlines()*2
    assert "M104 S251" not in api.trace()
    print("PASS native and OctoPrint slicer upload/select, FIFO automatic transition, no queue preheat", flush=True)

    Camera.item = "large"
    api.job("other.gcode")
    ticket = wait(lambda: api.held())["job"]
    api.crash_and_reboot()
    recovered = wait(lambda: api.held("recovered"))
    assert recovered["filename"] == "other.gcode" and recovered["job"] != ticket
    api.expect_error(lambda: api.gcode("LNPB_OVERRIDE JOB="+ticket))
    api.gcode("LNPB_RECHECK")
    wait(lambda: api.held("Bed"))
    assert not api.trace()
    api.gcode("LNPB_CANCEL")
    Camera.item = "empty"
    api.park()
    # Native mid-print pause/resume, then error recovery and ambiguous dispatch.
    gcodes = data/"gcodes"
    (gcodes/"paused.gcode").write_text("PRINT_START\nPAUSE\nM140 S55\n")
    api.job("paused.gcode")
    wait(lambda: api.status("pause_resume")["is_paused"])
    api.post("/printer/print/resume")
    wait(lambda: api.status("print_stats")["state"] == "complete")
    assert "M104 S109" in api.trace() and "G1 X28" in api.trace() and "M140 S55" in api.trace()
    api.park()
    (gcodes/"bad.gcode").write_text("M104 S111\nLAB_FAIL\nM140 S201\n")
    api.job("bad.gcode")
    wait(lambda: api.status("print_stats")["state"] == "error")
    api.expect_error(lambda: api.gcode("M24"))
    assert "M140 S201" not in api.trace()
    api.gcode("SDCARD_RESET_FILE")
    (gcodes/"interrupt.gcode").write_text("M104 S99\nPAUSE\nM140 S201\n")
    api.job("interrupt.gcode")
    wait(lambda: api.status("pause_resume")["is_paused"])
    api.crash_and_reboot()
    interrupted = wait(lambda: api.held("interrupted"))
    api.expect_error(lambda: api.gcode("LNPB_OVERRIDE JOB="+interrupted["job"]))
    api.gcode("M24")
    assert api.status()["state"] == "held" and not api.trace()
    api.gcode("LNPB_CANCEL")
    print("PASS abrupt Klippy death, held request recovery, lost positioning, native pause/resume, failed/ambiguous starts", flush=True)
    extra_link = data.parent/"klipper/klippy/extras/leave_no_print_behind"
    assert extra_link.is_symlink() and extra_link.resolve() == PROJECT/"lnpb"
    extra_link.unlink()
    api.crash_and_reboot("error")
    assert "leave_no_print_behind" in api.get("/printer/info")["state_message"]
    try:
        api.job("next.gcode")
    except (requests.HTTPError, requests.ConnectionError):
        # Older Moonraker can close the HTTP response to a halted Klippy.
        pass
    else:
        raise AssertionError("A halted Klippy accepted a file")
    assert api.get("/server/info")["klippy_state"] == "error"
    print("PASS missing required Klipper extra prevents readiness and rejects a new file", flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    args = parser.parse_args()
    with stack(args.lab.resolve()) as (api, data):
        exercise(api, data)


if __name__ == "__main__":
    main()
