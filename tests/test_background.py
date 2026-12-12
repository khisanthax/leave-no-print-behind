"""Independent wall lighting and geometry controls inside the automatic region."""
import unittest

import numpy as np
from PIL import Image, ImageFilter

from lnpb import lighting, vision


class StructureMask(unittest.TestCase):
    spec = dict(corners=[[.12, .60], [.85, .60], [.96, .96], [.04, .96]])

    @staticmethod
    def scene(shadow=0, head=0, rail=0, tower=False):
        y, x = np.indices((240, 320))
        wall = 185 - 65*np.exp(-((y-79-.09*x-shadow)/8)**2)
        frame = np.repeat(wall.astype(np.uint8)[..., None], 3, 2)
        frame[144:] = 105
        frame[33+rail:46+rail] = 51
        frame[23:67, 67+head:106+head] = [164, 88, 59]
        if tower:
            # Challenging tip only. The base and all bed pixels match.
            frame[63:116, 199:210] = [49, 93, 118]
        return frame

    def test_diffuse_shadow_and_displacements(self):
        a = self.scene()
        envelope = vision.scene_mask(self.spec)
        plate = vision.scene_mask(dict(self.spec, roi=self.spec["corners"]))
        for shift in (-6, 9):
            for change in ({}, dict(head=6), dict(rail=4), dict(tower=True)):
                b = self.scene(shift, **change)
                with self.subTest(shift=shift, change=change):
                    m = vision.structure_mask(a, b, self.spec, None, envelope)
                    self.assertTrue(m[plate].all())
                    self.assertFalse(m[~envelope].any())
                    self.assertEqual(bool(lighting.different(a, b, 6, m)), bool(change))
                    self.assertEqual(bool(vision.scene_changed(a, b, self.spec)), bool(change))
                    if not change:
                        self.assertTrue(lighting.different(a, b, 6, envelope))

    def test_resampled_geometry(self):
        def softened(**options):
            image = Image.fromarray(self.scene(**options))
            return np.asarray(image.filter(ImageFilter.GaussianBlur(1)))

        a = softened()
        envelope = vision.scene_mask(self.spec)
        for change in ({}, dict(head=6), dict(rail=4), dict(tower=True)):
            with self.subTest(change=change):
                b = softened(shadow=9, **change)
                m = vision.structure_mask(a, b, self.spec, None, envelope)
                self.assertEqual(bool(lighting.different(a, b, 6, m)), bool(change))
                self.assertEqual(bool(vision.scene_changed(a, b, self.spec)), bool(change))

    def test_soft_low_contrast_hardware_far_above_plate(self):
        envelope = vision.scene_mask(self.spec)
        for color in (163, [185, 185, 215], [160, 195, 185]):
            for radius in (1, 1.5):
                with self.subTest(color=color, radius=radius):
                    frames = []
                    for x in (160, 172):
                        image = self.scene()
                        image[50:77, x:x+60] = color
                        blurred = Image.fromarray(image).filter(ImageFilter.GaussianBlur(radius))
                        frames.append(np.asarray(blurred))
                    m = vision.structure_mask(*frames, self.spec, None, envelope)
                    self.assertTrue(lighting.different(*frames, 6, m))

    def test_explicit_region_and_new_or_missing_outline(self):
        a, b = self.scene(), self.scene(tower=True)
        mask = vision.scene_mask(self.spec)
        explicit = dict(self.spec, roi=vision.suggested_region(self.spec["corners"]))
        self.assertTrue(np.array_equal(mask, vision.structure_mask(a, b, explicit, None, mask)))
        for first, second in ((a, b), (b, a)):
            m = vision.structure_mask(first, second, self.spec, None, mask)
            self.assertTrue(m[74, 199])
            self.assertTrue(lighting.different(first, second, 6, m))
