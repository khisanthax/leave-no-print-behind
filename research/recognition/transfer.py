"""Evaluate the frozen archive classifier on paired camera stills. No target labels in inference."""

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import load, models, read, small
from learn import predict
from meter import Meter
from paired import compare, features
from retrieval import write
from surface import screen
from vision import binary, measure, resize, sam, segment


def transfer(folder):
    tree = cv.ml.RTrees_load("trial/forest.xml")
    with np.load("trial/bank.npz") as z:
        trained = (tree, [z[n] for n in z.files])
    cache = {}
    results = []
    quality = []
    rows = read("paired.json")
    ann = read("paired-review.json")
    canonical = {r["frames"][2]: r["id"] for r in rows if r["id"] + "B" in ann}
    with Meter("transfer") as meter:
        nets = models(meter, True)
        for r in rows:
            k = r["id"]
            d = Path("paired") / k

            def get(n):
                return load(d / (n + ".png"))

            a = cv.addWeighted(get("a"), 0.5, get("a2"), 0.5, 0)
            b = get("b")
            cs = [get("c"), get("c2")]
            bed, scene = [
                resize(binary(get(n)[:, :, 0] > 0), (350, 600))
                for n in ("bed", "scene")
            ]
            with np.load(folder / (k + ".npz")) as z:
                truth = z["ctruth"]
                gt = z["manual"].copy()
            avec = nets[1].encode(a)[1]
            probes = []
            for c in cs:
                mask = segment(small(a), small(c), bed=bed, scene=scene)[0]
                current, v = features(c, mask, nets, meter)
                probes.append((current, v, nets[1].encode(c)[1], mask, avec))
            key = tuple(r["frames"][:3])
            if key not in cache:
                p = nets[1].encode(b)[1]
                masks = predict(trained, b, a, p)
                state = nets[0].embed(b)
                masks["refined"] = sam(nets[0], state, masks["ensemble"])
                masks["prompt"] = sam(nets[0], state, masks["neighbors"])
                for name, seed in masks.items():
                    quality.append(
                        dict(
                            id=canonical[key[2]],
                            mask=name,
                            format="native",
                            **measure(seed, gt),
                        )
                    )
                cache[key] = masks, p
            masks, p = cache[key]
            for name, seed in masks.items():
                outcome, details = compare(
                    probes, (b, seed, p), a, cs, bed, scene, nets, meter, truth
                )
                for method, v in outcome.items():
                    results.append(
                        dict(
                            id=k,
                            method="native_" + name + "_" + method,
                            truth=r["truth"],
                            group=r["group"],
                            base=r["base"],
                            raw=v,
                            screen=screen(r, v),
                            **details,
                        )
                    )
            np.savez_compressed(folder / (k + "-transfer.npz"), **masks)
    write(folder / "more.csv", results)
    write(folder / "transfer.csv", quality)


if __name__ == "__main__":
    transfer(Path(sys.argv[1]))
