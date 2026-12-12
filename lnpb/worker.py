"""One inspection per process. Only Klipper can commit a result or open a job."""

import hashlib
import json
import signal
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urljoin

import numpy as np
from PIL import Image, ImageDraw

from . import RELEASE, cameras, vision
from .settings import atomic_json, plate_config, profile_name, read_json


def capture_view(item, origin, since, action):
    camera, spec = item
    name = camera["name"]
    try:
        if action == "preview":
            image, _, _ = cameras.snapshot(camera, origin, spec, since, preview=True)
            image.thumbnail((720, 480))
            draw = ImageDraw.Draw(image)
            points = [(x*(image.width-1), y*(image.height-1)) for x, y in spec["corners"]]
            draw.line(points + [points[0]], fill="yellow", width=3)
            for point, label in zip(points, ("TL", "TR", "BR", "BL")):
                draw.text(point, label, fill="white", stroke_width=2, stroke_fill="black")
            draw.text((4, 4), name, fill="white", stroke_width=2, stroke_fill="black")
            return image
        def take():
            image, capture, wall = cameras.snapshot(camera, origin, spec, since)
            size = image.size
            if action == "completed":
                image.thumbnail((720, 480))
                return image, size, capture, wall
            return vision.crop_bed(image, spec["corners"]), size, capture, wall

        a, size, first, _ = take()
        time.sleep(0.35)
        b, size2, second, wall = take()
        if size != size2 or second <= first:
            raise ValueError("Image dimensions or capture clock failed the frame pair check")
        if action != "completed":
            vision.quality(a)
            vision.quality(b)
            vision.live_pair(a, b)
        identity = {k: camera.get(k) for k in
                    ("uid", "name", "rotation", "flip_horizontal", "flip_vertical")}
        target = urljoin(origin.rstrip("/") + "/", camera["snapshot_url"])
        identity["snapshot"] = hashlib.sha256(target.encode()).hexdigest()
        identity.update(size=list(size), config=spec)
        deadline = time.monotonic() + 2.0 - (time.time() - wall)
        return identity, a, b, deadline
    except Exception as exc:
        # HTTP exceptions can contain private URLs. Expose only local validation messages.
        if isinstance(exc, vision.Obscured):
            raise vision.Obscured(name + " — " + str(exc)) from exc
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise ValueError(name + " — " + reason) from exc


def run(req, staging):
    if req.get("release") != RELEASE:
        raise ValueError("Worker and Klipper versions differ. Restart Klipper while idle")
    cameras.check_queue(req["socket"])
    if req["action"] == "queue":
        return {"message": "Queue transition is empty"}
    entries = cameras.rpc(req["socket"], "server.webcams.list")["webcams"]
    if req["action"] == "discover":
        labels = [str(e["name"]) + (" (enabled)" if e.get("enabled") else " (disabled)")
                  for e in entries]
        return {"message": ", ".join(labels) or "No registered cameras"}
    profile = profile_name(req["profile"])
    specs = plate_config(req["profiles"], profile)
    items = []
    for name, spec in sorted(specs.items()):
        matches = [e for e in entries if e["name"] == name and e.get("enabled")]
        if len(matches) != 1 or not matches[0].get("snapshot_url") or not matches[0].get("uid"):
            raise ValueError(name + " is missing, disabled, duplicated or has no snapshot")
        items.append((matches[0], spec))
    since = time.time()
    time.sleep(0.25)
    action = req["action"]
    with ThreadPoolExecutor(max_workers=min(2, len(items))) as pool:
        futures = [pool.submit(capture_view, item, req["origin"], since, action) for item in items]
        views = [future.result() for future in futures]
    if action == "preview":
        contact_sheet(views, staging/"preview.jpg")
        return {"message": "Open lnpb-preview.jpg in the config files and verify all four corners"}
    if (len({v[0]["snapshot"] for v in views}) != len(views)
            or len({v[0]["uid"] for v in views}) != len(views)):
        raise ValueError("Required cameras resolve to duplicate views")
    deadline = min(view[3] for view in views)
    meta = {"format": 1, "profile": profile, "park": req["park"],
            "views": [v[0] for v in views]}
    if action == "calibrate":
        frames = {f"view{i}": np.uint8((a.astype(np.uint16)+b)//2)
                  for i, (_, a, b, _) in enumerate(views)}
        np.savez_compressed(staging/"reference.npz", metadata=json.dumps(meta), **frames)
        message = "Empty-bed reference saved"
    elif action == "completed":
        contact_sheet([v[2] for v in views], staging/"completed.jpg")
        message = "Completed-print image saved"
    elif action == "inspect":
        reference = Path(req["data"])/("reference-" + profile + ".npz")
        if not reference.is_file():
            raise ValueError("No reference for this plate. Calibrate an empty bed")
        with np.load(reference, allow_pickle=False) as stored:
            if json.loads(str(stored["metadata"])) != meta:
                raise ValueError("Camera configuration, park or plate calibration changed")
            for i, (_, a, b, _) in enumerate(views):
                ref = stored[f"view{i}"]
                if ref.shape != a.shape or ref.dtype != np.uint8:
                    raise ValueError("Invalid calibration frame")
                for frame in (a, b):
                    reason = vision.changed(ref, frame)
                    if reason:
                        raise vision.Obscured(items[i][0]["name"] + " — " + reason)
        message = "All calibrated views match"
    else:
        raise ValueError("Unknown inspection action")
    if time.monotonic() > deadline:
        raise ValueError("Inspection result expired")
    return {"message": message, "deadline": deadline}


def contact_sheet(images, path):
    sheet = Image.new("RGB", (max(im.width for im in images), sum(im.height for im in images)))
    y = 0
    for image in images:
        sheet.paste(image, (0, y))
        y += image.height
    sheet.save(path, quality=92)


def clean_abandoned(staging, data):
    # An abruptly terminated Klippy cannot remove its temporary evidence.
    # Only remove recognized files in this instance's expired request directories.
    if staging.parent != data:
        return
    for directory in data.glob("capture-*"):
        if directory == staging or directory.is_symlink() or not directory.is_dir():
            continue
        try:
            if time.time()-directory.stat().st_mtime < 60:
                continue
            old = read_json(directory/"request.json")
            if not isinstance(old, dict) or old.get("data") != str(data):
                continue
            for name in ("request.json", "result.json", "profiles.json", "reference.npz", "preview.jpg", "completed.jpg"):
                (directory/name).unlink(missing_ok=True)
            directory.rmdir()
        except (ValueError, OSError):
            continue


def main():
    # Bounds an orphaned worker even when a camera trickles data after Klippy exits.
    signal.alarm(12)
    request = Path(sys.argv[1])
    try:
        req = read_json(request)
        clean_abandoned(request.parent, Path(req["data"]))
        result = run(req, request.parent)
        result["ok"] = True
    except vision.Obscured as exc:
        result = {"ok": False, "obstruction": True, "message": str(exc)[:300]}
    except Exception as exc:
        message = str(exc) if type(exc) in (ValueError, FileNotFoundError) else type(exc).__name__
        result = {"ok": False, "message": message[:300]}
    result["release"] = RELEASE
    atomic_json(request.parent/"result.json", result)


if __name__ == "__main__":
    main()
