"""Run with python -m tests.illumination [--seed N].

Synthetic, single-view comparison after JPEG decoding. Dimensions are model
units on a 256-unit plate. A second exposure is evidence for the same trial.
Nothing here exercises camera timing, admission or physical qualification.
"""

import argparse
import io
import time
from collections import Counter
from typing import NamedTuple

import numpy as np
import PIL
from PIL import Image, ImageDraw, ImageFilter

from lnpb import compare, vision, worker

SIZE = (496, 376)
WIDTH, HEIGHT = SIZE
X, Y = np.meshgrid(np.arange(WIDTH, dtype=np.float32), np.arange(HEIGHT, dtype=np.float32))
U, V = X / WIDTH, Y / HEIGHT
LIGHTS = ("repeat", "warm", "partial", "spill", "day", "glint")
PARTS = ("bulky", "post", "panel", "rail", "open")
SIZES = {
    "bulky": (52, 38, 29),
    "post": (10, 10, 91),
    "panel": (106, 61, 3),
    "rail": (151, 6, 7),
    "open": (62, 70, 12),
    "scrap": (3, 2, 1),
}
COLORS = {"bright": (212, 210, 201), "black": (34, 37, 41), "color": (49, 103, 167)}
RAIL_ANGLES = (5, 22, 35, 61, 76, 109, 123, 143, 148, 161, 171, 179)
RECTANGLE = [(-.5, -.5), (.5, -.5), (.5, .5), (-.5, .5)]
BRACKET = [
    (-.5, -.5), (.14, -.5), (.43, -.28), (.5, .18), (.21, .5), (-.5, .5),
    (-.5, .33), (.12, .33), (.30, .10), (.25, -.14), (.08, -.29), (-.5, -.29),
]


def coverage(image):
    return np.asarray(image, dtype=np.float32) / 255


class Camera:
    """Fixed plate, frame and park. Light, objects and sensor noise vary independently."""

    def __init__(self, index, seed):
        self.index = index
        self.seed = seed
        self.side = index % 2
        pale = index >= 2
        self.grain = index in (1, 2)
        self.name = "-".join(("oblique" if self.side else "high", "pale" if pale else "dark",
                              "grain" if self.grain else "matte"))
        self.sensor = (3.25, 6.15, 6.1, 3.7)[index]
        self.quality = (86, 92, 92, 87)[index]
        level = (69, 83, 159, 176)[index] * self.rng().uniform(.94, 1.06)
        self.tint = np.array((1.03, 1., .945) if pale else (.98, 1., 1.04))
        self.flat = level + 6*U - 3*V + 5*np.exp(-((U-.71)**2*16 + (V-.29)**2*23))
        self.backdrop = self.plate(207 if not pale else 66)

    def rng(self, *indices):
        return np.random.default_rng([362719, self.seed, self.index, *indices])

    def project(self, x, y, z=0):
        # Project the plate plane and approximate height by vertical shear.
        a, b, c, d, e, f, g, h = self.matrix
        scale = 1 + g*x + h*y
        return ((a*x + b*y + c + (.09 if self.side else -.16)*z) / scale,
                (d*x + e*y + f - (1.22 if self.side else .34)*z) / scale)

    def plate(self, ink):
        if self.side:
            corners = [(115, 115), (366, 128), (462, 333), (32, 319)]
        else:
            corners = [(86, 81), (395, 85), (423, 343), (71, 338)]
        if self.seed:
            corners = [(WIDTH-1-x, y) for x, y in (corners[j] for j in (1, 0, 3, 2))]
        jitter = self.rng(88).integers(-6, 7, (4, 2))
        corners = [(x+int(dx), y+int(dy)) for (x, y), (dx, dy) in zip(corners, jitter)]
        self.spec = dict(corners=[[x/(WIDTH-1), y/(HEIGHT-1)] for x, y in corners], area=[0, 0, 8, 8])
        self.matrix = vision.perspective(corners)
        self.head_y = min(y for x, y in corners) - 29
        mask = Image.new("L", SIZE)
        ImageDraw.Draw(mask).polygon(corners, fill=255)
        marks = Image.new("L", SIZE)
        draw = ImageDraw.Draw(marks)
        p = self.project
        draw.line([p(4, 20), p(4, 242), p(250, 242)], fill=255, width=2)
        for k in range(21, 223, 23):
            draw.line([p(k, 242), p(k, 247)], fill=255, width=2)
        for k in (11, 17, 22):
            draw.line([p(k, 20), p(k, 30)], fill=255, width=3)
        grain = self.rng(2).normal(0, 12.2 if self.grain else 1., X.shape).astype(np.float32)
        pattern = (self.flat + grain)[..., None] * self.tint
        surface = np.where(coverage(marks)[..., None] > 0, ink, pattern)
        background = (39 + 7*V)[..., None] * np.array([1., 1.02, 1.08])
        return np.where(coverage(mask)[..., None] > 0, surface, background)

    def illumination(self, light):
        u = U if self.seed % 2 == 0 else 1-U
        shift = .04 * ((self.seed % 6)//2)
        if light == "warm":
            return (.97 + .07*(V-.5))[..., None] * np.array([1.086, 1., .90])
        if light == "day":
            return (1.02 + .31*(u-.5) + .11*(V-.5))[..., None] * np.array([.99, 1., 1.03])
        if light == "spill":
            spill = np.exp(-((u-.61+shift)**2*12 + (V-.46)**2*7)) - .4
            return 1 + spill[..., None] * np.array([.29, .17, .024])
        if light == "partial":
            return (.997 - .214/(1+np.exp(-(u+.41*V-.76+shift)*20)))[..., None]
        if light == "glint":
            return 1 + (.24*np.exp(-((u-.43+shift)**2*49 + (V-.53)**2*26)))[..., None]
        return 1.

    def silhouette(self, shape, index):
        rng = self.rng(index, 404)
        angle = rng.uniform(-.62, .72)
        cx, cy = rng.uniform(89, 168), rng.uniform(86, 172)
        if shape == "rib":
            angle = np.deg2rad(RAIL_ANGLES[index] + self.seed % 60 * 3)
            cx, cy = rng.uniform(99, 156), rng.uniform(101, 159)
            width, length, height = 168, (4.5, 6)[index % 2], 1
        else:
            width, length, height = SIZES[shape]
        if self.seed:
            width *= rng.uniform(.87, 1.12)
            length *= rng.uniform(.88, 1.1)
            height *= rng.uniform(.84, 1.1)
        if shape == "post":
            cy = max(cy, 132)
        co, si = np.cos(angle), np.sin(angle)

        def points(z):
            return [self.project(cx+x*width*co-y*length*si, cy+x*width*si+y*length*co, z)
                    for x, y in (BRACKET if shape == "open" else RECTANGLE)]

        mask = Image.new("L", SIZE)
        draw = ImageDraw.Draw(mask)
        top, base = points(height), points(0)
        for a, b, c, d in zip(base, base[1:]+base[:1], top, top[1:]+top[:1]):
            draw.polygon([a, b, d, c], fill=135)
        draw.polygon(top, fill=255)
        return mask

    def place(self, scene, shape, material, index):
        mask = self.silhouette(shape, index)
        surface = coverage(mask)
        wall = (surface > 0) & (surface < .99)
        rim = (coverage(mask.filter(ImageFilter.MinFilter(3))) < .99) & (surface > 0)
        if material not in ("faint", "clear"):
            shadow = np.roll(coverage(mask.filter(ImageFilter.GaussianBlur(3))), (2, 3), (0, 1))
            scene *= 1 - shadow[..., None] * (.052 if material == "translucent" else .123)
        if material == "matched":
            color = self.flat[..., None] * self.tint + 5
        elif material == "translucent":
            color = .73*scene + .27*np.array([134, 174, 155]) + 4
        elif material == "clear":
            color = .41*scene + .59*np.roll(scene, (1, -2), (0, 1)) + 3
            color += rim[..., None]*24
        elif material == "faint":
            contrast = (9, 11, 13)[index//4] * (-1, 1)[(index//2) % 2]
            color = self.flat[..., None] * self.tint + contrast
        else:
            color = np.full_like(scene, COLORS[material])
        if material != "faint":
            color -= wall[..., None] * (8 if material == "clear" else 14)
            color += rim[..., None] * (1 if material == "clear" else 7)
        return np.where((surface > 0)[..., None], color, scene)

    def render(self, light, shape, material, index):
        scene = self.backdrop.copy()
        if shape == "plate":
            scene = np.roll(scene, (5, -2), (0, 1))
        y = self.head_y - (6 if shape == "gantry" else 0)
        x = (312 if self.seed % 2 else 169) + (7 if shape == "head" else 0)
        scene[y-4:y+7] = (87, 85, 91)
        scene[y+5:y+7] = (148, 150, 155)
        scene[y-17:y+18, x:x+48] = (64, 72, 82)
        scene[y-11:y+8, x+8:x+39] = (155, 160, 163)
        scene[y+18:y+25, x+18:x+25] = (125, 109, 69)
        if shape == "camera":
            scene = np.roll(scene, (2, -3), (0, 1))
        elif shape == "outside":
            scene[21:144, 3:24] = (180, 40, 70)
        elif shape == "foreign":
            scene[60:207, 250:277] = (178, 121, 135)
        elif shape in SIZES or shape == "rib":
            scene = self.place(scene, shape, material, index)
        return (scene * self.illumination(light)).astype(np.float32)

    def pair(self, trial, light="repeat", shape="", material="", index=0):
        scene = self.render(light, shape, material, index)
        key = worker.projection(self.spec)

        def shot(frame):
            source = self.render(light, "bulky", "color", index) if frame and shape == "motion" else scene
            rng = self.rng(trial, frame, 781)
            pixels = source + rng.normal(0, self.sensor, source.shape).astype(np.float32)
            data = io.BytesIO()
            Image.fromarray(np.uint8(np.clip(np.rint(pixels), 0, 255))).save(data, "JPEG", quality=self.quality)
            image = Image.open(data).convert("RGB")
            return {key: vision.crop_bed(image, *key)}, vision.scene_view(image)

        beds, scenes = zip(shot(0), shot(1))
        return worker.View(dict(name=self.name, size=SIZE), beds, scenes, 0)


class Trial(NamedTuple):
    camera: str
    group: str
    light: str
    shape: str
    material: str
    index: int
    result: str
    control: str
    elapsed: float


def check(view, camera, reference):
    try:
        lost = worker.check_view(view, camera.spec, "0_0", reference)
        return "coverage" if lost else "match"
    except vision.Disturbed:
        return "disturbed"
    except vision.Unusable:
        return "quality"
    except vision.Obscured as exc:
        if str(exc).startswith("Localized"):
            return "localized"
        return "scene" if str(exc).startswith("View differs") else "quality"
    except ValueError as exc:
        if not str(exc).startswith(("Lighting", "Excessive camera noise", "Cannot see", "Frozen")):
            raise
        return "quality"


def calibrate(camera):
    # Only a disturbed calibration can use a second, complete empty pair.
    for attempt in range(2):
        view = camera.pair(attempt)
        result = check(view, camera, None)
        print(f"{camera.name} calibration {attempt+1}  {result}", flush=True)
        if result != "disturbed":
            break
    if result != "match":
        return None
    # Mirror the worker's archive in memory. Use the current comparator
    # marker only when the calibration itself selected the adaptive path.
    pair = [beds[worker.projection(camera.spec)] for beds in view.bed]
    noise = compare.calibration(*pair, vision.visible_mask(camera.spec))
    reference = {} if noise is None else {"lighting0_0": noise}
    for key, (a, b) in (("bed0_0", pair), ("scene0_0", view.scene)):
        reference[key] = np.uint8((a.astype(np.uint16) + b)//2)
    return reference


def run(camera):
    reference = calibrate(camera)
    if reference is None:
        print(f"{camera.name} skipped because calibration failed")
        return []
    rows = []

    def inspect(group, light="repeat", shape="", material="", index=0, control=""):
        # The noise stream is independent of placement and calibration.
        view = camera.pair(30+len(rows), light, shape, material, index)
        started = time.perf_counter()
        result = check(view, camera, reference)
        elapsed = 1000*(time.perf_counter()-started)
        rows.append(Trial(camera.name, group, light, shape, material, index, result, control, elapsed))
        return result

    materials = ("bright" if camera.seed % 2 else "black", "color", "matched", "translucent", "clear")
    for j, light in enumerate(LIGHTS):
        control = inspect("empty", light)
        for k, part in enumerate(PARTS):
            material = materials[(camera.index+j+k+camera.seed) % len(materials)]
            inspect("occupied", light, part, material, j*len(PARTS)+k, control)
    for change in ("head", "gantry", "camera", "plate", "foreign", "motion"):
        inspect("disturbance", shape=change)
    inspect("background", shape="outside")
    inspect("scrap", shape="scrap", material="color")
    if camera.grain:
        for index in range(len(RAIL_ANGLES)):
            inspect("faint rails", "repeat", "rib", "faint", index, rows[0].result)
    return rows


def outcomes(cases):
    detected = sum(row.result == "localized" and row.control == "match" for row in cases)
    missed = sum(row.result == "match" for row in cases)
    return detected, missed, len(cases)-detected-missed


def summary(rows):
    columns = ("match", "localized", "scene", "disturbed", "quality", "coverage")

    def heading(label, rate=""):
        print(f"{label:25} {'N':>4}" + "".join(f"{col:>11}" for col in columns) + rate)

    def counts(label, cases, rate=False):
        totals = Counter(row.result for row in cases)
        percent = f"{totals['localized']/len(cases):>11.1%}" if cases and rate else ""
        print(f"{label:25} {len(cases):4d}" + "".join(f"{totals[col]:>11}" for col in columns) + percent)

    print("\nA match on an occupied image is a miss. Only localized changes with")
    print("matching empty controls are credited to the part. A scene hold is separate.")
    heading("All comparisons")
    for group in ("empty", "occupied", "disturbance", "background", "scrap", "faint rails"):
        counts(group, [row for row in rows if row.group == group])
    for group, labels, attr in (("empty", LIGHTS, "light"), ("occupied", PARTS, "shape")):
        print()
        heading(f"{group.capitalize()} by {attr}")
        for label in labels:
            counts(label, [row for row in rows if row.group == group and getattr(row, attr) == label])
    print("\nAll occupied trials include misses and inconclusive comparisons in N.")
    for camera in ["All cameras"] + sorted({row.camera for row in rows}):
        print(f"{camera:25}    N   detected     missed  inconclusive     D/N")
        for shape in (*PARTS, "rib"):
            cases = [row for row in rows if row.shape == shape
                     and (camera == "All cameras" or row.camera == camera)]
            if cases:
                d, m, u = outcomes(cases)
                print(f"  {shape:23} {len(cases):4d} {d:10d} {m:10d} {u:13d} {d/len(cases):7.1%}")
    print("\nDiagnostic subset with matching empty controls")
    for camera in ["All cameras"] + sorted({row.camera for row in rows}):
        subset = [row for row in rows if camera == "All cameras" or row.camera == camera]
        heading(camera, "   detected")
        counts("  empty controls", [row for row in subset if row.group == "empty"])
        for shape in (*PARTS, "rib"):
            selected = [row for row in subset if row.shape == shape and row.control == "match"]
            if any(row.shape == shape for row in subset):
                counts("  " + ("faint rails" if shape == "rib" else shape), selected, rate=True)
    print("\nMisses, inconclusive inspections and empty interruptions by trial")
    for row in rows:
        if row.group in ("occupied", "faint rails") and (row.result != "localized" or row.control != "match"):
            label = "Miss" if row.result == "match" else "Unverified" if row.control != "match" else row.result
            print(f"{label:10} {row.camera} {row.light} {row.shape} {row.material} "
                  f"index {row.index}   control {row.control}")
        elif row.group in ("empty", "background") and row.result != "match":
            print(f"Empty      {row.camera} {row.light} {row.shape}   {row.result}")
        elif row.group == "disturbance" and row.result == "match":
            print(f"Miss       {row.camera} {row.shape}")
    if rows:
        p50, p95 = np.percentile([row.elapsed for row in rows], [50, 95])
        print(f"\ncheck_view only   p50 {p50:.1f} ms   p95 {p95:.1f} ms")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=0,
                        help="Nonnegative variation seed. Zero replays the first panel.")
    args = parser.parse_args()
    if args.seed < 0:
        parser.error("Use a nonnegative seed")
    print(f"Synthetic lighting panel   seed {args.seed}   Pillow {PIL.__version__}   NumPy {np.__version__}")
    rows = [trial for index in range(4) for trial in run(Camera(index, args.seed))]
    summary(rows)
    if len({row.camera for row in rows}) != 4:
        raise SystemExit("Incomplete panel. Review the failed calibrations above.")


if __name__ == "__main__":
    main()
