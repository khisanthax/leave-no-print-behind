"""Challenge old grants and restored evidence on a disposable native stack."""

import argparse
import json
import os
from pathlib import Path

from .stack import Camera, stack, wait


def exercise(api, data):
    config = data/"config/lnpb.json"
    settings = data/"lnpb/settings.json"
    ref = data/"lnpb/reference-default.npz"
    approve = "LNPB_QUALIFY CONFIRM=PILOT_APPROVED REVISION="

    def calibrate():
        api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
        wait(lambda: api.status()["state"] == "idle")
        result = api.status()
        assert result["message"] == "Empty-bed reference saved", result
        assert not result["automatic"] and result["capture"]
        return result["capture"]

    def verify_hold(reason):
        before = api.trace()
        api.job()
        wait(lambda: api.held(reason))
        assert not api.status("virtual_sdcard")["file_path"] and api.trace() == before
        api.gcode("LNPB_CANCEL")

    # Upgrade data modeled on the 5cf83c9 settings format. The old
    # automatic_profiles option is also present in this fixture.
    settings.write_text(json.dumps({"profile": "default", "parks": {}, "qualified": {"default": True},
                                    "captures": {"default": "legacy"}}))
    ref.write_bytes(b"old unbound reference")
    api.crash_and_reboot()
    assert not api.status()["automatic"]
    api.expect_error(lambda: api.gcode(approve+"legacy"))
    verify_hold("Calibration changed")
    first = calibrate()
    old = ref.read_bytes()
    api.gcode(approve + first)
    api.gcode("LNPB_SAVE_PARK CONFIRM=PARKED")
    Camera.mode = "offline"
    api.gcode("LNPB_CALIBRATE CONFIRM=EMPTY")
    wait(lambda: api.status()["state"] == "idle")
    assert api.status()["automatic"] and api.status()["capture"] == first
    assert ref.read_bytes() == old
    Camera.mode = "live"
    second = calibrate()
    assert first != second
    api.expect_error(lambda: api.gcode(approve + first))
    verify_hold("Observe mode")
    api.gcode(approve + second)
    assert api.status()["automatic"]
    print("PASS legacy upgrade, staged park, camera failure preserves approval, every new capture retires it", flush=True)

    # Restore a different but valid archive in place, even preserving mtime.
    stamp = ref.stat().st_mtime_ns
    ref.write_bytes(old)
    os.utime(ref, ns=(stamp, stamp))
    assert not api.status()["automatic"]
    api.expect_error(lambda: api.gcode(approve + second))
    verify_hold("Calibration changed")
    third = calibrate()
    api.gcode(approve + third)
    changed = json.loads(config.read_text())
    views = changed["profiles"]["default"]["cameras"]
    views["Bed"]["hidden"] = views["Side"]["hidden"] = [0]
    config.write_text(json.dumps(changed))
    assert not api.status()["automatic"]
    verify_hold("Calibration changed")
    gap = calibrate()
    assert api.status()["blind"] == [0]
    api.expect_error(lambda: api.gcode(approve + gap))
    verify_hold("Observe mode")
    views["Side"]["hidden"] = [63]
    config.write_text(json.dumps(changed))
    combined = calibrate()
    api.gcode(approve + combined)
    assert not api.status()["blind"] and api.status()["automatic"]
    Camera.side_item = "small"
    verify_hold("Side")
    Camera.side_item = None
    print("PASS restored archive, edited profiles, gap remains observe, complementary view veto", flush=True)

    # A transient fault must never make an old job survive cancellation.
    Camera.fail_next = 1
    start = Camera.fail_count
    api.job()
    wait(lambda: Camera.fail_count > start)
    api.gcode("LNPB_CANCEL")
    assert not api.trace() and api.status()["state"] == "idle"
    print("PASS cancel immediately after temporary camera failure", flush=True)

    # Position changes must not bind an obsolete preview or silently
    # replace a newer capture. Use simulated motion only in this native test.
    def stage():
        api.gcode("LNPB_SETUP CONFIRM=PARKED")
        return api.status()["setup"]

    def change(mode, token, capture):
        payload = json.dumps(views).encode().hex()
        api.gcode(f"LNPB_CALIBRATE CONFIRM=EMPTY {mode} REVISION={capture} STAGE={token} VIEWS={payload}")

    api.park()
    stale = stage()
    api.gcode("G1 X6 F1200\nM400")
    api.wait_settled()
    for mode in ("ADD=1", "POSITION=1"):
        api.expect_error(lambda: change(mode, stale, combined))
    token = stage()
    api.expect_error(lambda: change("ADD=1", stale, combined))
    assert api.status()["automatic"] and api.status()["capture"] == combined
    views["Bed"]["hidden"] = [63]
    change("ADD=1", token, combined)
    wait(lambda: api.status()["state"] == "idle")
    state = api.status()
    assert state["gaps"] == [[], [63]] and not state["automatic"], state
    current = state["capture"]
    api.expect_error(lambda: api.gcode(approve+current))
    api.expect_error(lambda: change("POSITION=2", stage(), combined))
    views["Side"]["hidden"] = [5]
    change("POSITION=2", stage(), current)
    wait(lambda: api.status()["state"] == "idle")
    valid = api.status()
    assert valid["gaps"] == [[], []] and valid["arrangements"][0] == state["arrangements"][0]
    assert valid["capture"] != current and not valid["automatic"]
    api.gcode(approve + valid["capture"])
    api.crash_and_reboot()
    assert api.status()["automatic"] and api.status()["arrangements"] == valid["arrangements"]
    print("PASS preview motion, stale edits, position-specific gap, targeted correction and restart", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    with stack(parser.parse_args().lab.resolve()) as (api, data):
        exercise(api, data)
