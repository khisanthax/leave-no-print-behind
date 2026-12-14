"""Process a trusted private research directory. No network or printer commands."""

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np
from meter import Meter
from networks import Dino, Mobile

from control_regions import soft_prior
from deposition import describe, parse
from guidance import (
    LocalClip,
    contour_score,
    edge_score,
    proposals,
)
from matrix import write
from projector import fit, points, polygon_mask, similarity, view_signature
from reference_trials import screening, target, test_refs
from render_paths import projection_errors, render, thumbnail

cv.setNumThreads(1)


def read(file):
    return json.loads(Path(file).read_text(encoding="utf8"))


def image(file):
    x = cv.imread(str(file))
    if x is None:
        raise ValueError("unreadable photo")
    return x


def trusted(record):
    path = Path(record["file"])
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != record["sha256"]:
            raise ValueError("input changed")
    return path


def prepare(row):
    m, a, photos = parse(trusted(row["toolpath"]))
    if not m["side"] or not photos:
        raise ValueError("missing plate or thumbnail")
    images = [cv.imdecode(np.frombuffer(x, "uint8"), -1) for x in photos]
    thumb = max(
        (b for b in images if b is not None and b.ndim == 3 and b.shape[-1] == 4),
        key=lambda x: x.size,
    )
    return m, a, thumb


def models(config):
    d = Path(config["models"])
    v = (
        cv.ml.RTrees_load(str(d / "trial/forest.xml")),
        list(dict(np.load(d / "trial/bank.npz")).values()),
    )
    return (
        v,
        (Mobile(d, config["gpu"]), Dino(d, config["gpu"])),
        LocalClip(config["clip"]),
    )


def photos(row):
    return [image(trusted(r)) for r in row["photos"]]


def calibration(plan):
    poses = {}
    library = []
    for name, spec in plan["poses"].items():
        pairs = []
        for row in spec["examples"]:
            m, a, _ = prepare(row)
            pairs.append(
                (points(a, m["side"], m["zmax"]), polygon_mask(row["outline"]))
            )
            if spec["route"]:
                library.append((name, view_signature(image(trusted(row["frame"])))))
        poses[name] = fit(pairs, moving=spec["coupling"]).tolist()
    return poses, library


def choose(photo, library):
    sig = view_signature(photo)
    return max(((k, similarity(sig, f)) for k, f in library), key=lambda r: r[1])


def process(plan):
    poses, library = calibration(plan)
    Path("poses.json").write_text(json.dumps(poses))
    model, nets, _ = models(plan)
    log = []
    with Meter("guidance") as meter:
        for row in plan["jobs"]:
            key = row["id"]
            m, a, thumb = prepare(row)
            folder = Path(key)
            folder.mkdir(exist_ok=True)
            cv.imwrite(str(folder / "thumb.png"), thumb)
            (folder / "measurements.json").write_text(json.dumps(describe(a)))
            early, mid, query, last = photos(row)

            def stage(frame, suffix, ratio):
                if not 0 < ratio <= 1:
                    raise ValueError("height fraction")
                name, sites = (
                    (row["pose"], None) if row.get("pose") else choose(frame, library)
                )
                # Zero sites is a diagnostic projection only. Never qualify by best effort.
                p = poses[name]
                projection = render(a, m, p, ratio)
                projection["thumbnail"] = thumbnail(thumb, projection["box"])
                if suffix == "":
                    projection["nomotion"] = render(a, m, p[:7] + [0, p[-1]])["solid"]
                    projection["linear"] = render(a, m, p[:-1] + [0])["solid"]
                np.savez_compressed(
                    folder / ("projection" + suffix + ".npz"), **projection
                )
                log.append(dict(id=key + suffix, pose=name, sites=sites, stage=ratio))
                return projection

            midshape = stage(mid, "mid", row["fractions"][0])["solid"]
            for suffix, frame, ratio in [
                ("q", query, row["fractions"][1]),
                ("", last, 1.0),
            ]:
                z = stage(frame, suffix, ratio)
                x = proposals((early, mid, frame), z, midshape, model, nets, meter)
                x["soft"] = soft_prior(x["sam"], z["solid"], x["sam_objects"])
                np.savez_compressed("pred-" + key + (suffix or "f") + ".npz", **x)
    write("routing.csv", log)


def geo(k, suffix=""):
    return dict(np.load(Path(k, "projection" + suffix + ".npz")))


def pred(k, suffix="f"):
    return dict(np.load("pred-" + k + suffix + ".npz"))


def evaluate(plan, annotations):
    rows = []
    shape = []
    for job in plan["jobs"]:
        k = job["id"]
        t = polygon_mask(annotations[k])
        if not t.any():
            continue
        z = geo(k)
        m = pred(k)
        last = photos(job)[-1]
        for name, mask in (z | m).items():
            if name == "objects":
                continue
            rows.append(dict(id=k, method=name, **projection_errors(mask, t)))
        for name in ["box", "polygon", "solid", "thumbnail", "slabs"]:
            shape.append(
                dict(
                    id=k,
                    method=name,
                    contour=contour_score(z[name], m["sam"]),
                    edge=edge_score(z[name], last),
                )
            )
    write("shape.csv", rows)
    write("comparisons.csv", shape)


def eligible(record):
    return record.get("verified") is True and record.get("chronological") is True


def stills(plan):
    rows = []
    for r in plan["stills"]:
        if not eligible(r):
            continue
        images = dict(np.load(trusted(r["images"])))
        votes, _, _ = test_refs(r, images, np.load(trusted(r["references"])))
        if r.get("job"):
            z = geo(r["job"])
            a = np.uint8(images["a"].mean(0))
            masks = {
                name: z[name]
                for name in ["box", "polygon", "slabs", "solid", "margin", "thumbnail"]
            }
            if r.get("growth"):
                masks["growth"] = pred(r["job"])["growth_geo"]
            for name, mask in masks.items():
                decision, _, _ = target(
                    a, images["b"], images["c"], mask, images["bed"], images["scene"]
                )
                votes["target_" + name] = screening(r, decision)
                votes["with_whole_" + name] = (
                    "P" if votes["baseline"] == "P" else screening(r, decision)
                )
        for method, value in votes.items():
            rows.append(dict(id=r["id"], truth=r["truth"], method=method, result=value))
    write("still-results.csv", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["process", "evaluate", "stills"])
    args = parser.parse_args()
    plan = read("plan.json")
    if args.action == "process":
        process(plan)
    elif args.action == "evaluate":
        evaluate(plan, read("annotations.json"))
    else:
        stills(plan)
