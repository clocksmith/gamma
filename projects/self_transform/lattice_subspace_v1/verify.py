"""Recompute paired gates from rows and verify fresh-process undo from packets."""

import json
import hashlib
import sys
from pathlib import Path
from xml.etree import ElementTree
import lattice_subspace_mve as m
import numpy as np
from scipy.stats import spearmanr, binomtest


def verify(root):
    def read(name):
        return json.loads((root / (name + ".json")).read_text())

    meta = read("run")
    assert meta["source"] == hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest()
    g = read("gate1")
    q, s = m.q16(np.fromfile(m.OLD / "base.i16", "<i2").reshape(562, 6).T / 256)
    packets = [bytes.fromhex(g["choices"][k]["packet"]) for k in ("motion", "posture")]
    assert all(len(p) == 26 for p in packets)
    assert m.audit(q, s, *packets) == g["rollback"]
    for k in ["dev", "seen_test"]:
        for task in ["motion", "posture"]:
            d = g[k][task]
            assert not d["eligible"]
            for arm in ["oblique", "coordinate", "dense"]:
                a = d[arm]
                assert (
                    a["grid"]
                    and a["correct"] == d["base"]["correct"] + a["fixed"] - a["broken"]
                )
                assert (
                    sum(n for y, old, new, n in a["transitions"] if new == y)
                    == a["fixed"]
                )
                assert (
                    sum(n for y, old, new, n in a["transitions"] if old == y)
                    == a["broken"]
                )
            assert (
                sum(d["per_subject"])
                == d["oblique"]["correct"] - d["coordinate"]["correct"]
            )
            assert d["share"] < 0.75
    streams = read("streams")
    summary = read("gate2")
    assert len(streams) == 24
    for stream in streams:
        e = stream["episodes"]
        assert len(e) == 24 and e[0]["B3"]["capture"] == e[0]["C"]["capture"]
        assert e[0]["B4a"]["loss"] == e[0]["B4b"]["loss"]
        for key in ("upright", "six_way"):
            assert stream[key]["base"] == stream[key]["restored"]
    data = [r for st in streams for r in st["episodes"]]
    assert len(data) == summary["trial_count"] == 576
    p = []
    for k, v in summary["arms"].items():
        assert abs(sum(ep[k]["loss"] for ep in data) / 576 - v["loss"]) < 1e-12
        assert sum(ep[k]["correct"] for ep in data) == round(v["accuracy"] * 24 * 576)
        if k != "C":
            diffs = [
                sum(ep[k]["loss"] - ep["C"]["loss"] for ep in s["episodes"])
                for s in streams
            ]
            n = sum(a > 0 for a in diffs)
            assert n == v["C_wins"]
            p.append(
                (
                    binomtest(
                        n, sum(a != 0 for a in diffs), 0.5, alternative="greater"
                    ).pvalue,
                    k,
                )
            )
    prev = 0
    for i, (val, k) in enumerate(sorted(p)):
        prev = max(prev, min(1, (len(p) - i) * val))
        assert prev == summary["holm"][k]
    points = read("points")
    assert len(points) == 1728
    for idx, k, x, y in points:
        ep = data[idx]
        base = ep["base"][0]
        assert 0 <= x <= 1 and x == ep[k]["capture"]
        assert y == (base - ep[k]["loss"]) / (base - ep["B4a"]["loss"])
    for k in ("B2", "B3", "C", "pooled"):
        paired = np.array(
            [[x, y] for _, arm, x, y in points if arm == k or k == "pooled"]
        )
        rho = spearmanr(paired[:, 0], paired[:, 1]).statistic
        print(k, len(paired), round(rho, 5))
    assert rho == summary["rho"] and rho < 0.80
    assert len(ElementTree.parse(root / "capture.svg").findall(".//{*}circle")) == len(
        points
    )
    assert not (g["pass"] or summary["passed"] or meta["promote"])
    print("Rollback, counts, paired losses, sign tests and plot verified.")


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    verify(Path(sys.argv[1] if len(sys.argv) > 1 else "first"))
