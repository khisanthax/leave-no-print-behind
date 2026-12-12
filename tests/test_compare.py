"""Synthetic smooth plates with persistent highlights and actual JPEG round trips."""

import io
import unittest
import time
from unittest.mock import patch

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
        camera = patch("lnpb.worker.cameras.snapshot", self.photo)
        camera.start()
        self.addCleanup(camera.stop)

    def photo(self, camera, origin, spec, since):
        self.sample += 1
        return render(self.sample, **self.options.get(camera["name"], {})), self.sample, time.time(), None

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

    def test_grain_under_a_matching_panel(self):
        # A neutral panel erases repeatable detail. Its signed color
        # differences average to zero in the larger comparison windows.
        y, x = np.mgrid[:256, :256]
        for grain in (15*(2*((x//2+y//2) % 2)-1), np.random.default_rng(1234).normal(0, 15, x.shape)):
            surface = np.where((x > 50) & (x < 235), 110 + grain, 110)
            r = np.uint8(np.repeat(surface[..., None], 3, axis=2))
            sample = r.copy()
            sample[90:195, 100:191] = 110
            self.assertTrue(compare.changed(r, sample, 3))
            sample[90:195, 100:191] = np.roll(r, 2, axis=1)[90:195, 100:191]
            self.assertTrue(compare.changed(r, sample, 3))

    def test_low_contrast_silhouettes(self):
        ref = np.full((256, 256, 3), 110, np.uint8)
        for bounds in ((48, 70, 194, 181), (148, 75, 156, 201), (20, 134, 239, 140)):
            frame = Image.fromarray(ref)
            ImageDraw.Draw(frame).rectangle(bounds, fill=(120,)*3)
            with self.subTest(bounds=bounds):
                self.assertTrue(compare.changed(ref, np.asarray(frame), 4))

    def test_stationary_light_on_hidden_head(self):
        mask = vision.visible_mask(dict(hidden=[27, 28, 35, 36]))
        ref = np.full((256, 256, 3), 110, np.uint8)
        ref[102:151, 103:152] = 195
        sample = np.uint8(np.where(mask[..., None], ref*1.08, ref))
        self.assertFalse(compare.changed(ref, sample, 3, mask))
        sample[102:151, 103:109] = 120
        self.assertTrue(compare.changed(ref, sample, 3, mask))

    def test_glare_needs_projective_cells_even_when_area_is_implicit(self):
        corners = [[.34, .23], [.66, .23], [.95, .90], [.05, .90]]
        for x, y, radius in ((256, 217, 18), (213, 130, 10), (256, 303, 20)):
            results = []
            for options in ({}, dict(area=[0, 0, 8, 8])):
                spec = dict(corners=corners, **options)
                def shot(*args):
                    self.sample += 1
                    rng = np.random.default_rng(self.sample)
                    frame = Image.new("RGB", (512, 384), (42,)*3)
                    draw = ImageDraw.Draw(frame)
                    draw.polygon([(a*511, b*383) for a, b in corners], fill=(115,)*3)
                    draw.ellipse((x-radius, y-radius, x+radius, y+radius), fill="white")
                    pixels = np.asarray(frame) + rng.normal(0, 1.5, (384, 512, 3))
                    frame = Image.fromarray(np.uint8(np.clip(pixels, 0, 255)))
                    return frame, self.sample, time.time(), None
                self.sample = 0
                with patch("lnpb.worker.cameras.snapshot", shot):
                    view = worker.capture_view((dict(name="top", snapshot_url="/cam"), spec),
                                               "http://localhost", time.time(), "calibrate", [dict(top=spec)])
                results.append(worker.check_view(view, spec, "0_0", None))
            self.assertEqual(*results)
            if radius == 18:
                self.assertTrue({43, 44, 51, 52} <= results[0])
            if radius == 10:
                self.assertTrue(results[0])

    def test_oblique_rails(self):
        ref = np.full((256, 256, 3), 110, np.uint8)
        for angle in np.arange(0, 91, 15):
            x, y = np.rint(95*np.array([np.cos(np.radians(angle)), np.sin(np.radians(angle))])).astype(int)
            image = Image.fromarray(ref)
            ImageDraw.Draw(image).line((128-x, 128-y, 128+x, 128+y), fill=(120,)*3, width=5)
            with self.subTest(angle=angle):
                self.assertTrue(compare.changed(ref, np.asarray(image), 4))

    def test_unstable_empty_setup_replaces_whole_pair_once(self):

        def transient(camera, *args):
            self.options["top"] = dict(shift=45 if self.sample == 1 else 0)
            return self.photo(camera, *args)

        with patch("lnpb.worker.cameras.snapshot", transient):
            self.f.calibrate()
        self.assertEqual(self.sample, 4)
        self.f.inspect()

    def test_bad_alternate_quality_cannot_hide_obstruction_action(self):
        view = worker.View(dict(name="top"), (), (), 0)
        errors = [vision.Unusable("Poor lighting"), vision.Obscured("Localized change")]
        with patch("lnpb.worker.check_view", side_effect=errors):
            with self.assertRaisesRegex(vision.Obscured, "Localized"):
                worker.match([view], [self.f.views, self.f.views], {})

    def test_subpixel_sampling_on_patterned_strip(self):
        y, x = np.mgrid[:256, :256]

        def strip(offset):
            value = 115 + 40*np.sin((x+offset)*.85)*(abs(x-128) < 52) + 9*np.sin(y*.63)
            return np.uint8(np.repeat(value[..., None], 3, axis=2))

        ref, current = strip(0), strip(.5)
        self.assertFalse(compare.changed(ref, current, 12))
        self.assertTrue(compare.changed(ref, np.roll(ref, 2, axis=1), 12))
        current[45:101, 77:175] = (106, 118, 123)
        self.assertTrue(compare.changed(ref, current, 12))

    def test_grain_does_not_hide_a_low_contrast_rail(self):
        rng = np.random.default_rng(1234)
        value = rng.normal(110, 13, (256, 256))
        ref = np.uint8(np.repeat(value[..., None], 3, axis=2))
        for end in (70, 155, 226):
            frame = Image.fromarray(ref)
            ImageDraw.Draw(frame).line((28, 70, 226, end), fill=(120,)*3, width=5)
            self.assertTrue(compare.changed(ref, np.asarray(frame), 3))
            self.assertTrue(compare.changed(ref, np.asarray(frame), 17))
