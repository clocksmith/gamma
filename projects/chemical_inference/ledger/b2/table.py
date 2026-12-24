"""python3 table.py b2.jsonl"""
import json, sys
from statistics import median
rows = [json.loads(x) for x in open(sys.argv[1])]; NEED = 0.62
print("| Variables | Clauses per variable | Clauses | Instances | Satisfiable | Median seconds | Worst seconds | Median decisions | Most decisions | 0.62 s over worst |"); print("|" + " --- |" * 10)
for n in (20, 30, 50, 80):
    for q in (3.5, 4.26):
        r = [x for x in rows if (x["n"], x["ratio"]) == (n, q)]; assert sorted(x["seed"] for x in r) == list(range(1, 21)); t = [x["seconds"] for x in r]; d = [x["decisions"] for x in r]
        cut = sum(x["satisfiable"] is None for x in r); print(f"| {n} | {q} | {r[0]['clauses']} | {len(r)}{f' ({cut} cut off)' if cut else ''} | {sum(bool(x['satisfiable']) for x in r)} | {median(t):.5f} | {max(t):.5f} | {median(d):g} | {max(d)} | {NEED / max(t):.0f} |")
