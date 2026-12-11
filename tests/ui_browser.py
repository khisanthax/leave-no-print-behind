"""Headless browser driver for tests.ui's two loopback-only URLs."""

import json
import re
import sys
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
        page.set_default_timeout(12000)
        try:
            page.goto(frontend)
            page.get_by_text("Standby", exact=True).first.wait_for(timeout=25000)
            page.get_by_text("G-Code Files", exact=True).first.click()
            page.get_by_text("next.gcode", exact=True).first.click()
            page.get_by_role("button", name=re.compile(r"^print$", re.I)).click()
            dialog = page.locator(".macro_prompt-dialog:visible").last
            dialog.get_by_text("Build plate inspection", exact=True).wait_for()
            dialog.get_by_role("button", name="Recheck", exact=True).click()
            dialog.get_by_text("XYZ position is unverified", exact=True).wait_for()
            dialog.get_by_role("button", name="Inspect for one-job override").click()
            dialog.get_by_text("Verify the entire build plate", exact=True).wait_for()
            dialog.get_by_role("button", name="Keep held").click()
            dialog.get_by_role("button", name="Cancel job").click()
            page.locator(".macro_prompt-dialog:visible").wait_for(state="hidden")
            state = api("/printer/objects/query?leave_no_print_behind&lnpb_trace")["status"]
            assert state["leave_no_print_behind"]["state"] == "idle"
            assert state["lnpb_trace"]["commands"] == []
            print("PASS Mainsail Files > Print, native hold dialog, Recheck, two-step override, Keep held and Cancel", flush=True)
        except Exception:
            print("Browser view:", ascii(page.locator("body").inner_text()[:3200]), flush=True)
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main(*sys.argv[1:])
