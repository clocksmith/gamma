"""The bound beside the exact pooled factor of study B1, where the full sum is known."""
import json, math, sys
exact = {}
for f in ("pool64", "pool96"):
    for l in open(f"../b1/{f}.jsonl"): r = json.loads(l); exact[r["n"], r["seed"]] = r
if __name__ == "__main__":
    print("keys:", list(next(iter(exact.values()))))
    for f in sys.argv[1:]:
        for l in open(f): r = json.loads(l); print(r["n"], r["seed"], "held", r["held"], "before>=%.3f after>=%.3f delta %.3f factor<=%.5f any<=%.5f  %.0f s" % (r["bits_before_at_least"], r["bits_after_at_least"], r["best_delta"], r["factor_at_most"], r["factor_at_most_any_delta"], r["seconds"]))
