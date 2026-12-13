"""Offline completion-photo experiment. No admission API or printer access.

A is the worker's calibrated reference. B is the optional contact sheet.
C is the same fresh pair used by check_view. No result here can open a job.
"""

import hashlib
import io
from typing import NamedTuple

import numpy as np
from PIL import Image, ImageFilter

from lnpb import compare as plate
from lnpb import vision, worker


class Binding(NamedTuple):
    # Simulated context from a verified completion. None of this is
    # recoverable from the installed worker's JPEG alone.
    job: str
    profile: str
    revision: str
    position: str
    cameras: tuple
    sizes: tuple


class Photo(NamedTuple):
    binding: Binding
    jpeg: bytes
    digest: bytes
    verified: bool = False


class Result(NamedTuple):
    baseline: str
    evidence: str
    augmented: str


def simulate(binding, images):
    """Run the existing passive thumbnail and sheet encoder in memory."""
    if tuple(im.size for im in images) != binding.sizes:
        raise ValueError("Simulated completion size mismatch")
    thumbs = []
    for source in images:
        image = source.copy()
        image.thumbnail((720, 480))
        thumbs.append(image)
    output = io.BytesIO()
    output.name = "completed.jpg"
    worker.contact_sheet(thumbs, output)
    jpeg = output.getvalue()
    return Photo(binding, jpeg, hashlib.sha256(jpeg).digest(), verified=True)


def panel(photo, expected, index, identity):
    """Unbound, damaged or differently ordered sheets provide no evidence."""
    if not isinstance(photo, Photo) or not isinstance(expected, Binding):
        return None
    if (photo.verified is not True or not all(expected) or photo.binding != expected
            or not 1 <= len(expected.cameras) <= 4
            or len(expected.cameras) != len(expected.sizes)
            or len(set(expected.cameras)) != len(expected.cameras)
            or not 0 <= index < len(expected.cameras)
            or expected.cameras[index] != identity["name"]
            or expected.sizes[index] != tuple(identity["size"])
            or hashlib.sha256(photo.jpeg).digest() != photo.digest):
        return None
    # Reproduce Pillow's aspect-ratio rounding without reading any files.
    def dimensions(size):
        width, height = size
        if not (0 < width <= 16384 and 0 < height <= 16384):
            raise ValueError("Unknown camera dimensions")
        image = Image.new("1", size)
        image.thumbnail((720, 480))
        return image.size

    sizes = [dimensions(size) for size in expected.sizes]
    with Image.open(io.BytesIO(photo.jpeg)) as sheet:
        if (sheet.format != "JPEG" or sheet.mode != "RGB" or
                sheet.size != (max(w for w, h in sizes), sum(h for w, h in sizes))):
            return None
        top = sum(h for w, h in sizes[:index])
        w, h = sizes[index]
        return sheet.crop((0, top, w, top+h))


def baseline(view, spec, frames, *, fresh, key="0_0"):
    """Use the actual per-view comparator. Time validity is a fixture input."""
    if fresh is not True:
        return "stale"
    try:
        missing = worker.check_view(view, spec, key, frames)
        return "coverage" if missing else "match"
    except vision.Disturbed:
        return "disturbed"
    except vision.Unusable:
        return "quality"
    except vision.Obscured as exc:
        if str(exc).startswith("View differs"):
            return "scene"
        return "localized" if str(exc).startswith("Localized") else "quality"
    except ValueError:
        return "quality"


def outline(empty, image):
    # Signed changes preserve edge polarity. Keep both luminance and color.
    # Do not search for a camera translation that could undo a real shift.
    delta = image.astype(np.int16) - empty
    return (vision.smooth(delta, 2) - vision.smooth(delta, 10)).astype(np.float32)


def evidence(empty, completed, current):
    """Match changed edges in place. 'returned' is local, never clearance."""
    template = outline(empty, completed)
    magnitude = np.max(np.abs(template), axis=2)
    floor = max(4., 2.5*np.percentile(magnitude, 75))
    # Require new contrast above nearby structure already present in A.
    # A second JPEG at thumbnail size can shift the edges of bright markings.
    prior = np.max(np.abs(outline(np.full_like(empty, 128), empty)), axis=2)
    prior = Image.fromarray(np.uint8(np.minimum(prior, 255)))
    nearby = np.asarray(prior.filter(ImageFilter.MaxFilter(5)))
    strong = (magnitude >= floor) & (magnitude > nearby)
    tiles = vision.tiles(strong, 8).sum((2, 3)) >= 8
    # Require adjoining patches, and abstain on widespread change.
    if (tiles.mean() > .35 or not ((tiles[1:] & tiles[:-1]).any()
                                  or (tiles[:, 1:] & tiles[:, :-1]).any())):
        return "uncertain"
    region = strong & tiles.repeat(8, 0).repeat(8, 1)
    b = template[region]
    energy = (b*b).sum()
    # Don't trust a template dominated by the boundary of the plate crop.
    # At the rim the larger smoothing window reaches outside the image.
    interior = (template**2).sum(axis=2)[10:-10, 10:-10]
    if interior[region[10:-10, 10:-10]].sum() < .5*energy:
        return "uncertain"
    votes = []
    for image in current:
        c = outline(empty, image)[region]
        # Compare A-B with A-C and explicitly test the B-C distance.
        ratio = np.sqrt((c*c).sum()/energy)
        agreement = (b*c).sum()/energy
        distance = np.sqrt(((b-c)**2).sum()/energy)
        if agreement > .30 and agreement > .60*ratio and distance < .85:
            votes.append("supported")
        elif ratio < .30 and abs(agreement) < .12:
            votes.append("returned")
        else:
            votes.append("uncertain")
    return votes[0] if len(votes) == 2 and votes[0] == votes[1] else "uncertain"


def compare(view, spec, frames, *, fresh, expected, photo, index=0, key="0_0"):
    """An additive research score. Never suppress any baseline hold."""
    original = baseline(view, spec, frames, fresh=fresh, key=key)
    fallback = Result(original, "unavailable", original)
    if original not in ("match", "localized"):
        return fallback
    try:
        image = panel(photo, expected, index, view.identity)
        if image is None:
            return fallback
        p = worker.projection(spec)
        completed = vision.crop_bed(image, *p)
        scene = vision.scene_view(image)
        plate.quality(completed, scene, vision.visible_mask(spec), vision.scene_mask(spec, image.size))
        if plate.clipped_cells(completed, spec):
            return fallback
        result = evidence(frames["bed"+key], completed, [shot[p] for shot in view.bed])
    except (OSError, ValueError, TypeError, IndexError, KeyError, OverflowError,
            Image.DecompressionBombError):
        return fallback
    extra = original == "match" and result == "supported"
    return Result(original, result, "supported" if extra else original)
