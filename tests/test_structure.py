"""A smooth bed, a fixed bright marking and a head just above the bed."""

import io
import unittest

import numpy as np
from PIL import Image

from lnpb import compare, vision, worker

from .scenes import QUADS


SPEC = {"corners": QUADS["top"]}
GRID = worker.projection(SPEC)


def capture(seed, contrast=18, shift=0, part=None, exposure=1., jpeg=False):
    pixels = np.full((360, 480, 3), 120.)
    pixels[:4] = 40
    pixels[4:32, 60+shift:181+shift] += contrast
    pixels[132:220, 69:82] = 215
    pixels[160:220, 82:108] = 215
    if part:
        width, height, color = part
        pixels[95:95+height, 150:150+width] += color
    pixels *= exposure
    pixels += np.random.default_rng(seed).normal(0, 1.25, pixels.shape)
    image = Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))
    if jpeg:
        data = io.BytesIO()
        image.save(data, "JPEG", quality=82)
        image = Image.open(data).convert("RGB")
    crops = {key: vision.crop_bed(image, *key) for key in (GRID, (GRID[0], True))}
    return crops, vision.scene_view(image)


def pair(seed=3, **options):
    beds, scenes = zip(*(capture(i, **options) for i in (seed, seed+1)))
    return worker.View(dict(name="top", size=[480, 360]), beds, scenes, 0)


def reference(**options):
    view = pair(seed=1, **options)
    worker.check_view(view, SPEC, "0_0", None)
    beds = [crops[GRID] for crops in view.bed]
    noise = compare.calibration(*beds, None)
    if noise is None:
        raise AssertionError("Fixture requires a calibrated smooth surface")

    def average(a, b):
        return np.uint8((a.astype(np.uint16)+b)//2)

    return dict(lighting0_0=noise, bed0_0=average(*beds), scene0_0=average(*view.scene))


class Structure(unittest.TestCase):
    def test_head_shift_above_the_plate(self):
        for contrast in (20, 24, 40, 60):
            frames = reference(contrast=contrast)
            worker.check_view(pair(contrast=contrast), SPEC, "0_0", frames)
            for shift in ((6, 12) if contrast < 40 else (3, 6)):
                with self.subTest(contrast=contrast, shift=shift), \
                        self.assertRaisesRegex(vision.Obscured, "arrangement"):
                    worker.check_view(pair(contrast=contrast, shift=shift), SPEC, "0_0", frames)

    def test_wide_and_chromatic_head_shifts(self):
        for jpeg in (False, True):
            for contrast, shift in ((18, 20), ((0, 0, 40), 6), ((22, -11, 0), 48)):
                options = dict(contrast=contrast, jpeg=jpeg)
                frames = reference(**options)
                with self.subTest(jpeg=jpeg, contrast=contrast):
                    worker.check_view(pair(**options), SPEC, "0_0", frames)
                    with self.assertRaisesRegex(vision.Obscured, "arrangement"):
                        worker.check_view(pair(shift=shift, **options), SPEC, "0_0", frames)

    def test_similar_luminance_different_color(self):
        for jpeg in (False, True):
            frames = reference(jpeg=jpeg)
            for width, height in ((184, 105), (9, 125), (215, 6)):
                for color in ((18, -9, 0), (22, -11, 0), (0, 0, 24)):
                    part = (width, height, color)
                    with self.subTest(jpeg=jpeg, part=part), self.assertRaisesRegex(vision.Obscured, "Localized"):
                        worker.check_view(pair(jpeg=jpeg, part=part), SPEC, "0_0", frames)

    def test_global_exposure_around_stationary_markings(self):
        for jpeg in (False, True):
            frames = reference(jpeg=jpeg)
            for exposure in (.88, .90, .92, 1., 1.08, 1.10, 1.12):
                with self.subTest(jpeg=jpeg, exposure=exposure):
                    clipped = worker.check_view(pair(jpeg=jpeg, exposure=exposure), SPEC, "0_0", frames)
                    self.assertFalse(clipped)
