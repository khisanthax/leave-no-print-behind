"""Perspective hypotheses on a common 600 by 350 evaluation grid."""

import math

import cv2 as cv
import numpy as np
from scipy.optimize import least_squares, minimize

SHAPE = (350, 600)


def polygon_mask(polys):
    a = np.zeros(SHAPE, "uint8")
    for p in polys:
        cv.fillPoly(a, [np.int32(p)], 1)
    return a


def iou(m, t):
    a = m > 0
    b = t > 0
    if not b.any():
        return None
    return float((a & b).sum() / (a | b).sum())


def project(xyz, p):
    # Horizontal axis, tilt, roll, relative vertical travel, radial coefficient.
    yaw, tilt, roll, cx, cy, f, d, beta, k = p
    x, y, z, h = xyz.T
    z = z - beta * h
    sn, cs = math.sin(yaw), math.cos(yaw)
    v = -sn * x + cs * y
    u = cs * x + sn * y
    a = -math.sin(tilt) * v - math.cos(tilt) * z
    b = np.maximum(d + math.cos(tilt) * v - math.sin(tilt) * z, 20)
    r = (math.cos(roll) * u - math.sin(roll) * a + (cx - 300) * d / f) / b
    s = (math.sin(roll) * u + math.cos(roll) * a + (cy - 175) * d / f) / b
    mag = f * (1 + k * (r * r + s * s))
    return np.column_stack([300 + mag * r, 175 + mag * s])


def grid(xy, z, h, side):
    return np.column_stack(
        (xy - side / 2, np.broadcast_to(z, len(xy)), np.full(len(xy), h))
    ).astype("f")


def points(a, side, h):
    return grid(a[:, 2:4], a[:, 4], h, side)


def bounds(x):
    return np.array([*x.min(0), *x.max(0)])


def raster(xy, radius=2):
    z = np.zeros(SHAPE, "uint8")
    uv = np.rint(xy).astype("int32")
    x, y = uv.T
    ok = (x >= 0) & (x < 600) & (y >= 0) & (y < 350)
    z[y[ok], x[ok]] = 1
    return cv.dilate(
        z, cv.getStructuringElement(cv.MORPH_ELLIPSE, (radius * 2 + 1,) * 2)
    )


def fit(samples, center=(290, 189), moving=1.0, yaw_hint=None):
    """Optional research fit using reviewed development material only."""
    pairs = []
    for cloud, mask in samples:
        y, x = np.nonzero(mask)
        pairs.append(
            (
                cloud[:: max(1, len(cloud) // 2400)].astype(float),
                bounds(np.column_stack([x, y])),
                cv.resize(mask, (150, 88), interpolation=cv.INTER_NEAREST),
            )
        )

    def penalty(p):
        return (
            np.array(
                [
                    (p[1] - 0.32) / 0.3,
                    p[2] / 0.12,
                    (p[5] - 430) / 180,
                    (p[6] - 380) / 170,
                    (p[7] - moving) / 0.22,
                    p[8] / 0.20,
                ]
            )
            * 6
        )

    def residual(p):
        return np.concatenate(
            [
                *(
                    np.clip(bounds(project(z, p)), [0, 0, 0, 0], [599, 349, 599, 349])
                    - b
                    for z, b, _ in pairs
                ),
                penalty(p),
            ]
        )

    lo = [-7, -0.18, -0.25, 125, 30, 160, 185, -0.18, -0.4]
    hi = [7, 1.25, 0.25, 470, 330, 850, 850, 1.25, 0.3]

    def score(p):
        if np.any(np.asarray(p) < lo) or np.any(np.asarray(p) > hi):
            return 1e4
        costs = []
        for cloud, b, target in pairs:
            xy = project(cloud, p)
            m = np.zeros((88, 150), "uint8")
            x, y = np.int32(np.rint(xy / 4)).T
            valid = (x >= 0) & (x < 150) & (y >= 0) & (y < 88)
            m[y[valid], x[valid]] = 1
            m = cv.morphologyEx(m, cv.MORPH_CLOSE, np.ones((3, 3), "uint8"))
            union = np.count_nonzero(m | target)
            costs.append(1 - np.count_nonzero(m & target) / max(1, union))
        return np.mean(costs) + np.mean(np.minimum(np.abs(residual(p)), 70)) * 0.002

    tries = []
    for yaw in np.arange(-3.14, 3.13, 0.52) if yaw_hint is None else [yaw_hint]:
        start = [yaw, 0.3, 0.0, *center, 430.0, 380.0, moving, 0.0]
        q = least_squares(
            residual,
            start,
            bounds=(lo, hi),
            max_nfev=45,
            loss="soft_l1",
            f_scale=10,
            x_scale="jac",
        ).x
        tries.append((score(q), q))
    init = min(tries, key=lambda v: v[0])[1]
    simplex = np.tile(init, (10, 1))
    simplex[1:] += np.diag([0.055, 0.035, 0.018, 3, 3, 22, 16, 0.03, 0.04])
    return minimize(
        score,
        init,
        method="Nelder-Mead",
        options={"initial_simplex": simplex, "maxiter": 240, "fatol": 0.0001},
    ).x


def view_signature(im):
    # Background selection independent of the target silhouette and file identity.
    gray = cv.cvtColor(cv.resize(im, (600, 350)), cv.COLOR_BGR2GRAY)
    mask = np.full(gray.shape, 255, "uint8")
    mask[120:, 125:475] = 0
    return cv.SIFT_create(nfeatures=600).detectAndCompute(gray, mask)


def similarity(left, right):
    a, d = left
    b, e = right
    if d is None or e is None or len(e) < 2:
        return 0
    pairs = cv.BFMatcher().knnMatch(d, e, k=2)
    return sum(
        1
        for x, y in pairs
        if x.distance < 0.78 * y.distance
        and np.linalg.norm(np.subtract(a[x.queryIdx].pt, b[x.trainIdx].pt)) < 15
    )
