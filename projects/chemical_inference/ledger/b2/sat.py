#!/usr/bin/env python3
"""Complete 3-SAT solver for study B2: branching with full look-ahead. Standard library only, one core.

    python3 sat.py N RATIO SEED...      one JSON row per instance

A literal is 2 v + s, true when variable v equals 1 - s, so literal ^ 1 is its negation. At each node every free variable is tried
both ways with unit propagation. If both fail the node is closed; if one fails the other is forced; if a try leaves no
new two-literal clause, every clause it touched is satisfied and it is kept without branching. Otherwise the solver
branches on the variable whose two tries leave the most new two-literal clauses (largest product, then largest sum).
The same rule runs on every instance.
"""
import json, random, sys, time

CUT = 60.0


def instance(n, ratio, seed):
    """round(ratio n) clauses over three distinct variables with fair signs; one random stream per seed."""
    rng = random.Random(seed); out = []
    for _ in range(round(ratio * n)):
        picked = []
        while len(picked) < 3:
            v = int(rng.random() * n)
            if v not in picked: picked.append(v)
        out.append(tuple(2 * v + (rng.random() < 0.5) for v in picked))
    return out


class Cut(Exception): pass


class Solver:
    def __init__(self, n, clauses, cut=CUT):
        self.n, self.clauses, self.value, self.trail = n, clauses, [-1] * (2 * n), []
        self.others = [[] for _ in range(2 * n)]          # for each literal, the other two of every clause that holds it
        for a, b, c in clauses: self.others[a].append((b, c)); self.others[b].append((a, c)); self.others[c].append((a, b))
        self.branches, self.stop = 0, time.perf_counter() + cut

    def assume(self, literal):
        """Set a literal and propagate. Returns the number of new two-literal clauses, or -1 on a conflict."""
        value, trail, others = self.value, self.trail, self.others; new = 0; at = len(trail)
        value[literal], value[literal ^ 1] = 1, 0; trail.append(literal)
        while at < len(trail):
            false = trail[at] ^ 1; at += 1
            for a, b in others[false]:
                x, y = value[a], value[b]
                if x == 1 or y == 1: continue
                if x == 0:
                    if y == 0: return -1
                    value[b], value[b ^ 1] = 1, 0; trail.append(b)
                elif y == 0: value[a], value[a ^ 1] = 1, 0; trail.append(a)
                else: new += 1
        return new

    def undo(self, mark):
        value, trail = self.value, self.trail
        while len(trail) > mark: x = trail.pop(); value[x] = value[x ^ 1] = -1

    def solve(self):
        """True when satisfiable; the model is then in self.value."""
        while True:                                       # look-ahead until nothing more is forced
            if time.perf_counter() > self.stop: raise Cut
            best, choice, changed = -1, None, False
            for v in range(self.n):
                if self.value[2 * v] != -1: continue
                mark = len(self.trail); yes = self.assume(2 * v); self.undo(mark)
                if yes == 0: self.assume(2 * v); changed = True; continue
                no = self.assume(2 * v + 1); self.undo(mark)
                if yes < 0 and no < 0: return False
                if yes < 0 or no == 0: self.assume(2 * v + 1); changed = True; continue
                if no < 0: self.assume(2 * v); changed = True; continue
                score = yes * no * 1024 + yes + no
                if score > best: best, choice = score, 2 * v + (no > yes)
            if len(self.trail) == self.n: return True
            if not changed: break
        self.branches += 1; mark = len(self.trail)
        for literal in (choice ^ 1, choice):              # the side that constrains less first
            if self.assume(literal) >= 0 and self.solve(): return True
            self.undo(mark)
        return False


def run(n, ratio, seed):
    clauses = instance(n, ratio, seed); start = time.perf_counter(); s = Solver(n, clauses); row = {"n": n, "ratio": ratio, "clauses": len(clauses), "seed": seed}
    try: answer = s.solve()
    except Cut: return dict(row, satisfiable=None, seconds=time.perf_counter() - start, decisions=s.branches)
    row.update(satisfiable=answer, seconds=time.perf_counter() - start, decisions=s.branches)
    if answer:
        model = [s.value[2 * v] for v in range(n)]
        assert set(model) <= {0, 1} and all(any(model[x >> 1] == 1 - (x & 1) for x in c) for c in clauses), "the model fails a clause"
        row["model"] = "".join(map(str, model))
    return row


if __name__ == "__main__":
    for seed in sys.argv[3:]: print(json.dumps(run(int(sys.argv[1]), float(sys.argv[2]), int(seed))), flush=True)
