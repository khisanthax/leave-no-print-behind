"""Conservative calibrated image comparison on a fixed, bounded bed grid."""

import math

import numpy as np
from PIL import Image, ImageFilter

GRID = 256


class Obscured(ValueError):
    """The bed image may be obstructed. Preserve the specific reason for diagnosis."""


def crop_bed(image, corners):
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
    grid = rgb.transform((GRID, GRID), Image.Transform.QUAD, box,
                         resample=Image.Resampling.BILINEAR)
    return np.asarray(grid)


def luma(rgb):
    return rgb[..., 0]*0.299 + rgb[..., 1]*0.587 + rgb[..., 2]*0.114


def tiles(a, edge):
    h, w = a.shape
    return a.reshape(h//edge, edge, w//edge, edge).transpose(0, 2, 1, 3)


def quality(view):
    y = luma(view)
    blocks = tiles(y, 32)
    if y.mean() < 28 or y.mean() > 225:
        raise ValueError("Lighting is outside the usable range")
    if ((blocks < 8) | (blocks > 247)).mean(axis=(2, 3)).max() > 0.09:
        raise ValueError("Clipping or glare obscures part of the bed")
    # Each region needs visible structure to verify alignment and coverage.
    if blocks.std(axis=(2, 3)).min() < 3:
        raise Obscured("Insufficient visible bed texture in part of the view")


def changed(ref, view):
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
    a = rt - rt.mean(axis=(2, 3), keepdims=True)
    b = vt - vt.mean(axis=(2, 3), keepdims=True)
    covariance = (a*b).mean(axis=(2, 3))
    scale = np.sqrt((a*a).mean(axis=(2, 3)) * (b*b).mean(axis=(2, 3)))
    if np.min(covariance / np.maximum(scale, 1)) < 0.76:
        return "Bed texture is obscured or the view moved"
    return None


def live_pair(first, second):
    # Check decoded bed pixels. HTTP headers, metadata, a timestamp overlay
    # outside the bed, or re-encoding the same JPEG cannot establish motion.
    diff = np.max(np.abs(first.astype(np.int16)-second), axis=2)
    if (tiles(diff, 64) >= 1).mean(axis=(2, 3)).min() < 0.002:
        raise ValueError("Frozen or indistinguishable camera frames")
    if (diff > 12).mean() > 0.02 or changed(first, second):
        raise Obscured("Scene changed during capture")
