"""Reversible matched forks. Pass the pinned UCI optdigits data directory explicitly."""

import hashlib
import json
import time
import sys
from pathlib import Path
import numpy as np

D = 65
STEP = 2**16
VELOCITY = 2**26
LIMITS = np.iinfo(np.int32)
PIN = {
    "tra": "e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd",
    "tes": "6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8",
}


def digest(x):
    return hashlib.sha256(x.tobytes()).hexdigest()


def load(path, suffix):
    fn = path / ("optdigits." + suffix)
    assert hashlib.sha256(fn.read_bytes()).hexdigest() == PIN[suffix]
    m = np.loadtxt(fn, delimiter=",", dtype=int)
    return np.column_stack((m[:, :64] / 16, np.ones(len(m)))), m[:, 64]


def prob(z):
    p = np.exp(z - z.max(axis=1, keepdims=True))
    return p / p.sum(axis=1, keepdims=True)


def score(data, w):
    x, y = data
    p = prob(x @ w)
    return float(-np.log(p[np.arange(len(y)), y]).mean()), float(
        (p.argmax(1) == y).mean()
    )


def grad(data, w, idx):
    x, y = data
    a = x[idx]
    p = prob(a @ w)
    p[np.arange(len(idx)), y[idx]] -= 1
    return a.T @ p / len(idx)


def unit(x):
    return x / max(1.0e-9, np.sqrt(np.mean(x * x)))


def quant(x, scale):
    z = np.rint(x * scale)
    assert np.isfinite(z).all() and z.min() >= LIMITS.min and z.max() <= LIMITS.max
    return z.astype(np.int32)


def edit(z, delta, sign):
    # Addition is a bijection for a fixed recorded delta. Refuse numerical wrap.
    v = z.astype(np.int64) + sign * delta.astype(np.int64)
    if v.min() < LIMITS.min or v.max() > LIMITS.max:
        raise OverflowError
    z[:] = v


def step(z, data, batch, frozen, live):
    w = z[0] / STEP
    phi = z[1] / STEP
    mult = np.exp(phi)
    a, b = batch
    g = grad(data, w, a)
    mi = quant(0.8 * (z[2] / VELOCITY) + 0.2 * g, VELOCITY)
    dw = -0.0125 * mult * unit(mi / VELOCITY)
    # Bound changes of every class logit, for inputs in the unit cube.
    dw = np.clip(dw, -0.0625, 0.0625)
    dw *= np.minimum(1.0, 0.249 / np.maximum(1.0e-10, np.abs(dw).sum(0)))
    q = quant(dw, STEP)
    change = q / STEP
    h = grad(data, w + change, b)
    # Local straight-through approximation to the hypergradient at the applied edit.
    mo = quant(0.8 * (z[3] / VELOCITY) + 0.2 * h * change, VELOCITY)
    # The sole arm switch. Both still update all 650 rule parameters.
    proposal = mult if live else frozen
    dphi = np.clip(-0.025 * proposal * unit(mo / VELOCITY), -0.0625, 0.0625)
    new_phi = quant(np.clip(phi + dphi, -1.5, 1.5), STEP)
    target = np.stack((z[0].astype(np.int64) + q, new_phi, mi, mo))
    delta = target - z
    assert np.max(np.abs(delta)) <= LIMITS.max
    delta = delta.astype(np.int32)
    edit(z, delta, 1)
    return delta


def permute(data, kind, perm):
    x, y = data
    if kind == "image":
        assert sorted(perm) == list(range(64))
        return x[:, perm + [64]], y
    assert kind == "labels" and sorted(perm) == list(range(10))
    return x, np.asarray(perm)[y]


def arm(parent, train, test, case, batches, live):
    z = parent.copy()
    frozen = np.exp(parent[1] / STEP)
    costs = 0
    curve = []
    accuracy = []
    retention = []
    log = []
    anchors = []
    for task, perm in enumerate(case["tasks"]):
        tr, te = [permute(data, case["kind"], perm) for data in (train, test)]
        loss = []
        acc = []
        for b in batches[task]:
            tic = time.perf_counter_ns()
            delta = step(z, tr, b, frozen, live)
            costs += time.perf_counter_ns() - tic
            log.append(delta)
            anchors.append(digest(z))
            error, a = score(te, z[0] / STEP)
            loss.append(error)
            acc.append(a)
        curve.append(loss)
        accuracy.append(acc)
        retention.append(score(test, z[0] / STEP)[0])
    logs = np.stack(log)
    counts = (logs[:, :2] != 0).sum(axis=(2, 3))
    assert counts.min() > 0
    bound = float((np.abs(logs[:, 0].astype(np.int64)).sum(axis=1) / STEP).max())
    peak = float(np.max(np.abs(logs[:, :2])) / STEP)
    assert bound <= 0.25 and peak <= 0.0625
    end_rule_rms = float(
        np.sqrt(np.mean(((z[1].astype(float) - parent[1]) / STEP) ** 2))
    )
    # Undo each edit, validating every intermediate state as well as the fork.
    tic = time.perf_counter_ns()
    for i in range(len(log) - 1, -1, -1):
        edit(z, log[i], -1)
        assert digest(z) == (anchors[i - 1] if i else digest(parent))
    undo = time.perf_counter_ns() - tic
    ok = z.tobytes() == parent.tobytes()
    assert ok
    result = dict(
        curve=curve,
        accuracy=accuracy,
        retention=retention,
        reversible=ok,
        max_step=peak,
        gradient_examples=int(batches.size),
        edits=len(log),
    )
    extra = dict(
        fork=digest(parent),
        first=anchors[0],
        end=anchors[-1],
        edits_hash=digest(logs),
        undo_bytes=logs.nbytes,
        edit_ns=costs,
        undo_with_checks_ns=undo,
        logit_bound=bound,
        rule_end_rms=end_rule_rms,
        mean_nonzero=counts.mean(0).tolist(),
        initial_loss=score(test, parent[0] / STEP)[0],
    )
    return result, extra


def trial(case, train, test):
    rng = np.random.default_rng(case["seed"])
    z = np.zeros((4, D, 10), dtype=np.int32)
    z[0] = quant(rng.normal(0, 0.01, (D, 10)), STEP)
    for _ in range(32):
        step(z, train, rng.integers(len(train[0]), size=(2, 128)), None, True)
    assert np.std(z[1]) > 0
    assert len(case["tasks"]) == 8 and len(set(map(tuple, case["tasks"]))) == 4
    assert set(map(tuple, case["tasks"][:4])) == set(map(tuple, case["tasks"][4:]))
    assert all(a != b for a, b in zip(case["tasks"], case["tasks"][1:]))
    batches = rng.integers(len(train[0]), size=(8, 12, 2, 128))
    row = dict(kind=case["kind"], seed=case["seed"])
    diag = {**row, "batch_hash": digest(batches)}
    for key in "BC" if case["seed"] % 2 else "CB":
        row[key], diag[key] = arm(z, train, test, case, batches, key == "C")
    assert diag["B"]["first"] == diag["C"]["first"]
    assert diag["B"]["end"] != diag["C"]["end"]
    return row, diag


if __name__ == "__main__":
    data, schedule, dest = map(Path, sys.argv[1:])
    dest.mkdir()
    train, test = load(data, "tra"), load(data, "tes")
    rows = []
    receipts = []
    with (dest / "trace.jsonl").open("x") as f:
        for case in json.loads(schedule.read_text()):
            row, receipt = trial(case, train, test)
            rows.append(row)
            receipts.append(receipt)
            print(json.dumps(receipt), file=f, flush=True)
            if len(rows) % 12 == 0:
                print("completed", len(rows), flush=True)
    (dest / "rows.json").write_text(json.dumps(rows, allow_nan=False) + "\n")
