#!/usr/bin/env python3
"""Exact digital baseline for sparse frustrated Ising instances (study B1). Standard library only, one core.

    python3 exact_ising.py ground  N SEED LOW HIGH     ground-state energy and state; then count and gap
    python3 exact_ising.py sum     N SEED LOW HIGH     log Z, p*(G) and 1,000 exact independent samples
    python3 exact_ising.py case    N SEED LOW HIGH     the instance as a Model A case file

Method. Variable elimination in a min-fill order. A table's lowest bit is the unit eliminated last and its highest bit
the unit eliminated next, so eliminating a unit joins the two halves of a table. Couplings and fields have three
decimals, so ground states are found in whole thousandths and ties are exact. When a bucket is wider than Z_BOUND,
the ground-state run splits it (mini-buckets with max-marginal matching). That gives an upper bound, and depth-first
branch and bound over the same order closes the gap. The sum has no such fallback. It is not solved when the stored
tables plus four working tables of the largest size pass MEMORY_ENTRIES (8 bytes each, 4.3 GB).
Nothing here depends on the instance except its size and its graph.
"""
import json, math, random, sys, time
from array import array
from operator import add, mul, sub

RESTARTS, Z_BOUND, MEMORY_ENTRIES, LIMIT = 64, 20, 1 << 29, 600.0


def instance(n, seed, low, high):
    """Random 4-regular graph by pairing with rejection, then couplings in sorted edge order, then fields; one stream."""
    rng = random.Random(seed)
    while True:
        stubs = [v for v in range(n) for _ in range(4)]
        for i in range(len(stubs) - 1, 0, -1):
            j = int(rng.random() * (i + 1)); stubs[i], stubs[j] = stubs[j], stubs[i]
        pairs = {(min(a, b), max(a, b)) for a, b in zip(stubs[::2], stubs[1::2]) if a != b}
        if len(pairs) == 2 * n: break
    def draw(lo, hi):
        size = round(lo + (hi - lo) * rng.random(), 3); return size if rng.random() < 0.5 else -size
    edges = [[i, j, draw(low, high)] for i, j in sorted(pairs)]
    return edges, [draw(0.05, 0.2) for _ in range(n)]


def min_fill(n, edges):
    """Best of RESTARTS min-fill orders with random ties, by total table size."""
    rng, best = random.Random(0), None
    start = [0] * n
    for i, j, _ in edges: start[i] |= 1 << j; start[j] |= 1 << i
    bits = lambda m: [k for k in range(n) if m >> k & 1]
    for _ in range(RESTARTS):
        adj, left, order, scopes, cost = start[:], set(range(n)), [], [], 0
        def fill(v):
            m = adj[v]; return sum((m & ~adj[u]).bit_count() - 1 for u in bits(m))
        score = {v: fill(v) for v in left}
        while left:
            low = min(score.values()); v = rng.choice([u for u in sorted(left) if score[u] == low]); m = adj[v]; near = bits(m)
            order.append(v); scopes.append(m); cost += 1 << len(near); left.remove(v); del score[v]
            touched = m
            for u in near: adj[u] = (adj[u] | m) & ~(1 << u) & ~(1 << v); touched |= adj[u]
            for u in bits(touched):
                if u in score: score[u] = fill(u)
            if best and cost >= best[0]: break
        else: best = (cost, order, scopes)
    return best


def insert(t, p):
    """Add an ignored bit at position p."""
    n, b = len(t), 1 << p
    if b >= n: return t + t
    if b * b <= n:
        r = array(t.typecode, bytes(2 * n * t.itemsize))
        for o in range(b): col = t[o::b]; r[o::2 * b] = col; r[o + b::2 * b] = col
        return r
    r = array(t.typecode)
    for k in range(0, n, b): block = t[k:k + b]; r += block; r += block
    return r


def split(t, p):
    """The two halves of a table by the bit at position p."""
    n, b = len(t), 1 << p
    if 2 * b == n: return t[:b], t[b:]
    if b * b <= n:
        r0 = array(t.typecode, bytes(n // 2 * t.itemsize)); r1 = array(t.typecode, r0)
        for o in range(b): r0[o::b] = t[o::2 * b]; r1[o::b] = t[o + b::2 * b]
        return r0, r1
    r0, r1 = array(t.typecode), array(t.typecode)
    for k in range(0, n, 2 * b): r0 += t[k:k + b]; r1 += t[k + b:k + 2 * b]
    return r0, r1


def expand(t, scope, wide):
    have = set(scope)
    for p, v in enumerate(wide):
        if v not in have: t = insert(t, p)
    return t


def project(t, scope, keep):
    for p in range(len(scope) - 1, -1, -1):
        if scope[p] not in keep: a, b = split(t, p); t = array(t.typecode, map(max, a, b))
    return t


class Model:
    def __init__(self, n, edges, fields):
        self.n = n; self.cost, self.order, _ = min_fill(n, edges)
        self.depth = {v: n - 1 - k for k, v in enumerate(self.order)}       # 0 is eliminated last and assigned first
        self.h = [0] * n; self.up = [[] for _ in range(n)]                  # by depth; up[d] holds (earlier depth, coupling)
        for v, h in enumerate(fields): self.h[self.depth[v]] = round(1000 * h)
        for i, j, c in edges: a, b = sorted((self.depth[i], self.depth[j])); self.up[b].append((a, round(1000 * c)))
        scope = [set(a for a, _ in u) for u in self.up]
        for d in range(n - 1, 0, -1):
            if scope[d]: scope[max(scope[d])] |= scope[d] - {max(scope[d])}
        self.scopes = [sorted(s) for s in scope]; self.width = max(map(len, self.scopes))

    def state(self, mask):
        """Index with bit i for unit i, from a mask by depth."""
        return sum(1 << v for v, d in self.depth.items() if mask >> d & 1)

    def weight(self, mask):
        s = [1 if mask >> d & 1 else -1 for d in range(self.n)]
        return sum(h * x for h, x in zip(self.h, s)) + sum(c * s[a] * s[d] for d in range(self.n) for a, c in self.up[d])

    def unsatisfied(self, mask):
        s = [1 if mask >> d & 1 else -1 for d in range(self.n)]
        return sum(c * s[a] * s[d] < 0 for d in range(self.n) for a, c in self.up[d])

    def local(self, d, pairs, field, wide):
        """Field and couplings of unit d at +1, over the units in wide."""
        scope = sorted(a for a, _ in pairs); size = dict(pairs)
        t = array("i", [field])
        for a in scope: t = array("i", [x - size[a] for x in t]) + array("i", [x + size[a] for x in t])
        return expand(t, scope, wide)

    def bounds(self, z, clock):
        """Mini-bucket elimination, exact where a scope has at most z units. inbox[d] and sent[d] hold (scope, table)."""
        inbox = [[] for _ in range(self.n)]; sent = [[] for _ in range(self.n)]; constant = [0] * self.n; self.split_buckets = 0
        for d in range(self.n - 1, -1, -1):
            clock()
            parts = []                                                       # [units, messages, couplings]
            for s, t in sorted(inbox[d], key=lambda m: -len(m[0])) + [((a, d), c) for a, c in self.up[d]]:
                units = set(s) - {d}
                for part in parts:
                    if len(part[0] | units) <= z: break
                else: part = [set(), [], []]; parts.append(part)
                part[0] |= units; part[1 if isinstance(t, array) else 2].append((s, t) if isinstance(t, array) else (s[0], t))
            if not parts: parts = [[set(), [], []]]
            built = []
            for k, (units, messages, pairs) in enumerate(parts):
                wide = sorted(units); plus = self.local(d, pairs, self.h[d] if k == 0 else 0, wide); minus = array("i", [-x for x in plus])
                for s, t in messages:
                    half = len(t) // 2; rest = [u for u in s if u != d]
                    minus = array("i", map(add, minus, expand(t[:half], rest, wide))); plus = array("i", map(add, plus, expand(t[half:], rest, wide)))
                built.append([wide, minus, plus])
            if len(built) > 1:
                self.split_buckets += 1; shared = set.intersection(*(set(b[0]) for b in built)); common = sorted(shared)
                for side in (1, 2):
                    marginals = [project(b[side], b[0], shared) for b in built]; total = marginals[0]; k = len(built)
                    for m in marginals[1:]: total = array("i", map(add, total, m))
                    mean = array("i", [x // k for x in total])
                    for i, b in enumerate(built):
                        goal = mean if i else array("i", [x - (k - 1) * (x // k) for x in total])
                        b[side] = array("i", map(add, b[side], expand(array("i", map(sub, goal, marginals[i])), common, b[0])))
            for wide, minus, plus in built:
                t = array("i", map(max, minus, plus))
                if wide: inbox[wide[-1]].append((wide, t)); sent[d].append((wide, t))
                else: constant[d] += t[0]
        return inbox, sent, constant

    def search(self, inbox, sent, constant, floor, clock, second=False):
        """Depth-first branch and bound. Returns (best, states at best, next distinct value or None, nodes)."""
        def picker(scope):
            chunks = {}
            for bit, d in enumerate(scope): chunks.setdefault(d // 11, []).append((d % 11, bit))
            out = []
            for c, pairs in chunks.items():
                look = [0] * 2048
                for d, bit in pairs:
                    for m in range(2048):
                        if m >> d & 1: look[m] |= 1 << bit
                out.append((11 * c, look))
            return out
        plan = [([(picker([u for u in s if u != d]), t, len(t) // 2) for s, t in inbox[d]], [(picker(s), t) for s, t in sent[d]],
                 self.h[d], constant[d], [(1 << a, c) for a, c in self.up[d]]) for d in range(self.n)]
        best, states, runner, nodes, n = floor, [], None, 0, self.n
        stack = [(sum(constant), 0, 0)]
        while stack:
            f, d, mask = stack.pop()
            limit = best if not second else (runner if runner is not None else -10 ** 9)
            if f <= limit and not (second and f == best): continue
            if d == n:
                if f > best: runner = best if second and states else runner; best, states = f, [mask]
                elif second and f == best: states.append(mask)
                elif second and (runner is None or f > runner): runner = f
                continue
            nodes += 1
            if not nodes & 65535: clock()
            messages, outgoing, field, sent_constant, pairs = plan[d]
            for bit, c in pairs: field += c if mask & bit else -c
            minus, plus = f - sent_constant - field, f - sent_constant + field
            for pick, t, half in messages:
                i = 0
                for shift, look in pick: i |= look[mask >> shift & 2047]
                minus += t[i]; plus += t[i + half]
            for pick, t in outgoing:
                i = 0
                for shift, look in pick: i |= look[mask >> shift & 2047]
                minus -= t[i]; plus -= t[i]
            if plus >= minus: stack.append((minus, d + 1, mask)); stack.append((plus, d + 1, mask | 1 << d))
            else: stack.append((plus, d + 1, mask | 1 << d)); stack.append((minus, d + 1, mask))
        return best, states, runner, nodes

    def partition(self, clock):
        """Sum-product elimination. Returns log Z and the messages each unit receives."""
        inbox = [[] for _ in range(self.n)]; log_z = 0.0
        for d in range(self.n - 1, -1, -1):
            clock(); wide = self.scopes[d]
            local = self.local(d, self.up[d], self.h[d], wide)
            plus = array("d", [math.exp(x / 1000) for x in local]) if len(wide) < 12 else None
            if plus is None:
                table = {x: math.exp(x / 1000) for x in set(local)}; plus = array("d", map(table.__getitem__, local))
            minus = array("d", [1 / x for x in plus])
            for s, t in inbox[d]:
                half = len(t) // 2; rest = s[:-1]
                minus = array("d", map(mul, minus, expand(t[:half], rest, wide))); plus = array("d", map(mul, plus, expand(t[half:], rest, wide)))
            t = array("d", map(add, minus, plus))
            if wide: inbox[wide[-1]].append((wide, t))
            else: log_z += math.log(t[0])
        return log_z, inbox

    def samples(self, inbox, count, rng):
        out = []
        for _ in range(count):
            mask = 0; s = [0] * self.n
            for d in range(self.n):
                x = self.h[d]
                for a, c in self.up[d]: x += c * s[a]
                plus, minus = math.exp(x / 1000), math.exp(-x / 1000)
                for scope, t in inbox[d]:
                    i = 0
                    for bit, u in enumerate(scope[:-1]): i |= (mask >> u & 1) << bit
                    minus *= t[i]; plus *= t[i + len(t) // 2]
                if rng.random() * (plus + minus) < plus: mask |= 1 << d; s[d] = 1
                else: s[d] = -1
            out.append(mask)
        return out


class Cut(Exception): pass


def timer(limit=LIMIT):
    start = time.perf_counter()
    def clock():
        spent = time.perf_counter() - start
        if spent > limit: raise Cut
        return spent
    return clock


def run_ground(n, edges, fields, limit=LIMIT):
    clock = timer(limit); m = Model(n, edges, fields); out = {"width": m.width, "table_entries": m.cost, "order_seconds": clock()}
    try:
        inbox, sent, constant = m.bounds(Z_BOUND, clock); out.update(bound=sum(constant) / 1000, split_buckets=m.split_buckets, bound_seconds=clock())
        best, states, _, nodes = m.search(inbox, sent, constant, -10 ** 9, clock)
        out.update(ground_seconds=clock(), nodes=nodes, log_weight=best / 1000, energy=-best / 1000)
        assert m.weight(states[0]) == best
    except Cut: return dict(out, ground="not solved by this method")
    clock = timer(limit)
    try:
        again, states, runner, nodes = m.search(inbox, sent, constant, best - 1, clock, second=True)
        assert again == best and all(m.weight(s) == best for s in states)
        out.update(count_seconds=clock(), count_nodes=nodes, ground_states=sorted(str(m.state(s)) for s in states), ground_count=len(states),
                   gap=(best - runner) / 1000 if runner is not None else None, unsatisfied=[m.unsatisfied(s) for s in states])
    except Cut: out["count"] = "not solved by this method"
    return out


def run_sum(n, edges, fields, limit=LIMIT):
    clock = timer(limit); m = Model(n, edges, fields); out = {"width": m.width, "table_entries": m.cost, "order_seconds": clock()}
    if m.cost + (4 << m.width) > MEMORY_ENTRIES: return dict(out, sum="not solved by this method", reason="table memory")
    try: log_z, inbox = m.partition(clock); out.update(log_z=log_z, sum_seconds=clock())
    except Cut: return dict(out, sum="not solved by this method", reason="time")
    clock = timer(limit); draws = m.samples(inbox, 1000, random.Random(1)); out["sample_seconds"] = clock()
    weights = [m.weight(s) for s in draws]; top = max(weights)
    out.update(sample_best=top / 1000, sample_best_count=weights.count(top), sample_mean=sum(weights) / 1e6)
    return out


def main(argv):
    job, n, seed, low, high = argv[0], int(argv[1]), int(argv[2]), float(argv[3]), float(argv[4])
    edges, fields = instance(n, seed, low, high); head = {"job": job, "n": n, "seed": seed, "magnitudes": [low, high]}
    if job == "case":
        return {"schema": "gamma.chemical_inference.case/v2", "id": f"b1-n{n}-s{seed}", "n": n, "edges": edges, "fields": fields, "K2": 100.0, "crosstalk": 0.0,
                "kinetics": {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0}, "perturbation": None, "stochastic": None}
    return {**head, **(run_ground if job == "ground" else run_sum)(n, edges, fields)}


if __name__ == "__main__":
    print(json.dumps(main(sys.argv[1:])))
