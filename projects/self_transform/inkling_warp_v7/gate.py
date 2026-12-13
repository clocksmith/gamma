"""Verify development headroom without reading candidate answers."""

import sys, json
from collections import Counter

rows = json.load(open(sys.argv[2] if len(sys.argv) > 2 else "cases.json"))
base = [json.loads(l) for l in open(sys.argv[1])]
assert base[-1]["type"] == "done"
pred = [r for r in base if r["type"] == "decision"]
assert [r["id"] for r in pred] == list(range(len(rows)))
for part in ("fit", "dev", "retain"):
    z = [(r, p) for r, p in zip(rows, pred) if r["part"] == part]
    miss = [r["pair"] for r, p in z if r["gold"] != p["answer"]]
    hits = len(z) - len(miss)
    print(part, hits, len(z), len(set(miss)), [p["answer"][0] for r, p in z])
    if part == "dev":
        ok = hits >= 4 and len(set(miss)) >= 6
print("qualifies", ok)
