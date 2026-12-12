"""Ordinary-owner workflows. Only the scene and simulated host use fixture controls."""

import json
import re
import sys
import time
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright

# The two synthetic views show the same four corners at these screen positions.
CORNERS = {"Bed": [(.08, .1), (.92, .1), (.92, .9), (.08, .9)],
           "Side": [(.22, .2), (.78, .2), (.94, .85), (.06, .85)]}
COMMANDS = ["M104 S120", "M140 S45", "G28", "PROBE", "G1 X4 Y3 Z2 F600", "G1 X0 Y0 Z0 F1200"]
GUARD = "leave_no_print_behind"


def button(parent, name):
    return parent.get_by_role("button", name=name, exact=True)


def main(setup_url):
    parsed = urlsplit(setup_url)
    if parsed.scheme != "http" or parsed.hostname != "127.0.0.1":
        raise ValueError("The browser fixture requires loopback")
    frontend = f"http://127.0.0.1:{parsed.port}"

    def fixture(name):
        request = Request(frontend + "/fixture/" + name, method="GET" if name == "state" else "POST")
        with urlopen(request, timeout=45) as response:
            return json.load(response)

    def state():
        return fixture("state")

    def until(check, message):
        deadline = time.monotonic() + 16
        while time.monotonic() < deadline:
            current = state()
            if check(current):
                return current
            time.sleep(.1)
        raise AssertionError(message)

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        context = browser.new_context()
        context.set_default_timeout(15000)
        page = context.new_page()

        def dialog():
            return page.locator(".macro_prompt-dialog:visible").last

        def open_setup():
            page.set_viewport_size({"width": 390, "height": 844})
            page.goto(setup_url)

        def mainsail():
            page.set_viewport_size({"width": 1280, "height": 800})
            page.locator(".status-panel:visible").first.wait_for(timeout=25000)

        def return_to_mainsail():
            page.get_by_role("link", name="Return to Mainsail").click()
            mainsail()

        def configure(cameras, hidden=None, gap=False, first_setup=False):
            before = state()
            open_setup()
            if not first_setup:
                button(page, "Recalibrate").click()
            for name in cameras:
                page.get_by_label(name, exact=True).check()
            button(page, "Set inspection position").click()
            button(page, "Use current position").click()
            for name in cameras:
                page.get_by_text("Outline the plate · " + name, exact=True).wait_for()
                canvas = page.locator("canvas")
                box = canvas.bounding_box()
                for x, y in CORNERS[name]:
                    canvas.click(position={"x": x*box["width"], "y": y*box["height"]})
                if hidden:
                    page.get_by_label("Mark hidden areas", exact=False).check()
                    grid = page.locator("#coverage")
                    grid.scroll_into_view_if_needed()
                    cells = grid.locator("button")
                    for first, last in hidden[name]:
                        if first == last:
                            cells.nth(first).click()
                            continue
                        for tile in (first, last):
                            target = cells.nth(tile).bounding_box()
                            page.mouse.move(target["x"]+target["width"]/2, target["y"]+target["height"]/2)
                            if tile == first:
                                page.mouse.down()
                        page.mouse.up()
                    assert grid.locator("[aria-pressed=true]").count() == (14 if name == "Bed" and not gap else 1)
                button(page, "Use outline").click()
            if gap:
                page.get_by_text("Orange areas have no declared view", exact=False).wait_for()
                assert page.locator("#union .gap:visible").count() == 1
            else:
                page.get_by_text("Your outlines cover the plate together", exact=False).wait_for()
            button(page, "Plate is empty — Capture references").click()
            page.get_by_text("Setup complete", exact=True).wait_for()
            saved = state()
            assert saved[GUARD]["automatic"] is False
            assert saved[GUARD]["capture"] and saved[GUARD]["capture"] != before[GUARD]["capture"]
            assert saved["lnpb_trace"]["commands"] == before["lnpb_trace"]["commands"]
            if gap:
                page.get_by_text("Observe mode only", exact=False).wait_for()
                assert saved[GUARD]["blind"] == [0]
                assert not page.get_by_text("Supervised qualification", exact=True).is_visible()
                print("PASS visible gap in setup, observe only with no promotion control", flush=True)
            else:
                page.get_by_text("Observe mode is on", exact=False).wait_for()
                assert not saved[GUARD]["blind"]
                print(f"PASS phone setup via installer link: {', '.join(cameras)}, observe mode, no motion", flush=True)

        def approve_fixture():
            # This click simulates an owner decision for the disposable lab only.
            page.get_by_text("Supervised qualification", exact=True).click()
            button(page, "Pilot passed and owner approved — Enable automatic starts").click()
            page.get_by_text("Automatic clearance is enabled", exact=False).wait_for()
            assert state()[GUARD]["automatic"]
            return_to_mainsail()

        def additional_position():
            fixture("empty")
            open_setup()
            page.get_by_text("Add another resting position", exact=True).click()
            add = button(page, "Plate is empty — Add position")
            previous = state()
            fixture("transient")
            add.click()
            page.get_by_role("alert").filter(has_text=re.compile(r"\S")).wait_for()
            failed = state()
            assert failed["failures"] == previous["failures"] + 1
            assert failed[GUARD]["automatic"] and failed[GUARD]["capture"] == previous[GUARD]["capture"]
            add.click()
            page.get_by_text("Observe mode is on", exact=False).wait_for()
            saved = state()
            assert saved[GUARD]["positions"] == 2 and not saved[GUARD]["automatic"]
            assert saved[GUARD]["capture"] != previous[GUARD]["capture"]
            assert saved["lnpb_trace"]["commands"] == previous["lnpb_trace"]["commands"]
            print("PASS failed addition retains approval, new position invalidates it for both views", flush=True)
            approve_fixture()

        def start(filename, near_idle=False):
            page.get_by_text("G-Code Files", exact=True).first.click()
            page.get_by_text(filename, exact=True).first.click()
            if near_idle:
                # Press Print just before the native idle timeout runs M84.
                # The fixture's three seconds start once Klippy reaches Ready.
                def window(s):
                    head = s["toolhead"]
                    return head["estimated_print_time"] - head["print_time"] >= 3
                before = until(window, "Did not reach the idle boundary")
                assert before["toolhead"]["homed_axes"] == "xyz"
            else:
                before = state()
            page.get_by_role("button", name=re.compile(r"^print$", re.I)).click()
            return before

        def held(before, filename):
            current = state()
            assert current[GUARD]["state"] == "held" and current[GUARD]["filename"] == filename
            assert current["print_stats"]["state"] == "paused"
            assert current["virtual_sdcard"]["file_path"] is None
            assert current["virtual_sdcard"]["progress"] == 0
            assert current["lnpb_trace"]["commands"] == before["lnpb_trace"]["commands"]
            return current

        def completed(before, filename):
            def finished(now):
                if now[GUARD]["state"] == "held":
                    raise AssertionError("Unexpected intervention: " + now[GUARD]["message"])
                return (now["print_stats"]["state"] == "complete" and
                        now["lnpb_trace"]["commands"] != before["lnpb_trace"]["commands"])

            done = until(finished, "Original print did not complete")
            assert done["print_stats"]["filename"] == filename
            assert done["lnpb_trace"]["commands"] == before["lnpb_trace"]["commands"] + COMMANDS
            dialog().wait_for(state="hidden")
            return done

        def silent(filename, cameras, label, unhomed=False, near_idle=False):
            before = start(filename, near_idle)
            if unhomed:
                assert not before["toolhead"]["homed_axes"]
            done = completed(before, filename)
            assert done["lnpb_trace"]["messages"] == before["lnpb_trace"]["messages"]
            assert done["frames"] >= before["frames"] + (4 if near_idle else 2)*cameras
            print(f"PASS {label}: original file and PRINT_END once, 0 LNPB messages or extra clicks", flush=True)
            return done

        def obstruction(scene, cameras, dismiss=False):
            filename = "next.gcode"
            fixture(scene)
            before = start(filename)
            resume = button(dialog(), "Bed cleared — Resume print")
            resume.wait_for()
            dialog().get_by_text(filename, exact=True).wait_for()
            dialog().get_by_text("Remove anything left on the plate", exact=False).wait_for()
            assert not button(dialog(), "Inspect for one-job override").is_visible()
            pending = held(before, filename)
            if dismiss:
                # Mainsail's close and play controls are icons. Verify the
                # hover text before clicking the native resume control.
                dialog().locator("button").first.click()
                dialog().wait_for(state="hidden")
                held(before, filename)
                play = page.locator(".status-panel button.success--text:visible").first
                play.hover()
                page.get_by_text("Resume print", exact=True).wait_for()
                play.click()
                resume.wait_for()
                retried = held(before, filename)
                assert retried[GUARD]["job"] == pending[GUARD]["job"]
                assert retried["frames"] >= pending["frames"] + 2*cameras
                print("PASS dismissed alert, native Resume while occupied: 2 deliberate clicks, still held", flush=True)
            frames = fixture("empty")
            resume.click()
            dialog().wait_for(state="hidden")
            done = completed(before, filename)
            assert done["frames"] >= frames + 2*cameras
            print(f"PASS {scene}: removal, 1 click, {done['frames'] - frames} fresh frames, same file once", flush=True)

        try:
            assert not state()["toolhead"]["homed_axes"]
            configure(["Bed"], first_setup=True)
            return_to_mainsail()
            before = start("next.gcode")
            button(dialog(), "Inspect for one-job override").click()
            dialog().get_by_text("Verify the entire build plate", exact=True).wait_for()
            button(dialog(), "Keep held").click()
            held(before, "next.gcode")
            button(dialog(), "Cancel job").click()
            dialog().wait_for(state="hidden")
            assert state()[GUARD]["state"] == "idle" and not state()["lnpb_trace"]["commands"]
            print("PASS observe-mode challenge, override withdrawn and canceled via Mainsail", flush=True)

            open_setup()
            approve_fixture()
            silent("next.gcode", 1, "unhomed first start", unhomed=True)
            fixture("object")
            fixture("empty")
            silent("other.gcode", 1, "consecutive print after part removal")
            done = silent("next.gcode", 1, "idle transition mid-inspection, new full pair", near_idle=True)
            assert done["toolhead"]["homed_axes"] == "xyz"
            page.close()
            # Accelerated idle with Klipper's native M84, not an elapsed night.
            idle = until(lambda s: s["idle_timeout"]["state"] == "Idle" and not s["toolhead"]["homed_axes"],
                         "Native idle timeout did not clear homing")
            assert idle["frames"] == done["frames"]
            page = context.new_page()
            page.goto(frontend)
            mainsail()
            silent("next.gcode", 1, "return after idle motor disable", unhomed=True)
            obstruction("object", 1)
            page.close()
            until(lambda s: s["idle_timeout"]["state"] == "Idle", "Still busy after completed print")
            fixture("restart")
            page = context.new_page()
            page.goto(frontend)
            mainsail()
            silent("other.gcode", 1, "after Klippy and MCU restart", unhomed=True)

            configure(["Bed"], hidden={"Bed": [(0, 0)]}, gap=True)
            # The overhead fixture models the head at back left (all touched
            # cells in rows 1-3, columns 1-4) and a sample visible only in the
            # side view (straddling cells 42 and 43). The side omits back right.
            fixture("head")
            configure(["Bed", "Side"], hidden={"Bed": [(0, 19), (42, 43)], "Side": [(7, 7)]})
            approve_fixture()
            before = state()
            fixture("transient")
            after = silent("other.gcode", 2, "complementary views after a camera interruption")
            assert after["failures"] == before["failures"] + 1
            additional_position()
            silent("next.gcode", 2, "second resting position")
            fixture("head")
            silent("other.gcode", 2, "original resting position")
            obstruction("side-only", 2, dismiss=True)
        except Exception:
            if not page.is_closed():
                print("Browser view:", ascii(page.locator("body").inner_text()[:500]), flush=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
