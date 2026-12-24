"""Pooled instances at matched size, every ledger input at the end favouring chemistry, programming priced at zero.
One depletion pass multiplies a state's weight by s for each unsatisfied edge, which equals adding delta = ln(1/s)/2 to every |J|.
python3 select_pool.py N DELTA_THOUSANDTHS,... SEED..."""
import json, math, sys, exact_ising as e
R, REP, L, RUN, CORE = 1e9, 6.02214076e15, math.log(1000), 250.0, 0.1 / 3600
n, deltas, seeds = int(sys.argv[1]), [int(x) for x in sys.argv[2].split(",")], [int(x) for x in sys.argv[3:]]
ground = {r["seed"]: r for r in map(json.loads, open("b1.jsonl")) if r["job"] == "ground" and r["n"] == n and r["magnitudes"][1] == 1.2}
for seed in seeds:
    edges, fields = e.instance(n, seed, 0.5, 1.2); g = ground[seed]; W, u = g["log_weight"], g["unsatisfied"][0]; assert g["ground_count"] == 1
    def log_z(d):
        z, _ = e.Model(n, [[i, j, c + math.copysign(d / 1000, c)] for i, j, c in edges], fields).partition(lambda: 0); return z
    base = W - log_z(0); rows = []
    for d in deltas:
        x = d / 1000; after = W + x * (2 * n - 2 * u) - log_z(d) if d else base; keep = -2 * x * u
        reads, molecules = R * math.exp(after) / L, REP * math.exp(base + keep) / L; M = min(reads, molecules)
        rows.append((M, x, -after / math.log(2), math.exp(keep), (after - base) / math.log(2)))
    M, x, bits, keep, gain = max(rows); cost = RUN / M; digital = g["ground_seconds"] * CORE
    print(json.dumps({"n": n, "seed": seed, "bits_before": round(-base / math.log(2), 2), "unsatisfied": u, "best_delta": x, "bits_after": round(bits, 2), "ground_yield": float("%.2g" % keep), "instances_per_run": float("%.3g" % M),
                      "chemistry_usd_per_instance": float("%.3g" % cost), "digital_seconds": round(g["ground_seconds"], 2), "digital_usd": float("%.3g" % digital), "factor": round(digital / cost, 2), "gain_bits_by_delta": {r[1]: round(r[4], 2) for r in rows}}), flush=True)
