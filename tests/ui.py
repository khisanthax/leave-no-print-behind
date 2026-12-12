"""Run a default installation and serve Mainsail against the private stack."""

import argparse
import json
import re
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import requests
from PIL import ImageDraw

from .install import bootstrap
from .scenes import scene
from .stack import PROJECT, stack, wait
from .stack import Camera as BaseCamera


class Camera(BaseCamera):
    """Raw, pre-JPEG views. Only scene changes and camera faults are scriptable."""

    scenes = {"empty", "object", "edge", "background", "marker", "light", "displaced",
              "left", "left-object", "right-blind", "right", "right-object",
              "right-background", "mixed"}

    def render(self, side, frame):
        pose = self.item
        light = pose == "light"
        image = scene(angle="side" if side else "top", frame=frame,
                      item="matching" if pose == "object" else "empty",
                      exposure=.94 if light else 1., shadow=6 if light else 0)
        draw = ImageDraw.Draw(image)
        if pose.endswith("background"):
            # A spool moving beside the plate even between paired captures.
            y = 110 + frame % 3 * 23
            draw.ellipse((0, y, 13, y + 28), fill=(225, 145, 23))
        if pose == "edge":
            draw.rectangle((40, 169, 48, 180), fill=(194, 53, 31))
        if pose == "marker":
            draw.rectangle((5, 155, 12, 169), fill=(194, 53, 31))
        if pose == "displaced":
            # An unrecognized head just outside the plate, whose back starts at y=36.
            draw.rectangle((166, 12, 208, 31), fill=(28, 132, 67))
        if not (pose.startswith(("left", "right")) or pose == "mixed"):
            return image

        # The head moves from the left to the right, covering different cells
        # in the overhead view. A second, stationary occluder covers 42 and 43.
        if not side:
            x = 261 if pose.startswith("right") else 45
            draw.rectangle((x, 41, x+157, 122), fill=(36, 55, 80))
            draw.rectangle((155, 223, 232, 247), fill=(36, 55, 80))
        else:
            # A bracket hides cell 7 until moved to cell 0. Leaving it at 7
            # when the head moves right creates a real common blind spot.
            x = 114 if pose in {"right", "right-object", "right-background", "mixed"} else 350
            draw.rectangle((x, 74, x+19, 88), fill=(36, 55, 80))
            if pose == "right-object":
                draw.rectangle((315, 78, 325, 86), fill=(214, 114, 32))
            if pose == "left-object":
                draw.rectangle((196, 204, 206, 214), fill=(214, 114, 32))
        return image


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("--browser-python", default=sys.executable)
    parser.add_argument("--venv-python", default=sys.executable)
    parser.add_argument("--views", type=int, choices=(1, 2), help="Only run this first-install scenario")
    args = parser.parse_args()
    for views in ([args.views] if args.views else [1, 2]):
        run(args, views)


def run(args, views):
    print(f"Fresh browser installation with {views} registered camera(s)", flush=True)
    Camera.item = "empty"
    assets = args.lab/"mainsail-dist"
    if not (assets/"index.html").is_file():
        raise ValueError("Extract the pinned Mainsail distribution into mainsail-dist")
    setup_path = None

    def first_install(root, env):
        nonlocal setup_path
        output = bootstrap(root, env, args.venv_python)
        # Resolve the advertised path on the lab's usual Mainsail origin.
        # No external DNS or assumption about the name of the setup route.
        link = re.search(r"^Setup: (https?://\S+)", output, re.MULTILINE)
        assert link, "Installer did not provide a setup link"
        setup_path = urlsplit(link[1]).path
        assert setup_path.startswith("/server/") and not setup_path.endswith("/")

    with stack(args.lab.resolve(), browser=True, bootstrap=first_install,
               camera=Camera, solo=views == 1) as (api, _):
        class Static(SimpleHTTPRequestHandler):
            def __init__(self, *params):
                super().__init__(*params, directory=str(assets))

            def reply(self, obj):
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(obj).encode())

            def proxy(self):
                # Same-origin Moonraker HTTP routes used by the real setup page.
                size = int(self.headers.get("Content-Length", "0"))
                response = requests.request(
                    self.command, api.base + self.path, data=self.rfile.read(size),
                    headers={"Content-Type": self.headers.get_content_type()},
                    timeout=10, allow_redirects=False)
                self.send_response(response.status_code)
                self.send_header("Content-Type", response.headers["Content-Type"])
                self.end_headers()
                self.wfile.write(response.content)

            def do_GET(self):
                path = urlsplit(self.path).path
                if path == "/fixture/state":
                    objects = "leave_no_print_behind&lnpb_trace&print_stats&virtual_sdcard&toolhead&idle_timeout"
                    state = api.get("/printer/objects/query?" + objects)["status"]
                    return self.reply(dict(state, frames=Camera.counter, failures=Camera.fail_count))
                if path in (setup_path, "/printer/objects/query", "/server/webcams/list"):
                    return self.proxy()
                if path == "/config.json":
                    cfg = json.loads((assets/"config.json").read_text())
                    cfg.update(hostname="127.0.0.1", port=urlsplit(api.base).port)
                    return self.reply(cfg)
                return super().do_GET()

            def do_POST(self):
                if self.path == "/printer/gcode/script":
                    return self.proxy()
                # Only the simulated environment changes here. All printer and
                # setup actions must come from the unmodified browser clients.
                if self.path == "/fixture/restart":
                    api.crash_and_reboot()
                    wait(lambda: not api.trace() and not api.status("toolhead")["homed_axes"])
                elif self.path == "/fixture/transient":
                    Camera.fail_next = 1
                elif self.path.removeprefix("/fixture/") in Camera.scenes:
                    Camera.item = self.path.removeprefix("/fixture/")
                else:
                    return self.send_error(404)
                self.reply(Camera.counter)

            def log_message(self, *args):
                pass
        with ThreadingHTTPServer(("127.0.0.1", 0), Static) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            driver = str(PROJECT/"tests/ui_browser.py")
            if args.browser_python.lower().endswith(".exe"):
                driver = subprocess.check_output(["wslpath", "-w", driver], text=True).strip()
            try:
                origin = f"http://127.0.0.1:{http.server_port}"
                subprocess.run([args.browser_python, driver, origin + setup_path, str(views)],
                               check=True, timeout=240)
            finally:
                http.shutdown()


if __name__ == "__main__":
    main()
