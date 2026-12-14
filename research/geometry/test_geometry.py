"""Supplementary fault checks, never physical performance evidence."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from control_regions import orient, soft_prior, surface_errors
from deposition import describe, parse
from guidance import associate
from projector import SHAPE, grid, project
from reference_trials import screening, select_reference, target
from render_paths import projection_errors, render, thumbnail

START = """G90
T0
M83
G1 X0 Y0 E-1
EXCLUDE_OBJECT_DEFINE NAME=test POLYGON=[[0,0],[3,0],[3,3],[0,3]]
EXCLUDE_OBJECT_START NAME=test
;LAYER_CHANGE
;Z:0.2
G1 Z0.2
;TYPE:Outer wall
"""
END = """EXCLUDE_OBJECT_END NAME=test
END_PRINT
G1 X100 E13
; printable_area = 0x0,20x0,20x20,0x20
"""
POSE = [0, 0.35, 0, 300, 175, 400, 320, 1, 0]


class Checks(unittest.TestCase):
    def test_provenance(self):
        from replay import eligible

        self.assertTrue(eligible(dict(verified=True, chronological=True)))
        for value in ("false", 1, None, False):
            self.assertFalse(eligible(dict(verified=value, chronological=True)))
            self.assertFalse(eligible(dict(verified=True, chronological=value)))
        self.assertFalse(eligible({}))

    def test_gallery_size(self):
        from identity import labeled_jobs

        gold = {"a": np.ones(SHAPE), "b": np.zeros(SHAPE)}
        with self.assertRaises(ValueError):
            labeled_jobs(gold, gold)
        gold["b"][1, 1] = 1
        self.assertEqual(labeled_jobs(gold, gold), ["a", "b"])

    def decode(self, body):
        with TemporaryDirectory() as folder:
            path = Path(folder, "case.txt")
            path.write_text(START + body + "\n" + END, encoding="utf8")
            m, a, _ = parse(path)
            return m, a

    def test_retract(self):
        m, a = self.decode("G1 X1 E1\nG1 E-1\nG1 Z4\nG1 X2\nG1 Z.2\nG1 X6 E2")
        self.assertEqual(m["counts"]["deposit"], 2)
        np.testing.assert_allclose(a[:, 0], [0, 4])
        self.assertEqual(describe(a)[0]["outer"], 2)

    def test_layer(self):
        m, a = self.decode("G1 X1 E.1\n;LAYER_CHANGE\n;Z:.32\nG1 Z.32\nG1 X2 E.2")
        self.assertEqual(list(a[:, 6]), [1, 1])
        self.assertEqual(describe(a)[0]["layers"], 2)
        self.assertTrue(render(a, m, POSE)["slabs"].any())

    def test_arc(self):
        m, a = self.decode("G2 X2 Y0 I1 J0 E1")
        self.assertEqual(m["counts"]["arc"], 1)
        self.assertGreater(len(a), 3)
        self.assertGreater(a[:, 3].max(), 0.9)
        self.assertEqual(a[-1, 2], 2)

    def test_absolute_and_reset(self):
        _, a = self.decode(
            "M82\nG92 E10\nG1 X1 E11\nG1 X2 E11\nG1 X3 E10\nG1 E11\nG91\nG1 X2 E1"
        )
        self.assertEqual(list(a[:, 2]), [1, 5])

    def test_reject(self):
        for bad in [
            "G10",
            "G5",
            "G92 X1",
            "G1 Xbad E1",
            "G1 X3 X4 E1",
            "G1 EInf",
            "G2 X1 R1 E1",
            "T1",
            "M200",
            "G1 Znan",
        ]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.decode("G1 X1 E1\n" + bad)

    def test_support(self):
        m, a = self.decode(
            "G1 X2 E1\n;TYPE:Support interface\nG1 X15 Y12 E1\n;TYPE:Brim\nG1 X5 Y8 E.1"
        )
        self.assertEqual(describe(a)[0]["support"], 1)
        self.assertEqual(describe(a)[0]["brim"], 1)
        r = render(a, m, POSE)
        self.assertTrue((r["aux"] & (1 - r["polygon"])).any())
        np.testing.assert_array_equal(r["solid"], r["objects"][0])

    def test_projection(self):
        q = grid(np.float32([[10, 10], [10, 10]]), np.array([0, 10]), 10, 20)
        uv = project(q, POSE)
        np.testing.assert_allclose(uv[1], [300, 175])
        self.assertGreater(uv[0, 1], uv[1, 1])
        self.assertAlmostEqual(orient(POSE)["distance_mm"], 320)

    def test_missing_evidence(self):
        m = np.zeros(SHAPE, "uint8")
        c = np.zeros((*SHAPE, 3), "uint8")
        self.assertEqual(target(c, c, [c, c], 1 - m, 1 - m, 1 - m)[0], "U")
        self.assertEqual(target(c, c, [c, c + 1], m, 1 - m, 1 - m)[0], "U")
        self.assertEqual(screening(dict(calls=[["match", None, None, 1, 0]]), "E"), "U")
        self.assertIsNone(select_reference([c], [c], 1 - m, 1 - m))
        self.assertEqual(associate((None, None), (None, None), "sift"), (0, None))

    def test_geometry_is_not_a_clearance(self):
        f = np.zeros((*SHAPE, 3), "uint8")
        mask = np.ones(SHAPE, "uint8")
        self.assertEqual(target(f, f + 120, [f, f + 1], mask, mask, mask)[0], "U")

    def test_blank(self):
        m = np.zeros(SHAPE, "uint8")
        self.assertEqual(projection_errors(m, m), {})
        self.assertEqual(projection_errors(m, 1 - m)["iou"], 0)
        self.assertEqual(surface_errors([[0, 0]], m), [])
        self.assertFalse(thumbnail(np.zeros((20, 30, 4), "uint8"), 1 - m).any())
        self.assertFalse(soft_prior(m, 1 - m, m).any())


if __name__ == "__main__":
    unittest.main()
