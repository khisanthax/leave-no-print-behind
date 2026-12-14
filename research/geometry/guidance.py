"""Visibility and identity experiments. All arrays remain local."""

import hashlib
from pathlib import Path

import cv2 as cv
import numpy as np
import onnxruntime as ort
from experiments import small
from learn import predict
from networks import norm
from vision import cleaned, grabcut, gray, maskbox, orb, resize, sam, segment

from render_paths import dilate


class LocalClip:
    def __init__(self, path):
        with Path(path).open("rb") as s:
            if (
                hashlib.file_digest(s, "sha256").hexdigest()
                != "583fd1110a514667812fee7d684952aaf82a99b959760c8d7dca7e0ab9839299"
            ):
                raise ValueError("unexpected CLIP model")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 3
        self.net = ort.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )

    def __call__(self, im):
        x = (
            cv.resize(im, (224, 224), interpolation=cv.INTER_CUBIC)[:, :, ::-1].astype(
                "f"
            )
            / 255
        )
        x = (x - np.float32([0.48145466, 0.4578275, 0.40821073])) / np.float32(
            [0.26862954, 0.26130258, 0.27577711]
        )
        return norm(
            self.net.run(
                None, {"pixel_values": np.ascontiguousarray(x.transpose(2, 0, 1)[None])}
            )[0][0]
        )


def tile(image, mask):
    if not mask.any():
        return None
    x, y, w, h = cv.boundingRect(mask)
    a = image[y : y + h, x : x + w].copy()
    a[mask[y : y + h, x : x + w] == 0] = 128
    s = max(w, h)
    b = np.full((s, s, 3), 128, np.uint8)
    i = (s - h) // 2
    j = (s - w) // 2
    b[i : i + h, j : j + w] = a
    return cv.resize(b, (224, 224), interpolation=cv.INTER_AREA)


def decode_prompt(net, state, shape):
    """Positive interior and nearby negative points. Internal holes are not assumed empty."""
    if not shape.any():
        return shape.copy()
    x, y, u, v = maskbox(shape, 6)
    coords = [[x, y], [u, v]]
    labels = [2, 3]
    dist = cv.distanceTransform(shape, cv.DIST_L2, 5)
    for i in range(3):
        _, score, _, (a, b) = cv.minMaxLoc(dist)
        if score < 1:
            break
        coords.append([a, b])
        labels.append(1)
        cv.circle(dist, (a, b), max(9, round(score * 2)), 0, -1)
    for a, b in [(x, y), (u, y), (x, v), (u, v)]:
        if not shape[b, a]:
            coords.append([a, b])
            labels.append(0)
    emb, (h, w), scale = state
    feed = dict(
        image_embeddings=emb,
        point_coords=np.float32([coords])
        * np.float32([w / 600 * scale[0], h / 350 * scale[1]]),
        point_labels=np.float32([labels]),
        mask_input=np.zeros((1, 1, 256, 256), "f"),
        has_mask_input=np.zeros(1, "f"),
        orig_im_size=np.float32([h, w]),
    )
    masks, quality, _ = net.decoder.run(None, feed)
    cands = [resize(np.uint8(m > 0), shape.shape) for m in masks[0]]
    scores = [
        float(q) * 0.3 + (m & shape).sum() / max(1, (m | shape).sum())
        for m, q in zip(cands, quality[0])
    ]
    return cands[int(np.argmax(scores))]


def timed_growth(early, middle, last, midshape, shape):
    """Approximate growth consistency. Never a clearance rule or a material label."""
    x = segment(early, last, middle)[0]
    change = cv.absdiff(early, last).max(2) > 19
    known = (dilate(midshape, 5) > 0) & (cv.absdiff(middle, last).max(2) < 28)
    appear = (midshape == 0) & (cv.absdiff(middle, last).max(2) > 16)
    support = cleaned(change & (known | appear), 18)
    return x, support & dilate(shape, 6)


def proposals(images, projection, midshape, model, nets, meter):
    early, mid, photo = images
    a, b, c = map(small, images)
    mobile, dino = nets
    z = projection
    with meter.sample("local"):
        local, raw = segment(a, c)
    with meter.sample("growth"):
        progress, combined = timed_growth(a, b, c, midshape, z["solid"])
    with meter.sample("dino_nearest"):
        neighbor = predict(model, photo, early, dino.encode(photo)[1])["neighbors"]
    m = dict(
        local=local,
        progress=progress,
        growth_geo=combined,
        neighbor=neighbor,
        gated=dilate(neighbor, 5) & z["margin"],
        difference_geo=raw & z["margin"],
    )
    with meter.sample("grabcut_blind"):
        m["grab"] = grabcut(c, local)
    with meter.sample("grabcut_prior"):
        m["grab_geo"] = grabcut(c, z["solid"])
    with meter.sample("sam_encode"):
        state = mobile.embed(photo)
    with meter.sample("sam_appearance"):
        m["sam"] = sam(mobile, state, neighbor)
    with meter.sample("sam_geometry_box"):
        m["sam_box"] = sam(mobile, state, z["box"], True)
    with meter.sample("sam_points"):
        m["sam_points"] = decode_prompt(mobile, state, z["solid"])
    m["sam_gate"] = m["sam"] & z["margin"]
    with meter.sample("sam_objects"):
        batch = np.zeros_like(z["solid"])
        for shape in z["objects"]:
            batch |= decode_prompt(mobile, state, shape) & dilate(shape, 6)
        m["sam_objects"] = batch
    m["fused"] = np.uint8(
        (m["sam_gate"] + m["sam_objects"] + combined + z["solid"] + m["gated"]) >= 2
    )
    return m


def descriptors(im, mask, kind):
    native = resize(mask, im.shape)
    if kind == "orb":
        return orb(im, native)
    kp, d = cv.SIFT_create(nfeatures=1400).detectAndCompute(gray(im), native * 255)
    return np.float32([p.pt for p in kp]), d


def associate(a, b, kind):
    p, d = a
    q, e = b
    if d is None or e is None or len(e) < 2:
        return 0, None
    bf = cv.BFMatcher(cv.NORM_HAMMING if kind == "orb" else cv.NORM_L2)
    good = [x for x, y in bf.knnMatch(d, e, k=2) if x.distance < 0.76 * y.distance]
    good = list(
        {x.trainIdx: x for x in sorted(good, key=lambda x: -x.distance)}.values()
    )
    if len(good) < 3:
        return 0, None
    src = np.float32([p[x.queryIdx] for x in good])
    dst = np.float32([q[x.trainIdx] for x in good])
    t, flag = cv.estimateAffinePartial2D(src, dst, ransacReprojThreshold=4)
    if t is None or not 0.7 < np.linalg.norm(t[:, 0]) < 1.4:
        return 0, None
    sites = len(np.unique(np.int32(src[flag[:, 0] > 0] / 8), axis=0))
    return (sites, t) if sites >= 3 else (0, None)


def contour_score(pred, observed):
    if not pred.any() or not observed.any():
        return None

    def shape(m):
        contours = cv.findContours(m, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]
        return max(contours, key=cv.contourArea)

    return 1 / (
        1 + cv.matchShapes(shape(pred), shape(observed), cv.CONTOURS_MATCH_I1, 0)
    )


def edge_score(pred, photo):
    if not pred.any():
        return None
    boundary = cv.morphologyEx(pred, cv.MORPH_GRADIENT, np.ones((3, 3), "uint8")) > 0
    new = cv.Canny(gray(small(photo)), 40, 95)
    return float((dilate(new, 3)[boundary] > 0).mean()) if boundary.any() else None
