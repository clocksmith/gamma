#!/usr/bin/env python3
"""Exact clocks for 6B's contract check: integrated times on the microstate chain, and the A5 slow-flip price.

    python3 checks/contract_check3.py

Statements here are about the protocol's models. Standard library only.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from contract_check import compile_ideal, edge_partition, ising_logs, microstates, normalise, transitions

DEV = Path(__file__).resolve().parent.parent / "cases" / "dev"
RATES = {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0}


def solve(rows, diagonal, root, rhs, tolerance=1e-10):
    """Conjugate gradient for the symmetrised generator, orthogonal to its null vector `root`."""
    def project(v):
        overlap = math.fsum(a * b for a, b in zip(v, root))
        return [a - overlap * b for a, b in zip(v, root)]

    def apply(v):
        return [d * v[k] - sum(w * v[t] for t, w in row) for k, (d, row) in enumerate(zip(diagonal, rows))]

    r = project(rhs)
    x, p = [0.0] * len(r), list(r)
    rr = start = math.fsum(v * v for v in r)
    while rr > tolerance ** 2 * start:
        q = apply(p)
        alpha = rr / math.fsum(a * b for a, b in zip(p, q))
        x = [a + alpha * b for a, b in zip(x, p)]
        r = [a - alpha * b for a, b in zip(r, q)]
        new = math.fsum(v * v for v in r)
        p = [a + new / rr * b for a, b in zip(r, p)]
        rr = new
    return project(x)


def load(name):
    case = json.loads((DEV / f"{name}.json").read_text())
    return case["n"], [tuple(e) for e in case["edges"]], case["fields"], case["K2"]


def microstate_times(name):
    n, edges, fields, k2 = load(name)
    x, y = compile_ideal(edges, fields, k2)
    states = microstates(n, edges, x, y, k2)
    keys = list(states)
    place = {s: k for k, s in enumerate(keys)}
    total = sum(states.values())
    root = [math.sqrt(states[s] / total) for s in keys]
    rows, diagonal = [], []
    for k, s in enumerate(keys):
        out = [(place[t], r) for t, r in transitions(s, n, edges, x, y, k2, RATES)]
        diagonal.append(sum(r for _, r in out))
        rows.append([(t, r * root[k] / root[t]) for t, r in out])
    watch = {"energy": [-sum(c * s[0][i] * s[0][j] for i, j, c in edges) - sum(h * v for h, v in zip(fields, s[0])) for s in keys]}
    for i in range(n):
        watch[f"spin {i}"] = [s[0][i] for s in keys]
    for i, j, _ in edges:
        watch[f"edge {i}{j}"] = [s[0][i] * s[0][j] for s in keys]
    times = {}
    for label, f in watch.items():
        mean = math.fsum(v * w * w for v, w in zip(f, root))
        g = [(v - mean) * w for v, w in zip(f, root)]
        times[label] = 2 * math.fsum(a * b for a, b in zip(solve(rows, diagonal, root, g), g)) / math.fsum(v * v for v in g)
    print(f"  {name} ({len(keys)} microstates): integrated time 2 * integral of rho: " + ", ".join(f"{k} {v:.1f}" for k, v in times.items()))


def relaxation(n, rate, logs):
    """1 / spectral gap of a reversible single-flip chain, by inverse iteration."""
    p = normalise(logs)
    root = [math.sqrt(v) for v in p]
    rows, diagonal = [], []
    for s in range(2 ** n):
        out = [(s ^ 1 << i, rate(s, i)) for i in range(n)]
        diagonal.append(sum(r for _, r in out))
        rows.append([(t, r * root[s] / root[t]) for t, r in out])
    v = [math.sin(1.0 + 3 * s) for s in range(2 ** n)]
    value = 0.0
    for _ in range(40):
        w = solve(rows, diagonal, root, v, 1e-8)
        norm = math.sqrt(math.fsum(a * a for a in w))
        size = math.sqrt(math.fsum(a * a for a in v))
        if abs(norm / size - value) < 1e-6 * norm / size:
            break
        value, v = norm / size, [a / norm for a in w]
    return norm / size


def price(name):
    n, edges, fields, k2 = load(name)
    x, y = compile_ideal(edges, fields, k2)
    logs = ising_logs(n, edges, fields)

    def chemical(s, i):
        spin = [1 if s >> k & 1 else -1 for k in range(n)]
        r = 1 / (1 + y[i, spin[i]])
        for e, (p, q, _) in enumerate(edges):
            if i == p:
                r *= (1 + x[e, 1, spin[q]] + x[e, -1, spin[q]]) / edge_partition(x, e, spin[p], spin[q], k2)
            elif i == q:
                r *= (1 + x[e, spin[p], 1] + x[e, spin[p], -1]) / edge_partition(x, e, spin[p], spin[q], k2)
        return r

    def glauber(s, i):
        return 1 / (1 + math.exp(logs[s] - logs[s ^ 1 << i]))

    a, b = relaxation(n, chemical, logs), relaxation(n, glauber, logs)
    print(f"  {name}: slow-flip relaxation {a:.3g} / k_flip, Glauber at one attempt per spin per 1/k_flip {b:.3g}, ratio {a / b:.3g}", flush=True)


if __name__ == "__main__":
    print("== exact integrated times on the microstate chain")
    microstate_times("dev-edge")
    microstate_times("dev-triangle-frustrated")
    print("== A5 kinetic price, slow-flip limit")
    for case in ("dev-edge", "dev-triangle-frustrated", "dev-k33", "dev-k33-noise", "dev-petersen-noise"):
        price(case)
