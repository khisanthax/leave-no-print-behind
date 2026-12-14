"""Development-only pixel classifier with optional patch neighbors and box refinement."""

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import load, models, read
from meter import Meter
from vision import binary, cleaned, gray, resize, sam


def tree_data(im, early, patches, bank):
    # Coarse grid for cost control. Shape and fixed-view cues compete against semantic patches.
    def down(x):
        return cv.resize(x, (240, 140), interpolation=cv.INTER_AREA)

    rgb = down(im)
    lab = cv.cvtColor(rgb, cv.COLOR_BGR2Lab)
    hsv = cv.cvtColor(rgb, cv.COLOR_BGR2HSV)
    y, x = np.mgrid[0:140, 0:240]
    g = gray(rgb)
    data = [
        x,
        y,
        *cv.split(lab),
        *cv.split(hsv),
        gray(down(early)),
        cv.absdiff(g, gray(down(early))),
    ]
    for r in (3, 11, 31):
        avg = cv.blur(g, (r, r))
        data.extend([avg, cv.absdiff(g, avg), cv.blur(cv.Canny(g, 30, 85), (r, r))])
    f = np.float32(np.stack(data, axis=-1)).reshape(140 * 240, -1)
    query = patches.reshape(256, -1)
    pred = []
    for part in bank:
        sim = query @ part.T
        pred.append(np.partition(sim, -3, axis=1)[:, -3:].mean(axis=1))
    heat = (pred[1] - pred[0]).reshape(16, 16)
    return f, cv.resize(heat, (240, 140), interpolation=cv.INTER_LINEAR)


def build(refs):
    rng = np.random.default_rng(117)
    examples = [[], []]
    for im, a, patches, mask in refs:
        weights = cv.resize(mask.astype("f"), (16, 16), interpolation=cv.INTER_AREA)
        for i, m in enumerate([weights < 0.01, weights > 0.28]):
            examples[i].append(patches[m])
    bank = [np.vstack(z).copy() for z in examples]
    # Match nearest-neighbor bank sizes to reduce class frequency bias.
    n = min(map(len, bank))
    bank = [x[rng.choice(len(x), n, replace=False)] for x in bank]
    xs = []
    ys = []
    for im, a, patches, mask in refs:
        f, _ = tree_data(im, a, patches, bank)
        m = resize(mask, (140, 240)).ravel()
        for i in [0, 1]:
            sel = np.flatnonzero(m == i)
            if len(sel):
                ids = rng.choice(
                    sel, min(len(sel), 1200 if i == 0 else 450), replace=False
                )
                xs.append(f[ids])
                ys.append(m[ids])
    cv.setRNGSeed(123)
    tree = cv.ml.RTrees_create()
    tree.setMaxDepth(16)
    tree.setMinSampleCount(8)
    tree.setTermCriteria((cv.TERM_CRITERIA_MAX_ITER, 48, 0))
    tree.train(np.vstack(xs), cv.ml.ROW_SAMPLE, np.int32(np.concatenate(ys)))
    return tree, bank


def predict(model, im, a, p):
    tree, bank = model
    f, heat = tree_data(im, a, p, bank)
    votes = tree.getVotes(f, 0)[1:].astype("f")
    prob = (votes[:, 1] / votes.sum(1)).reshape(140, 240)
    combined = 0.6 * prob + 0.4 * np.clip(0.25 + 3.7 * heat, 0, 1)

    def convert(v):
        return cleaned(resize(binary(v), (350, 600)), 35)

    seed = convert(combined > 0.48)
    return dict(
        forest=convert(prob > 0.55), neighbors=convert(heat > 0.065), ensemble=seed
    )


def data(r, u, folder):
    k = r["id"]
    im = load(Path(k, str(r["indices"][-2 if u == "q" else -1]) + ".png"))
    a = load(Path(k, str(r["indices"][0]) + ".png"))
    with np.load(folder / (k + u + ".npz"), allow_pickle=False) as z:
        return im, a, z["patches"], dict(z)


def learn(jobs, nets, meter, folder, part):
    refs = {}
    for r in jobs:
        if r["id"].startswith("R"):
            pair = []
            for u in "qf":
                im, a, p, d = data(r, u, folder)
                if "manual" in d:
                    pair.append((im, a, p, d["manual"]))
            if pair:
                refs[r["id"]] = pair
    with meter.sample("train"):
        model = build(sum(refs.values(), []))
    model[0].save(str(folder / "forest.xml"))
    np.savez_compressed(folder / "bank.npz", *model[1])
    for r in jobs:
        k = r["id"]
        if k[0] != part or (part == "R" and k not in refs):
            continue
        trained = (
            build(sum([pair for i, pair in refs.items() if i != k], []))
            if k in refs
            else model
        )
        for u in "qf":
            im, a, p, d = data(r, u, folder)
            with meter.sample("trees"):
                m = predict(trained, im, a, p)
            with meter.sample("refine"):
                state = nets[0].embed(im)
                m["refined"] = sam(nets[0], state, m["ensemble"])
                if part == "H":
                    m["prompt"] = sam(nets[0], state, m["neighbors"])
            for key, mask in m.items():
                feat = nets[1].isolated(im, resize(mask, im.shape))
                d.pop("vec_" + key, None)
                if feat is not None:
                    d["vec_" + key] = feat
            d.update(m)
            np.savez_compressed(folder / (k + u + ".npz"), **d)
        print(k, flush=True)


if __name__ == "__main__":
    with Meter("fit-" + sys.argv[2]) as meter:
        learn(
            read("job-index.json"),
            models(meter, True),
            meter,
            Path(sys.argv[1]),
            sys.argv[2],
        )
