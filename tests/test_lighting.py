"""Regression controls for matched occupied and empty synthetic exposures."""

import contextlib
import io
import unittest
from types import SimpleNamespace

import numpy as np

from lnpb import lighting

from .illumination import Camera, calibrate, check, outcomes


class Lighting(unittest.TestCase):
    def test_first_pair_and_matching_empty_control(self):
        for index, trials in (
            (0, [(1, "warm", 6, "post", "matched"),
                 (2, "partial", 10, "bulky", "matched"),
                 (3, "spill", 19, "open", "matched")]),
            (2, [(0, "repeat", 1, "post", "translucent"),
                 (1, "warm", 6, "post", "clear"),
                 (4, "day", 22, "panel", "translucent")]),
            (3, [(5, "glint", 28, "rail", "color")]),
        ):
            camera = Camera(index, 0)
            with contextlib.redirect_stdout(io.StringIO()):
                frames = calibrate(camera)
            self.assertIn("lighting0_0", frames)
            for group, light, placement, shape, material in trials:
                with self.subTest(camera=camera.name, light=light, shape=shape):
                    trial = 30 + 6*group
                    self.assertEqual(check(camera.pair(trial, light), camera, frames), "match")
                    view = camera.pair(trial+1+placement%5, light, shape, material, placement)
                    self.assertEqual(check(view, camera, frames), "localized")

    def test_low_contrast_translucent_panel(self):
        for seed, light, placement, control, trials in (
                (0, "day", 22, 54, (57, 111, 211, 231)),
                (4, "glint", 27, 60, (63, 128, 165, 200)),
                (4, "repeat", 2, 30, (33, 111, 333, 444))):
            camera = Camera(2, seed)
            with contextlib.redirect_stdout(io.StringIO()):
                frames = calibrate(camera)
            self.assertEqual(check(camera.pair(control, light), camera, frames), "match")
            for trial in trials:
                with self.subTest(seed=seed, trial=trial):
                    view = camera.pair(trial, light, "panel", "translucent", placement)
                    self.assertEqual(check(view, camera, frames), "localized")

    def test_white_balance_needs_support_beyond_bed(self):
        spec = Camera(0, 0).spec
        ref = np.full((240, 320, 3), 160, np.uint8)
        sample = np.uint8(ref*[1.08, .97, .88])
        region = np.ones(ref.shape[:2], bool)
        self.assertFalse(lighting.check_cast(ref, sample, ref, np.zeros_like(ref), region, spec, None))
        self.assertFalse(lighting.check_cast(ref, sample, ref, ref, region, spec, None))
        self.assertTrue(lighting.check_cast(ref, sample, ref, sample, region, spec, None))
        self.assertFalse(lighting.check_cast(ref, sample, ref, sample, ~region, spec, None))

    def test_disabled_credit_never_drops_a_trial(self):
        trials = [SimpleNamespace(result=result, control=control)
                  for result in ("localized", "match", "scene", "disturbed", "quality")
                  for control in ("match", "localized")]
        self.assertEqual(outcomes(trials), (1, 2, 7))
