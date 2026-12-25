"""6C's check. (1) At every delta both studies used, bits after the pass: bound <= exact. (2) Factors: the exact best against the bound on the registered grid,
the bound for any delta, and, for the 64-spin cases, the same bound with the grid carried on to 0.5 (added after seeing the registered grid stop short)."""
import json, sys, b4; from compare import exact
wide = [k / 1000 for k in range(0, 501, 25)]; bad = 0
rows = [json.loads(l) for f in ("check64.jsonl", "check96.jsonl") for l in open(f)]
for r in rows:
    x = exact[r["n"], r["seed"]]; gaps = {}
    for d, gain in x["gain_bits_by_delta"].items():
        for k, v in r["bits_after_by_delta"].items():
            if abs(float(k) - float(d)) < 1e-9: gaps[d] = x["bits_before"] - gain - v
    low = min(gaps.values()); bad += low < -0.0151                      # the exact table is rounded to 0.01 twice
    line = f"{r['n']} seed {r['seed']} held {r['held']:2d}: bits given away {low:.2f} to {max(gaps.values()):.2f}; exact factor {x['factor']}, grid to 0.3 {r['factor_at_most']:.3f}, any delta {r['factor_at_most_any_delta']:.3f}"
    if r["n"] == 64 and len(sys.argv) > 1:
        ground = next(g for g in map(json.loads, open("../b1/b1.jsonl")) if g["job"] == "ground" and (g["n"], g["seed"], g["magnitudes"][1]) == (64, r["seed"], 1.2))
        b4.GRID = wide; w = b4.run(64, 1.2, r["seed"], ground, r["held"]); line += f"; grid to 0.5 {w['factor_at_most']:.3f} at {w['best_delta']}, any delta {w['factor_at_most_any_delta']:.3f}"
        if w["factor_at_most_any_delta"] < x["factor"] - 0.0051: bad += 1; line += "  FAILS"
    if r["factor_at_most"] < x["factor"] - 0.0051: line += "  [grid to 0.3 is below the exact best]"
    if r["factor_at_most_any_delta"] < x["factor"] - 0.0051: bad += 1; line += "  ANY-DELTA FAILS"
    print(line, flush=True)
print("violations of the any-delta bound or of a per-delta bound:", bad)
