"""Hypothetical optical outcomes only. U represents insufficient optical evidence."""

import cv2 as cv
import numpy as np

from vision import binary, cleaned, kernel, normalize, regions


def evidence(ref, now, bed, scene):
    if np.count_nonzero(bed) < 256 or np.any(bed > scene):
        raise ValueError("invalid support")
    d, ch, new, lost, old, signed = normalize(ref, now)
    natural = (d <= 16) & (ch <= 10)
    seed = ((d > 28) | (ch > 14)) & (
        (cv.dilate(binary(new), kernel(3)) > 0) | (d > 42) | (ch > 21)
    )
    residual = cleaned(seed & scene.astype(bool), 42)
    edge = cv.morphologyEx(bed, cv.MORPH_GRADIENT, kernel(4)) & scene
    # Compare markings at the boundary and within the visible surface separately.
    out = {}
    for name, z in [("inner", bed), ("rim", edge)]:
        expected = (z > 0) & old
        out[name] = float(1 - lost[expected].mean()) if expected.sum() >= 12 else None
    out["fraction"] = float(natural[bed > 0].mean())
    out["gain"] = float(np.median(signed[bed > 0]))
    out["drift"] = float(np.mean(np.abs(signed[bed > 0]) > 40))

    def pool(m):
        return cv.resize(np.float32(m), (24, 14), interpolation=cv.INTER_AREA)

    weights = pool(bed)
    usable = weights > 0.4
    out["worst"] = (
        float((pool(natural * bed)[usable] / weights[usable]).min())
        if usable.any()
        else 0.0
    )
    out["on"] = int((residual & bed).sum())
    out["off"] = int((residual & (1 - bed)).sum())
    return residual, natural, out


def inspect(a, cs, bed, scene, footprint=None):
    if len(cs) != 2 or np.array_equal(*cs):
        return "U", np.zeros_like(bed), {}
    items = [evidence(a, c, bed, scene) for c in cs]
    m, n = [x[0] for x in items]
    stable = cleaned(m & cv.dilate(n, kernel(1)), 40)
    drift = float((m ^ n).sum() / max(1, bed.sum()))
    metrics = [p[2] for p in items]
    flat = all(
        s["fraction"] > 0.966
        and s["worst"] > 0.7
        and s["drift"] < 0.07
        and s["inner"] is not None
        and s["inner"] > 0.66
        and s["rim"] is not None
        and s["rim"] > 0.58
        for s in metrics
    )
    # A persistent above-plate residual cannot be dismissed by a global plate match.
    prior = None
    if footprint is not None:
        parts = regions(footprint, 16)
        prior = bool(parts)
        for part, _ in parts:
            z = part & (bed > 0)
            if z.sum() < 16 or any(p[1][z].mean() < 0.94 for p in items):
                prior = False
    rim = cv.dilate(bed, kernel(8))
    near = int((stable & rim).sum())
    if drift > 0.025:
        result = "U"
    elif near >= 55:
        result = "P"
    elif flat and not (m | n).any() and prior is not False:
        result = "E"
    else:
        result = "U"
    return (
        result,
        stable,
        dict(metrics=metrics, drift=drift, prior=prior, near=near, flat=flat),
    )


def screen(r, raw):
    if r["gaps"] or r["base"] not in ("match", "localized"):
        return "U"
    return raw
