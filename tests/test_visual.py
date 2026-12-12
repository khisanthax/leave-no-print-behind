"""Product-level image decisions using synthetic cameras and the real worker."""

import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import ImageDraw

from lnpb import RELEASE, vision
from lnpb.cameras import stamp
from lnpb.settings import blind_cells, plate_config
from lnpb.worker import TemporaryCameraError, run

from .scenes import QUADS, scene


class VisualAcceptance(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.config = self.root/"profiles.json"
        self.req = dict(socket="test", origin="http://localhost", release=RELEASE,
                        profile="plate", data=str(self.root), profiles=str(self.config))
        self.cameras = [dict(name=n, enabled=True, uid=n, snapshot_url="/"+n) for n in QUADS]
        self.views = {n: {"corners": q} for n, q in QUADS.items()}
        self.head = dict(top=0, side=0)
        self.item = {}
        self.reads = []
        self.offset = 0
        self.light = 1
        self.fault = None
        for name, fake in (("lnpb.worker.cameras.snapshot", self.snapshot),
                           ("lnpb.worker.cameras.check_queue", lambda _: None),
                           ("lnpb.worker.cameras.rpc", lambda *_: {"webcams": self.cameras}),
                           ("lnpb.worker.time.sleep", lambda _: None)):
            mock = patch(name, new=fake)
            mock.start()
            self.addCleanup(mock.stop)

    def snapshot(self, camera, origin, spec, since):
        n = camera["name"]
        self.reads.append(n)
        if self.fault:
            self.fault(n)
        image = scene(angle=n, frame=len(self.reads), exposure=self.light,
                      offset=self.offset, item=self.item.get(n, "empty"))
        # A rail and head entirely outside the plate. Moving the rail models
        # a changed gantry/Z arrangement with identical bed crop geometry.
        draw = ImageDraw.Draw(image)
        x = 70 + 130*self.head[n]
        draw.rectangle((0, 8, 479, 14), fill=(138, 138, 138))
        draw.rectangle((x, 2, x+48, 26), fill=(28, 39, 27))
        return image, float(len(self.reads)), time.time()

    def calibrate(self, append=False):
        self.config.write_text(json.dumps(dict(version=1, profiles={"plate": {"cameras": self.views}})))
        result = run(dict(self.req, action="calibrate", append=append), self.root)
        self.req["capture"] = result["digest"]
        (self.root/"reference.npz").replace(self.root/"reference-plate.npz")
        return result

    def inspect(self):
        return run(dict(self.req, action="inspect"), self.root)

    def test_fixed_bed_and_moving_bed(self):
        self.calibrate()
        self.light = 1.12
        self.inspect()
        self.head["top"] = 1
        with self.assertRaisesRegex(vision.Obscured, "arrangement"):
            self.inspect()
        self.head["top"] = 0
        self.offset = 3
        with self.assertRaises(vision.Obscured):
            self.inspect()

    def test_positions_must_match_as_a_set(self):
        self.calibrate()
        old = self.req["capture"]
        self.head.update(top=1, side=1)
        self.assertEqual(self.calibrate(append=True)["positions"], 2)
        self.assertNotEqual(old, self.req["capture"])
        self.inspect()
        self.head["top"] = 0
        with self.assertRaises(vision.Obscured):
            self.inspect()
        self.head["side"] = 0
        self.inspect()
        self.head.update(top=2, side=2)
        with self.assertRaises(vision.Obscured):
            self.inspect()

    def test_low_contrast_rail_displacement_outside_crop(self):
        def view(x, level, frame):
            im = scene(frame=frame)
            draw = ImageDraw.Draw(im)
            draw.rectangle((0, 0, 479, 34), fill=(62,)*3)
            draw.rectangle((x, 3, x+120, 30), fill=(level,)*3)
            return vision.scene_view(im)
        for level in (78, 82, 86):
            reference = view(60, level, 1)
            self.assertFalse(vision.scene_changed(reference, view(60, level, 2)))
            for shift in (6, 48, 170):
                with self.subTest(level=level, shift=shift):
                    self.assertTrue(vision.scene_changed(reference, view(60+shift, level, 2)))

    def test_emulated_bed_height_change(self):
        from PIL import Image
        reference = vision.scene_view(scene(angle="side"))
        image = Image.fromarray(reference)
        raised = np.asarray(image.resize((338, 254)).crop((9, 7, 329, 247)))
        self.assertTrue(vision.scene_changed(reference, raised))

    def test_complementary_views_and_unseen_strip(self):
        self.views["top"]["hidden"] = [42, 43]
        self.views["side"]["hidden"] = [0, 1]
        self.assertEqual(blind_cells(self.views), [])
        self.calibrate()
        self.inspect()
        self.item["side"] = "small"
        with self.assertRaisesRegex(vision.Obscured, "side"):
            self.inspect()
        self.views["side"]["hidden"].append(42)
        self.assertEqual(blind_cells(self.views), [42])
        self.views["top"] = dict(corners=QUADS["top"], area=[0, 0, 5, 8])
        self.views["side"] = dict(corners=QUADS["side"], area=[4, 0, 8, 8])
        self.assertEqual(blind_cells(self.views), [])
        self.views["top"]["area"][2] = 3
        self.assertEqual(len(blind_cells(self.views)), 8)

    def test_known_head_and_partial_tile_boundary(self):
        spec = {"area": [0, 0, 5, 8], "hidden": list(range(0, 64, 8))}
        mask = vision.visible_mask(spec)
        rng = np.random.default_rng(87)
        empty = rng.normal(100, 6, (256, 256, 3)).astype(np.uint8)
        empty[~mask] = 0
        vision.quality(empty, mask)
        self.assertIsNone(vision.changed(empty, empty, mask))
        other = empty.copy()
        other[2:32, 4:15] = 90
        self.assertIsNotNone(vision.changed(empty, other, mask))
        other[mask] = 255
        with self.assertRaises(ValueError):
            vision.quality(other, mask)

    def test_partial_fields_share_a_physical_map(self):
        # The top view sees only the left side. The oblique camera sees
        # the right, with overlap. Use physical corner order in both.
        self.views["top"] = {"area": [0, 0, 5, 8],
                             "corners": [[.08, .1], [.605, .1], [.605, .9], [.08, .9]]}
        self.views["side"] = {"area": [3, 0, 8, 8],
                              "corners": [[.43, .2], [.78, .2], [.94, .85], [.39, .85]]}
        self.assertEqual(blind_cells(self.views), [])
        self.calibrate()
        self.inspect()
        self.item["top"] = "red"
        with self.assertRaisesRegex(vision.Obscured, "top"):
            self.inspect()
        self.item.clear()
        self.item["side"] = "red"
        with self.assertRaisesRegex(vision.Obscured, "side"):
            self.inspect()

    def test_transient_scene_and_stable_veto(self):
        self.calibrate()
        self.reads.clear()

        def hand(n):
            if n == "side":
                self.head[n] = int(self.reads.count(n) == 2)

        self.fault = hand
        self.inspect()
        self.assertEqual(self.reads.count("side"), 4)
        self.fault = None
        self.reads.clear()
        self.item["top"] = "small"
        with self.assertRaises(vision.Obscured):
            self.inspect()
        self.assertEqual(self.reads.count("top"), 2)

    def test_retry_replaces_all_pairs(self):
        self.calibrate()
        self.reads.clear()

        def outage(n):
            if n == "top":
                self.fault = None
                raise OSError("synthetic camera interruption")

        self.fault = outage
        self.inspect()
        self.assertEqual(sorted(self.reads), ["side"]*4 + ["top"]*3)
        self.reads.clear()
        self.fault = lambda n: (_ for _ in ()).throw(OSError())
        with self.assertRaises(TemporaryCameraError):
            self.inspect()
        self.assertEqual(self.reads.count("top"), 2)

    def test_retry_discards_the_previous_clear_view(self):
        self.calibrate()
        self.reads.clear()

        def outage(n):
            if n == "side" and self.reads.count(n) > 2:
                self.item["side"] = "large"
            if n == "top" and self.reads.count(n) == 1:
                raise OSError()

        self.fault = outage
        with self.assertRaises(vision.Obscured):
            self.inspect()
        self.assertEqual(self.reads.count("side"), 4)

    def test_approval_bound_to_archive_and_camera(self):
        self.calibrate()
        file = self.root/"reference-plate.npz"
        original = file.read_bytes()
        self.calibrate()
        current = file.read_bytes()
        file.write_bytes(original)
        with self.assertRaisesRegex(ValueError, "Calibration changed"):
            self.inspect()
        file.write_bytes(current)
        self.cameras[0]["uid"] = "replacement"
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.inspect()

    def test_clock_detection_and_invalid_mask(self):
        now = time.time()
        headers = {"X-Timestamp": now}
        with self.assertRaisesRegex(ValueError, "timing"):
            stamp(headers, "auto", now)
        headers.update({"X-UStreamer-Online": "true", "X-UStreamer-Grab-Begin-Timestamp": 123,
                        "X-UStreamer-Send-Timestamp": 123.02})
        self.assertEqual(stamp(headers, "auto", now)[0], 123)
        for mask in ([-1], [64], [True], list(range(64))):
            self.views["top"]["hidden"] = mask
            self.config.write_text(json.dumps(dict(version=1, profiles={"plate": {"cameras": self.views}})))
            with self.assertRaises(ValueError):
                plate_config(self.config, "plate")
