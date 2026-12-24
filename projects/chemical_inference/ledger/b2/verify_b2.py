#!/usr/bin/env python3
"""6C's own check of study B2 and of the pooled cross-talk limit. 6A's files are used only to rebuild the instances.
python3 verify_b2.py B2_DIR"""
import json, math, sys
from pathlib import Path
import numpy as np

b2 = Path(sys.argv[1]); sys.path.insert(0, str(b2))
import sat as theirs      # instance() only

def holds(clauses, model):
    return all(any(model[x >> 1] == 1 - (x & 1) for x in c) for c in clauses)

def decide(n, clauses):
    """Own complete search: assign variables in order of first appearance, stop a branch at the first clause with every literal false."""
    by_last = [[] for _ in range(n)]; order, seen = [], set()
    for c in clauses:
        for x in c:
            if x >> 1 not in seen: seen.add(x >> 1); order.append(x >> 1)
    order += [v for v in range(n) if v not in seen]; place = {v: k for k, v in enumerate(order)}
    for c in clauses: by_last[max(place[x >> 1] for x in c)].append(c)
    value = [None] * n
    def go(k):
        if k == n: return True
        v = order[k]
        for bit in (1, 0):
            value[v] = bit
            if all(any(value[x >> 1] == 1 - (x & 1) for x in c) for c in by_last[k]) and go(k + 1): return True
        value[v] = None; return False
    return go(0)

def count(n, clauses):
    """Number of satisfying assignments by enumerating all 2^n."""
    states = np.arange(1 << n, dtype=np.int64); good = np.ones(1 << n, dtype=bool)
    for c in clauses:
        ok = np.zeros(1 << n, dtype=bool)
        for x in c: ok |= ((states >> (x >> 1)) & 1) == 1 - (x & 1)
        good &= ok
    return int(good.sum())

rows = [json.loads(line) for line in open(b2 / "b2.jsonl")]
print("rows", len(rows), "cells", sorted({(r["n"], r["ratio"]) for r in rows}), "cut off", sum(r["satisfiable"] is None for r in rows))
models = sum(1 for r in rows if r["satisfiable"] and holds(theirs.instance(r["n"], r["ratio"], r["seed"]), [int(ch) for ch in r["model"]]))
print("models that satisfy every clause (own check):", models, "of", sum(bool(r["satisfiable"]) for r in rows))
sys.setrecursionlimit(10000); wrong = done = 0
for r in rows:
    if r["n"] > 50: continue
    done += 1; wrong += decide(r["n"], theirs.instance(r["n"], r["ratio"], r["seed"])) != r["satisfiable"]
print("own search, n up to 50:", done, "instances,", wrong, "disagreements")
counted = json.loads((b2 / "count20.json").read_text())["solutions"]; wrong = 0
for r in rows:
    if r["n"] != 20: continue
    k = count(20, theirs.instance(20, r["ratio"], r["seed"])); wrong += k != counted[f"{r['ratio']}/{r['seed']}"] or (k > 0) != r["satisfiable"]
print("own enumeration at n = 20: 40 instances,", wrong, "disagreements with 6A's counts or answers")
R, L, RUN, CORE = 1e9, math.log(1000), 250.0, 0.1 / 3600; read_out = (R - L) / L
print("core-seconds an instance a ten-fold win needs at the read-count bound:", round(10 * RUN / read_out / CORE, 3))
for n in (30, 50, 80):
    for q in (3.5, 4.26):
        cell = [r for r in rows if (r["n"], r["ratio"]) == (n, q)]; worst = max(r["seconds"] for r in cell)
        print(n, q, "satisfiable", sum(bool(r["satisfiable"]) for r in cell), "of", len(cell), "worst s", round(worst, 5), "factor at the read-count bound", round(worst * CORE / (RUN / read_out), 3))
c30 = json.loads((b2 / "count30.json").read_text())["solutions"]
for q in ("3.5", "4.26"):
    bits = [30 - math.log2(v) for k, v in c30.items() if k.startswith(q + "/") and v]
    print("n = 30, ratio", q, "bits a uniform pool needs (6A's counts):", round(min(bits), 1), "to", round(max(bits), 1))

print("== pooled cross-talk, Model A, K2 = 100, |J| up to 1.2")
K2, high, low = 100.0, 1.2, 0.5; top = math.sqrt(K2 / math.expm1(2 * high)) - 2
def load(j, c):          # smaller root of K2 x = eta (1 + c + x)^2, by bisection on [0, 1 + c]
    eta = math.expm1(2 * j); f = lambda x: K2 * x - eta * (1 + c + x) ** 2; a, b = 0.0, 1.0 + c
    for _ in range(200):
        m = (a + b) / 2; a, b = (m, b) if f(m) < 0 else (a, m)
    return a
js = [low + (high - low) * (i + 0.5) / 400 for i in range(400)]
loose = max(c / (2 * sum(load(j, c) for j in js) / 400) for c in (top * k / 400 for k in range(1, 401)))
print("largest foreign load", round(top, 4), "| crosstalk x edges in the bath: filler", round(top / 4, 4), "no filler", round(loose, 3))
for n, seconds in ((64, 0.475), (96, 5.28), (128, 10.2), (145, 206.3)):
    need = 10 * RUN / (seconds * CORE); edges = 2 * n
    print(n, "instances needed", f"{need:.3g}", "over the read count" if need > read_out else f"crosstalk at most {top / 4 / (need * edges):.2g} with filler, {loose / (need * edges):.2g} without",
          "| fit at 0.001:", math.floor(top / 4 / (0.001 * edges)), math.floor(loose / (0.001 * edges)))
