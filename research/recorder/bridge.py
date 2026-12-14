"""Private workstation client of the registered Klipper fleet stdio server."""

import base64
import json
import os
import subprocess
import threading
from concurrent.futures import Future
from pathlib import Path

import tomllib


class Fleet:
    def __init__(self):
        d = tomllib.loads((Path.home() / ".codex/config.toml").read_text("utf8"))[
            "mcp_servers"
        ]["klipper_fleet"]
        if "Klipper MCP RC5" not in d["command"]:
            raise RuntimeError("Check registered RC5")
        self.p = subprocess.Popen(
            [d["command"], *d["args"]],
            env={**os.environ, **d["env"]},
            stdin=-1,
            stdout=-1,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
        self.n = 0
        self.lock = threading.Lock()
        self.jobs = {}
        threading.Thread(target=self.receive, daemon=True).start()
        self.send(
            "initialize",
            dict(
                protocolVersion="2024-11-05",
                capabilities={},
                clientInfo=dict(name="evidence", version="1"),
            ),
        )
        self.send("notifications/initialized", {}, False)

    def receive(self):
        try:
            self.readloop()
        finally:
            with self.lock:
                self.dead = True
                for f in self.jobs.values():
                    if not f.done():
                        f.set_exception(ConnectionError("RC5 disconnected"))
                self.jobs.clear()

    def readloop(self):
        for line in self.p.stdout:
            m = json.loads(line)
            with self.lock:
                f = self.jobs.pop(m.get("id"), None)
            if f:
                f.set_result(m)

    def send(self, method, params, wait=True):
        with self.lock:
            if getattr(self, "dead", False):
                raise ConnectionError()
            self.n += 1
            i = self.n
            m = dict(jsonrpc="2.0", method=method, params=params)
            if wait:
                m["id"] = i
                self.jobs[i] = f = Future()
            self.p.stdin.write((json.dumps(m) + "\n").encode())
            self.p.stdin.flush()
        if wait:
            try:
                return f.result(40)["result"]
            finally:
                with self.lock:
                    self.jobs.pop(i, None)

    def call(self, name, **args):
        r = self.send("tools/call", dict(name=name, arguments=args))
        if r.get("isError"):
            raise RuntimeError("read failed")
        if name == "snapshot":
            return base64.b64decode(r["content"][0]["data"], validate=True)
        return r["structuredContent"]

    def get(self, p, path):
        return self.call("moonraker", printer=p, endpoint=path, method="GET")["result"]

    def close(self):
        self.p.stdin.close()
        try:
            self.p.wait(5)
        except subprocess.TimeoutExpired:
            self.p.terminate()
