"""Fixed projected texture, independent lighting and real worker archives."""

import hashlib
import json
import unittest
from unittest.mock import patch

import numpy as np
from PIL import Image, ImageDraw

from lnpb import lighting, vision, worker
from . import test_visual


class DenseView(unittest.TestCase):
    def setUp(self):
        self.fixture = f = test_visual.VisualAcceptance()
        f.setUp()
        self.addCleanup(f.doCleanups)
        self.spec = dict(corners=[[.10, .23], [.90, .23], [.90, .96], [.10, .96]],
                         area=[0, 0, 8, 8])
        f.views = {"top": self.spec}
        self.grain = np.random.default_rng(431).normal(0, 15, (900, 1000))
        self.light, self.item = "repeat", ""
        camera = patch.object(worker.cameras, "snapshot", self.snapshot)
        camera.start()
        self.addCleanup(camera.stop)

    def snapshot(self, camera, *args):
        _, number, wall, source = self.fixture.snapshot(camera, *args)
        y, x = np.ogrid[:900, :1000]
        base = 132 + 9*x/1000 + 6*y/900
        grain = self.grain
        if self.light != "repeat":
            # Change the sampling phase of the fine finish, not the rim,
            # head, rail, part or calibration landmarks.
            grain = .4*grain + .6*np.roll(grain, 1, axis=1)
        bed = np.where(y > 206, base + grain, 176.)
        if self.item == "matched":
            bed[410:670, 370:750] = base[410:670, 370:750]
        if self.item == "substitute":
            bed[350:706, 450:485] = (base[350:706, 450:485]
                                     + np.random.default_rng(14).normal(0, 10, (356, 35)))
        if self.item == "matched-beam":
            bed[508:533, 188:816] = base[508:533, 188:816]
        if self.light == "shadow":
            bed -= 22*np.exp(-((y-470+.2*x)/152)**2)
        noise = np.random.default_rng(int(number)).normal(0, 4, bed.shape)
        image = Image.fromarray(np.uint8(bed+noise)).convert("RGB")
        pen = ImageDraw.Draw(image)
        dy = 18 if self.item == "gantry" else 0
        pen.rectangle((20, 92+dy, 965, 117+dy), fill=(49, 56, 61))
        pen.rectangle((230, 63, 318, 175), fill=(93, 105, 99))
        if self.item == "post":
            pen.rectangle((680, 101, 704, 415), fill=(166, 150, 146))
        if self.item == "rail":
            pen.rectangle((134, 759, 692, 772), fill=(115, 119, 119))
        if self.item == "glare":
            pen.ellipse((275, 285, 530, 460), fill="white")
        return image, number, wall, source

    def test_lighting_with_texture_and_structure_changes(self):
        f = self.fixture
        f.calibrate()
        self.light = "shadow"
        self.assertTrue(f.inspect()["covered"])
        for self.item in ("post", "matched", "rail", "gantry", "glare"):
            with self.subTest(item=self.item):
                reason = "arrangement" if self.item == "gantry" else "Localized"
                with self.assertRaisesRegex(vision.Obscured, reason):
                    f.inspect()

    def test_sampled_archive_and_legacy_selection(self):
        f = self.fixture
        f.calibrate()
        path = f.root/"reference-plate.npz"
        with np.load(path, allow_pickle=False) as stored:
            frames = dict(stored)
        meta = json.loads(str(frames["metadata"]))
        self.assertEqual(meta["format"], 5)
        self.assertLessEqual(frames["level0_0"], frames["lighting0_0"])
        self.assertEqual(frames["sampled0_0"].shape, (256, 256, 3))
        self.assertTrue(f.inspect()["covered"])

        def write(values):
            np.savez(path, **values)
            f.req["capture"] = hashlib.sha256(path.read_bytes()).hexdigest()

        write(dict(frames, metadata=json.dumps(dict(meta, format=4))))
        with self.assertRaisesRegex(ValueError, "format"):
            f.inspect()
        del frames["level0_0"]
        write(frames)
        with self.assertRaisesRegex(ValueError, "format"):
            f.inspect()
        del frames["sampled0_0"]
        write(dict(frames, metadata=json.dumps(dict(meta, format=4))))
        self.assertTrue(f.inspect()["covered"])
        f.calibrate(append=True)
        with np.load(path, allow_pickle=False) as stored:
            self.assertNotIn("sampled0_0", stored)
            self.assertIn("sampled1_0", stored)
            np.testing.assert_array_equal(stored["bed0_0"], frames["bed0_0"])

    def test_grain_loss_on_a_narrow_matched_print(self):
        self.grain *= .80
        self.fixture.calibrate()
        self.assertTrue(self.fixture.inspect()["covered"])
        for self.item in ("matched-beam", "substitute"):
            with self.subTest(item=self.item):
                with self.assertRaisesRegex(vision.Obscured, "Localized"):
                    self.fixture.inspect()

    def test_color_change_in_a_thin_outline_and_during_capture(self):
        active = np.ones((240, 320), bool)
        base = np.full((240, 320, 3), 110, np.uint8)
        first, second = base.copy(), base.copy()
        first[32:70, 66:69] = [141, 95, 107]
        second[32:70, 73:76] = [141, 95, 107]
        for a, b in ((first, second), (second, first), (first, base)):
            self.assertTrue(vision.color_strip(a, b, active))
            self.assertTrue(vision.scene_changed(a, b, self.spec, denoise=True, pair=True))
        diagonal = base.copy()
        for row in range(40, 68):
            diagonal[row, row+25:row+28] = [141, 95, 107]
        self.assertTrue(vision.color_strip(base, diagonal, active))
        active[:, :80] = False
        self.assertFalse(vision.color_strip(first, second, active))
        shade = first.copy()
        shade[:, 64:] = np.uint8(.74*shade[:, 64:])
        self.assertFalse(vision.color_strip(first, shade, ~active))

    def test_sampling_respects_source_boundary_and_short_axis(self):
        corners, projective = worker.projection(self.spec)
        photo = Image.new("RGB", (1001, 901), "black")
        ImageDraw.Draw(photo).rectangle((100, 207, 900, 864), fill="white")
        raw, sampled = vision.bed_grids(photo, corners, projective, True)
        self.assertEqual(raw.min(), 255)
        self.assertEqual(sampled.min(), 255)
        short = photo.resize((1500, 480))
        self.assertIsNone(vision.bed_grids(short, corners, projective, True)[1])
    def test_diffuse_glint_and_faint_contour(self):
        reference = np.full((256, 256, 3), 120, np.uint8)
        y, x = np.indices((256, 256))
        for radius in (14, 22, 28):
            glow = 26*np.exp(-((x+.3*y-164)/radius)**2 - ((y-126)/55)**2)
            plain = np.uint8(reference + glow[..., None])
            self.assertEqual(bool(lighting.weak_change(reference, (plain, plain))), radius == 14)
            for color in ([7, 7, 7], [14, -7, 0]):
                part = plain.copy()
                part[72:155, 91:193] = part[72:155, 91:193] + color
                self.assertTrue(lighting.weak_change(reference, (part, part)))
