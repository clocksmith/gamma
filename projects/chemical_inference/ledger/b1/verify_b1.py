#!/usr/bin/env python3
"""6C's own check of study B1. Own elimination code (numpy); 6A's file is used only to rebuild the instances.
python3 verify_b1.py B1_DIR GAMMA_PROJECT_DIR"""
import json, math, sys
from pathlib import Path
import numpy as np

b1, project = Path(sys.argv[1]), Path(sys.argv[2])
sys.path.insert(0, str(b1)); sys.path.insert(0, str(project / "score"))
import exact_ising as theirs      # instance() only
import score as scorer

def order_min_fill(n, edges):
    adj = [set() for _ in range(n)]
    for i, j, _ in edges: adj[i].add(j); adj[j].add(i)
    left, order = set(range(n)), []
    while left:
        def fill(v):
            near = adj[v]; return sum(1 for a in near for b in near if a < b and b not in adj[a])
        v = min(sorted(left), key=lambda u: (fill(u), len(adj[u])))
        for a in adj[v]:
            adj[a] |= adj[v] - {a}; adj[a].discard(v)
        left.remove(v); order.append(v)
    return order

def eliminate(n, edges, fields, mode):
    """log of the sum (mode 'sum') or the max (mode 'max') of exp(sum J s_i s_j + sum h s_i) over all states."""
    factors = [((v,), np.array([-h, h])) for v, h in enumerate(fields)]
    factors += [((min(i, j), max(i, j)), np.array([[c, -c], [-c, c]])) for i, j, c in edges]
    total = 0.0
    for v in order_min_fill(n, edges):
        mine = [f for f in factors if v in f[0]]; factors = [f for f in factors if v not in f[0]]
        scope = sorted(set().union(*(f[0] for f in mine)))
        table = np.zeros([2] * len(scope))
        for names, t in mine:
            shape = [2 if u in names else 1 for u in scope]; table = table + t.reshape(shape)
        axis = scope.index(v)
        if mode == "max": out = table.max(axis=axis)
        else:
            top = table.max(axis=axis, keepdims=True); out = np.squeeze(top, axis=axis) + np.log(np.exp(table - top).sum(axis=axis))
        rest = tuple(u for u in scope if u != v)
        if rest: factors.append((rest, out))
        else: total += float(out)
    return total

def log_weight(n, edges, fields, state):
    s = [1 if state >> i & 1 else -1 for i in range(n)]
    return sum(c * s[i] * s[j] for i, j, c in edges) + sum(h * x for h, x in zip(fields, s))

rows = [json.loads(line) for line in open(b1 / "b1.jsonl")]
ground = {(r["n"], r["seed"], r["magnitudes"][1]): r for r in rows if r["job"] == "ground"}
sums = {(r["n"], r["seed"], r["magnitudes"][1]): r for r in rows if r["job"] == "sum"}
LN2 = math.log(2)

print("== n = 16, the scorer's own enumeration against 6A's solver")
for seed in range(1, 6):
    case = json.loads((b1 / "cases16" / f"b1-n16-s{seed}.json").read_text()); law = scorer.target_law(case); best = scorer.ground_states(law)
    g, z = ground[(16, seed, 1.2)], sums[(16, seed, 1.2)]
    ranked = sorted(set(round(math.log(p), 9) for p in law), reverse=True)
    mine = {"ground": [str(i) for i in best], "bits": -math.log2(sum(law[i] for i in best)), "gap": ranked[0] - ranked[1]}
    his = {"ground": g["ground_states"], "bits": -(g["log_weight"] - z["log_z"]) / LN2, "gap": g["gap"]}
    ok = mine["ground"] == his["ground"] and abs(mine["bits"] - his["bits"]) < 1e-6 and abs(mine["gap"] - his["gap"]) < 1e-6
    print(seed, "agree" if ok else "DIFFER", mine["ground"], round(mine["bits"], 3), round(mine["gap"], 3))

print("== n = 16: depletion at s per unsatisfied edge against couplings raised by ln(1/s)/2, brute force")
case = json.loads((b1 / "cases16" / "b1-n16-s1.json").read_text()); n, edges, fields = case["n"], case["edges"], case["fields"]
law = scorer.target_law(case); best = scorer.ground_states(law)[0]; s = 0.6
def open_edges(state):
    x = [1 if state >> i & 1 else -1 for i in range(n)]; return sum(c * x[i] * x[j] < 0 for i, j, c in edges)
depleted = [p * s ** open_edges(k) for k, p in enumerate(law)]; share = depleted[best] / sum(depleted)
shifted = dict(case, edges=[[i, j, c + math.copysign(math.log(1 / s) / 2, c)] for i, j, c in edges]); law2 = scorer.target_law(shifted)
print("share after depletion", round(share, 9), "| share under raised couplings", round(law2[best], 9), "| same", abs(share - law2[best]) < 1e-9)

print("== n = 64: own elimination against 6A (ground log weight, log Z, bits before, bits after at 6A's best pass)")
pool = {r["seed"]: r for r in map(json.loads, open(b1 / "pool64.jsonl"))}
R, N, L, RUN, CORE = 1e9, 6.02214076e15, math.log(1000), 250.0, 0.1 / 3600
for seed in range(1, 6):
    edges, fields = theirs.instance(64, seed, 0.5, 1.2); g, z, pl = ground[(64, seed, 1.2)], sums[(64, seed, 1.2)], pool[seed]
    top, log_z = eliminate(64, edges, fields, "max"), eliminate(64, edges, fields, "sum")
    state = int(g["ground_states"][0]); w = log_weight(64, edges, fields, state)
    x = pl["best_delta"]; raised = [[i, j, c + math.copysign(x, c)] for i, j, c in edges]
    after = (log_weight(64, raised, fields, state) - eliminate(64, raised, fields, "sum"))
    base = w - log_z; u = g["unsatisfied"][0]
    instances = min(R * math.exp(after) / L, N * math.exp(base - 2 * x * u) / L); factor = g["ground_seconds"] * CORE / (RUN / instances)
    ok = abs(top - g["log_weight"]) < 1e-6 and abs(w - top) < 1e-6 and abs(log_z - z["log_z"]) < 1e-6 and abs(-after / LN2 - pl["bits_after"]) < 0.006 and abs(factor - pl["factor"]) < 0.006
    print(seed, "agree" if ok else "DIFFER", "max", round(top, 3), "logZ", round(log_z, 4), "bits before", round(-base / LN2, 2), "after", round(-after / LN2, 2), "instances", f"{instances:.3g}", "factor", round(factor, 3))

print("== best single pass on a uniformly random pool, 64 spins, 128 edges, 20 open in the ground state")
best = max(((min(math.log2(N * s ** 20 / L), math.log2(s ** 20 / ((1 + s) / 2) ** 128 * (R - L) / L)), s) for s in [k / 10000 for k in range(1, 10000)]))
print("bits", round(best[0], 2), "s", best[1], "yield", f"{best[1] ** 20:.2g}")
print("== read count alone, 64 spins: instances one run can read", f"{(R - L) / L:.4g}", "| factor at", max(ground[(64, k, 1.2)]["ground_seconds"] for k in range(1, 6)), "s worst:",
      round(max(ground[(64, k, 1.2)]["ground_seconds"] for k in range(1, 6)) * CORE / (RUN / ((R - L) / L)), 2))
for n in (64, 96):
    secs = [sums[(n, k, 1.2)]["sample_seconds"] for k in range(1, 6) if "sample_seconds" in sums[(n, k, 1.2)]]
    print(f"== exact sampler, {n} spins: {len(secs)} of 5 fit, worst {max(secs):.3f} s per 1,000; factor", round(max(secs) / 1000 * CORE / (RUN / R), 4))
