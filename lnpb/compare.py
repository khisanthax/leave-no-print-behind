"""Reference-relative analysis for smooth, reflective or noisy cameras."""

import numpy as np
from PIL import Image, ImageFilter

from . import lighting, vision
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
    # Always sampled on the common physical grid, including default
    # full-area views. Include the footprint of the largest window.
    footprint = Image.fromarray(np.pad(dense, 8)).filter(ImageFilter.MaxFilter(25))
    y, x = (axis + .5 for axis in np.nonzero(footprint))
    x0, y0, x1, y1 = spec.get("area", [0, 0, 8, 8])
    cols = x0 + x*(x1-x0)//256
    rows = y0 + y*(y1-y0)//256
    return set(np.unique(rows*8+cols).astype(int).tolist()) & visible_cells(spec)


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


def texture_lost(r, s, noise, integrated=None):
    # Strong grain can disappear beneath a plate-colored part, leaving
    # little signed residual after pooling. Check only high-signal tiles.
    base, current = (vision.tiles(vision.luma(rgb), 16) for rgb in (r, s))
    axis = (2, 3)
    strength = base.std(axis)
    strong = strength > max(4, .65*noise)
    contrast = current.std(axis)
    lost = strong & (contrast < .5*strength)

    def similarity(a, b):
        centered = a-a.mean(axis, keepdims=True)
        observed = b-b.mean(axis, keepdims=True)
        return (centered*observed).mean(axis) / np.maximum(1, a.std(axis)*b.std(axis))

    unmatched = strong & (similarity(base, current) < .45)
    if integrated is not None and unmatched.any():
        # An aliased tile must have positive evidence of the very same
        # finish in the area samples. Similar brightness is insufficient.
        first, second = map(lighting.highpass, integrated)
        full = similarity(vision.tiles(first, 16), vision.tiles(second, 16))
        # A narrow post can cover just one quarter of a tile. Require
        # positive correspondence in every quarter as well as the whole.
        quarters = similarity(vision.tiles(first, 8), vision.tiles(second, 8))
        weakest = vision.tiles(quarters, 2).min(axis)
        unmatched &= (full < .45) | (weakest < .25)
    lost |= unmatched
    # A single high-contrast feature at a tile boundary can flicker.
    # Loss of coherent structure spans neighboring tiles.
    return (lost[:, 1:] & lost[:, :-1]).any() or (lost[1:] & lost[:-1]).any()


def exposure(reference, sample, context=None):
    # The percentile spread of a smooth surface can approach zero.
    # Use robust central brightness instead, with bounded per-channel bias.
    r = reference.astype(np.float32)
    s = sample.astype(np.float32)
    gain = np.median(s) / max(1., np.median(r))
    if not .72 <= gain <= 1.36:
        raise ValueError("Lighting changed too far for comparison")
    delta = s - np.clip(r*gain, 0, 255)
    bias = np.median(delta.reshape(-1, 3), axis=0)
    if np.abs(bias).max() > 42 or (np.ptp(bias) > 19 and
                                   (context is None or not lighting.check_cast(r, s, *context))):
        raise ValueError("Lighting or surface color changed too far")
    delta -= bias
    return r, s, gain, delta


def changed(reference, sample, noise, mask=None):
    r, s, gain, delta = exposure(reference, sample)
    raw = s-r
    stationary = (r > 247).all(axis=2)
    if mask is not None:
        stationary |= ~mask
    stationary &= np.abs(raw).max(axis=2) <= 7
    delta[stationary] = raw[stationary]
    if texture_lost(r, s/gain, noise):
        return True
    # On textured surfaces a small change in sampling can brighten one
    # side of a grain and darken the other. Compensate only that alternating
    # component, bounded by texture present in both exposures. Preserve
    # the signed local difference and do not move either image.
    def grain(image):
        gray = vision.luma(image)
        low = vision.smooth(gray-128, 7)+128
        return vision.smooth(np.abs(gray-low), 7)
    # A reliable low-noise texture needs the unfiltered contour test.
    # Never activate compensation based on a change in the live scene.
    if noise > 6:
        shared = np.minimum(grain(r), grain(s))
        # Do not treat weak detail within the measured noise band as
        # dependable grain. This can erase a low-contrast rail.
        limit = np.where(shared > noise, np.minimum(2*shared, 96), 0)[..., None]
        delta -= np.clip(delta-vision.smooth(delta, 7), -limit, limit)
    # Preserve sustained low-contrast contours even when both plate
    # and part look almost neutral after diffuse-light compensation.
    # Pool along a contour, not across it. This retains narrow rails
    # and requires consistent polarity across several codec blocks.
    thin = vision.luma(vision.smooth(delta, 1))
    if lighting.contour(thin, max(7, .8*noise)):
        return True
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


def check(view, spec, pair, mask, noise, reference=None, *, local=False, sampled=None):
    a, b = pair
    vision.verify_live(a, b, mask)
    size = view.identity["size"]
    active = vision.scene_mask(spec, size)
    for bed, scene in zip(pair, view.scene):
        quality(bed, scene, mask, active)
    if changed(a, b, noise, mask):
        raise vision.Disturbed("Plate changed during capture")
    if reference is not None:
        ref, structure = reference
        if ref.shape != a.shape or ref.dtype != np.uint8:
            raise ValueError("Invalid calibration frame")
        # The original samples still control exposure, motion, clipping
        # and the independent weak-outline veto. For dense views compare
        # texture at the same spatial bandwidth in both exposures.
        base, observations, level = sampled if sampled is not None else (ref, pair, noise)
        for sample, scene, observed in zip(pair, view.scene, observations):
            if local:
                exposure(ref, sample, (structure, scene, active, spec, size))
                # Keep fine-grain evidence even when the area grid alone
                # would have too little texture to reveal a matched part.
                mismatch = ((sampled is not None and
                             (texture_lost(ref, sample, noise, (base, observed))
                              or lighting.faded(ref, sample, (base, observed), noise)))
                            or texture_lost(base, observed, level)
                            or lighting.different(base, observed, level))
            else:
                mismatch = changed(ref, sample, noise, mask)
            if mismatch:
                raise vision.Obscured("Localized image change on the plate")
        if local and (lighting.weak_change(ref, pair) or
                      (sampled is not None and lighting.weak_change(base, observations))):
            raise vision.Obscured("Localized image change on the plate")
    if vision.scene_changed(*view.scene, spec, size, denoise=True, pair=True):
        raise vision.Disturbed("Scene changed during capture")
    if reference is not None:
        for scene in view.scene:
            if local:
                region = vision.structure_mask(structure, scene, spec, size, active)
                mismatch = (lighting.different(structure, scene, noise, region)
                            or vision.color_strip(structure, scene, active))
            else:
                mismatch = vision.scene_changed(structure, scene, spec, size, denoise=True)
            if mismatch:
                raise vision.Obscured("View differs from the saved inspection arrangement")
    if spec.get("area") or spec.get("hidden"):
        physical = pair
    else:
        key = tuple(map(tuple, spec["corners"])), True
        physical = (crops[key] for crops in view.bed)
    return set().union(*(clipped_cells(bed, spec) for bed in physical))
