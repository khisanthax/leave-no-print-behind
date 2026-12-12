"""Mutable-profile, in-flight pose, timeout and resource checks on the upstream stack."""

import argparse
import hashlib
import json
import os
import subprocess
import tempfile
import time
from pathlib import Path

from lnpb import RELEASE

from .stack import PROJECT, Camera, stack, wait


def exercise(api, data, lab):
    profiles = data/"config/lnpb.json"
    spec = json.loads(profiles.read_text())
    spec["profiles"]["steel"] = spec["profiles"]["default"]
    profiles.write_text(json.dumps(spec))
    api.gcode("LNPB_PROFILE NAME=steel")
    api.job("next.gcode")
    wait(lambda: api.held("No reference"))
    api.gcode("LNPB_CANCEL")
    api.park()
    api.gcode("LNPB_SAVE_PARK CONFIRM=PARKED")
    api.job()
    wait(lambda: api.held("No reference"))
    api.gcode("LNPB_CANCEL")
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    ref = data/"lnpb/reference-steel.npz"
    wait(ref.is_file)
    original = hashlib.sha256(ref.read_bytes()).digest()
    api.job()
    wait(lambda: api.held("Observe mode"))
    assert api.status()["automatic"] is False
    api.gcode("LNPB_CANCEL")
    Camera.mode = "offline"
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    wait(lambda: api.status()["state"] == "idle")
    assert hashlib.sha256(ref.read_bytes()).digest() == original
    Camera.mode = "slow"
    api.job()
    api.expect_error(lambda: api.gcode("LNPB_PROFILE NAME=default"))
    api.gcode("G1 Y6 F1200\nM400\nG1 Y0\nM400")
    wait(lambda: api.held("changed during"))
    assert all(not s.startswith(("M104", "M140", "PROBE")) for s in api.trace())
    Camera.mode = "trickle"
    api.gcode("LNPB_RECHECK")
    wait(lambda: api.held(), 16)
    assert "timed out" in api.status()["message"].lower() or "worker stopped" in api.status()["message"].lower()
    Camera.mode = "live"
    api.gcode("LNPB_RECHECK")
    os.utime(ref)
    wait(lambda: api.held("Calibration changed"))
    api.gcode("LNPB_CANCEL")
    assert not api.status()["capture"]
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    wait(lambda: api.status()["state"] == "idle" and api.status()["capture"])
    assert api.status()["capture"] != original.hex()
    Camera.size = (1280, 720)
    api.job()
    wait(lambda: api.held("Camera configuration"))
    api.gcode("LNPB_CANCEL")
    api.crash_and_reboot()
    assert api.status()["profile"] == "steel" and api.status()["park"]["xyz"] == [0, 0, 0]
    api.park()
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    wait(lambda: api.status()["state"] == "idle" and "reference saved" in api.status()["message"])
    print("PASS profile persistence, missing/changed reference, failed calibration, moving bed returning to park, hard worker timeout, changed resolution")

    settings = json.loads((data/"lnpb/settings.json").read_text())
    request = {"release": RELEASE, "action": "inspect", "profiles": str(profiles), "profile": "steel",
               "capture": settings["calibrations"]["steel"]["revision"], "data": str(data/"lnpb"),
               "socket": str(data/"comms/moonraker.sock")}
    base = api.get("/printer/objects/query?configfile")["status"]["configfile"]["settings"]
    request["origin"] = base["leave_no_print_behind"]["webcam_origin"]
    samples = []
    for _ in range(5):
        with tempfile.TemporaryDirectory(dir=data/"lnpb") as tmp:
            path = Path(tmp)/"request.json"
            path.write_text(json.dumps(request))
            start = time.monotonic()
            proc = subprocess.Popen([lab/"moon-env/bin/python", "-m", "lnpb.worker", path], cwd=PROJECT,
                                    env=dict(os.environ, OPENBLAS_NUM_THREADS="1", OMP_NUM_THREADS="1"))
            peak_kib = 0
            # Read the worker's own address-space high-water mark after exec.
            # wait4 can also report the synthetic camera parent's pre-exec peak.
            while proc.poll() is None:
                try:
                    status = Path(f"/proc/{proc.pid}/status").read_text().splitlines()
                    for line in status:
                        if line.startswith("VmHWM:"):
                            peak_kib = max(peak_kib, int(line.split()[1]))
                except FileNotFoundError:
                    pass
                time.sleep(.01)
            result = json.loads((path.parent/"result.json").read_text())
            assert proc.returncode == 0 and result["ok"], result
            assert peak_kib > 0
            samples.append((round(time.monotonic()-start, 3), peak_kib))
    print("Two 1280x720 JPEG cameras; per-worker (wall seconds, peak KiB):", samples)
    Camera.size = (480, 360)
    for name, url in (("Aux top", "/top-two"), ("Aux side", "/side-two")):
        api.post("/server/webcams/item", json={"name": name, "stream_url": url, "snapshot_url": url})
    cams = spec["profiles"]["default"]["cameras"]
    spec["profiles"]["single"] = {"cameras": {"Bed": cams["Bed"]}}
    spec["profiles"]["four"] = {"cameras": dict(cams, **{"Aux top": cams["Bed"], "Aux side": cams["Side"]})}
    profiles.write_text(json.dumps(spec))
    for name in ("single", "four"):
        api.gcode("LNPB_PROFILE NAME="+name)
        api.gcode("LNPB_SAVE_PARK CONFIRM=PARKED")
        api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
        wait(lambda: (data/f"lnpb/reference-{name}.npz").exists())
        api.job()
        wait(lambda: api.held("Observe mode"))
        api.gcode("LNPB_CANCEL")
    print("PASS single-camera and four-camera profile calibration and clear observation")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    lab = parser.parse_args().lab.resolve()
    with stack(lab) as (api, data):
        exercise(api, data, lab)
