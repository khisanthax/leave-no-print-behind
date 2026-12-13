"""Local Moonraker discovery and bounded, time-qualified snapshot reads."""

import io
import re
from email.parser import BytesHeaderParser
import json
import math
import socket
import time
import uuid
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit, urlunsplit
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


class BufferedFrame(ValueError):
    """Valid timing identifies an old frame that can be discarded on a stream."""


def stamp(headers, clock, since, *, multipart=False):
    # Real HTTP headers are case insensitive and may contain duplicate fields.
    fields = {}
    for key, value in headers.items():
        key = key.lower()
        if key.startswith("x-ustreamer-") or key == "x-timestamp":
            if key in fields:
                raise ValueError("Ambiguous camera capture timing")
            fields[key] = value
    headers = fields
    if clock == "auto":
        # A bare response timestamp cannot establish the origin of a frame.
        if headers.get("x-ustreamer-online") is None:
            raise ValueError("Cannot verify fresh images from this camera (missing capture timing). Preview only until capture timing is verified")
        clock = "ustreamer"
    def number(key):
        try:
            value = float(headers[key])
        except (KeyError, ValueError, TypeError):
            raise ValueError("Missing camera capture time")
        if not math.isfinite(value) or value <= 0:
            raise ValueError("Invalid camera capture time")
        return value

    if clock == "ustreamer":
        if headers.get("x-ustreamer-online", "").lower() in ("false", "0"):
            raise CameraOffline("Camera is offline")
        if headers.get("x-ustreamer-online", "").lower() not in ("true", "1"):
            raise ValueError("uStreamer reports camera offline or lacks frame metadata")
        suffix = "time" if multipart else "timestamp"
        other = "timestamp" if multipart else "time"
        if any(f"x-ustreamer-{field}-{other}" in headers for field in ("grab", "grab-begin", "grab-end", "send")):
            raise ValueError("Mixed camera capture timing")
        keys = [f"x-ustreamer-{grab}-{suffix}" for grab in ("grab-begin", "grab")]
        present = [key for key in keys if key in headers]
        if len(present) != 1:
            raise ValueError("Missing or ambiguous camera capture time")
        captured = number(present[0])
        sent = number("x-ustreamer-send-" + suffix)
        # Newer versions also expose the dequeue time. It cannot replace
        # the earlier device timestamp or contradict the capture interval.
        end = "x-ustreamer-grab-end-" + suffix
        if end in headers and (present[0] != keys[0] or not captured <= number(end) <= sent):
            raise ValueError("Inconsistent camera capture timing")
        age = sent - captured
        wall_send = number("x-timestamp")
        if wall_send > time.time() + .10:
            raise ValueError("Camera clock differs from inspection host")
        wall_capture = wall_send - age
        if age < 0:
            raise ValueError("Inconsistent camera capture timing")
        if age > 2:
            raise BufferedFrame("uStreamer capture is stale")
    else:
        if any(field.startswith("x-ustreamer-") for field in headers):
            raise ValueError("Select the ustreamer capture clock for this camera")
        captured = number("x-timestamp")
        wall_capture = (captured if clock == "unix" else
                        time.time() + (captured-time.monotonic()))
    now = time.time()
    if wall_capture > now + .10:
        raise ValueError("Camera clock differs from inspection host")
    if wall_capture < since - .10 or now-wall_capture > 2:
        raise BufferedFrame("Frame predates inspection or camera clock differs")
    return captured, wall_capture


LIMIT = 8*1024*1024


def snapshot_target(camera, origin):
    still = camera.get("snapshot_url")
    target = urlsplit(urljoin(origin.rstrip("/") + "/", still or camera.get("stream_url") or ""))
    if target.scheme not in ("http", "https") or not target.hostname or target.username or target.password:
        raise ValueError("Configure an HTTP(S) snapshot without inline credentials")
    if camera.get("service") == "webrtc-go2rtc" and target.path.endswith(("/webrtc.html", "/stream.html")):
        sources = parse_qs(target.query, keep_blank_values=True).get("src", [])
        if len(sources) != 1 or not re.fullmatch(r"[\w. -]+", sources[0], re.ASCII):
            raise ValueError("Expected a single registered go2rtc camera name")
        target = target._replace(path=target.path.rsplit("/", 1)[0]+"/api/frame.jpeg",
                                 query=urlencode({"src": sources[0]}))
    elif not still:
        raise ValueError("No registered snapshot or supported go2rtc viewer")
    return target._replace(fragment="")


def stream_target(camera, origin, target):
    # uStreamer serves both native paths and MJPG-streamer action aliases.
    # Only use the registered counterpart on the very same camera route.
    if not camera.get("stream_url"):
        return None
    if target.query == "action=snapshot":
        expected = target._replace(query="action=stream")
    elif not target.query and target.path.endswith("/snapshot"):
        expected = target._replace(path=target.path[:-len("snapshot")]+"stream")
    else:
        return None
    stream = urlsplit(urljoin(origin.rstrip("/") + "/", camera["stream_url"]))
    query = (expected.query + "&" if expected.query else "") + "extra_headers="
    if stream == expected:
        return expected._replace(query=query+"1")
    if any(stream == expected._replace(query=query+value) for value in ("1", "true", "yes")):
        return stream
    return None


def stream_frame(response, since):
    # An idle server may first send its last buffered image, even when
    # the connection is new. Never use it as evidence.
    deadline = time.monotonic() + 2
    stream_part(response)
    for index in range(4):
        try:
            separator = response.read(2)
            if len(separator) < 2:
                raise OSError("Camera stream ended early")
            if separator != b"\r\n":
                raise ValueError("Invalid camera stream separator")
            data, headers = stream_part(response)
        except OSError as exc:
            if index:
                raise BufferedFrame("Camera stream ended with stale frames") from exc
            raise
        try:
            capture, wall = stamp(headers, "auto", since, multipart=True)
        except BufferedFrame:
            if index == 3 or time.monotonic() >= deadline:
                raise
            continue
        if index and time.monotonic() >= deadline:
            raise BufferedFrame("Camera buffer did not drain in time")
        return data, capture, wall


def stream_part(response):
    boundary = response.headers.get_boundary()
    first = response.readline(80)
    if len(first) < 80 and not first.endswith(b"\n"):
        raise OSError("Camera stream ended early")
    if (response.headers.get_content_type() != "multipart/x-mixed-replace" or not boundary
            or len(boundary) > 70 or first != b"--"+boundary.encode("ascii")+b"\r\n"):
        raise ValueError("Invalid camera stream boundary")
    block = bytearray()
    while len(block) < 8192:
        line = response.readline(1024)
        if len(line) < 1024 and not line.endswith(b"\n"):
            raise OSError("Camera stream ended early")
        if line == b"\r\n":
            break
        if not line.endswith(b"\r\n") or line.startswith((b" ", b"\t")):
            raise ValueError("Incomplete camera frame headers")
        block.extend(line)
    else:
        raise ValueError("Oversized camera frame headers")
    headers = BytesHeaderParser().parsebytes(bytes(block))
    if (headers.defects or headers.get_content_type() != "image/jpeg"
            or len(headers.get_all("Content-Length", [])) != 1):
        raise ValueError("Invalid camera stream frame")
    length = int(headers["Content-Length"])
    if not 0 < length <= LIMIT:
        raise ValueError("Invalid camera frame length")
    data = response.read(length)
    # Some USB encoders pad JPEG frames to a word boundary.
    if len(data) != length:
        raise OSError("Camera stream ended early")
    if not data.startswith(b"\xff\xd8") or not data.rstrip(b"\0").endswith(b"\xff\xd9"):
        raise ValueError("Incomplete camera stream frame")
    return data, headers


def snapshot(camera, origin, spec, since, preview=False):
    from PIL import Image
    target = snapshot_target(camera, origin)
    opener = build_opener(ProxyHandler({}), NoRedirect())

    def read(endpoint):
        query = (endpoint.query + "&" if endpoint.query else "") + "lnpb=" + uuid.uuid4().hex
        request = Request(urlunsplit(endpoint._replace(query=query)),
                          headers={"Cache-Control": "no-cache, no-store", "Pragma": "no-cache"})
        return opener.open(request, timeout=3)

    clock = spec.get("clock", "auto")
    stream = None
    with read(target) as response:
        if not preview and clock == "auto" and not any(
                key.lower().startswith("x-ustreamer-") for key in response.headers):
            stream = stream_target(camera, origin, target)
        if stream is None:
            capture, wall = (None, None) if preview else stamp(response.headers, clock, since)
            data = response.read(LIMIT+1)
    if stream:
        with read(stream) as response:
            data, capture, wall = stream_frame(response, since)
    if not preview and time.time()-wall > 2:
        raise ValueError("Camera frame became stale during transfer")
    if len(data) > LIMIT:
        raise ValueError("Snapshot exceeds 8 MiB")
    with Image.open(io.BytesIO(data)) as source:
        if (source.format not in ("JPEG", "PNG") or source.width*source.height > 10_000_000
                or getattr(source, "n_frames", 1) != 1):
            raise ValueError("Unsupported image format or dimensions")
        return source.convert("RGB"), capture, wall, stream.geturl() if stream else None
