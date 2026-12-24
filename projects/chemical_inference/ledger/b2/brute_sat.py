"""Count satisfying assignments by enumerating all 2^n of them, as bits of large integers. Shares only instance() with sat.py.
python3 brute_sat.py ROWS.jsonl N        checks every row of that size"""
import json, sys, time
from sat import instance
LOW = 20
def pattern(v, bits):
    """Bit k is set when bit v of k is set, for k below 2^bits."""
    block = ((1 << (1 << v)) - 1) << (1 << v); size = 2 << v
    while size < 1 << bits: block |= block << size; size *= 2
    return block
def count(n, clauses):
    low = min(n, LOW); full = (1 << (1 << low)) - 1; ones = [pattern(v, low) for v in range(low)]; lit = [x for o in ones for x in (o, full ^ o)]; total = 0
    for top in range(1 << (n - low)):
        good = full
        for c in clauses:
            hold = 0; done = False
            for x in c:
                v, s = x >> 1, x & 1
                if v < low: hold |= lit[x]
                elif (top >> (v - low) & 1) == 1 - s: done = True; break
            if not done:
                good &= hold
                if not good: break
        total += good.bit_count()
    return total
rows = [r for r in map(json.loads, open(sys.argv[1])) if r["n"] == int(sys.argv[2])]; start = time.time(); wrong = 0
for r in rows:
    k = count(r["n"], instance(r["n"], r["ratio"], r["seed"])); wrong += (k > 0) != r["satisfiable"]; r["solutions"] = k
print(json.dumps({"n": int(sys.argv[2]), "instances": len(rows), "satisfiable": sum(r["solutions"] > 0 for r in rows), "disagreements": wrong, "seconds": round(time.time() - start, 1), "solutions": {f"{r['ratio']}/{r['seed']}": r["solutions"] for r in rows}}))
