"""The bound against brute force at n = 14, hold 4: the slice sum equals the direct sum over its states, never passes Z, and the any-delta bound holds between grid points."""
import math, random, b4; from bound import *
def weights(n, edges, fields, d):
    out = []
    for k in range(1 << n):
        s = [1 if k >> i & 1 else -1 for i in range(n)]; out.append(sum((c + math.copysign(d, c)) * s[i] * s[j] for i, j, c in edges) + sum(h * x for h, x in zip(fields, s)))
    return out
worst = 0.0; loose = []
for seed in (1001, 1002, 1003):
    n = 14; edges, fields = e.instance(n, seed, 0.5, 1.2); g = e.run_ground(n, edges, fields); state = int(g["ground_states"][0]); s = [1 if state >> i & 1 else -1 for i in range(n)]
    held, _ = clamp(n, edges, 0, 4); S = Slices(n, edges, fields, held, s); mask = sum(1 << v for v in held); W, u = g["log_weight"], g["unsatisfied"][0]
    for d in (0.0, 0.1, 0.3):
        w = weights(n, edges, fields, d); part = [x for k, x in enumerate(w) if ((k ^ state) & mask).bit_count() <= 1]; mine = log_add([S.log_sum((), d)] + [S.log_sum((v,), d) for v in held])
        worst = max(worst, abs(mine - log_add(part))); assert mine <= log_add(w) + 1e-12; loose.append((log_add(w) - mine) / math.log(2)); assert abs(w[state] - (W + d * (2 * n - 2 * u))) < 1e-9
    old = b4.R, b4.REP; b4.R, b4.REP = 1e3, 1e5                              # scaled so that the crossing falls inside the grid at this size
    try:
        r = b4.run(n, 1.2, seed, g, 4); exact = 0.0
        for k in range(0, 401, 5):
            d = k / 1000; z = log_add(weights(n, edges, fields, d)); z0 = log_add(weights(n, edges, fields, 0.0)) if k == 0 else z0
            exact = max(exact, min(b4.R / L * math.exp(W + d * (2 * n - 2 * u) - z), b4.REP / L * math.exp(W - z0 - 2 * d * u)))
        money = g["ground_seconds"] * CORE / RUN; print(f"seed {seed}: best delta {r['best_delta']}, instances exact {exact:.4g}, bound on grid {r['instances_per_run_at_most']:.4g}, any delta {r['factor_at_most_any_delta'] / money:.4g}")
        assert exact <= r["factor_at_most_any_delta"] / money * (1 + 1e-9) and r["factor_at_most"] <= r["factor_at_most_any_delta"] * (1 + 1e-12)
    finally: b4.R, b4.REP = old
print("largest slice-sum error in log Z: %.2g; bits lost by the slices: %.2f to %.2f" % (worst, min(loose), max(loose)))
