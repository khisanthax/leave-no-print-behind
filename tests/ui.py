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

from .install import bootstrap
from .stack import PROJECT, Camera, stack, wait


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("--browser-python", default=sys.executable)
    parser.add_argument("--venv-python", default=sys.executable)
    args = parser.parse_args()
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

    with stack(args.lab.resolve(), browser=True, bootstrap=first_install) as (api, _):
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
                elif self.path == "/fixture/object":
                    Camera.item = "matching"
                elif self.path == "/fixture/head":
                    Camera.item, Camera.side_item = "toolhead", "empty"
                elif self.path == "/fixture/side-only":
                    Camera.item, Camera.side_item = "empty", "small"
                elif self.path == "/fixture/empty":
                    Camera.item, Camera.side_item = "empty", None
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
                subprocess.run([args.browser_python, driver, origin + setup_path],
                               check=True, timeout=180)
            finally:
                http.shutdown()


if __name__ == "__main__":
    main()
