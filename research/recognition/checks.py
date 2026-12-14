"""Offline mechanism tests. No real data, network connection or model required."""

import tempfile
import unittest
from pathlib import Path

import numpy as np

from experiments import label
from prepare import check_image, definitions, indices
from surface import inspect, screen
from vision import fit, measure, patch_map, projection


class ResearchChecks(unittest.TestCase):
    def test_order(self):
        for n in range(4, 16):
            sample = indices(list(range(n)))
            self.assertEqual(sample, sorted(set(sample)))
            self.assertEqual(len(sample), 4)
        for source in ([1, 3, 2, 4], [0, 0, 2, 3], [0, 1, 2]):
            with self.assertRaises(ValueError):
                indices(source)

    def test_placeholder(self):
        with self.assertRaises(ValueError):
            check_image(np.full((20, 30, 3), 128, "uint8"))

    def test_missing_gt(self):
        z = np.zeros((10, 10), "uint8")
        self.assertIsNone(measure(z, z))
        self.assertEqual(measure(z, z + 1)["iou"], 0)

    def test_empty_patch_bank(self):
        z = np.zeros((16, 16, 384), "f")
        self.assertFalse(patch_map(z, np.zeros((100, 100)), z).any())
        self.assertEqual(fit((None, None), (None, None)), (0, None))

    def test_limits(self):
        self.assertEqual(screen(dict(gaps=2, base="localized"), "P"), "U")
        for base in ("scene", "disturbed", "unknown"):
            self.assertEqual(screen(dict(gaps=0, base=base), "E"), "U")

    def test_repetition(self):
        a = np.zeros((120, 200, 3), "uint8")
        z = np.ones(a.shape[:2], "uint8")
        self.assertEqual(inspect(a, [a, a.copy()], z, z)[0], "U")
        self.assertEqual(inspect(a, [a], z, z)[0], "U")

    def test_no_vacuous_return(self):
        a = np.random.default_rng(17).integers(32, 209, (350, 600, 3), "uint8")
        bed = np.zeros(a.shape[:2], "uint8")
        bed[175:] = 1
        scene = np.ones_like(bed)
        b = a.copy()
        b[10, 10] = 0
        outside = np.zeros_like(bed)
        outside[20:50, 30:65] = 1
        self.assertEqual(inspect(a, [a, b], bed, scene)[0], "E")
        for mask in [np.zeros_like(bed), outside]:
            self.assertEqual(inspect(a, [a, b], bed, scene, mask)[0], "U")
        c = a.copy()
        c[20:50, 30:65] = 255
        b = c.copy()
        b[0, 0] = 1
        self.assertNotEqual(inspect(a, [c, b], bed, scene)[0], "E")

    def test_geometry(self):
        self.assertIsNone(projection([], None, None, (10, 10)))
        with self.assertRaises(ValueError):
            label([[[1, 2], [3, 4]]], (350, 600))
        with tempfile.TemporaryDirectory() as folder:
            f = Path(folder) / "sample.txt"
            f.write_text(
                "G90\n; max_z_height: 10.2\nEXCLUDE_OBJECT_DEFINE NAME=x POLYGON=[[0,2],[2,0],[4,1]]\n"
            )
            p, h = definitions(f)
            self.assertEqual((len(p), h), (1, 10.2))
            f.write_text("EXCLUDE_OBJECT_DEFINE NAME=x POLYGON=[[0,1],[NaN,5],[0,2]]")
            with self.assertRaises(ValueError):
                definitions(f)


if __name__ == "__main__":
    unittest.main()
