"""Reproduce the completion-photo study on synthetic inputs, without a printer.

python -m tests.completion_trials --seed 31
python -m tests.completion_trials --cost baseline
python -m tests.completion_trials --cost both
python -m tests.completion_trials --cost paired
"""

import argparse
import contextlib
import csv
import io
import sys
import time
from collections import Counter

import numpy as np
from PIL import Image

from lnpb import vision, worker
from . import completion as abc
from .illumination import Camera, PARTS, SIZE, U, V, calibrate, coverage


CASES = ("steady", "day", "warm", "partial", "glint", "sharp", "reflection",
         "outside", "occlusion", "moved", "replaced", "faint",
         "two_lights", "shared", "early_removal")
FINISH = ("black", "bright", "color", "translucent", "matched", "clear")


def picture(camera, raw, seed):
    rng = camera.rng(6001, seed)
    values = raw + rng.normal(0, camera.sensor, raw.shape)
    buffer = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(np.rint(values), 0, 255))).save(
        buffer, format="JPEG", quality=camera.quality)
    buffer.seek(0)
    with Image.open(buffer) as image:
        return image.convert("RGB")


def view(camera, raw, seed):
    p = worker.projection(camera.spec)
    shots = [picture(camera, raw, seed+i) for i in (0, 1)]
    beds = tuple({p: vision.crop_bed(image, *p)} for image in shots)
    scenes = tuple(vision.scene_view(image) for image in shots)
    return worker.View(dict(name=camera.name, size=SIZE), beds, scenes, 0)


def setup(index, seed):
    camera = Camera(index, seed)
    with contextlib.redirect_stdout(io.StringIO()):
        frames = calibrate(camera)
    if frames is None:
        raise ValueError("Calibration failed. Report this angle separately.")
    binding = abc.Binding("previous", "plate", "calibration", "park", (camera.name,), (SIZE,))
    return camera, frames, binding


def render(camera, case, shape="", slot=0, *, before=False):
    """No object mask or ground truth is given to the matcher."""
    light = case if not before and case in ("day", "warm", "partial", "glint") else "repeat"
    if case == "two_lights":
        light = "warm" if before else "day"
    if before and case == "early_removal":
        shape = ""
    empty = camera.render("repeat", "outside" if case == "outside" and not before else "", "", 0)
    scene = empty
    if shape:
        placement = slot + 2
        material = FINISH[(slot + CASES.index(case) + camera.seed) % len(FINISH)]
        if case == "moved" and not before:
            placement += 29
        if case == "replaced" and before:
            shape = PARTS[(slot+2) % len(PARTS)]
            placement += 43
        if case == "faint":
            silhouette = coverage(camera.silhouette(shape, placement))
            scene = empty + (5*silhouette)[..., None]
        else:
            scene = camera.place(empty.copy(), shape, material, placement)
        if case == "occlusion" and not before:
            # Retain one side of the footprint and silhouette. This is a
            # visibility stress test, not a measured hardware occlusion.
            visible = coverage(camera.silhouette(shape, placement)) > 0
            columns = np.where(visible)[1]
            scene[:, :int(np.median(columns))] = empty[:, :int(np.median(columns))]
    scene = scene * camera.illumination(light)
    if case == "shared":
        # Unrelated light pattern appears after A and persists in B and C.
        # A repeated outline alone cannot distinguish this from a part.
        scene = scene * (1 - .15*((U > .23) & (U < .68) & (V > .51)))[..., None]
    if case == "sharp" and not before:
        scene = scene * (1 - .23*(U+.43*V > .71))[..., None]
    if case == "reflection" and not before:
        scene = scene + 38*np.exp(-((U-.42+.21*V)/.017)**2 - ((V-.58)/.15)**2)[..., None]
    return scene


def run(seed, output=None):
    rows = []
    for camera_index in (3, 2):
        cam, frames, binding = setup(camera_index, seed)
        for j, case in enumerate(CASES):
            offset = 200*j
            empty = view(cam, render(cam, case), offset)
            for i, shape in enumerate(PARTS):
                b = picture(cam, render(cam, case, shape, i, before=True), offset+10+i)
                photo = abc.simulate(binding, [b])
                item = view(cam, render(cam, case, shape, i), offset+40+2*i)
                results = []
                for current in (empty, item):
                    # The ABC wrapper calls the unchanged comparator first,
                    # once, on the same decoded C and calibrated A.
                    results.append(abc.compare(current, cam.spec, frames, fresh=True,
                                               expected=binding, photo=photo))
                rows.append((cam.name, case, shape, *results))
    if output:
        writer = csv.writer(output)
        writer.writerow(["camera", "case", "shape", "empty_AC", "empty_B", "empty_ABC",
                         "occupied_AC", "occupied_B", "occupied_ABC"])
        for camera, case, shape, empty, occupied in rows:
            writer.writerow([camera, case, shape, *empty, *occupied])
    return rows


def score(rows):
    def outcome(control, detected):
        if detected == "match":
            return "miss"
        if control == "match" and detected in ("localized", "supported"):
            return "detected"
        return "inconclusive"

    for camera in sorted({r[0] for r in rows}):
        group = [row for row in rows if row[0] == camera]
        print(camera)
        # Multiple B images use one identical current empty control.
        print("unique controls", dict(Counter(v.baseline for _, _, s, v, _ in group if s == PARTS[0])))
        print("empty given B", dict(Counter((e.baseline, e.evidence) for _, _, _, e, _ in group)))
        for shape in PARTS:
            trials = [(c, o) for _, _, s, c, o in group if s == shape]
            print(shape, "AC", dict(Counter(outcome(c.baseline, o.baseline) for c, o in trials)),
                  "ABC", dict(Counter(outcome(c.augmented, o.augmented) for c, o in trials)))
        for case in CASES:
            subset = [o for _, label, _, _, o in group if label == case]
            print(case, dict(Counter((o.baseline, o.evidence) for o in subset)))
        for kind, i in (("empty", 3), ("occupied", 4)):
            # Counterfactual count only. Never turn a veto into clearance.
            print("returned over localized", kind,
                  sum(row[i].baseline == "localized" and row[i].evidence == "returned" for row in group))


def sweep(seed):
    """Vary only a persistent step in illumination, including a missing part.

    The same pixels outside a faint part change in B and C. Comparing B with
    and without the part helps expose support for a light pattern alone.
    """
    for index in (3, 2):
        camera, frames, binding = setup(index, seed)
        clean = render(camera, "steady")
        part = render(camera, "faint", "post", 1)
        band = ((U > .33) & (U < .62) & (V > .44) & (V < .68))[..., None]
        for step in (0, 4, 6, 8, 10, 12, 16, 24):
            empty = view(camera, clean - step*band, 4010)
            occupied = view(camera, part - step*band, 4020)
            for label, source in (("with post", part), ("without post", clean)):
                previous = picture(camera, source - step*band, 4000)
                photo = abc.simulate(binding, [previous])
                results = [abc.compare(current, camera.spec, frames, fresh=True,
                                       expected=binding, photo=photo)
                           for current in (empty, occupied)]
                print(camera.name, step, label, *results[0], *results[1])


def paired_cost(camera, frames, ident, photo, scenes, repeats):
    # Time the original check inside each wrapper call. This removes the
    # need to infer small overheads by subtracting independent runs.
    import tracemalloc
    from unittest.mock import patch

    original = abc.baseline
    elapsed = []
    results = []

    def clock():
        return np.array((time.perf_counter(), time.process_time()))

    def timed(*args, **kwargs):
        start = clock()
        decision = original(*args, **kwargs)
        elapsed.append(clock()-start)
        return decision

    def call(scene):
        return abc.compare(scene, camera.spec, frames, fresh=True, expected=ident, photo=photo)

    with patch.object(abc, "baseline", timed):
        totals = []
        for _ in range(repeats):
            for scene in scenes:
                start = clock()
                result = call(scene)
                totals.append(clock()-start)
                results.append(result)
    print("paired", dict(Counter(results)), "B bytes", len(photo.jpeg))
    for label, runs in (("A/C", elapsed), ("B only", np.subtract(totals, elapsed)), ("ABC", totals)):
        print(label, "wall & CPU ms, p50/p95", np.round(np.percentile(runs, (50, 95), axis=0)*1000, 2))

    # Isolate B allocations after A/C has returned. Replay the actual A/C
    # decision for each scene and check that all votes are unchanged.
    with patch.object(abc, "baseline", lambda *args, **kwargs: saved.baseline):
        tracemalloc.start()
        for scene, saved in zip(scenes, results):
            if call(scene) != saved:
                raise AssertionError("Replay changed")
        peak = tracemalloc.get_traced_memory()[1]
        tracemalloc.stop()
    print("B only traced KiB", round(peak/1024))


def cost(mode, seed, repeats=5):
    # Run modes in separate Linux processes with identical inputs. Report
    # both process high-water memory and incremental traced allocations.
    import resource
    import tracemalloc

    camera, frames, ident = setup(3, seed)
    photo = abc.simulate(ident, [picture(camera, render(camera, "steady", "panel", 1), 910)])
    scenes = [view(camera, render(camera, case, shape, 1), 1000+2*i)
              for i, (case, shape) in enumerate((("steady", ""), ("day", "panel"),
                                                  ("warm", ""), ("glint", "panel")))]
    if mode == "paired":
        return paired_cost(camera, frames, ident, photo, scenes, repeats)
    counts = Counter()

    def call(scene):
        if mode == "baseline":
            return abc.baseline(scene, camera.spec, frames, fresh=True)
        return abc.compare(scene, camera.spec, frames, fresh=True,
                           expected=ident, photo=photo).baseline

    times = []
    for _ in range(repeats):
        for scene in scenes:
            start, cpu = time.perf_counter(), time.process_time()
            counts[call(scene)] += 1
            times.append((time.perf_counter()-start, time.process_time()-cpu))
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    tracemalloc.start()
    for scene in scenes:
        call(scene)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    print(mode, "AC results", dict(counts), "B bytes", len(photo.jpeg))
    print("wall & CPU ms, p50/p95", np.round(np.percentile(times, (50, 95), axis=0)*1000, 2))
    print("peak process KiB", rss, "traced KiB", round(peak/1024))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", type=int, default=31)
    parser.add_argument("--csv", action="store_true", help="send paired results to stdout")
    parser.add_argument("--sweep", action="store_true", help="probe persistent shadows")
    parser.add_argument("--cost", choices=("baseline", "both", "paired"))
    args = parser.parse_args()
    if args.cost:
        cost(args.cost, args.seed)
    elif args.sweep:
        sweep(args.seed)
    elif args.csv:
        run(args.seed, sys.stdout)
    else:
        score(run(args.seed))
