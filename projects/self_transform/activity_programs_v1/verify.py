"""Audit saved decisions and integer instructions without any search or fitting."""

from pathlib import Path
import hashlib
import json
import struct
import sys

import numpy as np

from blind import cases
from judge.score import evaluate
from study import training, verify


def check_rows(root):
    with (root / "decisions.csv").open() as f:
        d = np.genfromtxt(f, names=True, delimiter=",", dtype=int)
    preds = {
        k: d[k]
        for k in d.dtype.names
        if k == "base" or k.startswith(("motion_", "posture_"))
    }
    report = json.loads((root / "score.json").read_text())
    scores = evaluate(d["truth"], d["subject"], preds)
    for key in ("adapter_pass", "program_pass", "subject_count"):
        assert scores[key] == report[key]
    for t, item in scores["tasks"].items():
        for k, val in item.items():
            assert val == report["tasks"][t][k]
        ix = d["truth"] <= 3 if t == "motion" else d["truth"] > 3
        for arm in ("global", "refresh"):
            old = d["truth"][ix] == d["base"][ix]
            new = d["truth"][ix] == d[arm][ix]
            saved = report["tasks"][t][arm]
            assert (sum(new), sum(~old & new), sum(old & ~new)) == (
                saved["correct"],
                saved["corrected"],
                saved["broken"],
            )
    print(
        root,
        len(d),
        "adapter",
        scores["adapter_pass"],
        "program",
        scores["program_pass"],
    )
    return d, scores


def replay(root):
    weights = {
        p.stem: np.fromfile(p, "<i2").reshape(562, 6) for p in root.glob("*.i16")
    }
    for packet in sorted(root.glob("*.rev")):
        magic, n, *codes = struct.unpack("<4sI48I", packet.read_bytes())
        assert n == 48 and magic == b"ACT1"
        hist = json.loads(packet.with_suffix(".trace.json").read_text())
        m = weights["base"].astype(np.int64)
        touched = set()

        def check(index):
            assert m.min() >= -32768 and m.max() <= 32767
            assert hashlib.sha256(m.astype("<i2").tobytes()).hexdigest() == hist[index]

        def edit(z, d):
            r = z % 1024
            j = (z // 1024) % 32
            h = (z // 32768) % 32
            v = z // 1048576 % 512
            assert v in range(1, 257) and z < 2**30 and j != h
            if z >= 2**29:
                v = -v
            for col, offset in [(j, v), (h, -v)]:
                if col != 31:
                    assert col // 3 == int(packet.stem.startswith("posture"))
                    touched.add((r, col))
                    m[r, col] += d * offset

        check(0)
        for i, z in enumerate(codes):
            edit(z, 1)
            check(i + 1)
        weights[packet.stem] = m.astype("<i2")
        for i in reversed(range(n)):
            edit(codes[i], -1)
            check(i)
        assert np.array_equal(m, weights["base"])
        print(
            packet.name,
            len(touched),
            "unique weights",
            len({r for r, _ in touched}),
            "rows",
        )
    return weights


def features(path, val, test, weights):
    center = np.fromfile("validation/center.f64", "<f8")
    for d, (x, y, s) in ((val, training(path)), (test, cases.load(path))):
        idx = d["source_row_1based"] - 1
        assert np.array_equal(s[idx], d["subject"]) and np.array_equal(
            y[idx], d["truth"]
        )
        x = np.c_[x[idx] - center, np.ones(len(idx))]
        for k, w in weights.items():
            pred = np.einsum("ij,jk->ik", x, w, optimize=False).argmax(1) + 1
            assert np.array_equal(pred, d[k])
    print("All nine predictions verified on both splits")
    for row, truth, other, task in [
        (80, 1, 2, "motion"),
        (10, 5, 4, "posture"),
        (1106, 6, 5, "posture"),
    ]:
        a = x[row - 1]
        assert test["truth"][row - 1] == truth

        def margin(w):
            return a * (w[:, truth - 1].astype(float) - w[:, other - 1]) / 256.0

        old = margin(weights["base"])
        new = margin(weights[task + "_program"])
        delta = new - old
        j = np.argmax(abs(delta))
        print(
            "row",
            row,
            "pair",
            truth,
            other,
            "margin",
            old.sum(),
            new.sum(),
            "largest term 1-based",
            j + 1,
            delta[j],
        )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("require checks")
    root = Path("validation")
    verify(Path("."), "FREEZE.sha256")
    verify(root, "LOCK.sha256")
    val, score = check_rows(root)
    if not score["adapter_pass"]:
        raise RuntimeError("qualification failed")
    test, _ = check_rows(Path("test"))
    assert not set(test["subject"]) & set(val["subject"])
    weights = replay(root)
    for k, w in weights.items():
        assert (
            hashlib.sha256(w.tobytes()).hexdigest()
            == json.loads(Path("test/score.json").read_text())["heads"][k]
        )
    if len(sys.argv) == 2:
        features(sys.argv[1], val, test, weights)
