"""Headless browser driver for tests.ui's two loopback-only URLs."""

import json
import re
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright


def main(frontend, backend):
    if any(urlsplit(url).hostname != "127.0.0.1" for url in (frontend, backend)):
        raise ValueError("The browser fixture requires loopback")
    def api(path, body=None):
        req = Request(backend+path, data=json.dumps(body).encode() if body is not None else None,
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=5) as response:
            return json.load(response)["result"]
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()
        page.set_default_timeout(15000)
        def fixture(name):
            with urlopen(frontend+"/fixture/"+name, timeout=5) as response:
                return int(response.read())

        def state():
            return api("/printer/objects/query?leave_no_print_behind&lnpb_trace&print_stats&virtual_sdcard")["status"]

        def completed(before):
            for _ in range(120):
                current = state()
                commands = current["lnpb_trace"]["commands"][before:]
                if commands and current["print_stats"]["state"] == "complete":
                    assert commands == ["M104 S120", "M140 S45", "G28", "PROBE", "G1 X4 Y3 Z2 F600"], commands
                    return
                time.sleep(.1)
            raise AssertionError("Original print did not complete")

        def start():
            page.get_by_text("G-Code Files", exact=True).first.click()
            page.get_by_text("next.gcode", exact=True).first.click()
            page.get_by_role("button", name=re.compile(r"^print$", re.I)).click()

        def park():
            api("/printer/gcode/script", {"script": "G28\nM400"})
            time.sleep(1)

        def button(parent, name):
            return parent.get_by_role("button", name=name, exact=True)

        try:
            page.goto(frontend)
            page.get_by_text("Standby", exact=True).first.wait_for(timeout=25000)
            start()
            dialog = page.locator(".macro_prompt-dialog:visible").last
            dialog.get_by_text("Build plate inspection", exact=True).wait_for()
            dialog.get_by_role("button", name="Recheck", exact=True).click()
            dialog.get_by_text("XYZ position is unverified", exact=True).wait_for()
            button(dialog, "More options").click()
            dialog.get_by_role("button", name="Inspect for one-job override").click()
            dialog.get_by_text("Verify the entire build plate", exact=True).wait_for()
            dialog.get_by_role("button", name="Keep held").click()
            button(dialog, "More options").click()
            dialog.get_by_role("button", name="Cancel job").click()
            page.locator(".macro_prompt-dialog:visible").wait_for(state="hidden")
            assert state()["leave_no_print_behind"]["state"] == "idle"
            assert state()["lnpb_trace"]["commands"] == []
            print("PASS Mainsail Files > Print, native hold dialog, Recheck, two-step override, Keep held and Cancel", flush=True)
            setup = browser.new_page(viewport={"width": 390, "height": 844})
            setup.set_default_timeout(12000)
            setup.goto(backend+"/server/lnpb/setup")
            for name in ("Bed", "Side"):
                setup.get_by_label(name, exact=True).check()
            button(setup, "Set inspection position").click()
            park()
            button(setup, "Use current position").click()
            for name, quad in (("Bed", [(.08,.1),(.92,.1),(.92,.9),(.08,.9)]),
                               ("Side", [(.22,.2),(.78,.2),(.94,.85),(.06,.85)])):
                setup.get_by_text("Outline the plate · "+name, exact=True).wait_for()
                canvas = setup.locator("canvas")
                box = canvas.bounding_box()
                for x, y in quad:
                    canvas.click(position={"x": x*box["width"], "y": y*box["height"]})
                button(setup, "Use outline").click()
            button(setup, "Plate is empty — Capture references").click()
            setup.get_by_text("Setup complete", exact=True).wait_for()
            assert state()["leave_no_print_behind"]["automatic"] is False
            start()
            button(dialog, "Inspect for one-job override").wait_for()
            assert state()["virtual_sdcard"]["file_path"] is None
            button(dialog, "Cancel job").click()
            dialog.wait_for(state="hidden")
            setup.reload()
            setup.get_by_text("Supervised qualification", exact=True).click()
            button(setup, "Pilot passed and owner approved — Enable automatic starts").click()
            setup.get_by_text("Automatic clearance is enabled", exact=False).wait_for()
            print("PASS narrow-screen camera selection, current pose, two corner outlines, capture, observe by default and simulated pilot promotion", flush=True)
            baseline = state()["lnpb_trace"]
            start()
            completed(len(baseline["commands"]))
            assert state()["lnpb_trace"]["messages"] == baseline["messages"]
            assert not dialog.is_visible()
            print("PASS commissioned clear start with zero LNPB messages or prompt events", flush=True)
            park()
            fixture("object")
            before = state()["lnpb_trace"]["commands"]
            start()
            resume = button(dialog, "Bed cleared — Resume print")
            resume.wait_for()
            assert not dialog.get_by_text("Inspect for one-job override").is_visible()
            pending = state()
            assert pending["virtual_sdcard"]["file_path"] is None
            assert pending["virtual_sdcard"]["progress"] == 0
            assert pending["leave_no_print_behind"]["filename"] == "next.gcode"
            assert pending["lnpb_trace"]["commands"] == before
            dialog.locator("button").first.click()
            dialog.wait_for(state="hidden")
            assert state()["leave_no_print_behind"]["state"] == "held"
            api("/printer/gcode/script", {"script": "LNPB_STATUS"})
            resume.wait_for()
            dialog.locator("button").first.click()
            dialog.wait_for(state="hidden")
            api("/printer/print/resume", {})
            resume.wait_for()
            assert state()["lnpb_trace"]["commands"] == before
            frames = fixture("empty")
            resume.click()
            completed(len(before))
            assert fixture("count") >= frames+4
            dialog.wait_for(state="hidden")
            print("PASS obstruction, dismissal, blocked native resume, one click, four new frames and exact original dispatch", flush=True)
        except Exception:
            print("Guard:", ascii(state()["leave_no_print_behind"]), flush=True)
            if "setup" in locals():
                print("Setup view:", ascii(setup.locator("body").inner_text()[:1200]), flush=True)
            print("Browser view:", ascii(page.locator("body").inner_text()[-550:]), flush=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
