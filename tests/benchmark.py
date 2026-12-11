"""Held-out synthetic decision matrix. Run with python -m tests.benchmark."""

import json
import platform
import resource
import time
from collections import Counter, defaultdict

import numpy as np
import PIL

from lnpb import vision

from .scenes import PLATES, QUADS, scene


def main():
    groups = defaultdict(Counter)
    timing = []
    # Independent seeds for positions, surface grain and frame noise.
    seeds = [29, 43, 61, 83, 109, 137, 167, 197]
    for seed in seeds:
        for plate in PLATES:
            for angle, corners in QUADS.items():
                def image(frame, **kw):
                    return vision.crop_bed(scene(seed, angle, plate, frame=frame, **kw), corners)
                r1, r2 = image(101), image(102)
                vision.quality(r1)
                vision.quality(r2)
                vision.live_pair(r1, r2)
                ref = np.uint8((r1.astype(np.uint16) + r2)//2)
                cases = [("empty", {}), ("brighter", {"exposure": 1.20}),
                         ("dimmer_shadow", {"exposure": .84, "shadow": 12}),
                         ("poor_lighting", {"exposure": .14}),
                         ("camera_shift", {"offset": 3})]
                cases += [(item, {"item": item}) for item in
                          ("large", "flat", "matching", "small", "black", "white", "red",
                           "toolhead", "changed_plate", "glare", "speck", "faint_speck", "optically_identical")]
                for label, kwargs in cases:
                    a, b = image(201, **kwargs), image(202, **kwargs)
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
    print(json.dumps({"platform": platform.machine(), "python": platform.python_version(),
                      "pillow": PIL.__version__, "numpy": np.__version__,
                      "seeds": seeds, "scenes": len(timing),
                      "counts": dict(groups),
                      "pair_analysis_ms_p50_p95": np.percentile(timing, [50, 95]).round(2).tolist(),
                      "total_benchmark_peak_rss_kib": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss},
                     indent=2))


if __name__ == "__main__":
    main()
