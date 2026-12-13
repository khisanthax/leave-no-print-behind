"""Offline partial-view challenges. Never creates a printer profile."""
from collections import Counter
from itertools import product

import numpy as np
from PIL import Image, ImageDraw

from lnpb import compare, settings, vision, worker
from .test_regions import projector, pixel


# Width, depth and height as fractions of the bed width (square fixture).
PARTS = {
    "post": (.06, .06, .32),
    "panel": (.44, .10, .015),
    "rail": (.06, .44, .035),
    "block": (.22, .22, .18),
    "open": (.25, .18, .12),
}
SIZE = (640, 480)


class FixedView:
    """Perspective camera cropped at its near edge. Both views use physical XY."""

    def __init__(self, rear, rows=3):
        _, self.project = projector(180 if rear else 0, 30)
        self.name = "rear" if rear else "front"
        self.sign = -1 if rear else 1
        top, bottom = (8-rows, 8) if rear else (0, rows)
        # The bed itself continues outside the image. A tall silhouette
        # can still project above the near edge of this field of view.
        self.cut = self.project(0, self.sign*(.5-rows/8), 0)[1]
        area = [0, top, 8, bottom]
        self.spec = {"area": area, "corners": [
            list(map(float, self.point(x, y/8, 0)))
            for x, y in ((0, top), (1, top), (1, bottom), (0, bottom))]}
        settings.validate_views({self.name: self.spec})
        self.key = worker.projection(self.spec)
        empty = self.pair(0)
        self.check(empty, None)
        beds = [d[self.key] for d in empty.bed]
        self.ref = {}
        noise = compare.calibration(*beds, vision.visible_mask(self.spec))
        if noise is not None:
            self.ref["lighting0_0"] = noise
        for name, (a, b) in (("bed", beds), ("scene", empty.scene)):
            self.ref[name+"0_0"] = np.uint8((a.astype(np.uint16)+b)//2)
        if self.check(self.pair(2), self.ref):
            raise ValueError("Clipped empty control")

    def point(self, x, y, z):
        u, v = self.project(x-.5, .5-y, z)
        return .5 + 1.50*(u-.5), 1.0 + 2.7*(v-self.cut)

    def render(self, seed, part, x, y):
        im = Image.new("RGB", SIZE, (188, 186, 181))
        draw = ImageDraw.Draw(im)
        draw.rectangle((0, 30, SIZE[0], 52), fill=(47, 46, 53))

        def face(vertices, color):
            draw.polygon([pixel(self.point(*p), SIZE) for p in vertices], fill=color)

        face([(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0)], (105, 106, 112))
        if part:
            width, depth, height = PARTS[part]
            # Clamp the center to keep the entire part on the plate.
            x = np.clip(x, width/2, 1-width/2)
            y = np.clip(y, depth/2, 1-depth/2)
            color = (57, 83, 101) if x < .5 else (208, 196, 164)
            side = tuple(c-24 for c in color)
            boxes = [(x, y, width, depth)]
            if part == "open":
                boxes = [(x+sign*(width/2-.025), y, .05, depth) for sign in (-1, 1)]
                boxes.append((x, y-depth/2+.025, width, .05))
            for cx, cy, w, d in boxes:
                left, right = cx-w/2, cx+w/2
                far, near = cy-self.sign*d/2, cy+self.sign*d/2
                edge = left if cx > .5 else right
                face([(edge, far, 0), (edge, near, 0), (edge, near, height),
                      (edge, far, height)], side)
                face([(left, near, 0), (right, near, 0), (right, near, height),
                      (left, near, height)], side)
                face([(left, far, height), (right, far, height), (right, near, height),
                      (left, near, height)], color)
        noise = np.random.default_rng(seed).normal(0, 1.6, (SIZE[1], SIZE[0], 1))
        return Image.fromarray(np.uint8(np.clip(np.asarray(im)+noise, 0, 255)))

    def pair(self, seed, part=None, x=.5, y=.5):
        frames = [self.render(i, part, x, y) for i in (seed, seed+1)]
        return worker.View(dict(name=self.name, size=list(SIZE)),
                           tuple({self.key: vision.crop_bed(im, *self.key)} for im in frames),
                           tuple(vision.scene_view(im) for im in frames), 0)

    def check(self, view, frames):
        return worker.check_view(view, self.spec, "0_0", frames)

    def outcome(self, part, x, y):
        try:
            clipped = self.check(self.pair(2, part, x, y), self.ref)
            return "uncertain" if clipped else "match"
        except (vision.Disturbed, vision.Unusable):
            return "uncertain"
        except vision.Obscured as exc:
            return "localized" if "Localized" in str(exc) else "scene"
        except ValueError:
            return "uncertain"


def challenge():
    cameras = [FixedView(False), FixedView(True)]
    print("Unseen cells:", settings.blind_cells({v.name: v.spec for v in cameras}))
    for part in PARTS:
        counts = Counter()
        # Include the seam itself. Row centers alone missed the worst gap.
        for row, x in product((*range(8), 3.5), (.25, .75)):
            a, b = [v.outcome(part, x, (row+.5)/8) for v in cameras]
            counts[a, b] += 1
        print(part, dict(counts), flush=True)


if __name__ == "__main__":
    challenge()
