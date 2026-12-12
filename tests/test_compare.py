"""Synthetic smooth plates with persistent highlights and actual JPEG round trips."""

import io
import unittest

import numpy as np
from PIL import Image, ImageDraw

from lnpb import compare, vision, worker

from . import test_visual


def render(seed, part="", brightness=1., glare=False, shift=0, noise=4, quality=83):
    rng = np.random.default_rng(seed)
    y, x = np.mgrid[:360, :480]
    level = 113 + 12*x/480 + 4*y/360
    base = np.repeat(level[..., None], 3, axis=2)
    image = Image.fromarray(base.astype(np.uint8))
    pen = ImageDraw.Draw(image)
    pen.rectangle((0, 0, 479, 7), fill=(40, 41, 38))
    pen.rectangle((65+shift, 8, 140+shift, 31), fill=(93, 95, 96))
    pen.line((4, 20, 4, 320), fill="white", width=3)
    # Permanent printed lettering and a small specular spot.
    pen.line((65, 120, 65, 158, 88, 158), fill="white", width=5)
    pen.ellipse((240, 272, 251, 282), fill="white")
    if glare:
        pen.ellipse((182, 160, 268, 246), fill="white")
    if part == "tower":
        pen.rectangle((312, 62, 321, 197), fill=(82, 77, 88))
    if part == "rail":
        pen.rectangle((51, 303, 306, 309), fill=(172, 172, 172))
    if part == "panel":
        pen.rectangle((147, 100, 360, 205), fill=(138, 138, 138))
    if part == "ring":
        pen.ellipse((250, 96, 355, 157), outline=(55, 56, 57), width=8)
    if part == "color":
        pen.rectangle((310, 123, 367, 210), fill=(157, 104, 138))
    if part == "edge":
        pen.rectangle((38, 205, 61, 222), fill="black")
    array = np.asarray(image)*brightness + rng.normal(0, noise, base.shape)
    output = io.BytesIO()
    Image.fromarray(np.uint8(np.clip(array, 0, 255))).save(output, "JPEG", quality=quality)
    return Image.open(output).convert("RGB")


class Smooth(unittest.TestCase):
    def setUp(self):
        self.f = test_visual.VisualAcceptance()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.f.views.pop("side")
        self.options = {}
        self.sample = 0
        from unittest.mock import patch
        camera = patch("lnpb.worker.cameras.snapshot", self.photo)
        camera.start()
        self.addCleanup(camera.stop)

    def photo(self, camera, origin, spec, since):
        import time
        self.sample += 1
        return render(self.sample, **self.options.get(camera["name"], {})), self.sample, time.time()

    def test_compressed_empty_and_parts(self):
        self.f.calibrate()
        for brightness, quality in ((1, 80), (.94, 85), (1.06, 81)):
            self.options["top"] = dict(brightness=brightness, quality=quality)
            with self.subTest(brightness=brightness):
                self.f.inspect()
        for part in ("tower", "rail", "panel", "ring", "edge", "color"):
            self.options["top"] = dict(part=part)
            before = self.sample
            with self.subTest(part=part), self.assertRaisesRegex(vision.Obscured, "Localized"):
                self.f.inspect()
            self.assertEqual(self.sample-before, 2)

    def test_smooth_rail_motion_and_glare(self):
        self.f.calibrate()
        self.options["top"] = dict(shift=55)
        with self.assertRaisesRegex(vision.Obscured, "arrangement"):
            self.f.inspect()
        self.options["top"] = dict(glare=True)
        with self.assertRaisesRegex(ValueError, "Glare"):
            self.f.calibrate()
        self.options["top"] = dict(noise=60, quality=98)
        with self.assertRaisesRegex(ValueError, "noise"):
            self.f.calibrate()

    def test_clipped_cells_require_simultaneous_coverage(self):
        self.f.views["side"] = self.f.views["top"].copy()
        self.options["top"] = dict(glare=True)
        self.f.calibrate()
        self.assertTrue(self.f.inspect()["covered"])
        self.options["side"] = dict(part="tower")
        with self.assertRaisesRegex(vision.Obscured, "Localized"):
            self.f.inspect()
        self.options["side"] = dict(glare=True)
        with self.assertRaisesRegex(ValueError, "Glare"):
            self.f.calibrate()

    def test_pair_failures_are_not_clear(self):
        spec = self.f.views["top"]
        def capture(image):
            return ({worker.projection(spec): vision.crop_bed(image, spec["corners"])}, vision.scene_view(image))
        def check(a, b):
            beds, scenes = zip(capture(a), capture(b))
            view = worker.View(dict(name="top", size=a.size), beds, scenes, 0)
            worker.check_view(view, spec, "0_0", None)
        with self.assertRaisesRegex(ValueError, "Frozen"):
            check(render(4), render(4))
        with self.assertRaises(vision.Disturbed):
            check(render(4), render(5, part="tower"))
        with self.assertRaisesRegex(ValueError, "structure"):
            check(*(Image.fromarray(np.uint8(np.random.default_rng(i).normal(120, 2, (360, 480, 3))))
                    for i in range(2)))
        with self.assertRaisesRegex(ValueError, "Lighting"):
            check(render(3, brightness=.12), render(4, brightness=.12))

    def test_seams_and_partial_coverage(self):
        bed = np.full((256, 256, 3), 120, np.uint8)
        bed[116:140, 116:140] = 255
        area = dict(area=[2, 1, 6, 7], hidden=[27])
        self.assertEqual(compare.clipped_cells(bed, area), {28, 35, 36})
