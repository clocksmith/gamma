#!/usr/bin/env python3
"""Study B4: a proven upper bound on what one selection pass can do for pooled instances whose exact sum does not fit.

A sum of exact weights over any set of distinct states is a lower bound on Z. The set here is a slice: every state in which a few
clamped spins hold fixed values, summed exactly by variable elimination over the spins left free. The slice always holds the ground state.
Uses exact_ising.py (study B1) unchanged for the instance and the elimination.
"""
import json, math, os, sys, time
from array import array
from operator import add, mul
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "b1"))
import exact_ising as e

R, REP, L, RUN, CORE = 1e9, 6.02214076e15, math.log(1000), 250.0, 0.1 / 3600


def free_model(n, edges, fields, held):
    """The instance left when the spins in held are fixed. Returns the model and the weight the held spins bring."""
    free = [v for v in range(n) if v not in held]; name = {v: k for k, v in enumerate(free)}; h = [fields[v] for v in free]; rest = []; constant = sum(fields[v] * s for v, s in held.items())
    for i, j, c in edges:
        if i in held and j in held: constant += c * held[i] * held[j]
        elif i in held: h[name[j]] += c * held[i]
        elif j in held: h[name[i]] += c * held[j]
        else: rest.append([name[i], name[j], c])
    return e.Model(len(free), rest, h), constant


def log_sum(model):
    """exact_ising's sum, dropping each table once it is used."""
    inbox = [[] for _ in range(model.n)]; log_z = 0.0
    for d in range(model.n - 1, -1, -1):
        wide = model.scopes[d]; local = model.local(d, model.up[d], model.h[d], wide); table = {x: math.exp(x / 1000) for x in set(local)}
        plus = array("d", map(table.__getitem__, local)); minus = array("d", [1 / x for x in plus]); del local
        while inbox[d]:
            s, t = inbox[d].pop(); half = len(t) // 2; rest = s[:-1]
            minus = array("d", map(mul, minus, e.expand(t[:half], rest, wide))); plus = array("d", map(mul, plus, e.expand(t[half:], rest, wide)))
        t = array("d", map(add, minus, plus))
        if wide: inbox[wide[-1]].append((wide, t))
        else: log_z += math.log(t[0])
    return log_z


def order_cost(n, edges, held, restarts=2):
    keep = [x for x in edges if x[0] not in held and x[1] not in held]; name = {v: k for k, v in enumerate(v for v in range(n) if v not in held)}
    was, e.RESTARTS = e.RESTARTS, restarts
    try: cost, order, scopes = e.min_fill(len(name), [[name[i], name[j], c] for i, j, c in keep])
    finally: e.RESTARTS = was
    back = {k: v for v, k in name.items()}; wide = max(scopes, key=int.bit_count); return cost, [back[k] for k in range(len(name)) if wide >> k & 1]


def clamp(n, edges, budget, exactly=None):
    """Spins to hold: again and again the one of the widest bucket whose removal leaves the cheapest elimination."""
    held = []; cost, wide = order_cost(n, edges, held)
    while (cost > budget) if exactly is None else (len(held) < exactly):
        cost, wide, v = min((*order_cost(n, edges, held + [v]), v) for v in wide); held.append(v)
    return held, cost


class Slices:
    """Slices that share the held spins, and so one elimination order, and differ in the values they hold."""
    def __init__(self, n, edges, fields, held, state):
        self.n, self.edges, self.fields, self.held, self.state = n, edges, fields, held, state
        self.model, _ = free_model(n, edges, fields, {v: state[v] for v in held}); self.free = [v for v in range(n) if v not in held]

    def log_sum(self, flipped, delta):
        """Exact log sum over the free spins with every |J| raised by delta and the held spins in flipped turned over."""
        s = {v: -self.state[v] if v in flipped else self.state[v] for v in self.held}; m = self.model; name = {v: k for k, v in enumerate(self.free)}
        h = {v: self.fields[v] for v in self.free}; up = [[] for _ in range(m.n)]; constant = sum(self.fields[v] * x for v, x in s.items())
        for i, j, c in self.edges:
            c += math.copysign(delta, c)
            if i in s and j in s: constant += c * s[i] * s[j]
            elif i in s: h[j] += c * s[i]
            elif j in s: h[i] += c * s[j]
            else: a, b = sorted((m.depth[name[i]], m.depth[name[j]])); up[b].append((a, round(1000 * c)))
        m.up = up
        for v in self.free: m.h[m.depth[name[v]]] = round(1000 * h[v])
        return log_sum(m) + constant


def log_add(values):
    top = max(values); return top + math.log(math.fsum(math.exp(x - top) for x in values))
