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


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    with stack(parser.parse_args().lab.resolve()) as (api, data):
        exercise(api, data)
