"""Conservative calibrated image comparison on a fixed, bounded bed grid."""

import math

import numpy as np
from PIL import Image, ImageFilter

from .settings import visible_cells

GRID = 256


class Obscured(ValueError):
    """The bed image may be obstructed. Preserve the specific reason for diagnosis."""


class Disturbed(Obscured):
    """An unstable pair can be discarded and recaptured once."""


def scene_view(image):
    # Retain the entire field including the head, frame and gantry.
    return np.asarray(image.resize((320, 240), Image.Resampling.BILINEAR))


def scene_changed(reference, sample):
    """Match fixed structure without registering away a bed or toolhead shift."""
    if reference.shape != sample.shape or reference.dtype != np.uint8:
        raise ValueError("Invalid scene reference")
    # Normalize exposure before looking for displaced structure, so a
    # brightness change at an existing edge does not resemble a moved edge.
    gain = np.clip(np.median(sample) / max(1., np.median(reference)), .72, 1.36)
    raw = sample.astype(np.int16) - reference
    delta = sample.astype(np.int16) - (reference * gain).astype(np.int16)
    # A local illumination gradient is tolerable. A new edge or silhouette is not.
    bias = np.asarray(Image.fromarray(np.uint8(np.clip(delta + 128, 0, 255)))
                      .filter(ImageFilter.BoxBlur(12)), dtype=np.int16) - 128
    residual = np.max(np.abs(delta - np.clip(bias, -36, 36)), axis=2)
    blocks = tiles(residual, 8)
    if (blocks > 28).sum(axis=(2, 3)).max() >= 6 or blocks.mean(axis=(2, 3)).max() > 14:
        return True
    # A low-contrast head can leave a narrow but sustained edge above the
    # printable surface. Test both directions without wrapping frame edges.
    gray, original = luma(delta), luma(raw)
    for plane, before in ((gray, original), (gray.T, original.T)):
        # Ambient light can change on the bed but leave a separately lit
        # rail unchanged. Do not invent a new edge by applying global gain.
        edge = ((np.abs(plane[:, 3:] - plane[:, :-3]) > 10) &
                (np.abs(before[:, 3:] - before[:, :-3]) > 10))
        if tiles(np.pad(edge, ((0, 0), (1, 2))), 8).sum(axis=(2, 3)).max() >= 9:
            return True
    return False


def visible_mask(spec):
    if not spec.get("hidden"):
        return None
    x0, y0, x1, y1 = spec.get("area", [0, 0, 8, 8])
    x = x0 + (np.arange(GRID) + .5) * (x1-x0) / GRID
    y = y0 + (np.arange(GRID) + .5) * (y1-y0) / GRID
    ids = y.astype(int)[:, None]*8 + x.astype(int)
    return np.isin(ids, list(visible_cells(spec)))


def perspective(points):
    # Map the common plate plane back into this camera. Opposite edges
    # need not be parallel in the image. Pillow samples output pixel centres.
    rows = []
    for (u, v), (x, y) in zip(((0, 0), (GRID, 0), (GRID, GRID), (0, GRID)), points):
        rows.extend([[u, v, 1, 0, 0, 0, -x*u, -x*v],
                     [0, 0, 0, u, v, 1, -y*u, -y*v]])
    return tuple(np.linalg.solve(rows, np.asarray(points).ravel()))


def crop_bed(image, corners, projective=False):
    width, height = image.size
    points = [(x*(width-1), y*(height-1)) for x, y in corners]
    # A nearly edge-on view cannot resolve the rear of the build surface.
    area2 = abs(sum(a[0]*b[1] - a[1]*b[0]
                    for a, b in zip(points, points[1:] + points[:1])))
    longest = max(math.dist(a, b) for a, b in zip(points, points[1:] + points[:1]))
    if area2 / (2 * longest) < 96 or min(math.dist(a, b) for a, b in
                                           zip(points, points[1:] + points[:1])) < 96:
        raise ValueError("Too few source pixels across the plate")
    # Pillow QUAD expects upper left, lower left, lower right, upper right.
    box = tuple(n for idx in (0, 3, 2, 1) for n in points[idx])
    rgb = image if image.mode == "RGB" else image.convert("RGB")
    if projective:
        return np.asarray(rgb.transform((GRID, GRID), Image.Transform.PERSPECTIVE,
                                        perspective(points), resample=Image.Resampling.BILINEAR))
    grid = rgb.transform((GRID, GRID), Image.Transform.QUAD, box,
                         resample=Image.Resampling.BILINEAR)
    return np.asarray(grid)


def luma(rgb):
    return rgb[..., 0]*0.299 + rgb[..., 1]*0.587 + rgb[..., 2]*0.114


def tiles(a, edge):
    h, w = a.shape
    return a.reshape(h//edge, edge, w//edge, edge).transpose(0, 2, 1, 3)


def quality(view, visible=None):
    y = luma(view)
    blocks = tiles(y, 32)
    valid = np.ones_like(blocks, dtype=bool) if visible is None else tiles(visible, 32)
    if not 28 <= blocks[valid].mean() <= 225:
        raise ValueError("Lighting is outside the usable range")
    counts = valid.sum(axis=(2, 3))
    clipped = (((blocks < 8) | (blocks > 247)) & valid).sum(axis=(2, 3))
    if np.any(clipped > 0.09 * counts):
        raise Obscured("Clipping or glare obscures part of the bed")
    # Each region needs visible structure to verify alignment and coverage.
    active = counts > 0
    if blocks[active].std(axis=(1, 2), where=valid[active]).min() < 3:
        raise Obscured("Insufficient visible bed texture in part of the view")


def changed(ref, view, visible=None):
    """Return a human-readable reason, or None for a comparable clear image."""
    r = ref.astype(np.float32)
    v = view.astype(np.float32)
    ry, vy = luma(r), luma(v)
    r10, r90 = np.percentile(ry, [10, 90])
    v10, v90 = np.percentile(vy, [10, 90])
    gain = (v90-v10) / max(1., r90-r10)
    if not 0.72 <= gain <= 1.36:
        return "Exposure or surface contrast changed too far"
    offset = np.median((v-gain*r).reshape(-1, 3), axis=0)
    if np.abs(offset).max() > 42 or np.ptp(offset) > 19:
        return "Illumination or plate color changed too far"
    residual = v - (r*gain + offset)
    # Only compensate low-frequency neutral shading within a limited range.
    # Edges, changes of texture and color differences remain measurable.
    neutral = luma(residual)
    bias = Image.fromarray(np.uint8(np.clip(neutral+128, 0, 255)))
    smooth = np.asarray(bias.filter(ImageFilter.BoxBlur(14)), dtype=np.float32) - 128
    residual -= np.clip(smooth, -14, 14)[..., None]
    distance = np.max(np.abs(residual), axis=2)
    # Overlapping windows include the outermost rows and columns.
    for block, stride, threshold, count in ((3, 1, 24, 3), (6, 3, 12, 10), (12, 6, 7, 64)):
        mask = (distance > threshold).astype(np.int32)
        sums = np.pad(mask, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
        windows = sums[block:, block:] - sums[:-block, block:] - sums[block:, :-block] + sums[:-block, :-block]
        if max(windows[::stride, ::stride].max(), windows[-1, ::stride].max(),
               windows[::stride, -1].max(), windows[-1, -1]) >= count:
            return "Localized image change on the plate"
    # Conservative registration / lost texture test, including dark-on-dark.
    rt, vt = tiles(ry, 16), tiles(vy, 16)
    if visible is not None:
        valid = tiles(visible, 16)
        counts = np.maximum(1, valid.sum(axis=(2, 3), keepdims=True))
        # Fill the masked part with the visible mean. It contributes no
        # covariance, even at fractional tile boundaries in partial views.
        rt = np.where(valid, rt, (valid*rt).sum(axis=(2, 3), keepdims=True)/counts)
        vt = np.where(valid, vt, (valid*vt).sum(axis=(2, 3), keepdims=True)/counts)
    a = rt - rt.mean(axis=(2, 3), keepdims=True)
    b = vt - vt.mean(axis=(2, 3), keepdims=True)
    covariance = (a*b).mean(axis=(2, 3))
    scale = np.sqrt((a*a).mean(axis=(2, 3)) * (b*b).mean(axis=(2, 3)))
    scores = covariance / np.maximum(scale, 1)
    if visible is not None:
        # Only fully hidden cells can lack bed texture. Keep the residual
        # test above on every pixel, including the known toolhead silhouette.
        scores = scores[tiles(visible, 16).any(axis=(2, 3))]
    if np.min(scores) < 0.76:
        return "Bed texture is obscured or the view moved"
    return None


def live_pair(first, second, visible=None):
    # Check decoded bed pixels. HTTP headers, metadata, a timestamp overlay
    # outside the bed, or re-encoding the same JPEG cannot establish motion.
    diff = np.max(np.abs(first.astype(np.int16)-second), axis=2)
    active = np.ones_like(diff, dtype=bool) if visible is None else visible
    counts = tiles(active, 64).sum(axis=(2, 3))
    varied = tiles((diff >= 1) & active, 64).sum(axis=(2, 3))
    if np.any(varied < counts * 0.002):
        raise ValueError("Frozen or indistinguishable camera frames")
    if (diff > 12).mean() > 0.02 or changed(first, second, visible):
        raise Disturbed("Scene changed during capture")
