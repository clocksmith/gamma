from windowed import exact, woodbury, dual, setup
from ref.judge import oracle
from time import perf_counter_ns
from pathlib import Path
import random
import numpy as np
import json
import sys
import gc


def run(raw, rng):
    name, X, y, p, b = raw
    raw = X, y, p, b
    true, fixed = oracle(*raw)
    arms = {"exact": exact, "woodbury": woodbury, "dual": dual}
    row = dict(
        name=name,
        truth=true,
        fixed=fixed,
        arms={k: dict(ns=[]) for k in arms},
        common_ns=[],
    )
    extra = dict(name=name, fused_ns=[])
    for t in range(8):
        start = perf_counter_ns()
        data, f = setup(*raw)
        dt = perf_counter_ns() - start
        assert np.isclose(f, fixed, rtol=1e-7)
        if t:
            row["common_ns"].append(dt)
        order = list(arms) + ["fused"]
        rng.shuffle(order)
        for key in order:
            if key == "fused":
                start = perf_counter_ns()
                a1, b1 = setup(*raw, fused=True)
                dt = perf_counter_ns() - start
                assert np.allclose([a1, b1], [true, fixed], rtol=1e-7)
                if t:
                    extra["fused_ns"].append(dt)
                continue
            fn = arms[key]
            start = perf_counter_ns()
            a = fn(*data)
            dt = perf_counter_ns() - start
            arm = row["arms"][key]
            if t:
                assert a[:2] == (arm["lower"], arm["decision"])
                arm["ns"].append(dt)
            arm["lower"], arm["decision"] = a[:2]
            if key == "dual":
                arm["upper"] = a[2]
    return row, extra


if __name__ == "__main__":
    from blind.cases import cases

    gc.disable()
    path = Path(sys.argv[1])
    path.mkdir()
    rng = random.Random(2644355)
    rows = []
    extra = []
    for raw in cases():
        r, m = run(raw, rng)
        rows.append(r)
        extra.append(m)
        print(r["name"], r["arms"]["dual"]["upper"], flush=True)
    for k, obj in [("results", rows), ("extra", extra)]:
        (path / (k + ".json")).write_text(
            json.dumps(obj, indent=2, allow_nan=False) + "\n"
        )
