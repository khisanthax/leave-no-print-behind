"""Offline-only invariants and a byte-for-byte passive worker round trip."""

import hashlib
import io
import time
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image

from lnpb import worker
from . import completion as abc, test_visual
from .completion_trials import picture, render, setup, view


class Completion(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.camera, cls.frames, cls.expected = setup(3, 31)
        raw = render(cls.camera, "steady", "panel", 1)
        cls.b = abc.simulate(cls.expected, [picture(cls.camera, raw, 32)])
        cls.empty = view(cls.camera, render(cls.camera, "steady"), 44)
        cls.part = view(cls.camera, raw, 46)

    def check(self, current, b, fresh=True, expected=None):
        return abc.compare(current, self.camera.spec, self.frames, fresh=fresh,
                           expected=expected or self.expected, photo=b)

    def test_same_part_and_matched_removal(self):
        self.assertEqual(self.check(self.part, self.b),
                         ("localized", "supported", "localized"))
        self.assertEqual(self.check(self.empty, self.b), ("match", "returned", "match"))

    def test_missing_untrusted_or_stale_b_is_neutral_on_both_outcomes(self):
        old = self.expected
        bad = b"damaged"
        examples = [None, self.b.jpeg, self.b._replace(jpeg=bad),
                    self.b._replace(jpeg=bad, digest=hashlib.sha256(bad).digest()),
                    self.b._replace(verified=False),
                    abc.simulate(old, [Image.new("RGB", old.sizes[0], "black")])]
        for change in (dict(job="older"), dict(profile="other"), dict(revision="old"),
                       dict(position="other"), dict(cameras=("different",))):
            examples.append(self.b._replace(binding=old._replace(**change)))
        for frame, status in ((self.part, "localized"), (self.empty, "match")):
            # Exercise the full comparator once for each baseline, then
            # isolate B handling without re-running the same AC image.
            self.assertEqual(abc.baseline(frame, self.camera.spec, self.frames, fresh=True), status)
            with patch.object(abc, "baseline", return_value=status):
                for photo in examples:
                    self.assertEqual(self.check(frame, photo), (status, "unavailable", status))

    def test_freshness_quality_and_other_vetoes_win(self):
        self.assertEqual(self.check(self.part, self.b, False), ("stale", "unavailable", "stale"))
        frozen = self.empty._replace(bed=(self.empty.bed[0],)*2, scene=(self.empty.scene[0],)*2)
        self.assertEqual(self.check(frozen, self.b), ("quality", "unavailable", "quality"))
        moved = view(self.camera, self.camera.render("repeat", "head", "", 0), 70)
        result = self.check(moved, self.b)
        self.assertNotEqual(result.baseline, "match")
        self.assertEqual(result.baseline, result.augmented)
        other = view(self.camera, render(self.camera, "steady", "post"), 75)
        self.assertEqual(self.check(other, self.b).augmented, "localized")

    def test_local_return_is_not_global_clearance(self):
        a = np.full((256, 256, 3), 125, np.uint8)
        b = a.copy()
        b[30:80, 24:94] = 54
        c = a.copy()
        c[145:215, 139:228] = 54
        self.assertEqual(abc.evidence(a, b, (c, c)), "returned")
        self.assertEqual(abc.evidence(a, b, (c, b)), "uncertain")
        with patch.object(abc, "evidence", return_value="returned"):
            self.assertEqual(self.check(self.part, self.b), ("localized", "returned", "localized"))

    def test_fixed_marking_and_crop_edge_cannot_stand_in_for_a_part(self):
        a = np.full((256, 256, 3), 105, np.uint8)
        a[95:113, 115:195] = 191
        b = a.copy()
        b[95:113, 115:195] = 208
        self.assertEqual(abc.evidence(a, b, (b, b)), "uncertain")
        rim = a.copy()
        rim[:4, 2:200] = 170
        self.assertEqual(abc.evidence(a, rim, (rim, rim)), "uncertain")
        # Strong new edges away from the mark still vote.
        b[140:170, 60:199] = 181
        self.assertEqual(abc.evidence(a, b, (b, b)), "supported")

    def test_shared_light_boundary_remains_an_ambiguity(self):
        a = np.full((256, 256, 3), 145, np.uint8)
        shade = a.copy()
        shade[50:180, 70:170] = 120
        # A persistent shadow can resemble a print, even on an empty bed.
        # Capture this limitation so it stays visible in future reviews.
        self.assertEqual(abc.evidence(a, shade, (shade, shade)), "supported")
        self.assertEqual(abc.evidence(a, shade, (a, a)), "returned")

    def test_current_passive_sheet_includes_only_second_thumbnails(self):
        f = test_visual.VisualAcceptance()
        f.setUp()
        self.addCleanup(f.doCleanups)
        f.calibrate()
        archive = f.root/"reference-plate.npz"
        before = archive.read_bytes()
        names = ("side", "top")
        sizes = ((1280, 720), (640, 480))
        identity = abc.Binding("prior", "plate", "rev", "park", names, sizes)
        source = [Image.new("RGB", size, color) for size, color in zip(sizes, ("red", "blue"))]
        seen = dict.fromkeys(names, 0)

        def snapshot(camera, *args):
            name = camera["name"]
            seen[name] += 1
            image = source[names.index(name)].copy()
            if seen[name] == 1:
                image.paste("green", (0, 0, image.width, image.height))
            return image, float(seen[name]), time.time(), None

        with patch.object(worker.cameras, "snapshot", snapshot):
            worker.run(dict(f.req, action="completed"), f.root)
        data = (f.root/"completed.jpg").read_bytes()
        photo = abc.simulate(identity, source)
        self.assertEqual(data, photo.jpeg)
        self.assertEqual(seen, {"side": 2, "top": 2})
        self.assertEqual(archive.read_bytes(), before)
        with Image.open(io.BytesIO(data)) as image:
            self.assertEqual(image.size, (720, 885))
        for i, name in enumerate(names):
            camera = dict(name=name, size=sizes[i])
            self.assertIsNone(abc.panel(data, identity, i, camera))
            self.assertIsNone(abc.panel(photo, identity, 1-i, camera))
            tile = abc.panel(photo, identity, i, camera)
            self.assertEqual(tile.size, ((720, 405), (640, 480))[i])
            self.assertGreater(tile.getpixel((100, 100))[i*2], 240)
