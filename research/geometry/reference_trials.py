"""Experiments on owner-verified reference bursts. No camera interface."""

import cv2 as cv
import numpy as np
from surface import inspect
from vision import normalize

from render_paths import dilate


def select_reference(refs, cs, bed, scene):
    # Rank by appearance *outside* the target surface, avoid optimizing away a new part.
    context = (scene > 0) & (dilate(bed, 12) == 0)
    if context.sum() < 64:
        return None

    def summary(image):
        return np.percentile(image[context][::4], (10, 35, 50, 65, 90), axis=0)

    y = np.mean([summary(c) for c in cs], axis=0)
    return int(np.argmin([np.mean(np.abs(summary(a) - y)) for a in refs]))


def screening(row, value):
    raw, _, _, gaps, _ = row["calls"][0]
    return value if not gaps and raw in ["match", "localized"] else "U"


def optical(call):
    return dict(localized="P", match="E", supported="P").get(call, "U")


def test_refs(row, images, refs):
    a, b, cs, bed, scene = [images[key] for key in ("a", "b", "c", "bed", "scene")]
    pooled = np.uint8(np.mean(refs[:, :2], axis=1))
    chosen = select_reference(pooled, cs, bed, scene)
    base, prior, three, gaps, _ = row["calls"][0]
    evaluated = [optical(call[0]) if call[3] == 0 else "U" for call in row["calls"][1:]]
    raw = optical(base)
    scores = dict(
        baseline=raw,
        original_three=optical(three),
        first=evaluated[0],
        blind=evaluated[2],
        nearest=evaluated[chosen] if chosen is not None else "U",
        any_empty="E" if "E" in evaluated else ("P" if "P" in evaluated else "U"),
        all_empty="E"
        if set(evaluated) == {"E"}
        else ("P" if "P" in evaluated else "U"),
    )
    median = np.uint8(np.median(refs.reshape(-1, *b.shape), axis=0))
    mad = np.median(np.abs(refs.reshape(-1, *b.shape).astype("f") - median), axis=0)
    # Limit the fitted illumination correction and keep absolute residual checks.
    adjust = [
        np.uint8(
            c.astype("f")
            - np.clip(
                c.astype("f") - median,
                -np.minimum(8, 1.4826 * mad),
                np.minimum(8, 1.4826 * mad),
            )
        )
        for c in cs
    ]
    methods = dict(
        local=(np.uint8(a.mean(0)), cs),
        median=(median, cs),
        statistical=(median, adjust),
    )
    if chosen is not None:
        methods["selected_local"] = (pooled[chosen], cs)
    out = {}
    for name, (ref, pair) in methods.items():
        call, mask, detail = inspect(ref, pair, bed, scene)
        scores[name] = call
        scores["conditional_" + name] = call if call == "E" and raw == "P" else raw
        out[name] = mask
    out["closest"] = pooled[chosen] if chosen is not None else median
    out["median_image"] = median
    return {k: screening(row, v) for k, v in scores.items()}, out, chosen


def target(a, b, cs, region, bed, scene):
    """Test unchanged in-place detail, positive surface return and residual material separately."""
    support = (region > 0) & (scene > 0)
    if support.sum() < 32 or len(cs) != 2 or np.array_equal(*cs):
        return "U", np.zeros_like(bed), dict(reason="insufficient support")
    # Detect new edges and color features inside the predicted part.
    lum, ch, edge, _, _, _ = normalize(a, b)
    source = support & ((lum > 15) | (ch > 10) | edge)
    features = edge & support
    near = dilate(np.uint8(source), 2) > 0
    foot = (bed > 0) & support
    evidence = []
    for c in cs:
        current, color, new, _, _, _ = normalize(a, c)
        same = np.max(cv.absdiff(b, c), axis=2) < 20
        similar = (current > 12) | (color > 9) | new
        kept = float((source & same & similar).sum() / max(1, source.sum()))
        linked = float(
            (features & (dilate(np.uint8(new), 2) > 0)).sum() / max(1, features.sum())
        )
        exposed = float(
            ((current < 13) & (color < 10) & foot).sum() / max(1, foot.sum())
        )
        evidence.append([kept, linked, exposed])
    kept, linked, exposed = np.min(evidence, axis=0)
    whole, remain, details = inspect(a, cs, bed, scene, np.uint8(support))
    still = (
        source.sum() >= 32 and features.sum() >= 8 and kept >= 0.46 and linked >= 0.50
    )
    # A disappeared template is neutral. Explicit return must include the footprint and larger scene.
    returned = bool(
        foot.sum() >= 32
        and whole == "E"
        and exposed >= 0.95
        and not np.any(remain & near)
    )
    result = "P" if still else ("E" if returned else "U")
    return (
        result,
        np.uint8(source),
        dict(
            kept=float(kept),
            edge=float(linked),
            exposed=float(exposed),
            whole=whole,
            features=int(features.sum()),
            surface=int(foot.sum()),
        ),
    )
