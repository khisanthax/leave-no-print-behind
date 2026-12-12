"""Reference-relative analysis for smooth, reflective or noisy cameras."""

import numpy as np
from PIL import Image, ImageFilter

from . import vision
from .settings import visible_cells


def calibration(a, b, mask):
    """Select the comparator once, on the declared empty pair only."""
    diff = vision.verify_live(a, b, mask)
    noise = float(np.percentile(diff if mask is None else diff[mask], 95))
    if noise <= 6:
        try:
            for bed in (a, b):
                vision.quality(bed, mask)
        except vision.Obscured:
            pass
        else:
            return None
    if noise > 24:
        raise ValueError("Excessive camera noise during calibration")
    return noise


def clipped_cells(bed, spec):
    """Broad loss of dynamic range needs another view of these cells."""
    y = vision.luma(bed)
    clipped = np.uint8((y < 8) | (y > 247))*255
    # Use complete windows only. Replicating edge pixels would enlarge
    # bright lettering along the rim into a seemingly blind patch.
    def windows(radius, fraction):
        local = np.asarray(Image.fromarray(clipped).filter(ImageFilter.BoxBlur(radius)))
        return local[radius:-radius, radius:-radius] > 255*fraction

    dense = windows(8, .95) | np.pad(windows(12, .8), 4)
    # Require a spatially stable core. A single borderline window in
    # lettering can cross the clipping level with each JPEG encoding.
    dense = np.asarray(Image.fromarray(np.uint8(dense)).filter(ImageFilter.MinFilter(3)))
    if not dense.any():
        return set()
    # Include the footprint of each saturated window across grid seams.
    ys, xs = (axis + 8 for axis in np.nonzero(dense))
    x0, y0, x1, y1 = spec.get("area", [0, 0, 8, 8])
    lost = set()
    for shift in (-12, 12):
        x = x0 + (np.clip(xs+shift, 0, 255)+.5)*(x1-x0)//256
        for offset in (-12, 12):
            y = y0 + (np.clip(ys+offset, 0, 255)+.5)*(y1-y0)//256
            lost.update(np.unique(y*8+x).astype(int).tolist())
    return lost & visible_cells(spec)


def quality(bed, scene, mask, active):
    y = vision.luma(bed)
    visible = y if mask is None else y[mask]
    if not 28 <= visible.mean() <= 225 or ((visible < 8) | (visible > 247)).mean() > .2:
        raise ValueError("Lighting is outside the usable range")
    # Look for structure in the whole relevant scene, including the
    # plate outline and gantry. Ignore detail outside the inspection area.
    gray = vision.luma(scene)
    edges = np.zeros_like(active)
    for axis in (0, 1):
        delta = np.diff(gray, axis=axis)
        if axis:
            edges[:, 1:] |= active[:, 1:] & active[:, :-1] & (np.abs(delta) > 16)
        else:
            edges[1:] |= active[1:] & active[:-1] & (np.abs(delta) > 16)
    if gray[active].std() < 7 or (vision.tiles(edges, 16).sum((2, 3)) >= 8).sum() < 3:
        raise ValueError("Cannot see stable structure around the plate")


def changed(reference, sample, noise):
    # The percentile spread of a smooth surface can approach zero.
    # Use robust central brightness instead, with bounded per-channel bias.
    r = reference.astype(np.float32)
    s = sample.astype(np.float32)
    gain = np.median(s) / max(1., np.median(r))
    if not .72 <= gain <= 1.36:
        raise ValueError("Lighting changed too far for comparison")
    delta = s - np.clip(r*gain, 0, 255)
    bias = np.median(delta.reshape(-1, 3), axis=0)
    if np.ptp(bias) > 19 or np.abs(bias).max() > 42:
        raise ValueError("Lighting or surface color changed too far")
    delta -= bias
    # Preserve sustained low-contrast contours even when both plate
    # and part look almost neutral after diffuse-light compensation.
    gray = vision.luma(vision.smooth(delta, 2))
    for plane in (gray, gray.T):
        edges = np.abs(plane[:, 5:]-plane[:, :-5]) > 10
        if vision.tiles(np.pad(edges, ((0, 0), (2, 3))), 8).sum((2, 3)).max() >= 16:
            return True
    # Only compensate diffuse neutral light. A broad colored object or
    # a new outline should survive. Retain every pixel, even parked areas.
    shade = vision.smooth(np.mean(delta, axis=2), 14)
    delta -= np.clip(shade, -14, 14)[..., None]
    # Pool signed RGB before taking magnitudes. Random sensor and codec
    # errors tend to cancel, whereas a part changes neighboring pixels
    # together. The noise allowance is fixed by the empty calibration.
    fine = np.abs(vision.smooth(delta, 1)).max(axis=2)
    coarse = np.abs(vision.smooth(delta, 3)).max(axis=2)
    for plane, threshold, support in ((fine, 24, 6), (coarse, 7 + .25*noise, 24)):
        if vision.tiles(plane > threshold, 8).sum((2, 3)).max() >= support:
            return True
    return False


def check(view, spec, pair, mask, noise, reference=None):
    a, b = pair
    vision.verify_live(a, b, mask)
    size = view.identity["size"]
    active = vision.scene_mask(spec, size)
    for bed, scene in zip(pair, view.scene):
        quality(bed, scene, mask, active)
    if changed(a, b, noise):
        raise vision.Disturbed("Plate changed during capture")
    if reference is not None:
        ref, structure = reference
        if ref.shape != a.shape or ref.dtype != np.uint8:
            raise ValueError("Invalid calibration frame")
        for sample in pair:
            if changed(ref, sample, noise):
                raise vision.Obscured("Localized image change on the plate")
    if vision.scene_changed(*view.scene, spec, size, denoise=True):
        raise vision.Disturbed("Scene changed during capture")
    if reference is not None:
        for scene in view.scene:
            if vision.scene_changed(structure, scene, spec, size, denoise=True):
                raise vision.Obscured("View differs from the saved inspection arrangement")
    return clipped_cells(a, spec) | clipped_cells(b, spec)
