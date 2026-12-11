import unittest

import numpy as np

from lnpb import vision

from .scenes import QUADS, scene


def grid(**kwargs):
    return vision.crop_bed(scene(**kwargs), QUADS[kwargs.get("angle", "top")])


class VisionTests(unittest.TestCase):
    def test_both_views_and_plates(self):
        for angle in QUADS:
            for plate in ("gold", "charcoal", "steel"):
                options = dict(plate=plate, angle=angle)
                ref = grid(**options)
                vision.quality(ref)
                light = grid(**options, exposure=1.12, shadow=9, frame=2)
                self.assertIsNone(vision.changed(ref, light))
                vision.live_pair(ref, grid(**options, frame=3))
                for item in ("large", "flat", "small", "speck", "matching", "toolhead", "changed_plate"):
                    with self.subTest(angle=angle, plate=plate, item=item):
                        view = grid(**options, item=item)
                        self.assertIsNotNone(vision.changed(ref, view))

    def test_unusable_views(self):
        for bad in (grid(item="glare"), grid(exposure=.15), grid(item="untextured")):
            with self.assertRaises(ValueError):
                vision.quality(bad)
        with self.assertRaises(ValueError):
            vision.live_pair(grid(), grid())
        with self.assertRaises(ValueError):
            vision.crop_bed(scene(size=(120, 80)), QUADS["side"])
        self.assertIsNotNone(vision.changed(grid(), grid(offset=4)))

    def test_optically_indistinguishable_control(self):
        self.assertIsNone(vision.changed(grid(), grid(item="optically_identical", frame=2)))

    def test_edge_obstruction(self):
        ref = grid()
        for y, x in ((0, 0), (0, 250), (250, 0), (250, 250)):
            candidate = np.copy(ref)
            candidate[y:y+6, x:x+6] = 180
            self.assertIsNotNone(vision.changed(ref, candidate))
