"""Comparison behavior belongs to the approved view in each saved position."""

import hashlib
import json
import unittest
from unittest.mock import patch

import numpy as np

from lnpb import compare, worker

from . import test_compare, test_visual


class ArchiveModels(unittest.TestCase):
    def setUp(self):
        self.f = test_visual.VisualAcceptance()
        self.f.setUp()
        self.addCleanup(self.f.doCleanups)
        self.side = self.f.views.pop("side")
        self.archive = self.f.root/"reference-plate.npz"
        self.smooth = True

        def snapshot(camera, *args):
            image, frame, wall, source = self.f.snapshot(camera, *args)
            if self.smooth and camera["name"] == "top":
                image = test_compare.render(int(frame))
            return image, frame, wall, source

        camera = patch.object(worker.cameras, "snapshot", snapshot)
        camera.start()
        self.addCleanup(camera.stop)

    def read(self):
        with np.load(self.archive, allow_pickle=False) as archive:
            return dict(archive)

    def write(self, frames):
        np.savez(self.archive, **frames)
        self.f.req["capture"] = hashlib.sha256(self.archive.read_bytes()).hexdigest()

    def test_model_is_bound_to_the_recaptured_position(self):
        self.f.calibrate()
        legacy = self.read()
        legacy["noise0_0"] = legacy.pop("lighting0_0")
        legacy["metadata"] = json.dumps(dict(json.loads(str(legacy["metadata"])), format=3))
        self.write(legacy)
        with patch.object(compare, "check", wraps=compare.check) as check:
            self.assertTrue(self.f.inspect()["covered"])
            self.assertFalse(check.call_args.kwargs.get("local", False))

        self.f.calibrate(append=True)
        mixed = self.read()
        for key in ("noise0_0", "bed0_0", "scene0_0"):
            np.testing.assert_array_equal(mixed[key], legacy[key])
        self.assertEqual(json.loads(str(mixed["metadata"]))["format"], 4)
        self.assertNotIn("lighting0_0", mixed)
        self.assertIn("lighting1_0", mixed)
        self.assertNotIn("noise1_0", mixed)

        self.f.calibrate(position=1)
        current = self.read()
        self.assertNotIn("noise0_0", current)
        self.assertIn("lighting0_0", current)
        for key in ("lighting1_0", "bed1_0", "scene1_0"):
            np.testing.assert_array_equal(current[key], mixed[key])
        with patch.object(compare, "check", wraps=compare.check) as check:
            self.assertTrue(self.f.inspect()["covered"])
            self.assertTrue(check.call_args.kwargs["local"])

        self.smooth = False
        self.f.calibrate(position=1)
        strict = self.read()
        self.assertNotIn("noise0_0", strict)
        self.assertNotIn("lighting0_0", strict)
        with patch.object(compare, "check", side_effect=AssertionError):
            self.assertTrue(self.f.inspect()["covered"])

    def test_new_archive_cannot_run_as_an_old_calibration(self):
        self.f.calibrate()
        frames = self.read()
        metadata = json.loads(str(frames["metadata"]))
        self.assertEqual(metadata["format"], 4)
        frames["metadata"] = json.dumps(dict(metadata, format=3))
        self.write(frames)
        with self.assertRaisesRegex(ValueError, "calibration format"):
            self.f.inspect()

    def test_conflicting_model_in_an_alternate_position_invalidates_archive(self):
        self.f.calibrate()
        self.f.calibrate(append=True)
        frames = self.read()
        frames["noise1_0"] = frames["lighting1_0"]
        self.write(frames)
        with self.assertRaisesRegex(ValueError, "Conflicting comparison"):
            self.f.inspect()

    def test_strict_and_smooth_cameras_share_one_position(self):
        self.f.views["side"] = self.side
        self.f.calibrate()
        frames = self.read()
        self.assertNotIn("lighting0_0", frames)
        self.assertNotIn("noise0_0", frames)
        self.assertIn("lighting0_1", frames)
        with patch.object(compare, "check", wraps=compare.check) as check:
            self.assertTrue(self.f.inspect()["covered"])
            check.assert_called_once()
            self.assertEqual(check.call_args.args[0].identity["name"], "top")
            self.assertTrue(check.call_args.kwargs["local"])
