"""Same-camera, same-partition, closed-set cross-stage retrieval. No printing decisions."""

import csv
import sys
from collections import defaultdict
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import load, read, small
from meter import Meter
from vision import binary, fit, measure, orb, patch_map, resize


def write(name, rows):
    with open(name, "w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, sorted(set().union(*(row.keys() for row in rows))))
        w.writeheader()
        w.writerows(rows)


def read_item(r, probe, path):
    k = r["id"]
    name = k + ("q" if probe else "f")
    img = load(Path(k, str(r["indices"][-2 if probe else -1]) + ".png"))
    with np.load(path / (name + ".npz"), allow_pickle=False) as z:
        d = dict(z)
    return dict(id=k, img=img, x=d)


def assess(jobs, path, meter, select):
    seg = []
    scores = []
    pairs = []
    align = []
    for part in ["R", "V", "H"]:
        if part not in select:
            continue
        for view in ["X", "Y"]:
            group = [r for r in jobs if r["id"][0] == part and r["view"] == view]
            for r in group:
                for u in "qf":
                    if not (path / (r["id"] + u + ".npz")).exists():
                        raise FileNotFoundError(r["id"] + u)
            if not group:
                continue
            probes = [read_item(r, True, path) for r in group]
            gallery = [read_item(r, False, path) for r in group]
            for i, d in enumerate(probes + gallery):
                if "manual" not in d["x"]:
                    continue
                for key, m in d["x"].items():
                    if m.ndim != 2 or key == "manual":
                        continue
                    seg.append(
                        dict(
                            id=d["id"],
                            split=part,
                            stage="probe" if i < len(group) else "final",
                            method=key,
                            **measure(m, d["x"]["manual"]),
                        )
                    )
            common = [
                i
                for i in range(len(group))
                if "manual" in probes[i]["x"] and "manual" in gallery[i]["x"]
            ]
            print(part, view, "total", len(group), "dual annotations", len(common))
            if len(common) < 2:
                continue
            for key in (
                "previous",
                "local",
                "progress",
                "grab",
                "mobile",
                "hybrid",
                "manual",
                "box_mobile",
                "box_grab",
                "patch",
                "guided",
                "polygon",
                "full",
                "forest",
                "neighbors",
                "ensemble",
                "refined",
                "prompt",
            ):
                if key == "prompt" and part != "H":
                    continue
                if part == "R" and key in (
                    "forest",
                    "neighbors",
                    "ensemble",
                    "refined",
                ):
                    continue  # different fitted folds
                ids = [
                    i
                    for i in common
                    if key == "full"
                    or (key in probes[i]["x"] and key in gallery[i]["x"])
                ]
                if len(ids) < 2:
                    continue
                for d in [probes[i] for i in ids] + [gallery[i] for i in ids]:
                    mask = (
                        np.ones((350, 600), "uint8") if key == "full" else d["x"][key]
                    )
                    native = resize(mask, d["img"].shape)
                    with meter.sample("orb_native"):
                        d["orb"] = orb(d["img"], native)
                    with meter.sample("orb_small"):
                        d["small"] = orb(small(d["img"]), mask)
                for i in ids:
                    a = probes[i]
                    vals = defaultdict(list)
                    loc = {}
                    for j in ids:
                        b = gallery[j]
                        with meter.sample("orb_fit"):
                            cnt, T = fit(a["orb"], b["orb"])
                            tiny, _ = fit(a["small"], b["small"])
                        u = a["x"].get("vec_" + key)
                        v = b["x"].get("vec_" + key)
                        cos = float(u @ v) if u is not None and v is not None else -1.0
                        cur = {
                            "orb": cnt,
                            "small_orb": tiny,
                            "dino": cos,
                            "vote": cos + min(cnt, 20) / 60 if cos > -1 else -1,
                        }
                        for t, s in cur.items():
                            vals[t].append(s)
                        pairs.append(
                            dict(
                                split=part,
                                query=a["id"],
                                candidate=b["id"],
                                mask=key,
                                **cur,
                            )
                        )
                        if i == j:
                            h, w = b["img"].shape[:2]
                            if key == "full":
                                q = np.ones((350, 600), "uint8")
                            else:
                                q = a["x"][key]
                            obj = b["x"]["manual"]
                            with meter.sample("patch_search"):
                                heat = patch_map(
                                    a["x"]["patches"], q, b["x"]["patches"]
                                )
                                pick = resize(
                                    binary(heat >= max(0.47, float(heat.max()) - 0.11)),
                                    obj.shape,
                                )
                            follow = np.zeros_like(obj)
                            if T is not None:
                                follow = resize(
                                    cv.warpAffine(
                                        resize(q, (h, w)),
                                        T,
                                        (w, h),
                                        flags=cv.INTER_NEAREST,
                                    ),
                                    obj.shape,
                                )
                            loc = dict(
                                orb_iou=measure(follow, obj)["iou"],
                                patch_iou=measure(pick, obj)["iou"],
                            )
                    align.append(dict(id=a["id"], split=part, mask=key, **loc))
                    for mode, v in vals.items():
                        n = ids.index(i)
                        best = max(v)
                        abstain = (
                            best <= 0 if "orb" in mode else best <= -1
                        ) or v.count(best) > 1
                        scores.append(
                            dict(
                                id=a["id"],
                                split=part,
                                mask=key,
                                method=mode,
                                pool=len(ids),
                                correct=int(not abstain and v[n] == best),
                                abstain=int(abstain),
                                same=v[n],
                                other=max(v[:n] + v[n + 1 :]),
                                retrieved_iou=loc["orb_iou"]
                                if mode == "orb" and not abstain and v[n] == best
                                else 0
                                if mode == "orb"
                                else None,
                            )
                        )
            del gallery, probes
    write(path / "alignment.csv", align)
    write(path / "seg.csv", seg)
    write(path / "scores.csv", scores)
    write(path / "pairs.csv", pairs)
    for p in select:
        for m in sorted({r["mask"] for r in scores}):
            x = [
                r
                for r in seg
                if r["split"] == p and r["stage"] == "final" and r["method"] == m
            ]
            y = [r for r in scores if r["split"] == p and r["mask"] == m]
            if not y:
                continue
            print(
                p,
                m,
                round(np.mean([r["iou"] for r in x]), 3) if x else "-",
                len(y) // 4,
                *[
                    sum(r["correct"] for r in y if r["method"] == t)
                    for t in ["orb", "small_orb", "dino", "vote"]
                ],
                round(
                    np.mean([r["retrieved_iou"] for r in y if r["method"] == "orb"]), 3
                ),
            )


if __name__ == "__main__":
    cv.setNumThreads(4)
    with Meter(sys.argv[1] + "-retrieval") as meter:
        assess(read("job-index.json"), Path(sys.argv[1]), meter, sys.argv[2])
