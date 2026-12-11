"""Seeded synthetic camera observing a textured plate through a trapezoidal view."""

import numpy as np
from PIL import Image

QUADS = {"top": [[.08, .10], [.92, .10], [.92, .90], [.08, .90]],
         "side": [[.22, .20], [.78, .20], [.94, .85], [.06, .85]]}
PLATES = {"charcoal": (66, 68, 70), "gold": (154, 120, 71), "steel": (140, 142, 144)}


def scene(seed=10, angle="top", plate="charcoal", item="empty", exposure=1.,
          shadow=0., frame=1, size=(480, 360), offset=0):
    width, height = size
    gy, gx = np.mgrid[0:height, 0:width]
    tl, tr, br, bl = QUADS[angle]
    v = (gy/(height-1)-tl[1])/(bl[1]-tl[1])
    left = tl[0] + v*(bl[0]-tl[0])
    right = tr[0] + v*(br[0]-tr[0])
    u = (gx/(width-1)-left)/(right-left)
    x = np.clip((u*255+offset).round().astype(int), 0, 255)
    y = np.clip((v*255).round().astype(int), 0, 255)
    rng = np.random.default_rng(seed)
    texture = rng.normal(0, 8, (256, 256))
    texture += np.repeat(np.repeat(rng.normal(0, 6, (64, 64)), 4, 0), 4, 1)
    texture += 5*np.sin(np.arange(256)*.65)
    base = np.array(PLATES[plate])
    pix = base + texture[y, x, None]
    # Position varies across seeds, including regions close to a bed corner.
    cx, cy = (13 + seed*31 % 225, 13 + seed*17 % 224)
    radius = {"large": 35, "flat": 11, "small": 4, "matching": 12,
              "black": 16, "white": 16, "red": 16, "speck": 1}.get(item)
    if radius:
        mask = (np.abs(x-cx) <= radius) & (np.abs(y-cy) <= radius)
        color = {"black": (20, 22, 23), "white": (229, 229, 227),
                 "red": (190, 55, 38), "matching": base, "flat": base+14}.get(item, (75, 140, 176))
        pix[mask] = color
    if item == "toolhead":
        pix[(x < 105) & (y < 87)] = (36, 55, 80)
    if item == "faint_speck":
        pix[(x == cx) & (y == cy)] = base + 2
    if item == "glare":
        pix[(x-164)**2 + (y-110)**2 < 28**2] = 255
    if item == "changed_plate":
        pix = base + np.roll(texture, 17, 0)[y, x, None]
    if item == "untextured":
        pix[:] = base
    pix = pix*exposure - shadow*np.exp(-((x-100)**2+(y-95)**2)/5800)[..., None]
    pix += np.random.default_rng(frame).normal(0, 1.2, pix.shape)
    return Image.fromarray(np.uint8(np.clip(pix, 0, 255)))
