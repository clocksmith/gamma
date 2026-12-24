"""A second complete solver with no look-ahead and no pure or autarky rule: clause sets as Python sets, unit clauses, branch on a
literal of a shortest clause. Shares only instance() with sat.py. python3 plain.py ROWS.jsonl N [LIMIT_SECONDS]"""
import json, sys, time
from sat import instance
def reduce(clauses, literal):
    out = []
    for c in clauses:
        if literal in c: continue
        if literal ^ 1 in c:
            c = c - {literal ^ 1}
            if not c: return None
        out.append(c)
    return out
def solve(clauses):
    global nodes; nodes += 1
    while True:
        if clauses is None: return False
        if not clauses: return True
        short = min(clauses, key=len)
        if len(short) > 1: break
        clauses = reduce(clauses, next(iter(short)))
    weight = {}
    for c in clauses:
        for x in c: weight[x] = weight.get(x, 0) + (5 if len(c) == 2 else 1)
    x = max(short, key=lambda y: (weight[y] + weight.get(y ^ 1, 0), y))
    return solve(reduce(clauses, x)) or solve(reduce(clauses, x ^ 1))
rows = [r for r in map(json.loads, open(sys.argv[1])) if r["n"] == int(sys.argv[2])]; start = time.time(); wrong = done = 0; most = 0
for r in rows:
    if time.time() - start > float(sys.argv[3] if len(sys.argv) > 3 else 100): break
    nodes = 0; wrong += solve([frozenset(c) for c in instance(r["n"], r["ratio"], r["seed"])]) != r["satisfiable"]; done += 1; most = max(most, nodes)
print(f"n {sys.argv[2]}: {done} of {len(rows)} instances checked, {wrong} disagreements, unsatisfiable {sum(not r['satisfiable'] for r in rows[:done])}, most nodes {most}, {time.time() - start:.1f} s")
