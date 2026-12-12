"""Small, durable per-printer settings shared by the gate and worker."""

import hashlib
import json
import math
import os
import re
import tempfile
from pathlib import Path


def profile_name(value):
    if not isinstance(value, str) or not re.fullmatch(r"[a-zA-Z0-9_-]{1,48}", value):
        raise ValueError("Use a plate profile name of 1 to 48 letters, digits, _ or -")
    return value


def read_json(path):
    with Path(path).open(encoding="utf-8") as stream:
        return json.load(stream)


def sync_directory(directory):
    handle = os.open(directory, os.O_RDONLY)
    try:
        os.fsync(handle)
    finally:
        os.close(handle)


def remove_journal(path):
    path.unlink(missing_ok=True)
    sync_directory(path.parent)


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, delete=False,
                                     encoding="utf-8") as stream:
        temp = Path(stream.name)
        try:
            json.dump(value, stream, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            temp.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp, path)
        sync_directory(path.parent)
    finally:
        temp.unlink(missing_ok=True)


def visible_cells(spec):
    """Return declared coverage in common physical order, rear left first."""
    area = spec.get("area", [0, 0, 8, 8])
    hidden = spec.get("hidden", [])
    if (not isinstance(area, list) or len(area) != 4
            or any(type(n) is not int or not 0 <= n <= 8 for n in area)
            or area[0] >= area[2] or area[1] >= area[3]):
        raise ValueError("Choose a rectangular region of the plate")
    if (not isinstance(hidden, list) or any(type(n) is not int or not 0 <= n < 64 for n in hidden)):
        raise ValueError("Invalid hidden area")
    left, top, right, bottom = area
    cells = {y*8+x for x in range(left, right) for y in range(top, bottom)} - set(hidden)
    if not cells:
        raise ValueError("Select a camera with a visible portion of the plate")
    return cells


def blind_cells(specs):
    return sorted(set(range(64)).difference(*(visible_cells(spec) for spec in specs.values())))


def config_digest(specs, origin):
    return hashlib.sha256(json.dumps([specs, origin], sort_keys=True).encode()).hexdigest()


def plate_config(path, profile):
    spec = read_json(path)
    if spec.get("version") != 1:
        raise ValueError("Expected version 1 in the profiles file")
    profiles = spec.get("profiles", {})
    if profile not in profiles:
        raise ValueError("Plate profile is missing from the profiles file")
    return validate_views(profiles[profile].get("cameras"))


def validate_region(points):
    if (not isinstance(points, list) or len(points) < 3
            or any(not isinstance(p, list) or len(p) != 2
                   or any(type(v) not in (float, int) or not 0 <= v <= 1 for v in p) for p in points)
            or len({tuple(p) for p in points}) != len(points)):
        raise ValueError("Use at least three different points on the snapshot")

    def cross(a, b, p):
        return (b[0]-a[0])*(p[1]-a[1]) - (b[1]-a[1])*(p[0]-a[0])

    edges = list(zip(points, points[1:] + points[:1]))
    if not abs(sum(a[0]*b[1] - b[0]*a[1] for a, b in edges)) > 0:
        raise ValueError("Choose an inspection region with a visible area")
    for i, (a, b) in enumerate(edges):
        for j in range(i+2, len(edges)):
            if i == 0 and j == len(edges)-1:
                continue
            c, d = edges[j]
            if any(max(a[k], b[k]) < min(c[k], d[k]) or max(c[k], d[k]) < min(a[k], b[k])
                   for k in (0, 1)):
                continue
            if cross(a, b, c)*cross(a, b, d) <= 0 and cross(c, d, a)*cross(c, d, b) <= 0:
                raise ValueError("The inspection region lines must not cross")


def validate_views(cameras):
    if not isinstance(cameras, dict) or not 1 <= len(cameras) <= 4:
        raise ValueError("Configure one to four required cameras per profile")
    for name, cam in cameras.items():
        if not name.strip() or not isinstance(cam, dict):
            raise ValueError("Each view needs a Moonraker camera name")
        visible_cells(cam)
        if "roi" in cam:
            validate_region(cam["roi"])
        if cam.get("clock", "auto") not in ("auto", "ustreamer", "unix", "host_monotonic"):
            raise ValueError("Unknown camera capture clock")
        quad = cam.get("corners")
        if not isinstance(quad, list) or len(quad) != 4:
            raise ValueError("Mark four bed corners TL, TR, BR, BL")
        for vertex in quad:
            if (not isinstance(vertex, list) or len(vertex) != 2
                    or not all(type(v) in (float, int) and math.isfinite(v)
                               and 0 <= v <= 1 for v in vertex)):
                raise ValueError("Bed corner coordinates must be between zero and one")
        winding = None
        for i in range(4):
            a, b, c = [quad[(i + d) % 4] for d in range(3)]
            cross = (b[0]-a[0])*(c[1]-b[1]) - (b[1]-a[1])*(c[0]-b[0])
            if abs(cross) <= 0.025 or (winding is not None and (cross > 0) != winding):
                raise ValueError("Bed corners must enclose a sufficiently wide convex view")
            winding = cross > 0
    return cameras


def file_id(stat):
    return (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
