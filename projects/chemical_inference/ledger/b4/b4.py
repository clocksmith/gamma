#!/usr/bin/env python3
"""python3 b4.py N HIGH SEED [HOLD]      one JSON row; HOLD forces the number of held spins, for checking the bound where the sum is known

The set of states: a few held spins at their ground-state values, plus every state in which exactly one of them is turned over. Spins are held
until the elimination costs at most BUDGET table entries. Everything reported as a bound is proven, up to rounding in double precision.
"""
from bound import *

BUDGET, GRID, CUT = 1 << 20, [k / 1000 for k in range(0, 301, 25)], 600.0


def between(points, molecules):
    """Largest min(reads, molecules) for any delta >= 0, not only on the grid. The log of the reads bound is concave in delta, because log Z of a fixed
    set is convex, so the line through two grid points lies above it outside them. The log of the molecule bound is a falling straight line."""
    lines = lambda i, j: ((points[j][1] - points[i][1]) / (points[j][0] - points[i][0]), points[i])
    best = -math.inf; last = len(points) - 1
    for k in range(last):
        a, b = points[k][0], points[k + 1][0]; over = [(molecules[1], (0.0, molecules[0]))]
        if k: over.append(lines(k - 1, k))
        if k + 1 < last: over.append(lines(k + 1, k + 2))
        at = lambda x: min(y + m * (x - x0) for m, (x0, y) in over); tries = [a, b]
        for p in range(len(over)):
            for q in range(p):
                (m1, (x1, y1)), (m2, (x2, y2)) = over[p], over[q]
                if m1 != m2: tries.append(min(b, max(a, (y2 - m2 * x2 - y1 + m1 * x1) / (m1 - m2))))
        best = max(best, max(map(at, tries)))
    return max(best, molecules[0] + molecules[1] * points[-1][0])          # past the grid the molecule bound only falls


def run(n, high, seed, ground, exactly=None):
    start = time.perf_counter(); edges, fields = e.instance(n, seed, 0.5, high); state = int(ground["ground_states"][0]); s = [1 if state >> i & 1 else -1 for i in range(n)]
    W, u, seconds = ground["log_weight"], ground["unsatisfied"][0], ground["ground_seconds"]; assert ground["ground_count"] == 1
    held, cost = clamp(n, edges, BUDGET, exactly); S = Slices(n, edges, fields, held, s); after = {}
    for d in GRID:
        if time.perf_counter() - start > CUT: return {"n": n, "high": high, "seed": seed, "result": "not finished in 600 s"}
        after[d] = W + d * (2 * n - 2 * u) - log_add([S.log_sum((), d)] + [S.log_sum((v,), d) for v in held])
    molecules = (math.log(REP / L) + after[0.0], -2.0 * u); reads = [(d, math.log(R / L) + x) for d, x in after.items()]
    M, d = max((min(y, molecules[0] + molecules[1] * x), x) for x, y in reads); full = between(reads, molecules); money = seconds * CORE / RUN; bits = lambda x: -x / math.log(2)
    return {"n": n, "high": high, "seed": seed, "held": len(held), "width": S.model.width, "digital_seconds": seconds, "unsatisfied": u, "bits_before_at_least": bits(after[0.0]), "best_delta": d,
            "bits_after_at_least": bits(after[d]), "instances_per_run_at_most": math.exp(M), "factor_at_most": math.exp(M) * money, "factor_at_most_any_delta": math.exp(full) * money,
            "bits_after_by_delta": {str(k): round(bits(x), 3) for k, x in after.items()}, "seconds": time.perf_counter() - start}


if __name__ == "__main__":
    n, high, seed = int(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3]); rows = [json.loads(x) for x in open(sys.path[0] + "/../b1/b1.jsonl")] if seed < 1000 else [json.load(open(f"dev-{n}-{seed}-{high}.json"))]
    ground = next(r for r in rows if r["job"] == "ground" and (r["n"], r["seed"], r["magnitudes"][1]) == (n, seed, high))
    print(json.dumps(run(n, high, seed, ground, int(sys.argv[4]) if len(sys.argv) > 4 else None)), flush=True)
