"""Local exposure compensation for comparing a pair with an empty reference."""

import numpy as np

from . import vision


def window(a, radius=12):
    """Summed area of each clipped window. No padding outside the image."""
    h, w = a.shape
    integral = np.zeros((h+1, w+1))
    np.cumsum(a, axis=0, dtype=np.float64, out=integral[1:, 1:])
    np.cumsum(integral, axis=1, out=integral)
    y, x = np.arange(h), np.arange(w)
    row = integral[np.minimum(h, y+radius+1)] - integral[np.maximum(0, y-radius)]
    return row[:, np.minimum(w, x+radius+1)] - row[:, np.maximum(0, x-radius)]


def residual(reference, sample, active):
    """Fit local illumination, keeping pixel locations fixed.

    Use the intersection of the window and the inspection region for
    every moment. A change outside it must not alter even one edge tile.
    """
    r, s = vision.luma(reference), vision.luma(sample)
    mask = True if active is None else active
    support = np.maximum(1, window(np.broadcast_to(mask, r.shape)))

    def mean(plane):
        return window(plane*mask)/support

    mr, ms = mean(r), mean(s)
    vr = np.maximum(0, mean(r*r)-mr*mr)
    vs = np.maximum(0, mean(s*s)-ms*ms)
    covariance = mean(r*s)-mr*ms
    correlation = covariance/np.maximum(1, np.sqrt(vr*vs))
    gain = np.clip(covariance/(vr+16), .5, 1.7)
    # Only a corresponding structure can explain a contrast change.
    prediction = mr + np.clip(ms-mr, -42, 42) + (r-mr)*np.where(correlation > .5, gain, 1)
    shared = np.sqrt(np.minimum(vr, vs))
    stable = np.clip((correlation-.65)/.2, 0, 1)
    scale = 1 + np.minimum(shared, 35)/12 * stable
    # Don't invent a new edge at a stationary highlight.
    raw = s-r
    limit = np.abs(raw) + 2
    light = np.clip(s-prediction, -limit, limit)*mask/scale

    # Color changes can be invisible in luma. Remove a bounded local
    # cast, never estimate it from the area outside the inspection mask.
    rgb = sample.astype(np.int16) - reference
    chroma = (rgb - raw[..., None])*np.broadcast_to(mask, r.shape)[..., None]
    color = np.zeros_like(r)
    for channel in chroma.transpose(2, 0, 1):
        shift = np.clip(mean(channel), -14, 14)
        distance = np.abs(vision.smooth((channel-shift)*mask/scale, 2))
        color = np.maximum(color, distance)
    return light, color


def connected(line, length):
    run = line
    for _ in range(length-1):
        prior = np.pad(run[:-1], ((1, 0), (1, 1)))
        run = line & (prior[:, :-2] | prior[:, 1:-1] | prior[:, 2:])
    return run.any()


def highpass(rgb):
    y = vision.luma(rgb)-128
    return y-vision.smooth(y, 2)


def faded(reference, sample, integrated=None, noise=None):
    def detail(rgb):
        y = vision.luma(rgb)-128
        return vision.smooth(np.abs(y-vision.smooth(y, 1)), 2)

    def sustained(pixels):
        line = vision.tiles(pixels, 8).sum(axis=(2, 3)) >= 8
        return connected(line, 6) or connected(line.T, 6)

    base = detail(reference)
    loss = (base >= 6) & (2*detail(sample) < base)
    if integrated is not None:
        # A thin rail may fall between the larger texture tiles.
        # Apply the same signal and contrast-loss criteria on sliding
        # patches and require a sustained run, as for fading below.
        count = window(np.ones(base.shape), 2)

        def contrast(rgb):
            y = vision.luma(rgb)-128
            return np.sqrt(np.maximum(0, window(y*y, 2)/count - (window(y, 2)/count)**2))

        before = contrast(reference)
        narrow = (before > max(4, .65*noise)) & (2*contrast(sample) < before)
        # Do not pool unrelated brightness and grain votes into a
        # single apparent contour. Each cue needs its own support.
        if sustained(narrow):
            return True
        # Point samples can change phase while the finish remains
        # visible. Require positive evidence on the integrated grid.
        a, b = map(highpass, integrated)
        product = window(a*a, 2)*window(b*b, 2)
        similarity = window(a*b, 2)/np.sqrt(np.maximum(1, product))
        loss &= similarity < .45
    return sustained(loss)


def contour(plane, threshold, length=4):
    """A sustained change can follow a narrow or diagonal silhouette."""
    for view in (plane, plane.T):
        step = view[:, 5:]-view[:, :-5]
        for sign in (1, -1):
            votes = vision.tiles(np.pad(sign*step > threshold, ((0, 0), (2, 3))), 8)
            line = votes.sum(axis=(2, 3)) >= 9
            if connected(line, length):
                return True
    return False


def weak_change(reference, pair):
    """Look for a stable, faint color or brightness change on the plate.

    The individual frames have already passed the motion and change
    checks. Averaging here adds evidence, it cannot cancel a veto.
    """
    sample = np.mean(pair, axis=0, dtype=np.float32)
    ratio = np.median(sample, axis=(0, 1))/np.maximum(1, np.median(reference, axis=(0, 1)))
    delta = sample - np.clip(reference*ratio, 0, 255)
    # Look for a step between a 5 px patch and its 25 px neighborhood.
    # This also catches color boundaries with little or no luma change.
    band = vision.smooth(delta, 2)-vision.smooth(delta, 12)
    # One noisy chroma channel should not outweigh a coherent outline.
    signal = (np.abs(band).max(axis=2) + np.abs(vision.luma(band)))/2
    threshold = np.clip(np.percentile(signal, 80)+1, 2.25, 6)
    # A broad reflection can curve enough to appear in the band.
    # Only remove its shared positive luminance inside a bright patch.
    # A step has opposing lobes. Its dark lobe, the RGB differences,
    # individual-frame checks and original noise estimate stay intact.
    bright = vision.smooth(vision.luma(delta), 12) > 14
    if bright.any():
        # A translucent print can add a faint tint over the highlight.
        # Only compensate where the local RGB shift is nearly neutral.
        bright &= np.ptp(vision.smooth(delta, 6), axis=2) <= 5
        bias = np.maximum(0, vision.smooth(vision.luma(band), 12))
        corrected = band - (bright*bias)[..., None]
        signal = (np.abs(corrected).max(axis=2) + np.abs(vision.luma(corrected)))/2
    # Use less weight at existing markings and where the filter has
    # fewer distinct pixels. Keep the full plate in every comparison.
    base = vision.smooth(vision.luma(reference)-128, 3)
    count = window(np.ones(base.shape))
    variance = window(base*base)/count - (window(base)/count)**2
    detail = np.sqrt(np.maximum(0, variance))
    response = signal*np.sqrt(count)/25/(1+detail/3)
    # Require more spatial support for faint edges (such as a
    # translucent panel) than for compact high-contrast patches.
    strong = vision.tiles(response > threshold, 8).sum((2, 3)) >= 12
    faint = vision.tiles(response > .8*threshold, 8).sum((2, 3)) >= 8
    return ((strong[:, 1:] & strong[:, :-1]).any() or (strong[1:] & strong[:-1]).any()
            or connected(faint, 7) or connected(faint.T, 7))


def translated_edge(reference, sample, active):
    """A translation can leave two narrow opposing edges.

    Along a short straight segment the signed step repeats. Subtract
    its scatter and discount edges present in both images. Require
    opposite responses across the displacement, without moving a frame.
    """
    def mean(strip):
        total = np.pad(strip.cumsum(0, dtype=np.float64), ((1, 0), (0, 0)))
        return (total[12:]-total[:-12])/12

    def displaced(a, b, mask):
        valid = mask[:, 2:] & mask[:, 1:-1] & mask[:, :-2]
        before = (a[:, 2:]-a[:, :-2])*valid
        after = (b[:, 2:]-b[:, :-2])*valid
        change = after-before
        step = mean(change)
        scatter = np.sqrt(np.maximum(0, mean(change**2)-step**2))
        shared = mean(np.minimum(np.abs(before), np.abs(after)))
        strong = np.abs(step)-scatter > 13*(1+shared/5)
        rise, fall = strong & (step > 0), strong & (step < 0)
        return (rise.any(axis=1) & fall.any(axis=1)).any()

    # The distance between old and new edges can exceed the segment
    # length. A colored head can move with almost no change in luma.
    for channel in range(3):
        a = reference[..., channel].astype(np.float32)
        b = sample[..., channel].astype(np.float32)
        if displaced(a, b, active) or displaced(a.T, b.T, active.T):
            return True
    return False


def moved(reference, sample, active):
    """Coherent displacement along an existing edge, without alignment."""
    r, s = vision.luma(reference), vision.luma(sample)
    for axis, slope in enumerate(np.gradient((r+s)*.5)):
        valid = active.copy()
        middle = np.swapaxes(valid, 0, axis)
        middle[1:-1] &= middle[:-2] & middle[2:]
        middle[[0, -1]] = False
        gradient = vision.tiles(slope*valid, 8)
        diff = vision.tiles((s-r)*valid, 8)
        cov = (gradient*diff).mean((2, 3)) - gradient.mean((2, 3))*diff.mean((2, 3))
        shift = cov/np.maximum(64, gradient.var((2, 3))+16)
        for sign in (1, -1):
            edge = np.swapaxes(sign*shift > .8, 0, axis)
            if (edge[:, :-1] & edge[:, 1:]).any():
                return True
    return False


def different(reference, sample, noise, active=None):
    if reference.shape != sample.shape or reference.dtype != np.uint8:
        raise ValueError("Invalid calibration frame")
    light, color = residual(reference, sample, active)
    if contour(vision.smooth(light, 1), max(8, .85*noise)):
        return True
    if active is None:
        if faded(reference, sample):
            return True
    elif moved(reference, sample, active) or translated_edge(reference, sample, active):
        return True
    average = vision.tiles(vision.smooth(light, 2), 8).mean((2, 3))
    return (np.abs(average).max() > (7 if active is None else 10)
            or vision.tiles(color, 8).mean((2, 3)).max() > 10)


def check_cast(reference, image, structure, scene, active, spec, size):
    """Only a consistent cast on and off the plate can explain color drift."""
    outside = active & ~vision.scene_mask(dict(corners=spec["corners"], roi=spec["corners"]), size)
    stable = outside & (structure.min(axis=2) >= 32) & (structure.max(axis=2) <= 215)
    if stable.sum() < 256:
        return False
    ratios = np.median(scene[stable]/structure[stable], axis=0)
    if np.any(ratios <= 0):
        return False
    cast = ratios/np.median(ratios)
    if np.abs(cast-1).max() > .13:
        return False
    difference = np.median(image-reference*ratios, axis=(0, 1))
    return np.ptp(difference) <= 12
