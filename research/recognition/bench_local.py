"""Component measurements. Run one process at a time on the same named source group."""

import sys
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import load, models, read, small
from learn import predict
from meter import Meter
from vision import fit, grabcut, orb, resize, sam, segment

cv.setNumThreads(1)
mode = sys.argv[1]
ims = []
for row in read("job-index.json"):
    if row["id"] not in ("R03", "R05", "R08", "R09", "R16", "R18"):
        continue
    k = row["id"]
    a, c = [load(Path(k, f"{i}.png")) for i in row["indices"][::3]]
    with np.load(Path("trial", k + "f.npz")) as q:
        ims.append((a, c, q["manual"], q["patches"]))
with Meter("bench-" + mode) as m:
    if mode in ("gpu", "cpu"):
        nets = models(m, mode == "gpu")
        t = cv.ml.RTrees_load("trial/forest.xml")
        with np.load("trial/bank.npz") as arr:
            bank = [arr[k] for k in arr.files]
    for i, (a, c, seed, p) in enumerate(ims * 2):
        prefix = "cold_" if i == 0 else ""
        if mode in ("gpu", "cpu"):
            with m.sample(prefix + "pipeline"):
                with m.sample(prefix + "dino"):
                    p = nets[1].encode(c)[1]
                with m.sample(prefix + "classifier"):
                    mask = predict((t, bank), c, a, p)["ensemble"]
                with m.sample(prefix + "encoder"):
                    state = nets[0].embed(c)
                with m.sample(prefix + "decoder"):
                    out = sam(nets[0], state, mask)
                with m.sample(prefix + "isolate"):
                    nets[1].isolated(c, resize(out, c.shape))
        else:
            with m.sample(prefix + "local"):
                out = segment(small(a), small(c))[0]
            with m.sample(prefix + "grab"):
                grabcut(small(c), out)
            with m.sample(prefix + "orb"):
                fit(orb(a, resize(seed, a.shape)), orb(c, resize(seed, c.shape)))
