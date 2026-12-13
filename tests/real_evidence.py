"""Offline per-view real-image experiment. Nothing here can release a job.

The caller must verify chronology, identity, park, placement and controls.
Images alone cannot supply those facts. A held or uncertain baseline stays so.
"""

from typing import NamedTuple

import numpy as np
from PIL import Image, ImageFilter

from lnpb import compare as plate
from lnpb import vision, worker
from . import completion


class Pattern(NamedTuple):
    vote: str
    selected: np.ndarray
    matched: np.ndarray


def _features(image, method, *, reference=False):
    """Four signed gradient directions or eight ternary rank tests."""
    gray = vision.luma(image).astype(np.float32)
    pad = np.pad(gray, 6, mode="edge")

    def shift(y, x):
        return pad[6+y:6+y+len(gray), 6+x:6+x+gray.shape[1]]

    vectors = [(0, 1), (1, 0), (1, 1), (1, -1)]
    if method == "contour":
        # Opposing samples across a candidate edge.
        values = [shift(2*y, 2*x) - shift(-2*y, -2*x) for y, x in vectors]
        margin = 18
    elif method == "rank":
        # Local intensity order is less sensitive to a global offset.
        values = [shift(k*y, k*x) - gray for k in (-5, 5) for y, x in vectors]
        margin = 12
    else:
        raise ValueError("Unknown experiment")
    if reference:
        # A weak existing line can cross the quantization boundary when lit.
        margin *= .45
    z = np.stack(values, axis=2)
    return (z > margin).astype(np.int8) - (z < -margin).astype(np.int8)


def pattern(empty, previous, current, method, visible=None):
    """Look for the same new structure in both frames, at the same site."""
    if len(current) != 2 or any(x.shape != empty.shape for x in (previous, *current)):
        raise ValueError("Expected a registered image pair")
    a = _features(empty, method, reference=True)
    b = _features(previous, method)
    change = (b != 0) & (a == 0)
    if visible is not None:
        # A hidden endpoint can otherwise vote through a visible center.
        vectors = [(0, 1), (1, 0), (1, 1), (1, -1)]

        def valid(k, y, x):
            return np.roll(visible, (-k*y, -k*x), axis=(0, 1))

        if method == "contour":
            tests = [valid(2, y, x) & valid(-2, y, x) for y, x in vectors]
        else:
            tests = [valid(k, y, x) for k in (-5, 5) for y, x in vectors]
        change &= np.stack(tests, axis=2)
    active = change.sum(axis=2)
    selected = active >= (2 if method == "contour" else 4)
    # Only diagnostic votes need the whole feature neighborhood. This
    # never crops a pixel from the original plate or scene inspection.
    domain = np.ones(selected.shape, bool) if visible is None else visible.copy()
    domain[:6] = domain[-6:] = False
    domain[:, :6] = domain[:, -6:] = False
    selected &= domain
    tiles = vision.tiles(selected, 8).sum((2, 3)) >= 6
    # Keep local groups. An isolated speck is poor identity evidence.
    keep = np.asarray(Image.fromarray(np.uint8(tiles)).filter(ImageFilter.MaxFilter(3)))
    selected &= keep.repeat(8, 0).repeat(8, 1).astype(bool)
    matches = selected.copy()
    for image in current:
        c = _features(image, method)
        matches &= ((change & (b == c)).sum(axis=2) * 3 >= 2 * active)
    n = int(selected.sum())
    if n < 32 or tiles.sum() < 2 or tiles.mean() > .35:
        vote = "uncertain"
    elif matches.sum() >= .55*n:
        vote = "supported"
    else:
        vote = "uncertain"
    return Pattern(vote, selected, matches)


def view(images, spec, name):
    if len(images) != 2 or images[0].size != images[1].size:
        raise ValueError("Expected two same-size camera frames")
    p = worker.projection(spec)
    beds = []
    for image in images:
        pixels, dense = vision.bed_grids(image, *p, True)
        slot = {p: pixels}
        if not p[1]:
            slot[(p[0], True)] = vision.crop_bed(image, p[0], True)
        if dense is not None:
            slot[(*p, "sampled")] = dense
        beds.append(slot)
    return worker.View(dict(name=name, size=images[0].size), tuple(beds),
                       tuple(vision.scene_view(im) for im in images), 0)


def reference(pair, spec):
    """Mirror worker calibration, retaining clipped cells for the report."""
    gaps = worker.check_view(pair, spec, "0_0", None)
    p = worker.projection(spec)
    beds = [shot[p] for shot in pair.bed]
    mask = vision.visible_mask(spec)
    noise = plate.calibration(*beds, mask)

    def average(frames):
        a, b = frames
        return np.uint8((a.astype(np.uint16)+b)//2)

    frames = dict(bed0_0=average(beds), scene0_0=average(pair.scene))
    if noise is not None:
        frames["lighting0_0"] = noise
        key = (*p, "sampled")
        if all(key in slot for slot in pair.bed):
            x, y = (slot[key] for slot in pair.bed)
            delta = np.abs(x.astype(np.int16)-y).max(axis=2)
            level = np.percentile(delta if mask is None else delta[mask], 95)
            frames.update(sampled0_0=average((x, y)), level0_0=min(noise, float(level)))
    return frames, gaps


def probe(pair, spec, frames, photo, binding, *, valid, index=0):
    """Reuse the passive-sheet tests, including all abstentions.

    valid is an offline fixture assumption for the optical comparison.
    The caller cannot infer sensor age from this result.
    """
    original = completion.compare(pair, spec, frames, fresh=valid,
                                  photo=photo, expected=binding, index=index)
    if original.evidence == "unavailable":
        return original, {}
    panel = completion.panel(photo, binding, index, pair.identity)
    p = worker.projection(spec)
    prev = vision.crop_bed(panel, *p)
    current = [slot[p] for slot in pair.bed]
    mask = vision.visible_mask(spec)
    signals = {method: pattern(frames["bed0_0"], prev, current, method, mask)
               for method in ("contour", "rank")}
    # Compare the upper part of the silhouette at scene resolution without
    # stretching a vertical face onto the bed plane. Keep the same region
    # constraints as the original scene comparison.
    ref = frames["scene0_0"]
    prior = vision.scene_view(panel)
    size = pair.identity["size"]
    active = vision.scene_mask(spec, size)
    region = active.copy()
    for scene in (prior, *pair.scene):
        region &= vision.structure_mask(ref, scene, spec, size, active)
    if mask is None:
        signals["scene"] = pattern(ref, prior, pair.scene, "rank", region)
    return original, signals


def decision(baseline, signal):
    if baseline == "match" and signal is not None and signal.vote == "supported":
        return "supported"
    return baseline
