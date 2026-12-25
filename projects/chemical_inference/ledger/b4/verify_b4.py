#!/usr/bin/env python3
"""6C's own check of study B4. Own elimination and own bound arithmetic, standard library only.

    python3 -B verify_b4.py        run from this folder

Study B4 bounds the ground state's share from above by summing exact weights over a set of states that holds the
ground state: a few spins held at their ground values, plus each state set with one held spin turned over. The sets
differ in the held spins, so no state is counted twice and the sum cannot pass Z. What can go wrong is a slice sum
that is too large, or arithmetic after it. This file checks both:

1. every row: the stated ground state has the stated weight and open edges, and the two factors follow from the
   row's own table of bits by this file's arithmetic;
2. 64 spins, where the whole sum fits: the bound never claims a smaller share than this file's exact one;
3. the row with the largest factor at 128 and at 145 spins: 6A's code gives the row's bits again, and its slice
   sums equal this file's own elimination of the same slices.
"""
import json, math, sys
from operator import add, mul
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "b1"))
import exact_ising as theirs      # instance() only
import bound as theirs_bound      # clamp() and Slices, the code under check
import b4 as theirs_b4            # BUDGET only

R, N, L, RUN, CORE, LN2 = 1e9, 6.02214076e15, math.log(1000), 250.0, 0.1 / 3600, math.log(2)


def min_fill_order(n, edges):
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
    """A table over `scope` as a table over `wide`. Bit p of an index is the spin wide[p], set when it is +1."""
    have = set(scope)
    for p, v in enumerate(wide):
        if v not in have:
            block = 1 << p; table = [x for k in range(0, len(table), block) for x in table[k:k + block] * 2]
    return table


def log_sum(n, edges, fields):
    """log of the sum of exp(sum J s_i s_j + sum h s_i) over all states. Tables hold weights and are rescaled after every spin."""
    order = min_fill_order(n, edges); place = {v: k for k, v in enumerate(order)}
    key = lambda scope: tuple(sorted(scope, key=lambda v: -place[v]))            # the spin summed first sits in the top bit
    factors = [((v,), [math.exp(-h), math.exp(h)]) for v, h in enumerate(fields)]
    for i, j, c in edges:
        a, b = key((i, j)); factors.append(((a, b), [math.exp(c), math.exp(-c), math.exp(-c), math.exp(c)]))
    total, width = 0.0, 0
    for v in order:
        mine = [f for f in factors if v in f[0]]; factors = [f for f in factors if v not in f[0]]
        wide = key(set().union(*(f[0] for f in mine))); table = None; width = max(width, len(wide) - 1)
        for scope, t in mine:
            t = widen(t, scope, wide); table = t if table is None else list(map(mul, table, t))
        half = len(table) // 2; out = list(map(add, table[:half], table[half:])); top = max(out); total += math.log(top)
        if len(wide) > 1: factors.append((wide[:-1], [x / top for x in out]))
    return total, width


def slice_log_sum(n, edges, fields, fixed, delta):
    """log of the sum over every state that agrees with `fixed`, every |J| raised by delta. Own conditioning, own elimination."""
    free = [v for v in range(n) if v not in fixed]; name = {v: k for k, v in enumerate(free)}
    h = [fields[v] for v in free]; rest = []; constant = sum(fields[v] * s for v, s in fixed.items())
    for i, j, c in edges:
        c += math.copysign(delta, c)
        if i in fixed and j in fixed: constant += c * fixed[i] * fixed[j]
        elif i in fixed: h[name[j]] += c * fixed[i]
        elif j in fixed: h[name[i]] += c * fixed[j]
        else: rest.append((name[i], name[j], c))
    value, width = log_sum(len(free), rest, h)
    return value + constant, width


def log_add(values):
    top = max(values); return top + math.log(math.fsum(math.exp(x - top) for x in values))


def best_any_delta(points, line):
    """Upper bound on the largest min(f, g) over delta >= 0. f is concave and known only at `points`; g is the falling line (value at 0, slope).

    Between two grid points a concave f lies under the line through the two points before them and under the line through the two after."""
    g = lambda x: line[0] + line[1] * x
    def through(i):
        (x0, y0), (x1, y1) = points[i], points[i + 1]; m = (y1 - y0) / (x1 - x0); return lambda x: y0 + m * (x - x0)
    best = g(points[-1][0])                                                   # past the grid, g only falls
    for k in range(len(points) - 1):
        caps = [g] + ([through(k - 1)] if k else []) + ([through(k + 1)] if k + 2 < len(points) else [])
        top = lambda x: min(c(x) for c in caps); a, b = points[k][0], points[k + 1][0]; best = max(best, top(a), top(b))
        for _ in range(100):                                                  # top is concave on [a, b]
            p, q = a + (b - a) / 3, b - (b - a) / 3
            if top(p) < top(q): a = p
            else: b = q
        best = max(best, top((a + b) / 2))
    return best


b1 = [json.loads(line) for line in open(HERE.parent / "b1" / "b1.jsonl")]
ground = {(r["n"], r["magnitudes"][1], r["seed"]): r for r in b1 if r["job"] == "ground"}
rows = [dict(json.loads(line), file=name) for name in ("b4.jsonl", "b4_rest.jsonl") for line in open(HERE / name)]
wrong = 0


def spins(n, state): return [1 if state >> i & 1 else -1 for i in range(n)]


print("== every row: the ground state's weight and open edges, then both factors from the row's own table of bits")
for r in rows:
    n, high, seed = r["n"], r["high"], r["seed"]; g = ground[(n, high, seed)]; edges, fields = theirs.instance(n, seed, 0.5, high)
    s = spins(n, int(g["ground_states"][0])); weight = sum(c * s[i] * s[j] for i, j, c in edges) + sum(h * x for h, x in zip(fields, s))
    opened = sum(c * s[i] * s[j] < 0 for i, j, c in edges); money = g["ground_seconds"] * CORE / RUN
    after = sorted((float(d), -bits * LN2) for d, bits in r["bits_after_by_delta"].items())          # log of the share bound
    line = (math.log(N / L) + after[0][1], -2.0 * opened); reads = [(d, math.log(R / L) + x) for d, x in after]
    grid = max(min(y, line[0] + line[1] * d) for d, y in reads); anywhere = best_any_delta(reads, line)
    ok = (len(edges) == 2 * n and abs(weight - g["log_weight"]) < 1e-6 and opened == g["unsatisfied"][0] == r["unsatisfied"] and r["digital_seconds"] == g["ground_seconds"]
          and abs(math.exp(grid) * money / r["factor_at_most"] - 1) < 0.01 and abs(math.exp(anywhere) * money / r["factor_at_most_any_delta"] - 1) < 0.01
          and r["factor_at_most"] <= r["factor_at_most_any_delta"] * (1 + 1e-9))
    wrong += not ok
    print(n, high, "seed", seed, "agree" if ok else "DIFFER", "held", r["held"], "bits before >=", round(r["bits_before_at_least"], 2), "| factor at most", f"{math.exp(anywhere) * money:.4f}",
          "at the stated miss probability,", f"{math.exp(anywhere) * money * L:.3f}", "at one read an instance |", r["file"])

print("== 64 spins: the bound against this file's exact share, at three settings of the pass")
exact = {}
for seed in range(1, 6):
    edges, fields = theirs.instance(64, seed, 0.5, 1.2); g = ground[(64, 1.2, seed)]; opened = g["unsatisfied"][0]
    for d in (0.0, 0.15, 0.3):
        z, _ = slice_log_sum(64, edges, fields, {}, d); exact[seed, d] = -(g["log_weight"] + d * (2 * 64 - 2 * opened) - z) / LN2
given = []
for r in map(json.loads, open(HERE / "check64.jsonl")):
    for d in (0.0, 0.15, 0.3):
        gap = exact[r["seed"], d] - r["bits_after_by_delta"][str(d)]; given.append(gap)
        if gap < -0.0006: wrong += 1; print("BOUND ABOVE THE EXACT SHARE", r["seed"], r["held"], d, gap)          # the row's table is rounded to 0.001
print(len(given), "comparisons over", len(given) // 3, "rows; bits the bound gives away:", f"{min(given):.4f}", "to", f"{max(given):.2f}",
      "| exact bits before:", [round(exact[k, 0.0], 2) for k in range(1, 6)])

print("== largest row at 128 and at 145 spins: 6A's code again, then its slice sums against own elimination")
for n in (128, 145):
    r = max((x for x in rows if x["n"] == n), key=lambda x: x["factor_at_most_any_delta"]); high, seed = r["high"], r["seed"]
    g = ground[(n, high, seed)]; edges, fields = theirs.instance(n, seed, 0.5, high); s = spins(n, int(g["ground_states"][0]))
    held, _ = theirs_bound.clamp(n, edges, theirs_b4.BUDGET); S = theirs_bound.Slices(n, edges, fields, held, s); opened = g["unsatisfied"][0]
    ok, worst, widths, checked = len(held) == r["held"], 0.0, set(), 0
    for d, stated in ((0.0, r["bits_before_at_least"]), (r["best_delta"], r["bits_after_at_least"])):
        terms = [S.log_sum((), d)] + [S.log_sum((v,), d) for v in held]; again = -(g["log_weight"] + d * (2 * n - 2 * opened) - log_add(terms)) / LN2
        ok = ok and abs(again - stated) < 1e-9
        for k, flipped in enumerate([None] + held):
            fixed = {v: -s[v] if v == flipped else s[v] for v in held}; mine, width = slice_log_sum(n, edges, fields, fixed, d)
            worst = max(worst, abs(mine - terms[k])); widths.add(width); checked += 1
    ok = ok and worst < 1e-6; wrong += not ok
    print(n, high, "seed", seed, "agree" if ok else "DIFFER", "held", len(held), "| 6A's code gives the row's bits before and after again | slice sums checked", checked,
          "| largest difference in a log sum", f"{worst:.1g}", "| own widths", min(widths), "to", max(widths))

print("== by size, largest factor over the instances bounded")
for n in sorted({r["n"] for r in rows}):
    part = [r for r in rows if r["n"] == n]; top = max(r["factor_at_most_any_delta"] for r in part)
    print(n, "spins:", len(part), "instances, factor at most", round(top, 3), "at the stated miss probability,", round(top * L, 2), "at one read an instance")
print("disagreements:", wrong); raise SystemExit(1 if wrong else 0)
