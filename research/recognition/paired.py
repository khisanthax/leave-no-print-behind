"""Screened counterfactuals on paired stills, no interface to admission."""

import json
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import extract, label, load, models, read, small
from meter import Meter
from retrieval import write
from surface import inspect, screen
from vision import binary, fit, measure, orb, patch_map, resize, segment


def features(im, mask, nets, meter):
    full = resize(mask, im.shape)
    with meter.sample("orb"):
        points = orb(im, full)
    with meter.sample("iso"):
        vec = nets[1].isolated(im, full)
    return points, vec


def compare(probes, bc, a, cs, bed, scene, nets, meter, truth):
    b, seed, patches = bc
    with meter.sample("zone"):
        decision, _, stats = inspect(small(a), [small(c) for c in cs], bed, scene, seed)
    left, vec = features(b, seed, nets, meter)
    points = []
    learned = []
    patch = []
    ious = []
    votes = []
    for c, (right, v, pp, mask, aa) in zip(cs, probes):
        with meter.sample("match"):
            cnt, T = fit(left, right)
            points.append(cnt)
            cosine = float(vec @ v) if vec is not None and v is not None else -1.0
            learned.append(cosine)
            affinity = patch_map(patches, seed, pp)
            delta = affinity - patch_map(patches, seed, aa)
            loc = resize(binary((affinity > 0.57) & (delta > 0.045)), bed.shape) & mask
            patch.append(int(loc.sum()))
            pred = np.zeros_like(bed)
            if T is not None:
                h, w = c.shape[:2]
                pred = resize(
                    cv.warpAffine(
                        resize(seed, b.shape), T, (w, h), flags=cv.INTER_NEAREST
                    ),
                    bed.shape,
                )
            q = measure(pred, truth)
            if q and len(points) == 1:
                ious.append(q["iou"])
            votes.append(int((pred & mask).sum()))
    good = stats and stats["drift"] <= 0.025
    hits = dict(
        orb=min(points) >= 5 and min(votes) >= 32,
        dino=min(learned) > 0.72,
        patch=min(patch) >= 40,
    )
    hits["combined"] = hits["orb"] or (hits["dino"] and hits["patch"])
    outcome = {
        m: "P" if hit and good else ("E" if not hit and decision == "E" else "U")
        for m, hit in hits.items()
    }
    outcome["recognition"] = outcome["combined"]
    outcome["combined"] = "P" if decision == "P" else outcome["combined"]
    return outcome, dict(
        orb_sites=min(points),
        transformed=min(votes),
        similarity=min(learned),
        patch_pixels=min(patch),
        c1_orb_alignment=min(ious) if ious else None,
        surface_positive=int(decision == "P"),
        zone=decision,
    )


def run(rows, nets, meter, out):
    ann = read("paired-review.json")
    byhash = {r["frames"][2]: ann[r["id"] + "B"] for r in rows if r["id"] + "B" in ann}
    canonical = {r["frames"][2]: r["id"] for r in rows if r["id"] + "B" in ann}
    cache = {}
    results = []
    all_stats = {}
    quality = []
    for r in rows:
        k = r["id"]
        d = Path("paired") / k

        def get(n):
            return load(d / (n + ".png"))

        a = cv.addWeighted(get("a"), 0.5, get("a2"), 0.5, 0)
        b = get("b")
        t = get("sheet")
        cs = [get("c"), get("c2")]
        if b.shape != t.shape or any(c.shape != a.shape for c in [*cs, b]):
            raise ValueError("view size")
        bed, scene = [
            resize(binary(get(n)[:, :, 0] > 0), (350, 600)) for n in ("bed", "scene")
        ]
        truth = label(ann.get(k + "C", []), bed.shape)
        gt = label(byhash[r["frames"][2]], bed.shape)
        with meter.sample("reference"):
            decision, resid, stats = inspect(small(a), list(map(small, cs)), bed, scene)
        all_stats[k] = stats

        def record(method, raw, **kw):
            results.append(
                dict(
                    id=k,
                    method=method,
                    truth=r["truth"],
                    group=r["group"],
                    base=r["base"],
                    raw=raw,
                    screen=screen(r, raw),
                    **kw,
                )
            )

        original = {"match": "E", "localized": "P"}.get(r["base"], "U")
        record("baseline", original)
        record("reference", decision)
        record(
            "challenge", decision if original == "P" and decision == "E" else original
        )
        probes = []
        avec = nets[1].encode(a)[1]
        for c in cs:
            with meter.sample("current"):
                mask = segment(small(a), small(c), bed=bed, scene=scene)[0]
                current, v = features(c, mask, nets, meter)
                pp = nets[1].encode(c)[1]
                probes.append((current, v, pp, mask, avec))
        archive = dict(cmask=probes[0][3], residual=resid, ctruth=truth)
        key = tuple(r["frames"][:3])
        if key not in cache:
            values = {}
            for fmt, im in [("native", b), ("sheet", t)]:
                prior = binary(get("old")[:, :, 0] > 0)
                m, p = extract(a, im, prior, gt, nets, meter, bed=bed, scene=scene)
                if fmt == "sheet":
                    del m["previous"]  # prior saved at native resolution only
                values[fmt] = m, p
                for mask, z in m.items():
                    if mask != "manual":
                        quality.append(
                            dict(
                                id=canonical[r["frames"][2]],
                                format=fmt,
                                mask=mask,
                                **measure(z, gt),
                            )
                        )
            cache[key] = values
        for fmt, im in [("native", b), ("sheet", t)]:
            masks, p = cache[key][fmt]
            for name, seed in masks.items():
                if fmt == "native":
                    archive[name] = seed
                if fmt == "sheet" and name in ("manual", "local", "mobile"):
                    archive["sheet_" + name] = seed
                with meter.sample("compare"):
                    outcome, details = compare(
                        probes, (im, seed, p), a, cs, bed, scene, nets, meter, truth
                    )
                for method, v in outcome.items():
                    record(fmt + "_" + name + "_" + method, v, **details)
        np.savez_compressed(out / (k + ".npz"), **archive)
        print(k, decision, flush=True)
    write(out / "decisions.csv", results)
    write(out / "quality.csv", quality)
    (out / "stats.json").write_text(json.dumps(all_stats))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True)
    with Meter(out.name) as meter:
        run(read("paired.json"), models(meter, True), meter, out)
