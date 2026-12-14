"""Offline analysis. Run in a disposable copy of the local study folder."""

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from meter import Meter
from networks import Dino, Mobile
from prepare import check_image
from vision import (
    binary,
    cleaned,
    grabcut,
    kernel,
    projection,
    resize,
    sam,
    segment,
)


def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def label(polys, shape):
    z = np.zeros(shape[:2], np.uint8)
    for p in polys:
        pts = np.array(p)
        if (
            pts.ndim != 2
            or pts.shape[1] != 2
            or len(pts) < 3
            or not np.isfinite(pts).all()
        ):
            raise ValueError("invalid polygon")
        cv.fillPoly(
            z, [np.rint(pts * [shape[1] / 600, shape[0] / 350]).astype("int32")], 1
        )
    return z


def small(im):
    return cv.resize(im, (600, 350), interpolation=cv.INTER_AREA)


def load(p):
    x = cv.imread(str(p))
    if x is None:
        raise FileNotFoundError(p)
    return x


def extract(
    a, im, prior, truth, nets, meter, mid=None, bed=None, scene=None, projected=None
):
    """Isolate assisted methods. No use of reviewed labels in automatic arms."""
    samnet, dino = nets
    short = small(im)
    z = (350, 600)
    with meter.sample("local"):
        local, raw = segment(small(a), short, bed=bed, scene=scene)
    m = dict(previous=resize(prior, z), local=local)
    if mid is not None:
        with meter.sample("progress"):
            m["progress"] = segment(small(a), short, small(mid))[0]
    seed = m.get("progress", local)
    if projected is not None:
        with meter.sample("polygon"):
            m["polygon"] = projected
            m["guided"] = raw & projected
    with meter.sample("grab"):
        m["grab"] = grabcut(short, seed)
    with meter.sample("encoder"):
        emb = samnet.embed(im)
    with meter.sample("auto_decode"):
        m["mobile"] = sam(samnet, emb, seed)
    with meter.sample("patches"):
        _, p = dino.encode(im)
        _, q = dino.encode(a)
        delta = 1 - (p * q).sum(2)
        new = binary(delta > max(0.21, float(np.percentile(delta, 75))))
        changed = resize(new, z)
        m["patch"] = changed
        m["hybrid"] = cleaned(
            (seed & changed) | (m["mobile"] & cv.dilate(seed, kernel(7))), 30
        )
    if truth.any():
        m["manual"] = truth
        with meter.sample("box_grab"):
            m["box_grab"] = grabcut(short, truth, True)
        with meter.sample("box_mobile"):
            m["box_mobile"] = sam(samnet, emb, truth, True)
    return m, p


def archive(jobs, nets, meter, output):
    plane = read("plane.json")
    finals = read("blind-review.json")
    if any(r["id"].startswith("V") for r in jobs):
        finals.update(read("blind-val.json"))
    probes = read("probe-review.json")
    if any(r["id"].startswith("H") for r in jobs):
        probes.update(read("check-q.json"))
        finals.update(read("check-f.json"))
    for row in jobs:
        k = row["id"]
        if row["indices"] != sorted(set(row["indices"])) or len(row["indices"]) != 4:
            raise ValueError("order or duplicate")
        a, mid, probe, last = [load(Path(k, f"{n}.png")) for n in row["indices"]]
        if any(
            np.array_equal(x, y)
            for i, x in enumerate([a, mid, probe, last])
            for y in [a, mid, probe, last][:i]
        ):
            raise ValueError("identical frames")
        for image in (a, mid, probe, last):
            check_image(image)
        for suffix, im, prior, annotations in [
            ("q", probe, "priorq", probes),
            ("f", last, "prior", finals),
        ]:
            previous = binary(load(Path(k, prior + ".png"))[:, :, 0] > 0)
            truth = label(annotations.get(k, []), (350, 600))
            projected = projection(
                row["polygons"], row["height"], plane.get(row["view"]), (350, 600)
            )
            m, patches = extract(
                a, im, previous, truth, nets, meter, mid=mid, projected=projected
            )
            features = {}
            for name, mask in m.items():
                native = resize(mask, im.shape)
                with meter.sample("isolated"):
                    feature = nets[1].isolated(im, native)
                if feature is not None:
                    features["vec_" + name] = feature
            with meter.sample("full"):
                features["vec_full"] = nets[1].encode(im)[0]
            np.savez_compressed(
                output / (k + suffix + ".npz"), patches=patches, **m, **features
            )
        print(k, flush=True)


def readmask(path):
    return binary(load(path)[:, :, 0] > 0)


def models(meter, gpu):
    cv.setNumThreads(1)
    with meter.sample("load_mobile"):
        m = Mobile(".", gpu)
    with meter.sample("load_dino"):
        d = Dino(".", gpu)
    return m, d


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output")
    parser.add_argument("--cpu", action="store_true")
    parser.add_argument("--split", choices=["R", "V", "H", "all"], default="all")
    args = parser.parse_args()
    out = Path(args.output)
    out.mkdir(exist_ok=True)
    with Meter(args.output) as meter:
        nets = models(meter, not args.cpu)
        archive(
            [
                r
                for r in read("job-index.json")
                if args.split == "all" or r["id"].startswith(args.split)
            ],
            nets,
            meter,
            out,
        )
