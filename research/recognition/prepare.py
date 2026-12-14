"""Helpers for authorized offline copies. A video index never supplies a bed-state label."""

import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


def indices(series):
    """Select increasing frame numbers from the archived sparse sample."""
    if len(series) < 4 or sorted(set(series)) != series:
        raise ValueError("need at least four ordered frames")
    result = [series[i] for i in (0, 2, -4, -1)]
    if result != sorted(set(result)):
        result = [series[i] for i in (0, 1, -2, -1)]
    return result


def check_image(image):
    if image is None or image.size == 0 or np.ptp(image) == 0:
        raise ValueError("missing or constant frame")


def sample(video, destination):
    video = Path(video)
    folder = Path(destination)
    folder.mkdir(exist_ok=False)
    with video.open("rb") as stream:
        source = hashlib.file_digest(stream, "sha256").hexdigest()
    g = cv.VideoCapture(str(video))
    try:
        n = int(g.get(cv.CAP_PROP_FRAME_COUNT))
        if n < 4:
            raise ValueError("insufficient frames")
        points = sorted(
            set(
                [
                    0,
                    n // 6,
                    n // 2,
                    int(0.75 * n),
                    int(0.88 * n),
                    int(0.95 * n),
                    n - 2,
                    n - 1,
                ]
            )
        )
        used = indices(points)
        digests = []
        valid = []
        for j in points:
            g.set(cv.CAP_PROP_POS_FRAMES, j)
            ok, x = g.read()
            if not ok or int(g.get(cv.CAP_PROP_POS_FRAMES)) != j + 1:
                raise ValueError("seek failed")
            f = folder / f"{j}.png"
            if np.ptp(x):
                valid.append(j)
            if not cv.imwrite(str(f), x, [cv.IMWRITE_PNG_COMPRESSION, 2]):
                raise OSError("write failed")
            digests.append(
                [j, hashlib.sha256(f.read_bytes()).hexdigest(), list(x.shape[:2])]
            )
        # Keep both reviewer targets fixed. Only substitute missing context
        # when its temporal role is unambiguous, and retain the original index.
        planned = list(used)
        if used[0] not in valid:
            choices = [j for j in valid if j < used[1]]
            if not choices:
                raise ValueError("no earlier context")
            used[0] = min(choices)
        if used[1] not in valid:
            choices = [j for j in valid if used[0] < j < used[1]]
            if not choices:
                raise ValueError("no earlier intermediate context")
            used[1] = max(choices)
        if not set(used).issubset(valid):
            raise ValueError("missing query or terminal image")
        if len({s for j, s, h in digests if j in used}) != 4:
            raise ValueError("duplicate sample")
        return dict(
            sha=source,
            count=n,
            planned=planned,
            indices=used,
            series=digests,
            fps=g.get(cv.CAP_PROP_FPS),
        )
    finally:
        g.release()


def definitions(path):
    """Parse polygon data only. The file is never sent to an interpreter."""
    polygons = []
    height = None
    with Path(path).open(encoding="utf8", errors="replace") as source:
        for line in source:
            if line.startswith("EXCLUDE_OBJECT_DEFINE ") and "POLYGON=" in line:
                value = line.split("POLYGON=", 1)[1].strip()
                if len(value) > 262144:
                    raise ValueError("excessive polygon")
                p = np.asarray(json.loads(value), dtype=float)
                if (
                    p.ndim != 2
                    or not 3 <= len(p) <= 8192
                    or p.shape[1] != 2
                    or not np.isfinite(p).all()
                ):
                    raise ValueError("invalid polygon")
                polygons.append(p.tolist())
            if line.startswith("; max_z_height:") or line.startswith(";Z:"):
                z = float(line.split(":", 1)[1].strip())
                if not np.isfinite(z) or abs(z) > 10000:
                    raise ValueError("invalid height")
                height = max(height or 0, z)
    return polygons, height
