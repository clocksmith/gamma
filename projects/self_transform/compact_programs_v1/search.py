"""Fits only from the development sufficient statistics. No access to test events."""

import json
import time
from pathlib import Path
import sys
import numpy as np
from wire import apply, pack, measure, sha
from corpus import LANGS

R = np.arange(729)
COL = np.arange(27)
GRID = [(alpha, beta) for beta in [0.0, 0.25, 0.75, 2.0] for alpha in [0.0, 32.0]]


def local(w, u):
    # Closed-form best singleton edit. A pair demotes the current winner while
    # promoting a competing output. The new winner also has to beat third place.
    cur = w.argmax(1)
    q = w.copy()
    q[R, cur] = -100000
    runner = q.max(1)
    needed = np.maximum((w[R, cur, None] - w) // 2 + 1, runner[:, None] - w + 1)
    cost = np.maximum(needed, 1)
    gains = u - u[R, cur, None]
    gains[cost > 256] = 0
    pick = gains.argmax(1)
    return cur, pick, cost[R, pick], gains[R, pick]


def fixed(w, u):
    cur, pick, k, g = local(w, u)
    return [
        (int(i), int(pick[i]), int(cur[i]), int(k[i]))
        for i in np.argsort(-g, kind="stable")[:48]
        if g[i] > 1e-8
    ]


def choose(w, u):
    # Re-evaluate the gain after each committed operation. Candidate block
    # offsets compete against the best exact single-row pair on the same scale.
    cur, pick, k, g = local(w, u)
    idx = int(g.argmax())
    amount = g[idx]
    op = (idx, int(pick[idx]), int(cur[idx]), int(k[idx]))
    baseline = u[R, cur, None]
    gaps = w[R, cur, None] - w + (COL > cur[:, None])
    q = w.copy()
    q[R, cur] = -100000
    second = q.argmax(1)
    margin = w[R, cur] - w[R, second] + (second > cur)
    down = u[R, second] - baseline[:, 0]
    for step in [32, 64, 128, 256]:
        delta = np.where(gaps <= step, u - baseline, 0.0)
        by = delta.reshape(27, 27, 27)
        dec = np.zeros_like(delta)
        dec[R, cur] = np.where(margin <= step, down, 0.0)
        dn = dec.reshape(27, 27, 27)
        for signed, v in [(step, by), (-step, dn)]:
            benefit = np.vstack((v.sum(0), v.sum(1), v.sum((0, 1))))
            r, a = divmod(int(benefit.argmax()), 27)
            if benefit[r, a] > amount + 1.0e-8:
                op = (729 + r, a, 31, signed)
                amount = benefit[r, a]
    return op, amount


def program(w, u):
    w = w.astype(int)
    ops = []
    for _ in range(48):
        op, v = choose(w, u)
        if v < 1.0e-8:
            break
        old = u[R, w.argmax(1)].sum()
        tmp = w.astype("<i2")
        apply(tmp, pack([op]))
        w = tmp.astype(int)
        assert abs(u[R, w.argmax(1)].sum() - old - v) < 1.0e-6
        ops.append(op)
    return ops


def propose(base, u, mode):
    if mode == "adapter":
        # Full task table. Posterior mean under a Dirichlet prior with optional
        # pooled retention counts. Quantize once at the same lattice resolution.
        v = u + 0.5
        z = np.rint(np.log(v / v.sum(1, keepdims=True)) * 256.0)
        assert np.isfinite(z).all() and np.max(np.abs(z)) <= 32767
        return z.astype("<i2"), None
    ops = (program if mode == "program" else fixed)(base.astype(int), u)
    z = base.copy()
    apply(z, pack(ops))
    return z, ops


def acc(z, vals):
    pred = z.argmax(1)
    return {k: int(a[R, pred].sum()) for k, a in vals.items()}


def fit(lang, mode, base, support, vals):
    start = time.process_time_ns()
    first = acc(base, vals)
    others = [k for k in LANGS if k != lang]
    retain = sum(support[k] for k in others) * 0.5
    p = np.exp(base.astype(float) / 256.0)
    p /= p.sum(axis=1, keepdims=True)
    options = []
    records = []
    for number, (alpha, beta) in enumerate(GRID):
        u = support[lang] + alpha * p + beta * retain
        z, ops = propose(base, u, mode)
        counts = acc(z, vals)
        damage = max(first[k] - counts[k] for k in others)
        violation = max(0, damage * 100 - 24576)
        key = (-violation, counts[lang], -damage, -number)
        options.append((key, z, ops, number))
        records.append(
            dict(
                alpha=alpha,
                beta=beta,
                correct=counts,
                violation=violation > 0,
                artifact_hash=sha(z.tobytes() if ops is None else pack(ops)),
            )
        )
    chosen, z, ops, n = max(options, key=lambda x: x[0])
    elapsed = time.process_time_ns() - start
    assert elapsed <= 5_000_000_000
    return (
        z,
        ops,
        dict(
            cpu_ns=elapsed,
            base_val=first,
            candidates=records,
            selected=n,
            within_retention_budget=chosen[0] == 0,
        ),
    )


def main(dest):
    dest.mkdir()
    with np.load("development.npz") as f:
        base = f["base"]
        support = {k: f[k + "_support"] for k in LANGS}
        val = {k: f[k + "_val"] for k in LANGS}
    assert all(a.sum() == 100000 for a in support.values()) and all(
        a.sum() == 24576 for a in val.values()
    )
    policies = {"base": base.argmax(1).tolist()}
    receipt = {}
    for lang in ["de", "es"]:
        for mode in ["fixed", "program", "adapter"]:
            name = lang + "_" + mode
            z, ops, d = fit(lang, mode, base, support, val)
            policy = z.argmax(1)
            policies[name] = policy.tolist()
            d["changed_contexts"] = int((policy != base.argmax(1)).sum())
            d["task_table_bytes"] = z.nbytes
            d["top1_only_bytes"] = len(bytes(policy.tolist()))
            if ops is not None:
                info = measure(base, ops)
                assert info["program_bytes"] * 16 <= base.nbytes
                assert info["intermediate_hashes"][-1] == sha(z.tobytes())
                d.update(ops=ops, undo=info)
                (dest / (name + ".rev")).write_bytes(pack(ops))
            else:
                (dest / (name + ".i16")).write_bytes(z.tobytes())
            receipt[name] = d
            print(name, d["selected"], d["changed_contexts"], d["cpu_ns"], flush=True)
    for fname, obj in [("policies", policies), ("receipt", receipt)]:
        (dest / (fname + ".json")).write_text(json.dumps(obj, allow_nan=False) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
