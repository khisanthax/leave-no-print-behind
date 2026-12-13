"""Do not confuse visible silhouettes with validated physical coverage."""
import unittest

from lnpb import settings
from .fixed_views import FixedView


class Complementary(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.views = [FixedView(False), FixedView(True)]

    def outcomes(self, part, y):
        return [v.outcome(part, .25, y) for v in self.views]

    def test_seam_height_and_orientation(self):
        missing = settings.blind_cells({v.name: v.spec for v in self.views})
        self.assertEqual(missing, list(range(24, 40)))
        # These placements share the exact same XY center. Tall and deep
        # parts project into view. A broad, shallow part can vanish entirely.
        self.assertEqual(self.outcomes("post", .5), ["localized", "localized"])
        self.assertEqual(self.outcomes("rail", .5), ["localized", "localized"])
        self.assertEqual(self.outcomes("panel", .5), ["match", "match"])

    def test_only_one_camera_sees_the_panel(self):
        self.assertEqual(self.outcomes("panel", .25), ["localized", "match"])
        self.assertEqual(self.outcomes("panel", .75), ["match", "localized"])
