"""One inspection per process. Only Klipper can commit a result or open a job."""

import hashlib
import io
import json
import secrets
import signal
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from http.client import IncompleteRead
from pathlib import Path
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageDraw

from . import RELEASE, cameras, compare, vision
from .settings import (
    atomic_json,
    blind_cells,
    plate_config,
    profile_name,
    read_json,
    validate_views,
    visible_cells,
)


class TemporaryCameraError(ValueError):
    """A short transport failure, distinct from a stable obstruction."""


def projection(spec):
    return tuple(map(tuple, spec["corners"])), bool(spec.get("area") or spec.get("hidden"))


def capture_view(item, origin, since, action, layouts, sampled=()):
    camera, spec = item
    name = camera["name"]
    try:
        if action == "preview":
            image, _, _, _ = cameras.snapshot(camera, origin, spec, since, preview=True)
            image.thumbnail((720, 480))
            draw = ImageDraw.Draw(image)
            points = [(x*(image.width-1), y*(image.height-1)) for x, y in spec["corners"]]
            draw.line(points + [points[0]], fill="yellow", width=3)
            for point, label in zip(points, ("1", "2", "3", "4")):
                draw.text(point, label, fill="white", stroke_width=2, stroke_fill="black")
            draw.text((4, 4), name, fill="white", stroke_width=2, stroke_fill="black")
            return image

        crops = {projection(layout[name]) for layout in layouts}
        if action == "calibrate":
            sampled = crops.copy()
        # Preserve historical comparison grids. Glare coverage uses a
        # projective grid even when the owner accepted the default area.
        crops.update((corners, True) for corners, _ in tuple(crops))

        def take():
            image, capture, wall, stream = cameras.snapshot(camera, origin, spec, since)
            size = image.size
            if action == "completed":
                image.thumbnail((720, 480))
                return image, None, size, capture, wall, stream
            # Resample each different outline once, then release the full
            # resolution image before decoding the next camera frame.
            beds = {}
            for key in crops:
                beds[key], integrated = vision.bed_grids(image, *key, key in sampled)
                if integrated is not None:
                    beds[(*key, "sampled")] = integrated
            return beds, vision.scene_view(image), size, capture, wall, stream

        a, scene_a, size, first, first_wall, source = take()
        time.sleep(0.35)
        b, scene_b, size2, second, wall, source2 = take()
        if source != source2:
            raise ValueError("Camera source changed during capture")
        if size != size2 or second <= first or wall <= first_wall:
            raise ValueError("Image dimensions or capture clock failed the frame pair check")
        # Both frames passed their own transfer deadline. The newest
        # observation bounds dispatch, including for a slow second read.
        identity = {k: camera.get(k) for k in
                    ("uid", "name", "rotation", "flip_horizontal", "flip_vertical")}
        target = cameras.snapshot_target(camera, origin).geturl()
        identity["snapshot"] = hashlib.sha256(target.encode()).hexdigest()
        if source:
            identity["stream"] = hashlib.sha256(source.encode()).hexdigest()
        identity.update(size=list(size))
        deadline = time.monotonic() + 2.0 - (time.time() - wall)
        return View(identity, (a, b), (scene_a, scene_b), deadline)
    except cameras.CameraOffline as exc:
        raise TemporaryCameraError(name + " — " + str(exc)) from exc
    except (OSError, IncompleteRead) as exc:
        # Transport exceptions may include private URLs.
        raise TemporaryCameraError("Could not read " + name + ". Check the camera and try again.") from exc
    except Exception as exc:
        reason = str(exc) if type(exc) in (ValueError, cameras.BufferedFrame) else type(exc).__name__
        raise ValueError(name + " — " + reason) from exc


class View(NamedTuple):
    identity: dict
    bed: tuple
    scene: tuple
    deadline: float


def select(entries, specs, origin):
    items = []
    for name, spec in sorted(specs.items()):
        matches = [e for e in entries if e["name"] == name and e.get("enabled")]
        if len(matches) != 1 or not matches[0].get("uid"):
            raise ValueError(name + " is missing, disabled, duplicated or has no snapshot")
        if not matches[0].get("snapshot_url"):
            # Only a registered go2rtc viewer can supply a missing still.
            cameras.snapshot_target(matches[0], origin)
        items.append((matches[0], spec))
    return items


def acquire(items, req, layouts, frames, identities):
    sampled = [{projection(layout[camera["name"]]) for j, layout in enumerate(layouts)
                if frames is not None and f"sampled{j}_{i}" in frames}
               for i, (camera, _) in enumerate(items)]
    start = time.monotonic()
    for attempt in range(2):
        since = time.time()
        time.sleep(.25)
        try:
            with ThreadPoolExecutor(max_workers=min(2, len(items))) as pool:
                jobs = [pool.submit(capture_view, item, req["origin"], since, req["action"], layouts, grids)
                        for item, grids in zip(items, sampled)]
                views, outage = [], None
                for job in jobs:
                    try:
                        views.append(job.result())
                    except TemporaryCameraError as exc:
                        if req["action"] != "inspect":
                            raise
                        views.append(None)
                        outage = exc
            if req["action"] in ("inspect", "calibrate"):
                if identities and (len(identities) != len(views) or any(
                        v and v.identity != old for v, old in zip(views, identities))):
                    raise ValueError("Camera configuration or plate calibration changed")
                # Complete pairs can veto this attempt even during an
                # outage. A partial set can never authorize dispatch.
                match(views, layouts, frames)
            if outage:
                raise outage
            return views
        except (TemporaryCameraError, vision.Disturbed) as error:
            # No mixing frames across attempts. Never retry a reference veto.
            retry = req["action"] == "inspect" or (
                req["action"] == "calibrate" and isinstance(error, vision.Disturbed))
            if attempt or not retry or time.monotonic()-start > 1.6:
                raise
            cameras.check_queue(req["socket"])


def read_reference(path, profile, expected):
    if not path.is_file():
        raise ValueError("No reference for this plate. Open setup and capture an empty bed")
    raw = path.read_bytes()
    if not expected or hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Calibration changed or predates visual setup. Capture a new reference")
    with np.load(io.BytesIO(raw), allow_pickle=False) as stored:
        info = json.loads(str(stored["metadata"]))
        if info["profile"] != profile:
            raise ValueError("Camera configuration or plate calibration changed")
        ids = info["views"]
        if info["format"] == 2 and info["positions"] == 1:
            # A single previous arrangement has an unambiguous camera map.
            layouts = [{v["name"]: v.pop("config") for v in ids}]
        elif info["format"] in (3, 4, 5):
            layouts = info["arrangements"]
        else:
            raise ValueError("Capture individual views for the saved positions in setup")
        if not layouts or not ids:
            raise ValueError("Incomplete calibration")
        sampled = {k[7:] for k in stored.files if k.startswith("sampled")}
        levels = {k[5:] for k in stored.files if k.startswith("level")}
        models = {k[8:] for k in stored.files if k.startswith("lighting")}
        keys = {f"{p}_{i}" for p in range(len(layouts)) for i in range(len(ids))}
        if (sampled != levels or not sampled <= models <= keys or
                (info["format"] == 5) != bool(sampled) or (info["format"] >= 4) != bool(models)):
            raise ValueError("Comparison model does not match the saved calibration format")
        if any("lighting"+name.removeprefix("noise") in stored.files
               for name in stored.files if name.startswith("noise")):
            raise ValueError("Conflicting comparison models in calibration")
        return ids, layouts, {key: stored[key] for key in stored.files if key != "metadata"}


def check_view(view, spec, key, frames):
    a, b = (beds[projection(spec)] for beds in view.bed)
    mask = vision.visible_mask(spec)
    # The approved archive selects the comparator for each position and
    # camera. Recapturing a different position must leave that choice intact.
    local = frames is None or "lighting"+key in frames
    if frames is None:
        noise = compare.calibration(a, b, mask)
    else:
        noise = frames.get(("lighting" if local else "noise")+key)
    if noise is not None:
        reference = None if frames is None else (frames["bed"+key], frames["scene"+key])
        sampled = None
        if frames is not None and "sampled"+key in frames:
            grid = (*projection(spec), "sampled")
            if not all(grid in beds for beds in view.bed):
                raise ValueError("Missing high resolution plate samples")
            observations = tuple(beds[grid] for beds in view.bed)
            sampled = frames["sampled"+key], observations, float(frames["level"+key])
        return compare.check(view, spec, (a, b), mask, float(noise), reference,
                             local=local, sampled=sampled)
    vision.quality(a, mask)
    vision.quality(b, mask)
    vision.live_pair(a, b, mask)
    if frames is not None:
        # A stable plate obstruction takes priority over a flicker in
        # another arrangement's wider view of the surrounding frame.
        ref = frames["bed"+key]
        if ref.shape != a.shape or ref.dtype != np.uint8:
            raise ValueError("Invalid calibration frame")
        for sample in (a, b):
            change = vision.changed(ref, sample, mask)
            if change:
                raise vision.Obscured(change)
    if vision.scene_changed(*view.scene, spec, view.identity["size"], pair=True):
        raise vision.Disturbed("Scene changed during capture")
    if frames is not None:
        for scene in view.scene:
            if vision.scene_changed(frames["scene"+key], scene, spec, view.identity["size"]):
                raise vision.Obscured("View differs from the saved inspection arrangement")
    return set()


def match(views, layouts, frames):
    # Test a whole layout on a single set of pairs. A different resting
    # position can change the outlines, relevant structures and blind cells.
    errors = []
    for position, layout in enumerate(layouts):
        disturbed = None
        lost, seen = set(), set()
        for i, view in enumerate(views):
            if view is None:
                continue
            name = view.identity["name"]
            try:
                clipped = check_view(view, layout[name], f"{position}_{i}", frames)
                lost.update(clipped)
                seen.update(visible_cells(layout[name]) - clipped)
            except vision.Disturbed as exc:
                # Check the remaining cameras. An unstable sample in one
                # cannot erase a stable veto in another.
                disturbed = vision.Disturbed(name + " — " + str(exc))
            except ValueError as exc:
                errors.append(type(exc)(name + " — " + str(exc)))
                break
        else:
            if not disturbed and lost - seen and all(views):
                errors.append(ValueError("Glare hides part of the plate. Include another view of that area"))
                continue
            if not disturbed:
                return
            errors.append(disturbed)
    # Only a layout with no stable veto can merit another set of pairs.
    # Keep the one-click obstruction action over a generic alternate error.
    for kind in (vision.Disturbed, vision.Obscured, vision.Unusable):
        for error in errors:
            if type(error) is kind:
                raise error
    raise errors[-1]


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
    items = select(entries, specs, req["origin"])
    editing = req.get("append") or req.get("position")
    identities, layouts, frames = None, [], {}
    if action == "inspect" or editing:
        reference = Path(req["data"])/("reference-" + profile + ".npz")
        identities, layouts, frames = read_reference(reference, profile, req.get("capture"))
        if req.get("position") != 1 and specs != layouts[0]:
            raise ValueError("Camera configuration or plate calibration changed")
    if action == "calibrate":
        target = validate_views(req.get("layout") or specs)
        if editing:
            original = layouts[0]
            if target.keys() != original.keys() or any(
                    target[n].get("clock", "auto") != original[n].get("clock", "auto") for n in original):
                raise ValueError("Keep the same cameras and timing, or recalibrate the whole plate")
        if req.get("position"):
            index = req["position"] - 1
            if not 0 <= index < len(layouts):
                raise ValueError("Unknown resting position")
            layouts[index] = target
        else:
            index = len(layouts)
            layouts.append(target)
        if specs != layouts[0]:
            raise ValueError("Calibration and plate settings disagree")
    candidates = [target] if action == "calibrate" else layouts
    views = acquire(items, req, candidates, frames if action == "inspect" else None, identities)
    if action == "preview":
        contact_sheet(views, staging/"preview.jpg")
        return {"message": "Open lnpb-preview.jpg in the config files and verify all four corners"}
    if any(len({v.identity[k] for v in views}) != len(views) for k in ("uid", "snapshot")):
        raise ValueError("Required cameras resolve to duplicate views")
    deadline = min(view.deadline for view in views)
    result = {"deadline": deadline}
    if action == "calibrate":
        for i, view in enumerate(views):
            spec = target[view.identity["name"]]
            pair = [beds[projection(spec)] for beds in view.bed]
            key = f"{index}_{i}"
            frames.pop("noise"+key, None)
            frames.pop("lighting"+key, None)
            frames.pop("sampled"+key, None)
            frames.pop("level"+key, None)
            noise = compare.calibration(*pair, vision.visible_mask(spec))
            if noise is not None:
                frames["lighting"+key] = noise
                grid = (*projection(spec), "sampled")
                if grid in view.bed[0]:
                    first, second = (beds[grid] for beds in view.bed)
                    delta = np.abs(first.astype(np.int16)-second).max(axis=2)
                    mask = vision.visible_mask(spec)
                    level = np.percentile(delta if mask is None else delta[mask], 95)
                    frames["level"+key] = min(noise, float(level))
                    frames["sampled"+key] = np.uint8((first.astype(np.uint16)+second)//2)
            for label, (a, b) in (("bed", pair), ("scene", view.scene)):
                frames[label+key] = np.uint8((a.astype(np.uint16)+b)//2)
        archive = staging/"reference.npz"
        # Older workers must reject the new model, even after a rollback.
        version = 4 if any(name.startswith("lighting") for name in frames) else 3
        if any(name.startswith("sampled") for name in frames):
            version = 5
        meta = {"format": version, "profile": profile, "views": [v.identity for v in views],
                "arrangements": layouts, "revision": secrets.token_hex(16)}
        np.savez(archive, metadata=json.dumps(meta), **frames)
        result.update(message="Empty-bed reference saved", positions=len(layouts), arrangements=layouts,
                      digest=hashlib.sha256(archive.read_bytes()).hexdigest())
    elif action == "completed":
        contact_sheet([v.bed[1] for v in views], staging/"completed.jpg")
        result["message"] = "Completed-print image saved"
    elif action == "inspect":
        result.update(message="All calibrated views match", digest=req["capture"],
                      covered=not any(blind_cells(layout) for layout in layouts))
    else:
        raise ValueError("Unknown inspection action")
    if select(registry(), specs, req["origin"]) != items:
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
        inconclusive = isinstance(exc, (vision.Unusable, vision.Disturbed))
        result = {"ok": False, "obstruction": not inconclusive, "message": str(exc)[:300]}
    except Exception as exc:
        message = str(exc) if type(exc) in (ValueError, TemporaryCameraError, FileNotFoundError) else type(exc).__name__
        result = {"ok": False, "message": message[:300]}
    result["release"] = RELEASE
    atomic_json(request.parent/"result.json", result)


if __name__ == "__main__":
    main()
