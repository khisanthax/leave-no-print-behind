"""Synthetic regression matrix for bed-only and regional scene comparison."""

import argparse
import json
import platform
import resource
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import PIL

from lnpb import vision

from .scenes import PLATES, QUADS, scene


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Compare every outcome count to the recorded baseline")
    args = parser.parse_args()
    groups = defaultdict(Counter)
    combined = defaultdict(Counter)
    timing = []
    # Independent seeds for positions, surface grain and frame noise.
    seeds = [29, 43, 61, 83, 109, 137, 167, 197]
    for seed in seeds:
        for plate in PLATES:
            for angle, corners in QUADS.items():
                def image(frame, **kw):
                    source = scene(seed, angle, plate, frame=frame, **kw)
                    return vision.crop_bed(source, corners), vision.scene_view(source)
                (r1, s1), (r2, s2) = image(101), image(102)
                vision.quality(r1)
                vision.quality(r2)
                vision.live_pair(r1, r2)
                ref = np.uint8((r1.astype(np.uint16) + r2)//2)
                full = np.uint8((s1.astype(np.uint16) + s2)//2)
                cases = [("empty", {}), ("brighter", {"exposure": 1.20}),
                         ("dimmer_shadow", {"exposure": .84, "shadow": 12}),
                         ("poor_lighting", {"exposure": .14}),
                         ("camera_shift", {"offset": 3})]
                cases += [(item, {"item": item}) for item in
                          ("large", "flat", "matching", "small", "black", "white", "red",
                           "toolhead", "changed_plate", "glare", "speck", "faint_speck", "optically_identical")]
                for label, kwargs in cases:
                    (a, sa), (b, sb) = image(201, **kwargs), image(202, **kwargs)
                    start = time.perf_counter()
                    try:
                        vision.quality(a)
                        vision.quality(b)
                        vision.live_pair(a, b)
                        clear = all(vision.changed(ref, frame) is None for frame in (a, b))
                    except ValueError:
                        clear = False
                    timing.append(1000 * (time.perf_counter()-start))
                    groups[label]["clear" if clear else "held"] += 1
                    spec = {"corners": corners}
                    all_clear = (clear and not vision.scene_changed(sa, sb, spec, (480, 360))
                                 and not any(vision.scene_changed(full, f, spec, (480, 360)) for f in (sa, sb)))
                    combined[label]["clear" if all_clear else "held"] += 1
    print(json.dumps({"platform": platform.machine(), "python": platform.python_version(),
                      "pillow": PIL.__version__, "numpy": np.__version__,
                      "seeds": seeds, "scenes": len(timing),
                      "counts": dict(groups),
                      "with_scene": dict(combined),
                      "pair_analysis_ms_p50_p95": np.percentile(timing, [50, 95]).round(2).tolist(),
                      "total_benchmark_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
                     indent=2))
    if args.check:
        expected = json.loads((Path(__file__).resolve().parents[1]/"docs/synthetic-results.json").read_text())
        if expected["counts"] != dict(groups) or expected["scenes"] != len(timing) or expected["seeds"] != seeds:
            raise SystemExit("Detection matrix differs from the reviewed baseline. Investigate before accepting.")
        if combined != groups:
            raise SystemExit("Region evaluation changed the bed-only classifications. Inspect both tables.")


if __name__ == "__main__":
    main()
