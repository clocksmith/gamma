#!/usr/bin/env python3
"""6C's own check of study B2 and of the pooled cross-talk limit. Standard library only; 6A's file is used only to rebuild the instances.

    python3 verify_b2.py [--count30]      run from this folder; --count30 also counts solutions at 30 variables
"""
import json, math, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.dont_write_bytecode = True
import sat as theirs      # instance() only


def holds(clauses, model):
    return all(any(model[x >> 1] == 1 - (x & 1) for x in c) for c in clauses)


def count(n, clauses, stop_at=None):
    """Own complete search. A branch ends at the first clause with every literal false. The order is fixed before the search:
    next comes the variable that closes the most clauses, then the one in the most clauses already begun.
    Returns the number of satisfying assignments, or stops once it reaches `stop_at`."""
    used = sorted({x >> 1 for c in clauses for x in c}); placed, order = set(), []
    while len(order) < len(used):
        def rank(v):
            mine = [c for c in clauses if any(x >> 1 == v for x in c)]
            closes = sum(all(x >> 1 == v or x >> 1 in placed for x in c) for c in mine)
            begun = sum(any(x >> 1 in placed for x in c) for c in mine)
            return (closes, begun, len(mine), -v)
        v = max((u for u in used if u not in placed), key=rank); placed.add(v); order.append(v)
    free = n - len(order); place = {v: k for k, v in enumerate(order)}; by_last = [[] for _ in order]
    for c in clauses: by_last[max(place[x >> 1] for x in c)].append(c)
    value = [None] * n; depth = len(order)
    def go(k):
        if k == depth: return 1 << free
        v, total = order[k], 0
        for bit in (1, 0):
            value[v] = bit
            if all(any(value[x >> 1] == 1 - (x & 1) for x in c) for c in by_last[k]):
                total += go(k + 1)
                if stop_at and total >= stop_at: break
        value[v] = None; return total
    return go(0)


rows = [json.loads(line) for line in open(HERE / "b2.jsonl")]; wrong = 0
print("rows", len(rows), "cut off", sum(r["satisfiable"] is None for r in rows))
models = sum(1 for r in rows if r["satisfiable"] and holds(theirs.instance(r["n"], r["ratio"], r["seed"]), [int(ch) for ch in r["model"]]))
wrong += models != sum(bool(r["satisfiable"]) for r in rows)
print("models that satisfy every clause:", models, "of", sum(bool(r["satisfiable"]) for r in rows))
sys.setrecursionlimit(10000); bad = done = 0
for r in rows:
    if r["n"] > 50: continue
    done += 1; bad += (count(r["n"], theirs.instance(r["n"], r["ratio"], r["seed"]), stop_at=1) > 0) != r["satisfiable"]
wrong += bad; print("own search, up to 50 variables:", done, "instances,", bad, "disagreements")
for n in ((20, 30) if "--count30" in sys.argv else (20,)):
    theirs_counts = json.loads((HERE / f"count{n}.json").read_text())["solutions"]; bad = 0
    for r in rows:
        if r["n"] == n: bad += count(n, theirs.instance(n, r["ratio"], r["seed"])) != theirs_counts[f"{r['ratio']}/{r['seed']}"]
    wrong += bad; print(f"own count of solutions at {n} variables: 40 instances,", bad, "disagreements with 6A's counts")
R, L, RUN, CORE = 1e9, math.log(1000), 250.0, 0.1 / 3600; read_out = (R - L) / L
print("core-seconds an instance a ten-fold win needs at the read-count bound:", round(10 * RUN / read_out / CORE, 3))
for n in (30, 50, 80):
    for q in (3.5, 4.26):
        cell = [r for r in rows if (r["n"], r["ratio"]) == (n, q)]; worst = max(r["seconds"] for r in cell)
        print(n, q, "satisfiable", sum(bool(r["satisfiable"]) for r in cell), "of", len(cell), "worst s", round(worst, 5), "factor at the read-count bound", round(worst * CORE / (RUN / read_out), 3))

print("== pooled cross-talk, Model A, K2 = 100, couplings 0.5 to 1.2")
K2, high, low = 100.0, 1.2, 0.5; top = math.sqrt(K2 / math.expm1(2 * high)) - 2
def load(j, c):          # smaller root of K2 x = eta (1 + c + x)^2, by bisection on [0, 1 + c]
    eta = math.expm1(2 * j); a, b = 0.0, 1.0 + c
    for _ in range(200):
        m = (a + b) / 2; a, b = (m, b) if K2 * m - eta * (1 + c + m) ** 2 < 0 else (a, m)
    return a
js = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
loose = max(c / (2 * sum(load(j, c) for j in js) / 400) for c in (top * k / 400 for k in range(1, 401)))
print("largest foreign load", round(top, 4), "| cross-talk times edges in the bath: filler", round(top / 4, 4), "no filler", round(loose, 3))
for n, seconds in ((64, 0.475), (96, 5.28), (128, 10.2), (145, 206.3)):
    need = 10 * RUN / (seconds * CORE); edges = 2 * n
    print(n, "instances needed", f"{need:.3g}", "over the read count" if need > read_out else f"cross-talk at most {top / 4 / (need * edges):.2g} with filler, {loose / (need * edges):.2g} without",
          "| fit at 0.001:", math.floor(top / 4 / (0.001 * edges)), math.floor(loose / (0.001 * edges)))
print("disagreements:", wrong); raise SystemExit(1 if wrong else 0)
