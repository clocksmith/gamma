#!/usr/bin/env python3
"""6C's own check of study B1. Own elimination code, standard library only; 6A's file is used only to rebuild the instances.

    python3 verify_b1.py        run from this folder
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent.parent / "score"))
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


def widen(table, scope, wide):
    """A table over `scope` as a table over `wide`. Bit p of an index is the unit wide[p], set when it is +1."""
    have = set(scope)
    for p, v in enumerate(wide):
        if v not in have:
            block = 1 << p; table = [x for k in range(0, len(table), block) for x in table[k:k + block] * 2]
    return table


def eliminate(n, edges, fields, mode):
    """log of the sum (mode 'sum') or the max (mode 'max') of exp(sum J s_i s_j + sum h s_i) over all states."""
    factors = [((v,), [-h, h]) for v, h in enumerate(fields)]
    factors += [((min(i, j), max(i, j)), [c, -c, -c, c]) for i, j, c in edges]
    total = 0.0
    for v in order_min_fill(n, edges):
        mine = [f for f in factors if v in f[0]]; factors = [f for f in factors if v not in f[0]]
        wide = sorted(set().union(*(f[0] for f in mine))); table = [0.0] * (1 << len(wide))
        for scope, t in mine: table = [a + b for a, b in zip(table, widen(t, scope, wide))]
        block = 1 << wide.index(v); out = []
        for k in range(0, len(table), 2 * block):
            low, high = table[k:k + block], table[k + block:k + 2 * block]
            if mode == "max": out += [a if a > b else b for a, b in zip(low, high)]
            else: out += [(a if a > b else b) + math.log1p(math.exp(-abs(a - b))) for a, b in zip(low, high)]
        rest = tuple(u for u in wide if u != v)
        if rest: factors.append((rest, out))
        else: total += out[0]
    return total


def log_weight(n, edges, fields, state):
    s = [1 if state >> i & 1 else -1 for i in range(n)]
    return sum(c * s[i] * s[j] for i, j, c in edges) + sum(h * x for h, x in zip(fields, s))


rows = [json.loads(line) for line in open(HERE / "b1.jsonl")]
ground = {(r["n"], r["seed"], r["magnitudes"][1]): r for r in rows if r["job"] == "ground"}
sums = {(r["n"], r["seed"], r["magnitudes"][1]): r for r in rows if r["job"] == "sum"}
LN2, wrong = math.log(2), 0

print("== 16 spins: the scorer's own enumeration against 6A's solver")
for seed in range(1, 6):
    case = json.loads((HERE / "cases16" / f"b1-n16-s{seed}.json").read_text()); law = scorer.target_law(case); best = scorer.ground_states(law)
    g, z = ground[(16, seed, 1.2)], sums[(16, seed, 1.2)]
    ranked = sorted(set(round(math.log(p), 9) for p in law), reverse=True)
    mine = {"ground": [str(i) for i in best], "bits": -math.log2(sum(law[i] for i in best)), "gap": ranked[0] - ranked[1]}
    his = {"ground": g["ground_states"], "bits": -(g["log_weight"] - z["log_z"]) / LN2, "gap": g["gap"]}
    ok = mine["ground"] == his["ground"] and abs(mine["bits"] - his["bits"]) < 1e-6 and abs(mine["gap"] - his["gap"]) < 1e-6; wrong += not ok
    print(seed, "agree" if ok else "DIFFER", mine["ground"], round(mine["bits"], 3), round(mine["gap"], 3))

print("== 16 spins: depletion at s per unsatisfied edge against couplings raised by ln(1/s)/2, by enumeration")
case = json.loads((HERE / "cases16" / "b1-n16-s1.json").read_text()); n, edges, fields = case["n"], case["edges"], case["fields"]
law = scorer.target_law(case); best = scorer.ground_states(law)[0]; s = 0.6
def open_edges(state):
    x = [1 if state >> i & 1 else -1 for i in range(n)]; return sum(c * x[i] * x[j] < 0 for i, j, c in edges)
depleted = [p * s ** open_edges(k) for k, p in enumerate(law)]; share = depleted[best] / sum(depleted)
law2 = scorer.target_law(dict(case, edges=[[i, j, c + math.copysign(math.log(1 / s) / 2, c)] for i, j, c in edges]))
ok = abs(share - law2[best]) < 1e-9; wrong += not ok
print("share after depletion", round(share, 9), "| share under raised couplings", round(law2[best], 9), "| same", ok)

print("== 16 to 64 spins: own elimination against 6A (ground log weight, log Z, bits before, bits after and factor at 6A's best pass); own search for the best pass where the factor is over 5")
R, N, L, RUN, CORE = 1e9, 6.02214076e15, math.log(1000), 250.0, 0.1 / 3600
for n in (16, 24, 32, 48, 64):
    pool = {r["seed"]: r for r in map(json.loads, open(HERE / f"pool{n}.jsonl"))}
    for seed in range(1, 6):
        edges, fields = theirs.instance(n, seed, 0.5, 1.2); g, z, pl = ground[(n, seed, 1.2)], sums[(n, seed, 1.2)], pool[seed]
        top, log_z = eliminate(n, edges, fields, "max"), eliminate(n, edges, fields, "sum")
        state = int(g["ground_states"][0]); w = log_weight(n, edges, fields, state); base = w - log_z; u = g["unsatisfied"][0]; money = g["ground_seconds"] * CORE / RUN

        def branches(x):
            """Logs of the two limits on instances solved in one run, at the stated miss probability: reads, then molecules."""
            raised = [[i, j, c + math.copysign(x, c)] for i, j, c in edges]
            return log_weight(n, raised, fields, state) - eliminate(n, raised, fields, "sum") + math.log(R / L), base - 2 * x * u + math.log(N / L)

        reads, molecules = branches(pl["best_delta"]); factor = math.exp(min(reads, molecules)) * money
        ok = (abs(top - g["log_weight"]) < 1e-6 and abs(w - top) < 1e-6 and abs(log_z - z["log_z"]) < 1e-6 and abs(-base / LN2 - pl["bits_before"]) < 0.006
              and abs(-(reads - math.log(R / L)) / LN2 - pl["bits_after"]) < 0.006 and abs(factor - pl["factor"]) < 0.006)
        line = f"{n} {seed} max {top:.3f} log Z {log_z:.4f} bits before {-base / LN2:.2f} after {-(reads - math.log(R / L)) / LN2:.2f} factor {factor:.3f}, at one read an instance {factor * L:.2f}"
        if factor * L >= 5:
            # The reads limit rises with the pass and the molecule limit falls, so the best pass is where they cross.
            low, high = 0.0, 4.0
            for _ in range(40):
                x = (low + high) / 2; a, b = branches(x)
                if a < b: low = x
                else: high = x
            a, b = branches(low); later, _ = branches(low + 0.01); best = math.exp(min(a, b)) * money
            ok = ok and later >= a and factor <= best * (1 + 1e-6) and best <= factor * 1.03
            line += f" | own search: best pass raises couplings by {low:.4f}, factor at one read an instance {best * L:.2f}"
        wrong += not ok; print("agree" if ok else "DIFFER", line)

print("== best single pass on a uniformly random pool, 64 spins, 128 edges, 20 open in the ground state")
bits, s = max((min(math.log2(N * s ** 20 / L), math.log2(s ** 20 / ((1 + s) / 2) ** 128 * (R - L) / L)), s) for s in [k / 10000 for k in range(1, 10000)])
print("bits", round(bits, 2), "per-site survival", s, "yield", f"{s ** 20:.2g}")
worst = max(ground[(64, k, 1.2)]["ground_seconds"] for k in range(1, 6))
print("== read count alone, 64 spins: one run reads out", f"{(R - L) / L:.4g}", "instances | factor at the worst", round(worst, 3), "s:", round(worst * CORE / (RUN / ((R - L) / L)), 2))
for n in (64, 96):
    secs = [sums[(n, k, 1.2)]["sample_seconds"] for k in range(1, 6) if "sample_seconds" in sums[(n, k, 1.2)]]
    print(f"== exact sampler, {n} spins: {len(secs)} of 5 fit, worst {max(secs):.3f} s per 1,000; factor", round(max(secs) / 1000 * CORE / (RUN / R), 4))
print("disagreements:", wrong); raise SystemExit(1 if wrong else 0)
