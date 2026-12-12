"""Serve unmodified Mainsail assets against the private stack for a browser test."""

import argparse
import json
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .stack import PROJECT, Camera, stack


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("lab", type=Path)
    parser.add_argument("--browser-python", default=sys.executable)
    args = parser.parse_args()
    assets = args.lab/"mainsail-dist"
    if not (assets/"index.html").is_file():
        raise ValueError("Extract the pinned Mainsail distribution into mainsail-dist")
    with stack(args.lab, browser=True) as (api, _):
        class Static(SimpleHTTPRequestHandler):
            def __init__(self, *params):
                super().__init__(*params, directory=str(assets))

            def do_GET(self):
                if self.path in ("/fixture/empty", "/fixture/object", "/fixture/count"):
                    if self.path != "/fixture/count":
                        Camera.item = "empty" if self.path == "/fixture/empty" else "matching"
                    self.send_response(200)
                    self.end_headers()
                    self.wfile.write(str(Camera.counter).encode())
                    return
                if urlsplit(self.path).path != "/config.json":
                    return super().do_GET()
                cfg = json.loads((assets/"config.json").read_text())
                cfg.update(hostname="127.0.0.1", port=urlsplit(api.base).port)
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(cfg).encode())

            def log_message(self, *args):
                pass
        with ThreadingHTTPServer(("127.0.0.1", 0), Static) as http:
            thread = threading.Thread(target=http.serve_forever, daemon=True)
            thread.start()
            driver = str(PROJECT/"tests/ui_browser.py")
            if args.browser_python.lower().endswith(".exe"):
                driver = subprocess.check_output(["wslpath", "-w", driver], text=True).strip()
            try:
                subprocess.run([args.browser_python, driver, f"http://127.0.0.1:{http.server_port}",
                                api.base], check=True, timeout=145)
            finally:
                http.shutdown()


if __name__ == "__main__":
    main()
