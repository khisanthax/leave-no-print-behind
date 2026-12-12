"""Product-level image decisions using synthetic cameras and the real worker."""

import hashlib
import json
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from lnpb import RELEASE, vision
from lnpb.cameras import stamp
from lnpb.settings import blind_cells, plate_config, validate_region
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
        return image, float(len(self.reads)), time.time(), None

    def calibrate(self, append=False, **options):
        self.config.write_text(json.dumps(dict(version=1, profiles={"plate": {"cameras": self.views}})))
        result = run(dict(self.req, action="calibrate", append=append, **options), self.root)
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

    def test_separate_projections_and_occlusions(self):
        # A dark head obscures opposite corners at different rests. The
        # second camera still sees that location. Both the projected bed
        # and the active texture mask must be chosen for the same position.
        resting = 0
        def snapshot(camera, *args):
            image, stamp, wall, route = self.snapshot(camera, *args)
            if camera["name"] == "top":
                x = 392 if resting else 42
                ImageDraw.Draw(image).rectangle((x, 40, x+36, 64), fill=(0, 0, 0))
                if resting:
                    image = image.transform(image.size, Image.Transform.AFFINE, (1, 0, 0, 0, 1, -14))
            return image, stamp, wall, route

        self.views["top"]["hidden"] = [0]
        self.views["side"]["hidden"] = [1]
        second = {"top": {"corners": [[x, y+14/359] for x, y in QUADS["top"]], "hidden": [7]},
                  "side": {"corners": QUADS["side"], "hidden": [2]}}
        with patch("lnpb.worker.cameras.snapshot", snapshot):
            self.calibrate()
            resting = 1
            self.head["side"] = 1
            saved = self.calibrate(append=True, layout=second)
            self.assertEqual(saved["arrangements"], [self.views, second])
            self.reads.clear()
            self.assertTrue(self.inspect()["covered"])
            self.assertCountEqual(self.reads, ["top", "side"]*2)
            self.head["side"] = 0
            with self.assertRaises(vision.Obscured):
                self.inspect()
            resting = 0
            self.assertTrue(self.inspect()["covered"])

    def test_gap_cannot_borrow_visibility_from_another_position(self):
        for spec in self.views.values():
            spec["hidden"] = [5]
        self.calibrate()
        other = {name: dict(spec, hidden=[60]) for name, spec in self.views.items()}
        self.calibrate(append=True, layout=other)
        self.assertFalse(self.inspect()["covered"])
        fixed = {name: dict(spec, hidden=[]) for name, spec in other.items()}
        self.calibrate(position=2, layout=fixed)
        self.assertFalse(self.inspect()["covered"])
        self.views = fixed
        self.calibrate(position=1, layout=fixed)
        self.assertTrue(self.inspect()["covered"])

    def test_position_clock_or_camera_change_rejected(self):
        self.calibrate()
        for other in ({"top": self.views["top"]},
                      dict(self.views, top=dict(self.views["top"], clock="unix"))):
            with self.assertRaisesRegex(ValueError, "same cameras"):
                self.calibrate(append=True, layout=other)
        self.assertTrue(self.inspect()["covered"])

    def test_legacy_visual_archive_compatibility(self):
        self.calibrate()
        path = self.root/"reference-plate.npz"
        with np.load(path, allow_pickle=False) as archive:
            info = json.loads(str(archive["metadata"]))
            frames = {k: archive[k] for k in archive if k != "metadata"}
        info.pop("arrangements")
        for view in info["views"]:
            view["config"] = self.views[view["name"]]
        for count in (1, 2):
            info.update(format=2, positions=count)
            np.savez(path, metadata=json.dumps(info), **frames)
            self.req["capture"] = hashlib.sha256(path.read_bytes()).hexdigest()
            if count == 1:
                self.assertTrue(self.inspect()["covered"])
            else:
                with self.assertRaisesRegex(ValueError, "individual views"):
                    self.inspect()

    def test_region_validation_and_relevant_configuration(self):
        for region in ([], [[0, 0], [1, 1]], [[0, 0], [1, 1], [.4, .4]],
                       [[0, 0], [1, 1], [1, 0], [.1, 1]], [[0, 0], [1, 1], [1, 0], [0, 0]],
                       [[0, 0], [1, 1], [2, 0]], [[0, 0], [1, 1], [1, float("nan")]]):
            with self.subTest(region=region), self.assertRaises(ValueError):
                validate_region(region)
        self.views["side"]["roi"] = [[.1, .1], [.95, .05], [.92, .8], [.5, .5], [.1, .93]]
        self.calibrate()
        self.inspect()
        self.views["side"]["roi"][0][0] = .2
        self.config.write_text(json.dumps(dict(version=1, profiles={"plate": {"cameras": self.views}})))
        with self.assertRaisesRegex(ValueError, "configuration"):
            self.inspect()

    def test_emulated_bed_height_change(self):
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

    def test_separately_lit_parked_head_and_changing_plate_light(self):
        self.views["top"]["hidden"] = [0]

        def snapshot(camera, *args):
            image, stamp, wall, route = self.snapshot(camera, *args)
            if camera["name"] == "top":
                ImageDraw.Draw(image).rectangle((42+dx, 40, 72+dx, 64), fill=color)
            return image, stamp, wall, route

        with patch("lnpb.worker.cameras.snapshot", snapshot):
            for color in ((190, 190, 190), (114, 60, 180)):
                self.light, dx = 1, 0
                self.calibrate()
                for self.light in (.88, 1.08, 1.12):
                    with self.subTest(color=color, exposure=self.light):
                        dx = 0
                        self.assertTrue(self.inspect()["covered"])
                        dx = 4
                        with self.assertRaises(vision.Obscured):
                            self.inspect()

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

    def test_disturbance_cannot_hide_another_cameras_stable_veto(self):
        self.calibrate()
        self.head["top"] = 1
        wide = dict(self.views["side"], roi=[[0, 0], [1, 0], [1, 1], [0, 1]])
        self.calibrate(append=True, layout=dict(self.views, side=wide))
        self.head["top"] = 0
        self.reads.clear()

        def snapshot(camera, *args):
            # A forbidden retry would now see a clear plate.
            self.item["top"] = "small" if self.reads.count("top") < 2 else "empty"
            image, stamp, wall, route = self.snapshot(camera, *args)
            if camera["name"] == "side" and self.reads.count("side") == 2:
                ImageDraw.Draw(image).rectangle((10, 30, 43, 90), fill="white")
            return image, stamp, wall, route

        with patch("lnpb.worker.cameras.snapshot", snapshot), self.assertRaisesRegex(vision.Obscured, "top"):
            self.inspect()
        self.assertCountEqual(self.reads, ["top", "side"]*2)

    def test_stable_object_and_motion_in_wider_alternate_view(self):
        self.calibrate()
        wide = dict(self.views["side"], roi=[[0, 0], [1, 0], [1, 1], [0, 1]])
        self.calibrate(append=True, layout=dict(self.views, side=wide))
        self.reads.clear()
        self.item["side"] = "small"

        def snapshot(camera, *args):
            image, stamp, wall, route = self.snapshot(camera, *args)
            if camera["name"] == "side" and self.reads.count("side") == 2:
                ImageDraw.Draw(image).rectangle((3, 70, 22, 100), fill=(223, 101, 30))
            return image, stamp, wall, route

        with patch("lnpb.worker.cameras.snapshot", snapshot), self.assertRaises(vision.Obscured):
            self.inspect()
        self.assertCountEqual(self.reads, ["top", "side"]*2)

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

    def test_failed_camera_does_not_erase_another_cameras_veto(self):
        self.calibrate()
        self.reads.clear()

        def outage(n):
            if n == "side" and self.reads.count("side") == 1:
                raise OSError("brief disconnect")
            if n == "top":
                self.item[n] = "large" if self.reads.count(n) <= 2 else "empty"

        self.fault = outage
        with self.assertRaisesRegex(vision.Obscured, "top"):
            self.inspect()
        self.assertCountEqual(self.reads, ["side", "top", "top"])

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
