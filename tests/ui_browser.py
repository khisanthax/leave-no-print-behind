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
LEFT = [0, 1, 2, 3, 8, 9, 10, 11, 16, 17, 18, 19, 42, 43]
RIGHT = [4, 5, 6, 7, 12, 13, 14, 15, 20, 21, 22, 23, 42, 43]


def button(parent, name):
    return parent.get_by_role("button", name=name, exact=True)


def main(setup_url, views):
    count = int(views)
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
        context = browser.new_context(has_touch=True)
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

        actions = 0

        def tap(control, **kwargs):
            nonlocal actions
            control.tap(**kwargs)
            actions += 1

        def drag(start, end):
            nonlocal actions
            page.mouse.move(*start)
            page.mouse.down()
            page.mouse.move(*end, steps=5)
            page.mouse.up()
            actions += 1

        def mark(gestures):
            checkbox = page.get_by_label("Mark hidden areas", exact=False)
            if not checkbox.is_checked():
                tap(checkbox)
            grid = page.locator("#coverage")
            grid.scroll_into_view_if_needed()
            cells = grid.locator("button")

            def center(tile):
                target = cells.nth(tile).bounding_box()
                return target["x"]+target["width"]/2, target["y"]+target["height"]/2

            for first, last in gestures:
                if first == last:
                    tap(cells.nth(first))
                else:
                    drag(center(first), center(last))

        def outline(name, new=False, gestures=()):
            page.get_by_text("Outline the plate · " + name, exact=True).wait_for()
            if new:
                canvas = page.locator("#image")
                box = canvas.bounding_box()
                for x, y in CORNERS[name]:
                    tap(canvas, position={"x": x*box["width"], "y": y*box["height"]})
            if gestures:
                mark(gestures)
            tap(button(page, "Use outline"))

        def verify_saved(before, gaps):
            page.get_by_text("Setup complete", exact=True).wait_for()
            saved = state()
            guard = saved[GUARD]
            assert not guard["automatic"] and guard["capture"] != before[GUARD]["capture"]
            assert guard["positions"] == len(gaps) == len(guard["arrangements"])
            assert guard["gaps"] == gaps
            assert saved["lnpb_trace"]["commands"] == before["lnpb_trace"]["commands"]
            if any(gaps):
                page.get_by_text("Observe mode only", exact=False).wait_for()
                assert not page.get_by_text("Supervised qualification", exact=True).is_visible()
                assert guard["blind"] == sorted(set().union(*gaps))
            else:
                page.get_by_text("Observe mode is on", exact=False).wait_for()
                assert not guard["blind"]
            return guard["arrangements"]

        def configure(repeat=False, gap=False):
            before, initial = state(), actions
            open_setup()
            if repeat:
                tap(button(page, "Recalibrate"))
            names = ["Bed"] if count == 1 else ["Bed", "Side"]
            for name in names:
                camera = page.get_by_label(name, exact=True)
                camera.wait_for()
                if count == 1 or repeat:
                    assert camera.is_checked()
                else:
                    tap(camera)
            tap(button(page, "Use current position"))
            for name in names:
                gestures = []
                if gap:
                    gestures = [(0, 0)]
                elif not repeat and count == 2:
                    gestures = [(0, 19), (42, 43)] if name == "Bed" else [(7, 7)]
                outline(name, new=not repeat, gestures=gestures)
            if gap:
                page.get_by_text("Orange areas have no declared view", exact=False).wait_for()
                assert page.locator("#union .gap:visible").count() == 1
            else:
                page.get_by_text("Your outlines cover the plate together", exact=False).wait_for()
            tap(button(page, "Plate is empty — Capture references"))
            layout, = verify_saved(before, [[0]] if gap else [[]])
            if gap:
                assert layout["Bed"]["roi"] == before[GUARD]["views"]["Bed"]["roi"]
            else:
                assert all(not spec.get("roi") for spec in layout.values())
            if repeat and not gap:
                assert layout == before[GUARD]["views"]
            if count == 2:
                assert sorted(layout["Bed"]["hidden"]) == LEFT and layout["Side"]["hidden"] == [7]
            mode = "visible gap, observe only" if gap else "recalibration" if repeat else "initial setup"
            region = "custom region retained" if gap else "automatic region"
            print(f"PASS {count}-camera {mode}: {actions-initial} actions, {region}, no motion", flush=True)

        def approve_fixture():
            # This click simulates an owner decision for the disposable lab only.
            page.get_by_text("Supervised qualification", exact=True).click()
            button(page, "Pilot passed and owner approved — Enable automatic starts").click()
            page.get_by_text("Automatic clearance is enabled", exact=False).wait_for()
            assert state()[GUARD]["automatic"]
            return_to_mainsail()

        def additional_position():
            previous, initial = state(), actions
            fixture("displaced" if count == 1 else "right-blind")
            open_setup()
            tap(button(page, "Add another resting position"))
            add = button(page, "Plate is empty and coverage matches — Add position")
            add.wait_for()
            first = previous[GUARD]["views"]
            if count == 1:
                fixture("transient")
                tap(add)
                page.get_by_role("alert").filter(has_text=re.compile(r"\S")).wait_for()
                failed = state()
                assert failed["failures"] == previous["failures"] + 1
                assert failed[GUARD]["automatic"] and failed[GUARD]["capture"] == previous[GUARD]["capture"]
                print("PASS failed addition retains approval, one retry", flush=True)
                initial += 1
            else:
                tap(button(page, "Edit Bed"))
                outline("Bed", gestures=[(0, 19), (4, 23)])
                assert page.locator("#positionUnion .gap:visible").count() == 1
            tap(add)
            original, new = verify_saved(previous, [[], [] if count == 1 else [7]])
            assert original == first
            if count == 1:
                assert new == original
                print(f"PASS unchanged coverage reused in {actions-initial} actions, approval retired", flush=True)
            else:
                assert sorted(new["Bed"]["hidden"]) == RIGHT and new["Side"] == first["Side"]
                print(f"PASS moved head leaves gap 7 only in second position, {actions-initial} actions", flush=True)
                previous, initial = state(), actions
                fixture("right")
                open_setup()
                tap(button(page, "Update a saved position"))
                button(page, "Edit Side").wait_for()
                assert page.locator("#source").input_value() == "1"
                tap(button(page, "Edit Side"))
                outline("Side", gestures=[(7, 7), (0, 0)])
                assert not page.locator("#positionUnion .gap:visible").count()
                tap(button(page, "Plate is empty and coverage matches — Update position"))
                original, updated = verify_saved(previous, [[], []])
                assert original == first and updated["Bed"] == new["Bed"]
                assert updated["Side"]["hidden"] == [0]
                print(f"PASS repaired only second position in {actions-initial} actions, first intact", flush=True)
            approve_fixture()

        def custom_region():
            # Treat a marker next to the bed as a required frame reference.
            # First verify it really was outside the automatic region.
            fixture("marker")
            silent("other.gcode", 1, "stationary marker outside automatic region")
            fixture("empty")
            previous, initial = state(), actions
            open_setup()
            tap(button(page, "Update a saved position"))
            tap(button(page, "Edit Bed"))
            tap(page.get_by_text("Adjust inspection region", exact=True))
            automatic = page.get_by_text("Automatic inspection region", exact=True)
            automatic.wait_for()
            canvas = page.locator("#image")
            box = canvas.bounding_box()
            point = {"x": .04*box["width"], "y": .45*box["height"]}
            tap(canvas, position=point)
            tap(button(page, "Use automatic region"))
            automatic.wait_for()
            # Use a different location. A no-op removal would leave six vertices.
            tap(canvas, position={"x": point["x"], "y": .66*box["height"]})
            tap(button(page, "Remove point"))
            tap(canvas, position=point)
            canvas.scroll_into_view_if_needed()
            box = canvas.bounding_box()
            y = box["y"] + point["y"]
            drag((box["x"] + point["x"], y), (box["x"] + 1, y))
            tap(button(page, "Use outline"))
            tap(button(page, "Plate is empty and coverage matches — Update position"))
            edited, other = verify_saved(previous, [[], []])
            region = edited["Bed"]["roi"]
            assert len(region) == 5 and min(x for x, y in region) < .01
            assert edited["Bed"]["corners"] == previous[GUARD]["views"]["Bed"]["corners"]
            assert other == previous[GUARD]["arrangements"][1]
            print(f"PASS optional region reset, add, remove, add, move, save in {actions-initial} actions", flush=True)
            approve_fixture()
            obstruction("marker", 1)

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

        def obstruction(scene, cameras, cleared="empty", dismiss=False):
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
            frames = fixture(cleared)
            resume.click()
            dialog().wait_for(state="hidden")
            done = completed(before, filename)
            assert done["frames"] >= frames + 2*cameras
            print(f"PASS {scene}: removal, 1 click, {done['frames'] - frames} fresh frames, same file once", flush=True)

        def one_view():
            nonlocal page
            configure()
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
            fixture("background")
            silent("other.gcode", 1, "moving spool beside plate")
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

            fixture("light")
            silent("next.gcode", 1, "dimmer light with diffuse shadow")
            obstruction("edge", 1)
            obstruction("displaced", 1)
            additional_position()
            silent("other.gcode", 1, "second resting position with unchanged coverage")
            fixture("empty")
            silent("next.gcode", 1, "first resting position with unchanged coverage")
            custom_region()
            configure(repeat=True, gap=True)

        def two_views():
            fixture("left")
            configure()
            configure(repeat=True)
            approve_fixture()
            before = state()
            fixture("transient")
            after = silent("other.gcode", 2, "complementary views after a camera interruption")
            assert after["failures"] == before["failures"] + 1
            additional_position()
            fixture("right-background")
            silent("next.gcode", 2, "second resting position, background motion")
            obstruction("right-object", 2, cleared="right")
            fixture("left")
            silent("other.gcode", 2, "original resting position")
            obstruction("left-object", 2, cleared="left", dismiss=True)
            obstruction("mixed", 2, cleared="left")

        try:
            assert not state()["toolhead"]["homed_axes"]
            if count == 1:
                one_view()
            else:
                two_views()
        except Exception:
            if not page.is_closed():
                print("Browser view:", ascii(page.locator("body").inner_text()[:500]), flush=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
