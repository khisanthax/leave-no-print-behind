# Offline recognition experiments

These scripts replay copies. They have no printer or admission interface. No package here is needed to use LNPB. See the [study and decision](../../docs/recognition.md). Keep the data directory, model files and all generated output **outside any checkout**. Treat local paths, arrays and saved models as trusted research inputs only.

## Isolated setup

The reference workstation used Python 3.13 on Windows, NumPy 2.2.5, opencv-python-headless 4.12.0.88, onnxruntime-directml 1.24.4, psutil 7.2.2 and ONNX 1.21.0 for graph inspection. Use a separate virtual environment. The historical optical export also used SciPy 1.15.3 and Pillow 12.2.0. No production requirements were edited. Disable network access for inference. No custom operators or remote model code are required.

Use only the specific exports whose SHA-256 digests appear in [networks.py](networks.py). Verify the content before loading. The study compared file size and hash with the repository blob metadata, inspected initializers and operators, ran ONNX checks and compared CPU with DirectML smoke outputs. Matching a publisher digest verifies file identity, without guaranteeing supply chain security.

| Research input | Provenance | Local bytes |
| --- | --- | ---: |
| MobileSAM encoder | [Acly export](https://huggingface.co/Acly/MobileSAM/tree/0d3b403339b4674a82493d5e97964dd78089ddc8), mobile_sam_image_encoder.onnx | 28,157,093 |
| Multi-mask decoder | Same revision, sam_mask_decoder_multi.onnx | 16,496,559 |
| DINOv2 small | [Xenova export](https://huggingface.co/Xenova/dinov2-small/tree/c2bb04a51fab207c420665f1946016107bffc701/onnx), model.onnx | 88,459,888 |

[MobileSAM](https://github.com/ChaoningZhang/MobileSAM) and the standard [DINOv2](https://github.com/facebookresearch/dinov2) projects use Apache-2.0 terms for the relevant upstream work. The Acly export card lists MIT. Preserve upstream notices and check export rights separately before any distribution. These experiments use a local copy only. The runtime and numerical stack include MIT, Apache, BSD and other third-party notices. The wheel inventory and hashes remain private. No project license, model redistribution or runtime installation is approved by this study.

## Private data contract

Run from a disposable data copy with the scripts on the Python import path. Pass script paths explicitly. Do not put source media next to these scripts in the repository.

- `prepare.py` samples source video into numbered PNGs and checks ordered indices. Check all frames against sequential decoding, exclude placeholders and note any substitution. Parse polygon definitions as data only. An early image is a progression baseline with unknown occupancy.
- `job-index.json` holds an array of records. Each has an anonymous `id` beginning R (development), V (reserved) or H (confirmation), `view`, `indices` in early, intermediate, query, terminal order, `polygons` as arrays of XY vertices, and `height` in mm or null. Each ID folder holds the numbered PNGs and the prior algorithm's masks `priorq.png` and `prior.png`. These are proposal masks, never production truth. The private prior experiment used a full search with the lower 60% as a provisional anchor for uncalibrated clips. `plane.json` maps a view to four plate XY corners, four corresponding image points at 600 by 350, vertical pixels/mm in `scale` and a `moving_plate` flag. Omit unknown geometry. The fit is only a research prior.
- Blind polygon JSON maps IDs to lists of visible polygons drawn on a 600 by 350 grid. An empty list represents unknown or unsupported visibility. R and the separate camera singleton use `blind-review.json`. V uses `blind-val.json`. Their query file is `probe-review.json`. H uses `check-q.json` and `check-f.json`. Keep split assignment and evaluation separate. Never select the best prediction using its overlap with a label.
- `paired.json` holds the still case ID, anonymous group, truth, the original optical outcome in `base`, count of reference gaps and five ordered source digests in `frames`. Per-case folders in `paired/` contain `a.png`, `a2.png`, `b.png`, `sheet.png`, `c.png`, `c2.png`, `bed.png`, `scene.png` and the earlier automatic B mask `old.png`. Sheet panels are reconstructed with the original camera order and resampled back to the same dimensions. `paired-review.json` keys append B or C to the case ID. C outlines score only the first observation. Use [the original replay tools](../../tests/real_evidence.py) for the production comparison and preserve its separate quality outcomes.

## Run order

Use simple local output folder names. Run `python <script-directory>/checks.py` for the data-free mechanism tests. For a complete private data copy use the following script arguments in order.

```text
experiments.py trial --split R
learn.py trial R
experiments.py trial --split V
learn.py trial V
experiments.py trial --split H
learn.py trial H
retrieval.py trial RVH
paired.py final
transfer.py final
structure.py
bench_local.py classic
bench_local.py gpu
bench_local.py cpu
```

The actual confirmation was run in a separate folder with the same R artifacts and byte-identical fitted model. Its additional direct patch prompt was evaluated on V afterward as a diagnostic. All script invocations must use the same source hashes. The first archive stage accepts `--cpu`. Other neural runners use DirectML on the reference host. The MobileSAM decoder runs on CPU. Training and testing use OpenCV with fixed seeds. The manually supplied mask and box arms are privileged experiments. Full-frame retrieval is a confounding control.

The public material permits inspection and new replays on authorized data. It deliberately omits the private corpus, annotation geometry, per-device transforms, cached features and previous private intermediate masks. It cannot reproduce the owner's photographs or numerical results without those inputs.
