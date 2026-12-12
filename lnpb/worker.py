"""One inspection per process. Only Klipper can commit a result or open a job."""

import hashlib
import io
import json
import secrets
import signal
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urljoin

import numpy as np
from PIL import Image, ImageDraw

from . import RELEASE, cameras, vision
from .settings import atomic_json, plate_config, profile_name, read_json


class TemporaryCameraError(ValueError):
    """A short transport failure, distinct from a stable obstruction."""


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
            for point, label in zip(points, ("1", "2", "3", "4")):
                draw.text(point, label, fill="white", stroke_width=2, stroke_fill="black")
            draw.text((4, 4), name, fill="white", stroke_width=2, stroke_fill="black")
            return image

        def take():
            image, capture, wall = cameras.snapshot(camera, origin, spec, since)
            size = image.size
            if action == "completed":
                image.thumbnail((720, 480))
                return image, None, size, capture, wall
            mapped = bool(spec.get("hidden") or spec.get("area"))
            return (vision.crop_bed(image, spec["corners"], mapped),
                    vision.scene_view(image), size, capture, wall)

        a, scene_a, size, first, _ = take()
        time.sleep(0.35)
        b, scene_b, size2, second, wall = take()
        if size != size2 or second <= first:
            raise ValueError("Image dimensions or capture clock failed the frame pair check")
        mask = vision.visible_mask(spec)
        if action != "completed":
            vision.quality(a, mask)
            vision.quality(b, mask)
            vision.live_pair(a, b, mask)
            if vision.scene_changed(scene_a, scene_b):
                raise vision.Disturbed("Scene changed during capture")
        identity = {k: camera.get(k) for k in
                    ("uid", "name", "rotation", "flip_horizontal", "flip_vertical")}
        target = urljoin(origin.rstrip("/") + "/", camera["snapshot_url"])
        identity["snapshot"] = hashlib.sha256(target.encode()).hexdigest()
        identity.update(size=list(size), config=spec)
        deadline = time.monotonic() + 2.0 - (time.time() - wall)
        return View(identity, (a, b), (scene_a, scene_b), mask, deadline)
    except (vision.Disturbed, vision.Obscured) as exc:
        raise type(exc)(name + " — " + str(exc)) from exc
    except cameras.CameraOffline as exc:
        raise TemporaryCameraError(name + " — " + str(exc)) from exc
    except OSError as exc:
        # Transport exceptions may include private URLs.
        raise TemporaryCameraError("Could not read " + name + ". Check the camera and try again.") from exc
    except Exception as exc:
        reason = str(exc) if type(exc) is ValueError else type(exc).__name__
        raise ValueError(name + " — " + reason) from exc


class View(NamedTuple):
    identity: dict
    bed: tuple
    scene: tuple
    mask: object
    deadline: float


def select(entries, specs):
    items = []
    for name, spec in sorted(specs.items()):
        matches = [e for e in entries if e["name"] == name and e.get("enabled")]
        if len(matches) != 1 or not matches[0].get("snapshot_url") or not matches[0].get("uid"):
            raise ValueError(name + " is missing, disabled, duplicated or has no snapshot")
        items.append((matches[0], spec))
    return items


def acquire(items, req):
    start = time.monotonic()
    for attempt in range(2):
        since = time.time()
        time.sleep(.25)
        try:
            with ThreadPoolExecutor(max_workers=min(2, len(items))) as pool:
                jobs = [pool.submit(capture_view, item, req["origin"], since, req["action"])
                        for item in items]
                return [job.result() for job in jobs]
        except (TemporaryCameraError, vision.Disturbed):
            # No mixing frames across attempts. Never retry a reference veto.
            if attempt or req["action"] != "inspect" or time.monotonic()-start > 1.6:
                raise
            cameras.check_queue(req["socket"])


def read_reference(path, meta, expected):
    if not path.is_file():
        raise ValueError("No reference for this plate. Open setup and capture an empty bed")
    raw = path.read_bytes()
    if not expected or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Calibration changed or predates visual setup. Capture a new reference")
    with np.load(io.BytesIO(raw), allow_pickle=False) as stored:
        info = json.loads(str(stored["metadata"]))
        count = info.pop("positions")
        info.pop("revision")
        if info != meta:
            raise ValueError("Camera configuration or plate calibration changed")
        return count, {key: stored[key] for key in stored.files if key != "metadata"}


def match(views, count, frames):
    # Never assemble a clearance from cameras matching different positions.
    reason = "Unrecognized inspection arrangement"
    for position in range(count):
        for i, view in enumerate(views):
            key = f"{position}_{i}"
            ref = frames["bed"+key]
            if ref.shape != view.bed[0].shape or ref.dtype != np.uint8:
                raise ValueError("Invalid calibration frame")
            change = next((r for sample in view.bed
                           if (r := vision.changed(ref, sample, view.mask))), None)
            if change:
                reason = view.identity["name"] + " — " + change
                break
            if any(vision.scene_changed(frames["scene"+key], s) for s in view.scene):
                reason = view.identity["name"] + " — View differs from the saved inspection arrangement"
                break
        else:
            return
    raise vision.Obscured(reason)


def run(req, staging):
    if req.get("release") != RELEASE:
        raise ValueError("Worker and Klipper versions differ. Restart Klipper while idle")
    cameras.check_queue(req["socket"])
    action = req["action"]
    if action == "queue":
        return {"message": "Queue transition is empty"}

    def registry():
        return cameras.rpc(req["socket"], "server.webcams.list")["webcams"]

    entries = registry()
    if action == "discover":
        labels = [str(e["name"]) + (" (enabled)" if e.get("enabled") else " (disabled)")
                  for e in entries]
        return {"message": ", ".join(labels) or "No registered cameras"}
    profile = profile_name(req["profile"])
    specs = plate_config(req["profiles"], profile)
    items = select(entries, specs)
    views = acquire(items, req)
    if action == "preview":
        contact_sheet(views, staging/"preview.jpg")
        return {"message": "Open lnpb-preview.jpg in the config files and verify all four corners"}
    if any(len({v.identity[k] for v in views}) != len(views) for k in ("uid", "snapshot")):
        raise ValueError("Required cameras resolve to duplicate views")
    deadline = min(view.deadline for view in views)
    meta = {"format": 2, "profile": profile, "views": [v.identity for v in views]}
    reference = Path(req["data"])/("reference-" + profile + ".npz")
    count, frames = 0, {}
    result = {"deadline": deadline}
    if action == "inspect" or req.get("append"):
        count, frames = read_reference(reference, meta, req.get("capture"))
    if action == "calibrate":
        for i, view in enumerate(views):
            for label, (a, b) in (("bed", view.bed), ("scene", view.scene)):
                frames[f"{label}{count}_{i}"] = np.uint8((a.astype(np.uint16)+b)//2)
        archive = staging/"reference.npz"
        meta.update(positions=count+1, revision=secrets.token_hex(16))
        np.savez(archive, metadata=json.dumps(meta), **frames)
        result.update(message="Empty-bed reference saved", positions=count+1,
                      digest=hashlib.sha256(archive.read_bytes()).hexdigest())
    elif action == "completed":
        contact_sheet([v.bed[1] for v in views], staging/"completed.jpg")
        result["message"] = "Completed-print image saved"
    elif action == "inspect":
        match(views, count, frames)
        result.update(message="All calibrated views match", digest=req["capture"])
    else:
        raise ValueError("Unknown inspection action")
    if select(registry(), specs) != items:
        raise ValueError("Camera configuration changed during inspection")
    if time.monotonic() > deadline:
        raise ValueError("Inspection result expired")
    return result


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
            for name in ("request.json", "result.json", "profiles.json", "reference.npz", "previous.npz",
                         "preview.jpg", "completed.jpg"):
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
        message = str(exc) if type(exc) in (ValueError, TemporaryCameraError, FileNotFoundError) else type(exc).__name__
        result = {"ok": False, "message": message[:300]}
    result["release"] = RELEASE
    atomic_json(request.parent/"result.json", result)


if __name__ == "__main__":
    main()
