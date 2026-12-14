"""Local frozen ONNX experiments. Only the three pinned, self-contained exports are supported."""

import hashlib
from pathlib import Path

import cv2 as cv
import numpy as np
import onnxruntime as ort

HASHES = {
    "model.onnx": "83141175ec78b4ff9a2bb58a4c7c264ba0054d1c2e122e5a8114b79a8d4179ea",
    "mobile_sam_image_encoder.onnx": "580f5fb648ea1062c0aabc26217aed56921985f03f0cbbd852bba81d760cc749",
    "sam_mask_decoder_multi.onnx": "8976b90a87ba50a6a72217a5ff994f7d25ce16f2229fcc1ed259e1294c622ffe",
}


def session(folder, name, gpu):
    path = Path(folder, name)
    with path.open("rb") as stream:
        if hashlib.file_digest(stream, "sha256").hexdigest() != HASHES[name]:
            raise ValueError("unexpected model")
    opt = ort.SessionOptions()
    opt.enable_mem_pattern = False
    opt.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
    opt.intra_op_num_threads = 3
    opt.log_severity_level = 3
    providers = ["CPUExecutionProvider"]
    if gpu:
        providers.insert(0, "DmlExecutionProvider")
    net = ort.InferenceSession(str(path), opt, providers=providers)
    if net.get_providers()[0] != providers[0]:
        raise RuntimeError("requested backend unavailable")
    return net


def norm(v):
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-8)


class Dino:
    def __init__(self, folder, gpu):
        self.net = session(folder, "model.onnx", gpu)

    def encode(self, bgr):
        x = (
            cv.resize(bgr, (224, 224), interpolation=cv.INTER_AREA)[:, :, ::-1].astype(
                "f"
            )
            / 255
        )
        x = (x - np.float32([0.485, 0.456, 0.406])) / np.float32([0.229, 0.224, 0.225])
        y = self.net.run(
            None, {"pixel_values": np.ascontiguousarray(x.transpose(2, 0, 1)[None])}
        )[0][0]
        assert y.shape == (257, 384) and np.isfinite(y).all()
        return norm(y[0]), norm(y[1:].reshape(16, 16, -1))

    def isolated(self, bgr, mask):
        if not mask.any():
            return None
        x, y, w, h = cv.boundingRect(mask.astype("uint8"))
        cut = bgr[y : y + h, x : x + w].copy()
        cut[mask[y : y + h, x : x + w] == 0] = (104, 116, 124)
        s = max(h, w)
        canvas = np.full((s, s, 3), [104, 116, 124], np.uint8)
        i, j = (s - h) // 2, (s - w) // 2
        canvas[i : i + h, j : j + w] = cut
        return self.encode(canvas)[0]


class Mobile:
    def __init__(self, folder, gpu):
        self.encoder = session(folder, "mobile_sam_image_encoder.onnx", gpu)
        self.decoder = session(folder, "sam_mask_decoder_multi.onnx", False)

    def embed(self, bgr):
        h, w = bgr.shape[:2]
        s = 1024 / max(h, w)
        nw, nh = round(s * w), round(s * h)
        a = cv.resize(bgr, (nw, nh), interpolation=cv.INTER_LINEAR)
        e = self.encoder.run(
            None, {"input_image": np.ascontiguousarray(a[:, :, ::-1], dtype="f")}
        )[0]
        assert e.shape == (1, 256, 64, 64) and np.isfinite(e).all()
        return (e, (h, w), (nw / w, nh / h))

    def predict(self, state, box):
        e, (h, w), scale = state
        coords = np.array(box).reshape(1, 2, 2) * scale
        data = dict(
            image_embeddings=e,
            point_coords=coords.astype("f"),
            point_labels=np.float32([[2, 3]]),
            mask_input=np.zeros((1, 1, 256, 256), "f"),
            has_mask_input=np.zeros(1, "f"),
            orig_im_size=np.float32([h, w]),
        )
        masks, iou, _ = self.decoder.run(None, data)
        assert (
            masks.shape == (1, 4, h, w)
            and np.isfinite(iou).all()
            and np.isfinite(masks).all()
        )
        return masks[0] > 0, iou[0]
