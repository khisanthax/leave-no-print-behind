"""Current Klippy lifecycle, pose and supervised promotion on a software fixture."""

import argparse
import json
import time
from pathlib import Path

from .scenes import QUADS
from .stack import PAYLOAD, Camera, stack, wait


def exercise(api, data):
    def stage():
        api.gcode("LNPB_SETUP CONFIRM=PARKED")
        return api.status()["setup"]

    def capture(revision):
        views = json.dumps({"Bed": {"corners": QUADS["top"]}}).encode().hex()
        api.gcode(f"LNPB_CALIBRATE CONFIRM=EMPTY REVISION={revision} VIEWS={views}")
        wait(lambda: api.status()["state"] == "idle")
        return api.status()

    api.park()
    stale = stage()
    revision = stage()
    api.expect_error(lambda: capture(stale))
    state = capture(revision)
    assert state["guided"] and not state["automatic"]
    assert state["park"]["revision"] == revision
    cmd = "LNPB_QUALIFY CONFIRM=PILOT_APPROVED REVISION="
    api.gcode(cmd + state["capture"])
    assert api.status()["automatic"]
    api.crash_and_reboot()
    assert api.status()["automatic"]
    api.park()
    Camera.mode = "offline"
    failed = capture(stage())
    assert failed["automatic"] and failed["capture"] == state["capture"]
    assert failed["park"]["revision"] == revision
    Camera.mode = "live"
    new = capture(stage())
    assert new["capture"] != state["capture"] and not new["automatic"]
    api.expect_error(lambda: api.gcode(cmd + state["capture"]))
    api.job()
    wait(lambda: api.held("observe mode"))
    api.gcode("LNPB_CANCEL")
    api.gcode(cmd + new["capture"])
    print("PASS staged setup, simulated promotion persistence, failed capture, recalibration and stale pilot decision", flush=True)

    (data/"gcodes/end.gcode").write_text("G1 Y5 F1200\nPRINT_END\n")
    trace = api.status("lnpb_trace")
    api.job("end.gcode")
    wait(lambda: api.status("print_stats")["state"] == "complete")
    wait(lambda: (data/"lnpb/completed-default.jpg").exists())
    assert api.status("lnpb_trace")["messages"] == trace["messages"]
    frames = Camera.counter
    time.sleep(.65)
    assert Camera.counter == frames
    before = api.trace()
    api.gcode("G1 Y1 F1200\nG1 Y0\nM400\nSDCARD_PRINT_FILE FILENAME=end.gcode")
    assert api.status()["state"] == "checking"
    wait(lambda: api.status("print_stats")["state"] == "complete")
    assert api.trace()[len(before):] == ["G1 Y1 F1200", "G1 Y0", "G1 Y5 F1200", "G1 X0 Y0 Z0 F1200"]
    assert api.status("lnpb_trace")["messages"] == trace["messages"]
    print("PASS existing PRINT_END, quiet optional photo, idle capture count and passive settling", flush=True)

    api.gcode("G1 Y1 F1200\nG1 Y0\nM400\nSDCARD_PRINT_FILE FILENAME=end.gcode\nLNPB_CANCEL")
    before = api.trace()
    time.sleep(.7)
    assert api.status()["state"] == "idle" and api.trace() == before
    api.gcode("SET_IDLE_TIMEOUT TIMEOUT=2\nG1 Y1 F1200\nG1 Y0\nM400")
    wait(lambda: api.status("idle_timeout")["state"] == "Idle" and not api.status("toolhead")["homed_axes"])
    before = api.trace()
    messages = api.status("lnpb_trace")["messages"]
    api.job()
    wait(lambda: api.status("print_stats")["state"] == "complete")
    assert api.trace()[len(before):] == PAYLOAD.splitlines()
    assert api.status("lnpb_trace")["messages"] == messages
    assert not (data/"lnpb/pending.json").exists()
    api.crash_and_reboot()
    assert not api.status("toolhead")["homed_axes"]
    api.job()
    wait(lambda: api.status("print_stats")["state"] == "complete")
    assert api.trace() == PAYLOAD.splitlines() and not api.status("lnpb_trace")["messages"]
    print("PASS cancellation while settling, silent commissioned starts after M84 and reboot", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    with stack(parser.parse_args().lab.resolve()) as (api, data):
        exercise(api, data)
