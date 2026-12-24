"""One table by n from b1.jsonl. python3 table.py b1.jsonl"""
import json, math, sys
from statistics import median
rows = [json.loads(x) for x in open(sys.argv[1])]; key = lambda r: (r["magnitudes"][1], r["n"], r["seed"])
ground = {key(r): r for r in rows if r["job"] == "ground"}; total = {key(r): r for r in rows if r["job"] == "sum"}
assert len(ground) + len(total) == len(rows), "an instance appears twice"
assert not [r for r in rows if "error" in r], [r for r in rows if "error" in r]
def two(v, d=2): return "none" if not v else f"{median(v):.{d}f} / {max(v):.{d}f}"
print("| Largest magnitude | n | Instances | Ground state found | Seconds, median / worst | Count and gap, s | log Z solved | Seconds, median / worst | 1,000 samples, s | Width | -log2 p*(G) | Unsatisfied edges |"); print("|" + " --- |" * 12)
for high in (1.2, 0.98):
    for n in sorted({k[1] for k in ground if k[0] == high}):
        g = [ground[k] for k in sorted(ground) if k[:2] == (high, n)]; s = {k[2]: total[k] for k in total if k[:2] == (high, n)}
        done = [r for r in g if "ground_seconds" in r]; z = [r for r in s.values() if "log_z" in r]
        bits = [(s[r["seed"]]["log_z"] - r["log_weight"]) / math.log(2) - math.log2(r["ground_count"]) for r in done if r["seed"] in s and "log_z" in s[r["seed"]] and "ground_count" in r]
        for r in done: assert r["seed"] not in s or s[r["seed"]].get("sample_best", -1e9) <= r["log_weight"]
        u = [x for r in g for x in r.get("unsatisfied", [])]; w = [r["width"] for r in g]
        print(f"| {high} | {n} | {len(g)} | {len(done)} | {two([r['ground_seconds'] for r in done])} | {two([r['count_seconds'] for r in g if 'count_seconds' in r])} | {len(z)} of {len(s)} | {two([r['sum_seconds'] for r in z])} | {two([r['sample_seconds'] for r in z])} | {min(w)} to {max(w)} | {f'{min(bits):.1f} to {max(bits):.1f}' if bits else 'unknown'} | {f'{min(u)} to {max(u)}' if u else 'unknown'} |")
hits = sum(total[k]["sample_best_count"] for k in total if "log_z" in total[k] and total[k]["sample_best"] == ground[k]["log_weight"]); want = sum(1000 * r["ground_count"] * math.exp(r["log_weight"] - total[k]["log_z"]) for k, r in ground.items() if k in total and "log_z" in total[k] and "ground_count" in r)
print(f"\nGround states among all exact samples: {hits}, expected {want:.1f} +- {math.sqrt(want):.1f}")
