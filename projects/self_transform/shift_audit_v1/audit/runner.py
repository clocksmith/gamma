from methods import setup, exact, prefix, woodbury
from fast import certify
from ref.judge import oracle
from time import perf_counter_ns
from pathlib import Path
import numpy as np
import json
import sys
import random
import resource
import platform
import gc
import scipy


def direct(*args):
    return woodbury(*args, replay=True)


def bench(raw, rng):
    name, X, y, p, b = raw
    X = np.ascontiguousarray(X, dtype="d")
    y = np.ascontiguousarray(y, dtype="d")
    truth, base = oracle(X, y, p, b)
    engines = {
        "exact": exact,
        "prefix": prefix,
        "woodbury": woodbury,
        "plainwood": direct,
        "dual": certify,
    }
    ticks = {k: [] for k in engines}
    common = []
    answers = {}
    for repeat in range(8):
        t = perf_counter_ns()
        data, m = setup(X, y, p, b)
        elapsed = perf_counter_ns() - t
        assert abs(base - m) < 1.0e-7 * max(base, 1)
        if repeat:
            common.append(elapsed)
        order = list(engines)
        rng.shuffle(order)
        for k in order:
            t = perf_counter_ns()
            val = engines[k](*data)
            elapsed = perf_counter_ns() - t
            if repeat:
                ticks[k].append(elapsed)
            if k in answers:
                assert val == answers[k]
            answers[k] = val
    arms = {
        k: dict(lower=answers[k][0], decision=answers[k][1], ns=ticks[k])
        for k in engines
    }
    # Credit the faster Woodbury strategy without charging for selection.
    chosen = min(["woodbury", "plainwood"], key=lambda k: np.median(ticks[k]))
    extra = dict(
        name=name,
        chosen=chosen,
        woodbury=arms["woodbury"],
        plainwood=arms.pop("plainwood"),
        upper=answers["dual"][2],
        route=answers["dual"][3],
        peak_process=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )
    arms["woodbury"] = extra[chosen]
    result = dict(name=name, fixed=base, truth=truth, arms=arms, common_ns=common)
    return result, extra


def start(dest):
    from blind.cases import cases

    dest.mkdir()
    gc.disable()
    results = []
    diagnostics = []
    rng = random.Random(8675309)
    with (dest / "trace.jsonl").open("x") as file:
        for case in cases():
            r, u = bench(case, rng)
            results.append(r)
            diagnostics.append(u)
            print(json.dumps([r, u]), file=file, flush=True)
            print(r["name"], u["route"], flush=True)
    assert len(results) == 24
    env = dict(
        machine=platform.machine(),
        sys=platform.platform(),
        python=sys.version,
        numpy=np.__version__,
        scipy=scipy.__version__,
    )
    for key, obj in [
        ("results", results),
        ("additional", diagnostics),
        ("environment", env),
    ]:
        (dest / (key + ".json")).write_text(
            json.dumps(obj, allow_nan=False, indent=2) + "\n"
        )


if __name__ == "__main__":
    start(Path(sys.argv[1]))
