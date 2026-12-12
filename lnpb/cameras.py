"""Local Moonraker discovery and bounded, time-qualified snapshot reads."""

import io
import json
import math
import socket
import time
import uuid
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


def rpc(sockpath, method, params=None):
    packet = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                         "params": params or {}}).encode() + b"\x03"
    with socket.socket(socket.AF_UNIX) as sock:
        sock.settimeout(3)
        sock.connect(str(sockpath))
        sock.sendall(packet)
        data = bytearray()
        remaining = 4*1024*1024
        deadline = time.monotonic()+3
        while remaining > 0 and time.monotonic() < deadline:
            sock.settimeout(max(.001, deadline-time.monotonic()))
            chunk = sock.recv(65536)
            remaining -= len(chunk)
            if not chunk or remaining < 0:
                raise ValueError("Incomplete or oversized Moonraker reply")
            data.extend(chunk)
            while b"\x03" in data:
                frame, _, data = data.partition(b"\x03")
                message = json.loads(frame)
                if message.get("id") != 1:
                    continue
                if "result" in message:
                    return message["result"]
                code = message.get("error", {}).get("code", "unknown")
                raise ValueError(f"Moonraker rejected {method} (code {code})")
    raise ValueError("Moonraker reply timed out or exceeded the size limit")


def check_queue(sockpath):
    options = rpc(sockpath, "server.config")["config"]["job_queue"]
    if options["job_transition_gcode"].strip():
        raise ValueError("Queue transition G-code precedes inspection. Check the final Moonraker include")


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class CameraOffline(ValueError):
    """A recognized source explicitly reports temporary loss of video."""


def stamp(headers, clock, since):
    if clock == "auto":
        # A bare response timestamp cannot establish the origin of a frame.
        if headers.get("X-UStreamer-Online") is None:
            raise ValueError("No recognized capture timing. Use a supported camera or verify Camera timing in setup")
        clock = "ustreamer"
    def number(key):
        try:
            value = float(headers[key])
        except (KeyError, ValueError, TypeError):
            raise ValueError("Missing camera capture time")
        if not math.isfinite(value):
            raise ValueError("Invalid camera capture time")
        return value

    if clock == "ustreamer":
        if headers.get("X-UStreamer-Online", "").lower() in ("false", "0"):
            raise CameraOffline("Camera is offline")
        if headers.get("X-UStreamer-Online", "").lower() not in ("true", "1"):
            raise ValueError("uStreamer reports camera offline or lacks frame metadata")
        captured = number("X-UStreamer-Grab-Begin-Timestamp")
        age = number("X-UStreamer-Send-Timestamp") - captured
        wall_send = number("X-Timestamp")
        wall_capture = wall_send - age
        if not 0 <= age <= 2:
            raise ValueError("uStreamer capture is stale")
    else:
        if headers.get("X-UStreamer-Online") is not None:
            raise ValueError("Select the ustreamer capture clock for this camera")
        captured = number("X-Timestamp")
        wall_capture = (captured if clock == "unix" else
                        time.time() + (captured-time.monotonic()))
    if wall_capture < since - 0.10 or not -0.10 <= time.time()-wall_capture <= 2:
        raise ValueError("Frame predates inspection or camera clock differs")
    return captured, wall_capture


def snapshot(camera, origin, spec, since, preview=False):
    from PIL import Image
    target = urlsplit(urljoin(origin.rstrip("/") + "/", camera["snapshot_url"]))
    if target.scheme not in ("http", "https") or not target.hostname or target.username or target.password:
        raise ValueError("Configure an HTTP(S) snapshot without inline credentials")
    query = (target.query + "&" if target.query else "") + "lnpb=" + uuid.uuid4().hex
    url = urlunsplit(target._replace(query=query, fragment=""))
    opener = build_opener(ProxyHandler({}), NoRedirect())
    request = Request(url, headers={"Cache-Control": "no-cache, no-store", "Pragma": "no-cache"})
    with opener.open(request, timeout=3) as response:
        capture, wall = ((None, None) if preview else
                         stamp(response.headers, spec.get("clock", "auto"), since))
        data = response.read(8*1024*1024+1)
        if not preview and time.time()-wall > 2:
            raise ValueError("Camera frame became stale during transfer")
    if len(data) > 8*1024*1024:
        raise ValueError("Snapshot exceeds 8 MiB")
    with Image.open(io.BytesIO(data)) as source:
        if (source.format not in ("JPEG", "PNG") or source.width*source.height > 10_000_000
                or getattr(source, "n_frames", 1) != 1):
            raise ValueError("Unsupported image format or dimensions")
        return source.convert("RGB"), capture, wall
