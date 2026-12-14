"""Alternative conditional adjudicator. Counterfactual only, no policy effect."""

import json
from pathlib import Path

import cv2 as cv
import numpy as np

from experiments import load, read, readmask, small
from retrieval import write
from surface import evidence, inspect, screen
from vision import binary, gray, kernel, regions, resize


def compatible(a, c, m, bed):
    # Each off-plate residual must retain the same local structure after illumination scaling.
    # Test both boundaries and background. Never discard a component attached to the plate.
    parts = regions(m, 1)
    if not parts:
        return True, []
    touch = cv.dilate(bed, kernel(8))
    scores = []
    for piece, (x, y, w, h, n) in parts:
        support = cv.dilate(binary(piece), kernel(9)) > 0
        ag, cg = gray(a), gray(c)
        values = [im[support].astype(float) for im in (ag, cg)]
        corr = (
            float(np.corrcoef(*values)[0, 1])
            if min(np.std(i) for i in values) > 3
            else -1.0
        )
        old, new = [cv.Canny(cv.GaussianBlur(im, (3, 3), 0), 35, 80) for im in (ag, cg)]

        def missing(x, y):
            known = (x > 0) & support
            if known.sum() < 8:
                return 1.0
            return float(((cv.dilate(y, kernel(2)) == 0) & known).sum() / known.sum())

        loss = max(missing(old, new), missing(new, old))
        scores.append([int(n), float(corr), loss, int((piece & touch).sum())])
    return all(
        cor > 0.88 and lost < 0.20 and overlap == 0 for n, cor, lost, overlap in scores
    ), scores


def conditional(a, cs, bed, scene):
    decision, _, stats = inspect(a, cs, bed, scene)
    details = []
    if (
        decision == "U"
        and stats
        and stats["flat"]
        and stats["drift"] <= 0.025
        and stats["near"] == 0
    ):
        for c in cs:
            m, _, _ = evidence(a, c, bed, scene)
            ok, detail = compatible(a, c, m, bed)
            details.append(detail)
            if not ok:
                return "U", details
        return "E", details
    return decision, details


def main():
    cv.setNumThreads(1)
    log = []
    for row in read("paired.json"):
        k = row["id"]
        folder = Path("paired", k)

        def get(n):
            return small(load(folder / (n + ".png")))

        a = cv.addWeighted(get("a"), 0.5, get("a2"), 0.5, 0)
        cs = [get("c"), get("c2")]
        bed, scene = [
            resize(readmask(folder / (n + ".png")), (350, 600))
            for n in ("bed", "scene")
        ]
        d, s = conditional(a, cs, bed, scene)
        base = {"localized": "P", "match": "E"}.get(row["base"], "U")
        vote = d if base == "P" and d == "E" else base
        log.append(
            dict(
                id=k,
                raw=d,
                screen=screen(row, d),
                review=screen(row, vote),
                scores=json.dumps(s),
            )
        )
        if s:
            print(k, d, s[0][:3])
    write("structure.csv", log)


if __name__ == "__main__":
    main()
