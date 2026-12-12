"""Validate first. Test access requires the sealed validation outputs."""

import csv, hashlib, json, platform, sys, time
from pathlib import Path
import scipy
import numpy as np
from blind import cases
from judge.score import evaluate
from model import (
    TASKS,
    LAMBDAS,
    digest,
    design,
    fit,
    centroid,
    candidate,
    predict,
    replay,
    quantize,
)


def save(path, obj):
    with path.open("x") as f:
        json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


def freeze(root, files):
    return "".join(
        hashlib.sha256((root / p).read_bytes()).hexdigest() + "  " + str(p) + "\n"
        for p in sorted(files)
    )


def verify(root, name):
    data = (root / name).read_text()
    if not data or data != freeze(
        root, [line.split("  ")[1] for line in data.splitlines()]
    ):
        raise ValueError(f"freeze mismatch {name}")


def training(path):
    with cases._archive(path) as z:

        def get(key, dtype):
            with z.open(f"UCI HAR Dataset/train/{key}_train.txt") as f:
                return np.loadtxt(f, dtype=dtype)

        return get("X", float), get("y", int), get("subject", int)


def read_heads(root):
    def head(k):
        return np.fromfile(root / (k + ".i16"), "<i2").reshape(562, 6)

    base = head("base")
    ws = {
        k: head(k)
        for k in ("base", "refresh", "global", "motion_adapter", "posture_adapter")
    }
    for t in TASKS:
        for arm in ["fixed", "program"]:
            name = f"{t}_{arm}"
            w, trace = replay(base, (root / (name + ".rev")).read_bytes())
            assert trace == json.loads((root / (name + ".trace.json")).read_text())
            ws[name] = w
    return ws


def report(out, root, raw, y, s, rows):
    x = design(raw, np.fromfile(root / "center.f64", "<f8"))
    ws = read_heads(root)
    preds = {k: predict(x, w) for k, w in ws.items()}
    scores = evaluate(
        y, s, {k: v for k, v in preds.items() if k not in ["refresh", "global"]}
    )
    for t in TASKS:
        mask = y <= 3 if t == "motion" else y > 3
        base = (preds["base"] == y) & mask
        for k in ["refresh", "global"]:
            good = (preds[k] == y) & mask
            scores["tasks"][t][k] = dict(
                correct=int(good.sum()),
                corrected=int((good & ~base).sum()),
                broken=int((base & ~good).sum()),
                gain_pp=100 * int(good.sum() - base.sum()) / int(mask.sum()),
            )
    scores["heads"] = {k: digest(w) for k, w in ws.items()}
    save(out / "score.json", scores)
    with (out / "decisions.csv").open("x") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["source_row_1based", "subject", "truth", *preds])
        writer.writerows(zip(rows, s, y, *preds.values()))
    print(out, "adapter", scores["adapter_pass"], "program", scores["program_pass"])
    for t, stats in scores["tasks"].items():
        print(t, stats["base"]["n"], stats["base"]["correct"], stats["global"])
        for name, a in stats["arms"].items():
            b = a["target"]
            print(
                name,
                b["corrected"],
                b["broken"],
                round(b["gain_pp"], 3),
                b["positive_subjects"],
                round(a["cross_skill_loss_pp"], 3),
                a["share"],
            )
    return scores


def train(path, root):
    root.mkdir()
    x, y, s = training(path)
    ids = np.unique(s)
    assert len(ids) == 21
    b = np.isin(s, ids[:5])
    v = np.isin(s, ids[15:])
    center = x[b].mean(0)
    center.astype("<f8").tofile(root / "center.f64")
    z = design(x, center)
    base = centroid(z[b], y[b])
    base.tofile(root / "base.i16")
    centroid(z[~v], y[~v]).tofile(root / "refresh.i16")
    inputs = z[~v]
    labels = y[~v]
    val = z[v]
    truth = y[v]
    old = predict(val, base) == truth
    audit = dict(
        base=ids[:5].tolist(),
        support=ids[5:15].tolist(),
        validation=ids[15:].tolist(),
        sha256_training=[digest(a) for a in (x, y, s)],
        arms={},
    )
    actual = {}
    for t, offset in list(TASKS.items()) + [("global", None)]:
        mask = (
            (truth > offset) & (truth <= offset + 3)
            if offset is not None
            else np.ones_like(old)
        )
        for arm in (
            ["adapter", "fixed", "program"] if offset is not None else ["global"]
        ):
            start = time.process_time_ns()
            name = f"{t}_{arm}" if t != "global" else t
            results = []
            choices = []
            for reg in LAMBDAS:
                if offset is None:
                    w = quantize(fit(inputs, labels - 1, 6, reg))
                    packet = None
                else:
                    w, packet = candidate(base, inputs, labels, offset, arm, reg)
                good = predict(val, w) == truth
                target = int(good[mask].sum())
                other = int(good[~mask].sum())
                ok = 100 * (int(old[~mask].sum()) - other) <= int((~mask).sum())
                rank = (1, target, other) if ok else (0, other, target)
                choices.append((rank, w, packet))
                results.append(
                    dict(
                        reg=reg,
                        target=target,
                        other=other,
                        eligible=ok,
                        sha256=digest(w),
                    )
                )
            j = max(range(len(choices)), key=lambda i: choices[i][0])
            _, w, packet = choices[j]
            if packet is not None:
                (root / (name + ".rev")).write_bytes(packet)
                end, trace = replay(base, packet)
                assert np.array_equal(w, end)
                save(root / (name + ".trace.json"), trace)
            else:
                w.tofile(root / (name + ".i16"))
            actual[name] = time.process_time_ns() - start
            if actual[name] > 30_000_000_000:
                raise RuntimeError("budget exceeded")
            audit["arms"][name] = dict(options=results, selected_index=j)
    save(root / "selection.json", audit)
    save(
        root / "cost.json",
        dict(
            cpu_ns=actual,
            python=platform.python_version(),
            platform=platform.platform(),
            numpy=np.__version__,
            scipy=scipy.__version__,
        ),
    )
    report(root, root, x[v], y[v], s[v], np.flatnonzero(v) + 1)
    (root / "LOCK.sha256").write_text(freeze(root, [p.name for p in root.iterdir()]))


def test(path, root, out):
    verify(root, "LOCK.sha256")
    if not json.loads((root / "score.json").read_text())["adapter_pass"]:
        raise RuntimeError("STOP. Validation failed.")
    if any(
        x > 30_000_000_000
        for x in json.loads((root / "cost.json").read_text())["cpu_ns"].values()
    ):
        raise RuntimeError("over budget")
    # Recheck the positive control from row-level predictions before test access.
    rows = np.genfromtxt(root / "decisions.csv", delimiter=",", names=True, dtype=int)
    p = {
        k: rows[k]
        for k in rows.dtype.names
        if k == "base" or k.startswith(("motion_", "posture_"))
    }
    if not evaluate(rows["truth"], rows["subject"], p)["adapter_pass"]:
        raise RuntimeError("STOP")
    read_heads(root)
    out.mkdir()
    x, y, s = cases.load(path)
    ids = json.loads((root / "selection.json").read_text())
    assert len(np.unique(s)) == 9 and not set(s).intersection(
        ids["base"] + ids["support"] + ids["validation"]
    )
    report(out, root, x, y, s, np.arange(1, len(y) + 1))


if __name__ == "__main__":
    if not __debug__:
        raise ValueError("require checks")
    verify(Path("."), "FREEZE.sha256")
    mode, path, root, *extra = sys.argv[1:]
    print(
        f"[run-contract] run_name=activity_{mode} pairs_input_spec=blind/manifest.json resume_from=none resume_stage=none decode=greedy eval_dataset_paths=UCI_HAR/{mode} device=cpu schedule=A_then_B runtime_mode=cpu"
    )
    if mode == "validation":
        train(path, Path(root))
    elif mode == "test":
        test(path, Path(root), Path(extra[0]))
    else:
        raise ValueError(mode)
