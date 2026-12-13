"""Mechanics and fault regressions only. Real scenes decide usefulness."""

import unittest

import numpy as np
from PIL import Image

from . import completion, real_evidence as study
from .scenes import QUADS
from .test_compare import render


class FieldExperiment(unittest.TestCase):
    def setUp(self):
        self.spec = {"corners": QUADS["top"]}

    def sample(self, kind="", mark=None):
        def image(seed, contrast):
            im = render(seed, kind if seed > 2 else "")
            if contrast is None:
                return im
            rgb = np.array(im)
            square = np.full((120, 175, 3), 105, dtype=int)
            square[30:82, 24:151] += contrast
            square += np.random.default_rng(seed).integers(-1, 2, (120, 175, 1))
            rgb[110:230, 150:325] = square
            return Image.fromarray(rgb)

        low, high = mark or (None, None)
        a, b, c, d, e = [image(i, low if i < 3 else high) for i in range(1, 6)]
        binding = completion.Binding("job", "plate", "rev", "park", ("test",), (a.size,))
        frames, _ = study.reference(study.view((a, b), self.spec, "test"), self.spec)
        return (study.view((d, e), self.spec, "test"), self.spec, frames,
                completion.simulate(binding, [c]), binding)

    def test_no_action_from_missing_or_stale_inputs(self):
        view, spec, frames, photo, binding = self.sample()
        for item in (photo.jpeg, None, photo._replace(verified=False),
                     photo._replace(binding=binding._replace(job="other"))):
            result, votes = study.probe(view, spec, frames, item, binding, valid=True)
            self.assertEqual(result, ("match", "unavailable", "match"))
            self.assertFalse(votes)
        result, votes = study.probe(view, spec, frames, photo, binding, valid=False)
        self.assertEqual(result.baseline, "stale")
        self.assertFalse(votes)

    def test_implicit_projection_and_vetoes(self):
        inputs = self.sample("panel")
        result, signals = study.probe(*inputs, valid=True)
        self.assertEqual(result.baseline, "localized")
        self.assertEqual(set(signals), {"scene", "rank", "contour"})
        for signal in signals.values():
            for veto in ("quality", "localized", "scene", "stale", "coverage", "disturbed"):
                self.assertEqual(study.decision(veto, signal), veto)

    def test_stationary_mark_brightening(self):
        for mark in ((16, 21), (11, 15)):
            result, signals = study.probe(*self.sample(mark=mark), valid=True)
            self.assertEqual(result.baseline, "match")
            self.assertEqual(len(signals), 3)
            for signal in signals.values():
                self.assertEqual(study.decision(result.baseline, signal), "match")

    def test_hidden_or_rim_only_evidence(self):
        a = np.full((256, 256, 3), 105, np.uint8)
        b = a.copy()
        b[:4, 2:200] = 170
        for method in ("rank", "contour"):
            self.assertEqual(study.pattern(a, b, [b, b], method).vote, "uncertain")
            hidden = np.zeros(a.shape[:2], bool)
            self.assertFalse(study.pattern(a, b, [b, b], method, hidden).selected.any())

    def test_mask_boundary_and_positive_path(self):
        a = np.full((256, 256, 3), 105, np.uint8)
        b = a.copy()
        b[:, :128] = 180
        valid = np.indices(a.shape[:2])[1] >= 128
        for method in ("rank", "contour"):
            hidden = study.pattern(a, b, [b, b], method, valid)
            self.assertFalse(hidden.selected.any())
            part = b.copy()
            part[40:180, 162:215] = 32
            signal = study.pattern(a, part, [part, part], method, valid)
            self.assertEqual(study.decision("match", signal), "supported")
            self.assertEqual(study.pattern(a, part, [part, a], method, valid).vote,
                             "uncertain")
