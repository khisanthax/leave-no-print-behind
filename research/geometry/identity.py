"""Closed-set retrieval and negative controls on local study copies."""

from pathlib import Path

import cv2 as cv
import numpy as np
from meter import Meter
from vision import resize

from guidance import associate, descriptors, tile
from matrix import write
from projector import SHAPE, iou, polygon_mask
from replay import geo, models, photos, pred, read


def descriptor(net, im):
    if im is None:
        return None
    return net.encode(im)[0] if hasattr(net, "encode") else net(im)


def score(a, b):
    if a is None or b is None:
        return -1.0
    return float(a @ b)


def evaluate(keys, rows, kind, label, x, ranking, loc=None):
    best = max(ranking)
    unknown = ranking.count(best) > 1 or best <= (0 if kind in ["orb", "sift"] else -1)
    i = keys.index(x)
    right = not unknown and ranking[i] == best
    rows.append(
        dict(
            id=x,
            method=kind,
            mask=label,
            n=len(keys),
            top=int(right),
            abstain=int(unknown),
            own=ranking[i],
            other=max(ranking[:i] + ranking[i + 1 :]),
            iou=(loc if right else 0) if loc is not None else None,
        )
    )


def labeled_jobs(jobs, gt):
    keys = [k for k in jobs if gt[k].any()]
    if len(keys) < 2:
        raise ValueError("retrieval needs at least two labeled jobs")
    return keys


def run():
    plan = read("plan.json")
    jobs = {x["id"]: x for x in plan["jobs"]}
    gt = {k: polygon_mask(v) for k, v in read("annotations.json").items()}
    keys = labeled_jobs(jobs, gt)
    rows = []
    with Meter("retrieval") as meter:
        _, nets, clip = models(plan)
        engines = {"clip": clip, "dino": nets[1]}
        for mode in [
            "full",
            "unguided",
            "bbox",
            "geometry",
            "refined",
            "background",
            "mask_only",
        ]:
            data = {}
            for k in keys:
                _, _, q, c = photos(jobs[k])
                for suffix, image in [("q", q), ("f", c)]:
                    z = geo(k, "q" if suffix == "q" else "")
                    d = pred(k, suffix)
                    mask = dict(
                        full=np.ones(SHAPE, "uint8"),
                        unguided=d["sam"],
                        bbox=z["box"],
                        geometry=z["margin"],
                        refined=d["fused"],
                        background=np.uint8(np.indices(SHAPE)[0] < 80),
                        mask_only=z["margin"],
                    )[mode]
                    if mode == "mask_only":
                        image = np.full_like(image, 222)
                    feat = {}
                    for kind in ["orb", "sift"]:
                        with meter.sample(kind + "-" + mode):
                            feat[kind] = descriptors(image, mask, kind)
                    cut = tile(image, resize(mask, image.shape))
                    for kind, net in engines.items():
                        with meter.sample(kind + "-" + mode):
                            feat[kind] = descriptor(net, cut)
                    data[k + suffix] = feat, mask, image.shape[:2]
            for x in keys:
                a, m, shape = data[x + "q"]
                for kind in ("orb", "sift", "clip", "dino"):
                    ranking = []
                    loc = None
                    for y in keys:
                        b, _, dst = data[y + "f"]
                        if kind in engines:
                            ranking.append(score(a[kind], b[kind]))
                        else:
                            with meter.sample(kind + "-fit"):
                                n, t = associate(a[kind], b[kind], kind)
                            ranking.append(n)
                            if y == x:
                                where = (
                                    resize(
                                        cv.warpAffine(
                                            resize(m, shape),
                                            t,
                                            dst[::-1],
                                            flags=cv.INTER_NEAREST,
                                        ),
                                        SHAPE,
                                    )
                                    if t is not None
                                    else np.zeros_like(m)
                                )
                                loc = iou(where, gt[y])
                    evaluate(keys, rows, kind, mode, x, ranking, loc)
        # Same gallery of independent automatic image crops for both geometry and thumbnail queries.
        rendered = {}
        for k in keys:
            im0 = photos(jobs[k])[-1]
            z = geo(k)
            mask = pred(k)["sam"]
            gray = np.full((*SHAPE, 3), 222, np.uint8)
            thumb = cv.imread(str(Path(k, "thumb.png")), -1)
            crops = {
                "photo": tile(im0, resize(mask, im0.shape)),
                "original_thumb": tile(thumb[:, :, :3], np.uint8(thumb[:, :, 3] > 70)),
                "thumb_shape": tile(gray, z["thumbnail"]),
                "projected": tile(gray, z["solid"]),
            }
            for name, crop in crops.items():
                for kind, net in engines.items():
                    with meter.sample(kind + "-shape"):
                        rendered[k, name, kind] = descriptor(net, crop)
        for x in keys:
            for kind in engines:
                for name in ["original_thumb", "thumb_shape", "projected"]:
                    ranking = [
                        score(rendered[x, name, kind], rendered[y, "photo", kind])
                        for y in keys
                    ]
                    evaluate(keys, rows, kind, name, x, ranking)
    write("identity-results.csv", rows)


if __name__ == "__main__":
    run()
