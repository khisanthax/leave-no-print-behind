"""Research-only mask and matching operators. All public image inputs use BGR."""

import cv2 as cv
import numpy as np


def binary(p):
    return np.asarray(p, dtype=np.uint8)


def kernel(r):
    return cv.getStructuringElement(cv.MORPH_ELLIPSE, (2 * r + 1, 2 * r + 1))


def gray(im):
    return cv.cvtColor(im, cv.COLOR_BGR2GRAY)


def resize(a, shape):
    return cv.resize(a, (shape[1], shape[0]), interpolation=cv.INTER_NEAREST)


def regions(m, minimum=16):
    n, labels, st, _ = cv.connectedComponentsWithStats(binary(m))
    return [
        (labels == i, st[i]) for i in np.argsort(-st[:, 4]) if i and st[i, 4] >= minimum
    ][:24]


def maskbox(m, margin=0):
    x, y, w, h = cv.boundingRect(binary(m))
    return (
        max(0, x - margin),
        max(0, y - margin),
        min(m.shape[1] - 1, x + w - 1 + margin),
        min(m.shape[0] - 1, y + h - 1 + margin),
    )


def measure(a, b):
    a = a > 0
    b = b > 0
    if not b.any():
        return None
    inter = (a & b).sum()
    return dict(
        iou=float(inter / (a | b).sum()),
        precision=float(inter / max(a.sum(), 1)),
        recall=float(inter / b.sum()),
    )


def normalize(a, im):
    # Signed low-frequency luminance field. Cap its influence. Color and new edges survive.
    lab1, lab2 = [
        cv.cvtColor(cv.GaussianBlur(x, (5, 5), 1), cv.COLOR_BGR2LAB).astype("f")
        for x in [a, im]
    ]
    delta = lab2 - lab1
    delta -= np.clip(np.median(delta[::5, ::5], axis=(0, 1)), [-28, -8, -8], [28, 8, 8])
    light = delta[:, :, 0]
    grid = cv.resize(light, (32, 20), interpolation=cv.INTER_AREA)
    bias = cv.resize(
        cv.GaussianBlur(grid, (5, 5), 1),
        light.shape[::-1],
        interpolation=cv.INTER_LINEAR,
    )
    resid = np.abs(light - np.clip(bias, -28, 28))
    chroma = cv.magnitude(delta[:, :, 1], delta[:, :, 2])

    def edge(x):
        return cv.Canny(binary(x[:, :, 0]), 32, 70, L2gradient=True) > 0

    old, now = edge(lab1), edge(lab2)
    new = now & (cv.dilate(binary(old), kernel(2)) == 0)
    lost = old & (cv.dilate(binary(now), kernel(2)) == 0)
    return resid, chroma, new, lost, old, light


def cleaned(x, area):
    x = cv.morphologyEx(binary(x), cv.MORPH_CLOSE, kernel(3))
    x = cv.morphologyEx(x, cv.MORPH_OPEN, kernel(1))
    keep = np.zeros_like(x)
    for m, _ in regions(x, area):
        keep[m] = 1
    return keep


def segment(a, im, mid=None, bed=None, scene=None):
    resid, chroma, novel, _, _, _ = normalize(a, im)
    near = cv.dilate(binary(novel), kernel(3)) > 0
    raw = cleaned((resid > 26) | (chroma > 13) | ((resid > 10) & near), 42)
    if bed is not None:
        rim = cv.dilate(bed, kernel(13)) > 0
        auto = np.zeros_like(bed)
        for m, _ in regions(raw & scene, 40):
            if (rim & m).sum() >= 12:
                auto[m] = 1
        return auto, raw
    # Progression is a separate task. Moving machinery can have larger changes than a print.
    h, w = raw.shape
    y, x = np.mgrid[0:h, 0:w]
    center = np.exp(-(((x / w - 0.53) / 0.31) ** 2) - ((y / h - 0.70) / 0.32) ** 2)
    support = (chroma > 25) | (resid > 36) | ((resid > 17) & near)
    if mid is not None:
        dm = cv.absdiff(im, mid).max(2)
        support &= (dm < 37) | (chroma > 24)
    parts = regions(cleaned(support, 40), 40)
    scores = []
    for m, (left, top, width, height, area) in parts:
        score = center[m].mean() * min(1, area / 380) ** 0.5
        score *= 1 + 1.2 * (chroma[m] > 22).mean()
        if width > 0.6 * w or top < 0.15 * h:
            score *= 0.25
        scores.append((float(score), m))
    scores.sort(key=lambda s: -s[0])
    mask = np.zeros_like(raw)
    for score, m in scores[:6]:
        if score >= max(0.20, 0.45 * scores[0][0]):
            mask[m] = 1
    return mask, raw


def grabcut(im, seed, oracle=False):
    if seed.sum() < 20 or seed.mean() > 0.83:
        return np.zeros_like(seed)
    m = np.zeros_like(seed)
    if oracle:
        x, y, u, v = maskbox(seed, 4)
        m[y : v + 1, x : u + 1] = cv.GC_PR_FGD
    else:
        m[cv.dilate(seed, kernel(8)) > 0] = cv.GC_PR_BGD
        m[seed > 0] = cv.GC_PR_FGD
        core = cv.erode(seed, kernel(2))
        m[core > 0] = cv.GC_FGD
    if not (m == 0).any():
        return np.zeros_like(seed)
    cv.setRNGSeed(42)
    cv.grabCut(im, m, None, None, None, 3, cv.GC_INIT_WITH_MASK)
    return m & 1


def sam(net, embedding, seed, oracle=False):
    if not seed.any():
        return np.zeros_like(seed)
    h, w = seed.shape
    H, W = embedding[1]
    seedfull = resize(seed, (H, W))
    groups = (
        [seedfull]
        if oracle
        else [binary(m) for m, _ in regions(cv.dilate(seed, kernel(4)), 30)[:3]]
    )
    out = np.zeros_like(seed)
    for item in groups:
        anchor = seedfull if oracle else resize(item & seed, (H, W))
        if not anchor.any():
            continue
        masks, quality = net.predict(embedding, maskbox(anchor, 4))
        if oracle:
            chosen = int(np.argmax(quality))
        else:
            agreement = [measure(m, anchor)["iou"] for m in masks]
            chosen = int(np.argmax(quality * 0.4 + np.array(agreement)))
        out |= resize(binary(masks[chosen]), (h, w))
    return out


def projection(polygons, height, calibration, shape):
    # Exploratory, fixed development camera approximations. Not a calibrated map.
    if not polygons or not calibration:
        return None
    h, w = shape
    H = cv.getPerspectiveTransform(
        np.float32(calibration["plate"]), np.float32(calibration["image"])
    )
    out = np.zeros((350, 600), np.uint8)
    drop = round((height or 0) * calibration["scale"])
    for p in polygons:
        xyz = cv.perspectiveTransform(np.float32([p]), H)[0]
        if not np.isfinite(xyz).all() or np.abs(xyz).max() > 5000:
            continue
        top = xyz.copy()
        if calibration["moving_plate"]:
            xyz[:, 1] += drop
        else:
            top[:, 1] -= drop
        hull = cv.convexHull(np.int32(np.vstack([xyz, top])))
        cv.fillConvexPoly(out, hull, 1)
    return resize(cv.dilate(out, kernel(7)), (h, w))


def orb(im, mask):
    key, desc = cv.ORB_create(
        nfeatures=1800, fastThreshold=8, edgeThreshold=9
    ).detectAndCompute(gray(im), binary(mask) * 255)
    return np.float32([k.pt for k in key]), desc


def fit(left, right):
    p, d = left
    q, e = right
    if d is None or e is None or min(len(p), len(q)) < 3:
        return 0, None
    hits = [
        a
        for a, b in cv.BFMatcher(cv.NORM_HAMMING).knnMatch(d, e, k=2)
        if a.distance < 0.78 * b.distance and a.distance < 65
    ]
    hits = list(
        {m.trainIdx: m for m in sorted(hits, key=lambda m: -m.distance)}.values()
    )
    if len(hits) < 3:
        return 0, None
    x = np.float32([p[m.queryIdx] for m in hits])
    y = np.float32([q[m.trainIdx] for m in hits])
    T, inliers = cv.estimateAffinePartial2D(
        x, y, method=cv.RANSAC, ransacReprojThreshold=4
    )
    if T is None or not 0.62 < np.linalg.norm(T[0, :2]) < 1.65:
        return 0, None
    sites = np.unique((x[inliers.ravel() > 0] / 8).astype(int), axis=0)
    return (len(sites), T) if len(sites) >= 3 else (0, None)


def patch_map(query, mask, other):
    small = cv.resize(mask.astype("f"), (16, 16), interpolation=cv.INTER_AREA)
    if not small.any():
        return np.zeros((16, 16), "f")
    bank = query[small >= max(0.06, small.max() * 0.5)]
    if not len(bank):
        bank = query[small == small.max()]
    return (other.reshape(-1, 384) @ bank.T).max(1).reshape(16, 16)
