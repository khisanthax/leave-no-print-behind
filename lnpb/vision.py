"""Conservative calibrated image comparison on a fixed, bounded bed grid."""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from .settings import visible_cells

GRID = 256
SCENE = (320, 240)


class Obscured(ValueError):
    """The bed image may be obstructed. Preserve the specific reason for diagnosis."""


class Disturbed(Obscured):
    """An unstable pair can be discarded and recaptured once."""


class Unusable(Obscured):
    """A quality hold cannot establish the presence of a print."""


def scene_view(image):
    # Retain the entire field including the head, frame and gantry.
    return np.asarray(image.resize(SCENE, Image.Resampling.BILINEAR))


def suggested_region(corners):
    """Allow more height for the head and rail on a foreshortened plate.

    This estimates image-up in an upright snapshot. A high park, camera
    roll or clutter in that direction can require the optional adjustment.
    Keep the setup sheet's preview in sync.
    """
    xs, ys = zip(*corners)
    cx, cy = sum(xs)/4, sum(ys)/4
    width, height = max(xs)-min(xs), max(ys)-min(ys)
    rise = max(.12*width, .80*width - .50*height)

    def clip(x):
        return min(1., max(0., x))

    return [[clip(cx + 1.1*(x-cx)), clip(cy + 1.1*(y-cy) - rise*(max(ys)-y)/height)]
            for x, y in corners]


def scene_mask(spec, size=None):
    """Keep only scene pixels whose resize kernel did not mix in background."""
    plate = spec["corners"]
    region = spec.get("roi") or suggested_region(plate)
    source = Image.new("L", size or SCENE)
    draw = ImageDraw.Draw(source)
    for polygon in (region, plate):
        draw.polygon([(round(x*(source.width-1)), round(y*(source.height-1)))
                      for x, y in polygon], fill=255)
    # The separate full-resolution plate crop always checks the outer edge,
    # even when an adjusted polygon is smaller than the plate.
    return np.asarray(source.resize(SCENE, Image.Resampling.BILINEAR)) == 255


def color_strip(first, second, active):
    """Look for a narrow colored silhouette even at constant luminance."""
    change = second.astype(np.int16) - first
    for axis in (0, 1):
        mask = active.swapaxes(0, axis)
        valid = mask[:, 3:-3] & mask[:, :-6] & mask[:, 6:]
        rgb = change.swapaxes(0, axis)
        # Require the same signed color contrast with both flanks.
        # A smooth cast or a single shadow edge lacks this reversal.
        for channel in range(3):
            delta = rgb[..., channel] - rgb[..., channel-1]
            left = delta[:, 3:-3] - delta[:, :-6]
            right = delta[:, 3:-3] - delta[:, 6:]
            votes = ((left > 20) & (right > 20)).astype(np.int8)
            votes -= (left < -20) & (right < -20)
            # A fixed colored edge can brighten with a new cast.
            # Look for the appearance or disappearance of a strip on
            # a previously or currently continuous background.
            quiet = np.zeros_like(valid)
            for frame in (first, second):
                layer = frame.swapaxes(0, axis)
                color = layer[..., channel].astype(np.int16) - layer[..., channel-1]
                center = color[:, 3:-3]
                quiet |= ((np.abs(center-color[:, :-6]) < 10) &
                          (np.abs(center-color[:, 6:]) < 10))
            votes[~(valid & quiet)] = 0
            total = np.pad(np.cumsum(votes, axis=0, dtype=np.int16), ((1, 0), (0, 0)))
            if np.abs(total[12:] - total[:-12]).max() >= 10:
                return True
            # A diagonal strip can cross a column in just a few rows.
            # Require uninterrupted support when following its slope.
            if np.count_nonzero(votes) >= 10:
                run = votes
                for offset in range(1, 10):
                    before = np.pad(run[:-1], ((0, 0), (1, 1)))
                    tail = votes[offset:]
                    linked = ((tail == before[:, :-2]) | (tail == before[:, 1:-1])
                              | (tail == before[:, 2:]))
                    run = tail * linked
                if run.any():
                    return True
    return False


def structure_mask(reference, sample, spec, size, active):
    """Keep the bed and structural boundaries inside the automatic envelope.

    Use both images so a missing head and a new tall silhouette each
    contribute their own outline. A hand-drawn region stays explicit.
    """
    if spec.get("roi") or reference.shape != sample.shape:
        return active
    plate = scene_mask(dict(spec, roi=spec["corners"]), size)
    # Keep two full comparison blocks above the rear rim. Even a
    # nearly invisible base can have a silhouette just above the plate.
    keep = plate.copy()
    for offset in range(1, 17):
        keep[:-offset] |= plate[offset:]
    rim = keep.copy()
    for frame in (reference, sample):
        pixels = frame.astype(np.int16)
        for axis in (0, 1):
            visible = active.swapaxes(0, axis)
            edges = keep.swapaxes(0, axis)
            step = np.abs(np.diff(pixels.swapaxes(0, axis), axis=0))
            step[~(visible[:-1] & visible[1:])] = 0
            # A sharp boundary concentrates contrast within a short
            # distance. A soft wall shadow spreads it across the band.
            band = np.pad(step, ((5, 5), (0, 0), (0, 0)))
            padded = band[3:-3]
            spread = sum(padded[i:i+len(step)] for i in range(5))
            sharp = ((step > 9) & (step*3 > spread*2)).any(axis=2)
            # Resampling can distribute one boundary over three pixels.
            wide = spread - padded[:-4] - padded[4:]
            sharp |= ((wide > 64) & (wide*8 > spread*7)).any(axis=2)
            # Keep long faint hardware edges too. Look for two blocks
            # of contrast between quiet surfaces, even after defocus.
            sides = sum(band[i:i+len(step)] for i in (0, 1, 2, 8, 9, 10))
            line = ((spread > 14) & (sides <= 3)).any(axis=2)
            line &= spread.max(axis=2) <= 64
            runs = np.lib.stride_tricks.sliding_window_view(line, 16, axis=1).all(axis=-1)
            centers = Image.fromarray(np.uint8(np.pad(runs, ((0, 0), (7, 8)))))
            sharp |= np.asarray(centers.filter(ImageFilter.MaxFilter(9)), dtype=bool)
            edges[1:] |= sharp
            edges[:-1] |= sharp
        # Without any reference landmarks above the rim, retain the
        # original comparison, including changes entering at a corner.
        if frame is reference and not (keep & ~rim).any():
            return active
    # Preserve context on either side of a boundary for displacement.
    margin = Image.fromarray(np.uint8(keep)).filter(ImageFilter.MaxFilter(5))
    return active & np.asarray(margin, dtype=bool)


def scene_changed(reference, sample, spec=None, size=None, *, denoise=False, pair=False):
    """Match fixed structure without registering away a bed or toolhead shift."""
    if reference.shape != sample.shape or reference.dtype != np.uint8:
        raise ValueError("Invalid scene reference")
    active = scene_mask(spec, size) if spec is not None else np.ones(reference.shape[:2], bool)
    if spec is not None and not pair:
        active = structure_mask(reference, sample, spec, size, active)
    if pair and denoise and color_strip(reference, sample, active):
        return True
    # Normalize exposure before looking for displaced structure, so a
    # brightness change at an existing edge does not resemble a moved edge.
    gain = np.clip(np.median(sample[active]) / max(1., np.median(reference[active])), .72, 1.36)
    raw = sample.astype(np.int16) - reference
    delta = sample.astype(np.int16) - (reference * gain).astype(np.int16)
    if denoise:
        # Filter differences inside the inspection region only. Blurring
        # whole images here would mix background into a boundary pixel.
        delta = sample.astype(np.int16) - np.clip(reference*gain, 0, 255).astype(np.int16)
        unchanged = np.abs(raw).max(axis=2) <= 7
        delta[unchanged] = raw[unchanged]
        raw[~active] = 0
        delta[~active] = 0
        raw, delta = smooth(raw, 2), smooth(delta, 2)
    # A local illumination gradient is tolerable. A new edge or silhouette is not.
    # Normalize the blur by the support inside the region at its edges.
    delta[~active] = 0
    blur = ImageFilter.BoxBlur(12)
    bias = np.asarray(Image.fromarray(np.uint8(np.clip(delta + 128, 0, 255)))
                      .filter(blur), dtype=np.int16) - 128
    support = np.asarray(Image.fromarray(np.uint8(active)*255).filter(blur))
    bias = bias*255 / np.maximum(support, 1)[..., None]
    residual = np.max(np.abs(delta - np.clip(bias, -36, 36)), axis=2)
    residual[~active] = 0
    blocks = tiles(residual, 8)
    if (blocks > 28).sum(axis=(2, 3)).max() >= 6 or blocks.mean(axis=(2, 3)).max() > 14:
        return True
    # A low-contrast head can leave a narrow but sustained edge above the
    # printable surface. Test both directions without wrapping frame edges.
    gray, original = luma(delta), luma(raw)
    for plane, before, valid in ((gray, original, active), (gray.T, original.T, active.T)):
        # Ambient light can change on the bed but leave a separately lit
        # rail unchanged. Do not invent a new edge by applying global gain.
        edge = (valid[:, 3:] & valid[:, :-3] &
                (np.abs(plane[:, 3:] - plane[:, :-3]) > 10) &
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


def perspective(points, grid=GRID):
    # Map the common plate plane back into this camera. Opposite edges
    # need not be parallel in the image. Pillow samples output pixel centres.
    rows = []
    for (u, v), (x, y) in zip(((0, 0), (grid, 0), (grid, grid), (0, grid)), points):
        rows.extend([[u, v, 1, 0, 0, 0, -x*u, -x*v],
                     [0, 0, 0, u, v, 1, -y*u, -y*v]])
    return tuple(np.linalg.solve(rows, np.asarray(points).ravel()))


def crop_bed(image, corners, projective=False):
    return bed_grids(image, corners, projective, False)[0]


def bed_grids(image, corners, projective, sample):
    """Keep the original grid and optionally integrate dense source detail."""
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
    # At an oblique edge the region can end exactly on the outline.
    # Premultiplied alpha keeps outside pixels out of interpolation.
    alpha = Image.new("L", image.size)
    ImageDraw.Draw(alpha).polygon([(round(x), round(y)) for x, y in points], fill=255)
    rgb = rgb.copy()
    rgb.putalpha(alpha)
    method, params = ((Image.Transform.PERSPECTIVE, perspective(points)) if projective
                      else (Image.Transform.QUAD, box))
    grid = rgb.transform((GRID, GRID), method, params, resample=Image.Resampling.BILINEAR)
    original = np.asarray(grid.convert("RGB"))
    # Bilinear sampling at a single point can skip most of a finely
    # textured plate. Only sample extra points when both dimensions
    # have ample native detail. Keep source pixels outside the polygon
    # transparent until after reduction, including at oblique edges.
    if not sample or area2 / (2 * longest) < 2 * GRID:
        return original, None
    side = 3 * GRID
    dense = rgb.transform((side, side), method, perspective(points, side) if projective else box,
                          resample=Image.Resampling.BILINEAR)
    reduced = dense.resize((GRID, GRID), Image.Resampling.BOX)
    return original, np.asarray(reduced.convert("RGB"))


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
        raise Unusable("Clipping or glare obscures part of the bed")
    # Each region needs visible structure to verify alignment and coverage.
    active = counts > 0
    if blocks[active].std(axis=(1, 2), where=valid[active]).min() < 3:
        raise Unusable("Insufficient visible bed texture in part of the view")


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
    if visible is not None:
        # A separately illuminated parked head can be unchanged while
        # the bed brightens. Never invent a change on those stable pixels.
        # The smallest localized residual threshold below is seven.
        raw = np.max(np.abs(v-r), axis=2)
        stationary = ~visible & (raw <= 7)
        distance[stationary] = raw[stationary]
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


def smooth(delta, radius):
    biased = Image.fromarray(np.uint8(np.clip(delta + 128, 0, 255)))
    return np.asarray(biased.filter(ImageFilter.BoxBlur(radius)), dtype=np.int16) - 128


def verify_live(first, second, visible=None):
    # Check decoded bed pixels. HTTP headers, metadata, a timestamp overlay
    # outside the bed, or re-encoding the same JPEG cannot establish motion.
    diff = np.max(np.abs(first.astype(np.int16)-second), axis=2)
    active = np.ones_like(diff, dtype=bool) if visible is None else visible
    counts = tiles(active, 64).sum(axis=(2, 3))
    varied = tiles((diff >= 1) & active, 64).sum(axis=(2, 3))
    if np.any(varied < counts * 0.002):
        raise ValueError("Frozen or indistinguishable camera frames")
    return diff


def live_pair(first, second, visible=None):
    diff = verify_live(first, second, visible)
    if (diff > 12).mean() > 0.02 or changed(first, second, visible):
        raise Disturbed("Scene changed during capture")
