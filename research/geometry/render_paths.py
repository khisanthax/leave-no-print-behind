"""Compare projected occupied volumes and indexed material at low image cost."""

import cv2 as cv
import numpy as np

from projector import SHAPE, bounds, grid, iou, project, raster


def dilate(m, r):
    return cv.dilate(m, cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * r + 1,) * 2))


def segments(a, p, side, h):
    if not len(a):
        return np.zeros(SHAPE, "uint8")
    u = project(grid(a[:, :2], a[:, 4], h, side), p)
    v = project(grid(a[:, 2:4], a[:, 4], h, side), p)
    mask = raster(v, 1)
    long = np.max(np.abs(u - v), 1) > 1.5
    if long.any():
        lines = (
            np.rint(np.stack([u[long], v[long]], 1)).clip(-5000, 5000).astype("int32")
        )
        cv.polylines(mask, lines, False, 1, 1)
    return cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((3, 3), "uint8"))


def render(a, meta, p, stage=1.0):
    top = float(a[:, 4].max())
    h = top * stage
    b = a[a[:, 4] <= h + 0.001]
    if len(b) == 0:
        b = a[a[:, 4] == a[:, 4].min()]
    side = meta["side"]
    shape = SHAPE
    out = {
        n: np.zeros(shape, "uint8")
        for n in ("box", "polygon", "slabs", "flat", "solid", "skin", "aux")
    }
    objects = []
    for n in np.unique(b[:, 5]):
        item = b[b[:, 5] == n]
        xy = np.vstack([item[:, :2], item[:, 2:4]])
        x, y, u, v = bounds(xy)
        z = float(item[:, 4].max())

        def prism(pts, z0, z1):
            q = np.vstack([project(grid(pts, w, h, side), p) for w in [z0, z1]])
            return cv.convexHull(np.rint(q).astype("int32"))

        rect = np.float32([[x, y], [u, y], [u, v], [x, v]])
        pts = xy if n < 0 else np.float32(meta["objects"][int(n)])
        cv.fillConvexPoly(out["box"], prism(rect, 0, z), 1)
        cv.fillConvexPoly(out["polygon"], prism(pts, 0, z), 1)
        cv.fillConvexPoly(out["flat"], prism(pts, 0, 0), 1)
        # One convex outline per occupied layer, preserving changing height and size.
        seq = np.split(item, np.flatnonzero(np.diff(item[:, 7])) + 1)
        for layer in seq:
            hull = cv.convexHull(np.vstack([layer[:, :2], layer[:, 2:4]])).reshape(
                -1, 2
            )
            high = float(layer[:, 4].max())
            index = int(layer[0, 7])
            low = meta["layers"][index - 1] if index > 0 else 0
            cv.fillConvexPoly(
                out["slabs"], prism(hull, max(0, min(low, high)), high), 1
            )
        foreground = segments(item, p, side, h)
        out["solid"] |= foreground
        objects.append(foreground)
    out["skin"] = segments(b[np.isin(b[:, 6], [1, 3, 4, 5])], p, side, h)
    out["aux"] = segments(b[np.isin(b[:, 6], [3, 4, 5])], p, side, h)
    out["margin"] = dilate(out["solid"], 6)
    out["objects"] = np.asarray(objects)
    return out


def projection_errors(m, t):
    if not np.any(t):
        return {}
    x = cv.morphologyEx(m, cv.MORPH_GRADIENT, np.ones((3, 3), "uint8"))
    y = cv.morphologyEx(t, cv.MORPH_GRADIENT, np.ones((3, 3), "uint8"))
    if not x.any():
        return dict(iou=0.0, precision=0.0, recall=0.0)

    def center(q):
        return np.mean(np.argwhere(q), 0)

    def edge(a, b):
        return cv.distanceTransform(1 - b, cv.DIST_L2, 5)[a > 0]

    err = np.r_[edge(x, y), edge(y, x)]
    hit = int((m & t).sum())
    return dict(
        iou=iou(m, t),
        precision=hit / int(m.sum()),
        recall=hit / int(t.sum()),
        centroid=float(np.linalg.norm(center(m) - center(t))),
        contour=float(np.mean(err)),
        edge95=float(np.percentile(err, 95)),
        top=abs(int(np.where(t)[0].min()) - int(np.where(m)[0].min())),
    )


def thumbnail(thumb, region):
    out = np.zeros(SHAPE, "uint8")
    visible = np.uint8(thumb[:, :, 3] > 70)
    if not visible.any() or not region.any():
        return out
    x, y, w, h = cv.boundingRect(visible)
    i, j, u, v = cv.boundingRect(region)
    out[j : j + v, i : i + u] = cv.resize(
        visible[y : y + h, x : x + w], (u, v), interpolation=cv.INTER_NEAREST
    )
    return out
