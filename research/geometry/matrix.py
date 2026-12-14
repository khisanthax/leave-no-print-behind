"""Reconcile independent tasks without treating observations as independent placements."""

import csv
import json
from pathlib import Path

import numpy as np


def write(path, rows):
    with Path(path).open("w", newline="", encoding="utf8") as stream:
        w = csv.DictWriter(stream, sorted(set().union(*(r.keys() for r in rows))))
        w.writeheader()
        w.writerows(rows)


def read(name):
    return json.loads(Path(name + ".json").read_text())


def data(name):
    with open(name + ".csv", encoding="utf8") as f:
        return list(csv.DictReader(f))


def mean(rows, key, empty=""):
    v = [float(x[key]) for x in rows if x.get(key) not in (None, "")]
    return round(float(np.mean(v)), 4) if v else empty


def grouped(rows, key="method"):
    for k in sorted({r[key] for r in rows}):
        yield k, [r for r in rows if r[key] == k]


def vote(rows):
    return {
        label: sum(r["result"] == k for r in rows)
        for label, k in zip(["positive", "match", "unknown"], "PEU")
    }


def compute():
    a = [r for r in data("shape") + data("additional") if r["id"].startswith("T")]
    b = [r for r in data("still-results") if r["id"] != "N01"]
    c = data("identity-results")
    assert len(set(r["id"] for r in a)) == 15 and len(set(r["id"] for r in b)) == 43
    result = []
    for m, rows in grouped(a):
        assert len(rows) == 15
        result.append(
            dict(
                task="visible outline",
                method=m,
                n=len(rows),
                **{
                    k: mean(rows, k)
                    for k in (
                        "iou",
                        "precision",
                        "recall",
                        "centroid",
                        "contour",
                        "top",
                        "edge95",
                    )
                },
                distances=sum(bool(x["centroid"]) for x in rows),
                first_group_iou=mean(
                    [r for r in rows if int(r["id"][1:]) <= 10], "iou"
                ),
                second_group_iou=mean(
                    [r for r in rows if int(r["id"][1:]) > 10], "iou"
                ),
            )
        )
    for m, rows in grouped([r for r in data("similarity") if r["id"][0] == "T"]):
        result.append(
            dict(
                task="appearance proxy",
                method=m,
                n=len(rows),
                edge_agreement=mean(rows, "edge"),
                contour_similarity=mean(rows, "contour"),
                similarity_n=sum(bool(x["contour"]) for x in rows),
                mask_agreement=mean(rows, "output"),
            )
        )
    for truth, group in grouped(b, "truth"):
        for m, rows in grouped(group):
            result.append(dict(task=truth, method=m, n=len(rows), **vote(rows)))
    for phase, group in grouped(data("challenge"), "phase"):
        for m, rows in grouped(group):
            result.append(dict(task=phase, method=m, n=len(rows), **vote(rows)))
    for engine, group in grouped(c):
        for m, rows in grouped(group, "mask"):
            assert len(rows) == 15
            result.append(
                dict(
                    task="retrieval " + engine,
                    method=m,
                    n=len(rows),
                    top1=sum(int(r["top"]) for r in rows),
                    abstain=sum(int(r["abstain"]) for r in rows),
                    transfer_iou=mean(rows, "iou"),
                )
            )
    write("geometry-matrix.csv", result)
    print("matrix", len(result))
    for r in result:
        if r["task"] == "visible outline":
            print(
                r["method"],
                r["iou"],
                r["first_group_iou"],
                r["second_group_iou"],
                r["top"],
                r["centroid"],
            )
        if r["task"] == "appearance proxy":
            print(r["method"], r["contour_similarity"], r["edge_agreement"])
    vals = []

    def record(source, m, d):
        a = np.array(d, float)
        vals.append(
            dict(
                stage=source,
                method=m,
                n=len(d),
                wall_median_ms=round(np.median(a[:, 0]), 2),
                p95_ms=round(np.percentile(a[:, 0], 95), 2),
                cpu_mean_ms=round(a[:, 1].mean(), 2),
                process_peak_mib=round(a[:, 2].max() / 1048576, 2),
            )
        )

    for task in ("stills", "controls", "guidance", "retrieval"):
        samples = read(task + "-perf")
        for method in sorted({r[0] for r in samples}):
            record(
                task, method, [[r[1], r[2], r[4]] for r in samples if r[0] == method]
            )
        gpu = np.loadtxt(task + "-gpu.csv", delimiter=",", usecols=(1, 2))
        print(
            task,
            "gpu",
            np.round(np.percentile(gpu[:, 0], [50, 95, 100]), 2),
            gpu[:, 1].max(),
        )
    record("job", "parse", [[r["ms"], r["cpu"], r["peak"]] for r in data("parser")])
    z = [r for r in read("render-log") if r["source"][0] in "PT" and r["stage"] == 1]
    record(
        "job", "full_bundle_and_controls", [[r["ms"], r["cpu"], r["peak"]] for r in z]
    )
    print(
        "median render ms",
        round(np.median([r["render"] for r in z]), 1),
        "bytes",
        np.median([r["bytes"] for r in z]),
    )
    write("geometry-costs.csv", vals)
    for r in vals:
        if r["method"] in (
            "parse",
            "reload",
            "local",
            "growth",
            "grabcut_prior",
            "sam_encode",
            "sam_objects",
            "dino_nearest",
            "target",
            "sift-geometry",
            "orb-geometry",
            "dino-geometry",
            "clip-geometry",
        ):
            print(
                r["method"],
                r["wall_median_ms"],
                r["cpu_mean_ms"],
                r["process_peak_mib"],
            )


if __name__ == "__main__":
    compute()
