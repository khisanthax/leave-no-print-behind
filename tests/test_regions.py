"""Synthetic projection and background challenges, with no live cameras."""

import unittest
from itertools import product
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from lnpb import vision

from . import test_visual
from .scenes import QUADS, scene


def projector(azimuth, elevation, roll=0):
    """Independent pinhole model. Units are plate widths, origin at bed center."""
    a, e, r = np.deg2rad((azimuth, elevation, roll))
    right = np.array([np.cos(a), np.sin(a), 0])
    forward = np.array([-np.sin(a)*np.cos(e), np.cos(a)*np.cos(e), -np.sin(e)])
    down = np.cross(forward, right)
    rotation = np.array([[np.cos(r), -np.sin(r)], [np.sin(r), np.cos(r)]])

    def project(x, y, z):
        ray = (x, y, z) + 3*forward
        uv = rotation @ np.array([ray @ right, ray @ down]) / (ray @ forward)
        return [.5 + 1.55*uv[0], .56 + 1.93*uv[1]]

    corners = [project(x, y, 0) for x, y in ((-.5, .5), (.5, .5), (.5, -.5), (-.5, -.5))]
    return {"corners": corners}, project


def pixel(point, size=vision.SCENE):
    return tuple(round(v*(n-1)) for v, n in zip(point, size))


class Regions(unittest.TestCase):
    def test_upright_head_positions_and_displaced_gantry(self):
        # Both sides and oblique bearings. Camera elevation is independent
        # of yaw. A local expansion alone misses parts of the raised rail.
        for angles in ((0, 89), (0, 50), (0, 27), (0, 15), (35, 30), (-35, 40), (60, 60), (90, 22)):
            spec, project = projector(*angles)
            active = vision.scene_mask(spec)
            with self.subTest(angles=angles):
                for xyz in product((-.4, 0, .4), (-.4, 0, .4), (.2, .4)):
                    u, v = pixel(project(*xyz))
                    self.assertTrue(active[v, u], xyz)

                def rail(y, project=project):
                    image = Image.new("RGB", vision.SCENE, (60,)*3)
                    ends = [pixel(project(x, y, .4)) for x in (-.4, .4)]
                    ImageDraw.Draw(image).line(ends, fill=(80,)*3, width=6)
                    return np.asarray(image)

                self.assertTrue(vision.scene_changed(rail(-.3), rail(.3), spec))

    def test_rolled_camera_adjustment_and_plate_union(self):
        spec, project = projector(0, 30, 90)
        # The camera is on its side. A high carriage projects to the right.
        x, y = pixel(project(.25, 0, .6))
        self.assertFalse(vision.scene_mask(spec)[y, x])
        ref = np.full((240, 320, 3), 90, np.uint8)
        sample = ref.copy()
        sample[y-8:y+8, x-8:x+8] = 140
        spec["roi"] = [[.55, .14], [.96, .14], [.96, .92], [.55, .92]]
        self.assertTrue(vision.scene_changed(ref, sample, spec))
        # Even an adjustment omitting the left half cannot hide the plate.
        x, y = pixel(project(0, -.35, 0))
        self.assertLess(x, .55*320)
        sample = ref.copy()
        sample[y-4:y+4, x-4:x+4] = 255
        self.assertTrue(vision.scene_changed(ref, sample, spec))

    def test_moving_and_relocated_background_in_worker(self):
        fixture = test_visual.VisualAcceptance()
        fixture.setUp()
        self.addCleanup(fixture.doCleanups)
        fixture.calibrate()
        for moving in (False, True):
            fixture.reads.clear()

            def snapshot(camera, *args, moving=moving):
                image, stamp, wall, route = fixture.snapshot(camera, *args)
                if camera["name"] == "side" and (not moving or fixture.reads.count("side") % 2 == 0):
                    ImageDraw.Draw(image).ellipse((5, 42, 59, 144), fill=(250, 175, 115))
                return image, stamp, wall, route

            with patch("lnpb.worker.cameras.snapshot", snapshot):
                fixture.inspect()
                self.assertCountEqual(fixture.reads, ["side", "top"]*2)
        fixture.item["side"] = "small"
        with patch("lnpb.worker.cameras.snapshot", snapshot), self.assertRaises(vision.Obscured):
            fixture.inspect()
        self.assertEqual(len(fixture.reads), 8)

    def test_bright_background_touches_region_at_source_resolution(self):
        # Vary everything outside the region up to the last source pixel.
        # Comparing only a downsampled polygon leaks through interpolation.
        for size, angle in product(((320, 240), (480, 360), (1280, 720)), QUADS):
            with self.subTest(size=size, angle=angle):
                spec = {"corners": QUADS[angle]}
                outline = vision.suggested_region(spec["corners"])
                mask = Image.new("L", size)
                ImageDraw.Draw(mask).polygon([pixel(p, size) for p in outline], fill=255)
                image = Image.new("RGB", size, (60,)*3)
                changed = Image.composite(image, Image.new("RGB", size, "white"), mask)
                reference, current = map(vision.scene_view, (image, changed))
                self.assertFalse(vision.scene_changed(reference, current, spec, size))
                x, y = pixel(outline[0], size)
                ImageDraw.Draw(changed).rectangle((x, y, x+16, y+16), fill="white")
                self.assertTrue(vision.scene_changed(reference, vision.scene_view(changed), spec, size))

    def test_adjusted_region_meets_bed_at_first_source_row(self):
        t = test_visual.VisualAcceptance()
        t.setUp()
        self.addCleanup(t.doCleanups)
        t.views["side"]["roi"] = [[.1, 0], [.4, 0], [.48, .2], [.74, .2],
                                  [.8, 0], [.9, 0], [.97, .9], [.03, .9]]
        for mapped in (False, True):
            if mapped:
                t.views["side"]["area"] = [0, 0, 8, 8]
            t.calibrate()
            for y in (71, 72):
                def snapshot(cam, *args):
                    image, stamp, wall, route = t.snapshot(cam, *args)
                    if cam["name"] == "side":
                        ImageDraw.Draw(image).rectangle((245, 34, 295, y), fill="white")
                    return image, stamp, wall, route

                with self.subTest(mapped=mapped, row=y), patch("lnpb.worker.cameras.snapshot", snapshot):
                    if y == 71:  # Last pixel above rear edge at .20 * 359.
                        t.inspect()
                    else:
                        with self.assertRaisesRegex(vision.Obscured, "side"):
                            t.inspect()

    def test_oblique_auto_region_stops_at_the_rasterized_plate(self):
        for angles in ((35, 30), (-35, 40), (75, 22)):
            spec, _ = projector(*angles)
            size = (640, 480)
            mask = Image.new("L", size)
            for poly in (spec["corners"], vision.suggested_region(spec["corners"])):
                ImageDraw.Draw(mask).polygon([pixel(p, size) for p in poly], fill=255)
            base = Image.new("RGB", size, (70,)*3)
            white = Image.composite(base, Image.new("RGB", size, "white"), mask)
            for mapped in (True, False):
                with self.subTest(angles=angles, mapped=mapped):
                    a, b = [vision.crop_bed(im, spec["corners"], mapped) for im in (base, white)]
                    np.testing.assert_array_equal(a, b)

    def test_local_lighting_and_background_cannot_mask_an_edge(self):
        # Most of the frame is background. It cannot control gain or bias.
        spec = {"corners": [[.3, .4], [.7, .4], [.7, .8], [.3, .8]]}
        active = vision.scene_mask(spec)
        self.assertLess(active.mean(), .5)
        rng = np.random.default_rng(372)
        base = rng.integers(65, 155, (240, 320, 1))
        ref = np.zeros((240, 320, 3), dtype=np.uint8)
        ref[active] = base[active]
        shadow = np.linspace(0, 12, 240)[:, None, None]
        current = np.uint8(np.clip(base*1.13 - shadow, 0, 255))
        sample = np.full_like(ref, 255)
        sample[active] = current[active]
        self.assertFalse(vision.scene_changed(ref, sample, spec))
        # The upper edge lies at y=62. Move the shadowing object from
        # immediately outside the region across its boundary.
        sample[48:62, 110:185] = 80
        self.assertFalse(vision.scene_changed(ref, sample, spec))
        sample[58:66, 110:185] = 80
        self.assertTrue(vision.scene_changed(ref, sample, spec))

    def test_off_plate_low_contrast_head_and_frozen_bed(self):
        def view(x):
            image = scene()
            draw = ImageDraw.Draw(image)
            draw.rectangle((0, 0, 479, 34), fill=(62,)*3)
            draw.rectangle((x, 3, x+120, 30), fill=(78,)*3)
            return vision.scene_view(image)

        spec = {"corners": QUADS["top"]}
        for shift in (6, 48, 170):
            self.assertTrue(vision.scene_changed(view(60), view(60+shift), spec, (480, 360)))
        image = scene()
        other = image.copy()
        ImageDraw.Draw(other).rectangle((0, 0, 12, 359), fill="white")
        with self.assertRaisesRegex(ValueError, "Frozen"):
            vision.live_pair(*(vision.crop_bed(frame, spec["corners"]) for frame in (image, other)))
