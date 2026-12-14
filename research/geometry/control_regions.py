"""Offline controls to distinguish object evidence from coincident scene changes."""

import cv2 as cv
import numpy as np

from reference_trials import target
from render_paths import dilate


def supports(shape, masks, truth=None):
    out = {
        "padded": shape,
        "appearance": masks["sam"],
        "intersection": shape & masks["sam"],
        "seeded": masks["sam_objects"],
        "grab": masks["grab_geo"],
    }
    if "growth_geo" in masks:
        out["combined"] = masks["growth_geo"]
        out["combined_appearance"] = out["combined"] & masks["sam"]
    if truth is not None:
        out["annotated"] = truth
        for pixels in (0, 4, 8, 16):
            out["outside_" + str(pixels)] = shape & (1 - dilate(truth, pixels))
    return out


def region_calls(images, regions, pair):
    a = np.uint8(images["a"].mean(0))
    for name, mask in regions.items():
        decision, where, detail = target(
            a, images["b"], pair, mask, images["bed"], images["scene"]
        )
        yield name, decision, where, detail


def edges(mask):
    return cv.morphologyEx(mask, cv.MORPH_GRADIENT, np.ones((3, 3), "uint8"))


def soft_prior(appearance, shape, seeded):
    """Keep independently observed components. Try a fallback for empty proposals."""
    if not appearance.any():
        return seeded.copy()
    boundary = dilate(appearance, 4)
    return appearance | (seeded & shape & boundary)


def orient(p):
    """Return an effective pinhole hypothesis. Z relative to a zero-height bed."""
    yaw, tilt, roll, cx, cy, f, d, beta, k = p
    sn, cs = np.sin(yaw), np.cos(yaw)
    u = np.array([cs, sn, 0])
    v = np.array([-sn, cs, 0])
    z = np.array([0.0, 0.0, 1.0])
    a = -np.sin(tilt) * v - np.cos(tilt) * z
    b = np.cos(tilt) * v - np.sin(tilt) * z
    R = np.stack(
        [np.cos(roll) * u - np.sin(roll) * a, np.sin(roll) * u + np.cos(roll) * a, b]
    )
    C = -R.T @ np.array([(cx - 300) * d / f, (cy - 175) * d / f, d])
    return dict(
        x_mm=C[0],
        y_mm=C[1],
        z_mm=C[2],
        distance_mm=np.linalg.norm(C),
        yaw_deg=np.degrees(yaw),
        tilt_deg=np.degrees(tilt),
        roll_deg=np.degrees(roll),
        fx_grid=f,
        hfov_deg=np.degrees(2 * np.arctan(300 / f)),
        vfov_deg=np.degrees(2 * np.arctan(175 / f)),
        height_coupling=beta,
        radial=k,
        center_x=cx,
        center_y=cy,
    )


def surface_errors(points, mask):
    if not points or not mask.any():
        return []
    dist = cv.distanceTransform(np.uint8(mask == 0), cv.DIST_L2, 5)
    return [float(dist[y, x]) for x, y in points]
