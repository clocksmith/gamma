#!/usr/bin/env python3
"""Seat 6B's independent oracle for the Chemical Inference protocol, draft 2.

Written from PROTOCOL.md alone. Exact numbers only: nothing here is simulated.

    python3 checks/oracle.py ising   CASE.json OUT.json
    python3 checks/oracle.py funnel  CASE.json OUT.json
    python3 checks/oracle.py readout CASE.json OUT.json

A case the protocol does not define is refused with exit status 2 and no output
file. Section names (A1, P2, F5 ...) are the protocol's.
"""

import json
import math
import random
import sys
from operator import itemgetter, mul, sub

ISING_SCHEMA = "gamma.chemical_inference.case/v2"
FUNNEL_SCHEMA = "gamma.chemical_inference.funnel-case/v1"
READOUT_SCHEMA = "gamma.chemical_inference.readout-case/v1"

RT = 0.593                  # kcal/mol, P2
GROUND_TOL = 1e-9           # log-weight tolerance that defines G
ERROR_STREAM = 1000000      # seed offset of the measurement-error stream
MAX_SPINS = 16
MAX_CHAIN_STATES = 1500000  # refuse, rather than exhaust memory

# Species of one edge, in the protocol's draw order. Index = 2*(a == -1) + (b == -1).
PP, PM, MP, MM = 0, 1, 2, 3
ONES4 = (1.0, 1.0, 1.0, 1.0)


class CaseError(ValueError):
    """The case is malformed, or the protocol does not say what it means."""


# --------------------------------------------------------------------------
# Reading cases
# --------------------------------------------------------------------------

def need(obj, key, where):
    if not isinstance(obj, dict) or key not in obj:
        raise CaseError(f"{where}: missing {key!r}")
    return obj[key]


def number(value, where, low=None, high=None, above=None):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise CaseError(f"{where}: expected a finite number, got {value!r}")
    if low is not None and value < low:
        raise CaseError(f"{where}: {value!r} is below {low}")
    if high is not None and value > high:
        raise CaseError(f"{where}: {value!r} is above {high}")
    if above is not None and value <= above:
        raise CaseError(f"{where}: {value!r} must be greater than {above}")
    return float(value)


def integer(value, where, low):
    if isinstance(value, bool) or not isinstance(value, int) or value < low:
        raise CaseError(f"{where}: expected an integer of at least {low}, got {value!r}")
    return value


class Instance:
    """The unperturbed part of a Model A case."""

    def __init__(self, case):
        if need(case, "schema", "case") != ISING_SCHEMA:
            raise CaseError(f"case: schema must be {ISING_SCHEMA}")
        self.id = need(case, "id", "case")
        self.n = integer(need(case, "n", "case"), "n", 1)
        if self.n > MAX_SPINS:
            raise CaseError(f"n: enumeration is defined for n <= {MAX_SPINS}")
        self.edges, self.J = [], []
        seen = set()
        edges = need(case, "edges", "case")
        if not isinstance(edges, list):
            raise CaseError("edges: expected a list")
        for e, item in enumerate(edges):
            if not isinstance(item, list) or len(item) != 3:
                raise CaseError(f"edges[{e}]: expected [i, j, J]")
            i = integer(item[0], f"edges[{e}][0]", 0)
            j = integer(item[1], f"edges[{e}][1]", 0)
            if i >= self.n or j >= self.n or i == j or frozenset((i, j)) in seen:
                raise CaseError(f"edges[{e}]: self-loop, repeated edge or unknown unit")
            seen.add(frozenset((i, j)))
            self.edges.append((i, j))
            self.J.append(number(item[2], f"edges[{e}][2]"))
        fields = need(case, "fields", "case")
        if not isinstance(fields, list) or len(fields) != self.n:
            raise CaseError("fields: expected one number per unit")
        self.h = [number(v, f"fields[{i}]") for i, v in enumerate(fields)]
        self.K2 = number(need(case, "K2", "case"), "K2", above=0)
        self.c = number(need(case, "crosstalk", "case"), "crosstalk", low=0) * 4 * len(self.edges)
        kinetics = need(case, "kinetics", "case")
        self.k = {name: number(need(kinetics, name, "kinetics"), name, above=0)
                  for name in ("k_off", "k_h", "k_close", "k_flip")}


# --------------------------------------------------------------------------
# Model A: loads, edge tables, laws
# --------------------------------------------------------------------------

def coupling_ceiling(K2, c):
    return 0.5 * math.log1p(K2 / (2.0 + c) ** 2)


def rail(J):
    """The two species dosed for a coupling of this sign."""
    return (PP, MM) if J > 0 else (PM, MP)


def compile_bridge_load(J, K2, c):
    """A3: the common load of the rail's two species."""
    eta = math.expm1(2.0 * abs(J))
    top = K2 / (2.0 + c) ** 2
    if eta > top * (1.0 + 1e-12):
        raise CaseError(f"|J| = {abs(J)!r} is above the coupling ceiling "
                        f"{coupling_ceiling(K2, c)!r}; A3 gives no dose")
    g = 1.0 + c
    root = math.sqrt(max(0.0, K2 * (K2 - 4.0 * eta * g)))
    return min(1.0, 2.0 * eta * g * g / ((K2 - 2.0 * eta * g) + root))


def compile_field_loads(h):
    """A3: (y(+), y(-))."""
    return (math.expm1(2.0 * h), 0.0) if h > 0 else (0.0, math.expm1(-2.0 * h))


def compile_loads(inst):
    x = []
    for J in inst.J:
        row = [0.0] * 4
        if J != 0:
            load = compile_bridge_load(J, inst.K2, inst.c)
            for species in rail(J):
                row[species] = load
        x.append(row)
    return x, [compile_field_loads(h) for h in inst.h]


def edge_table(x, di, dj, dc, K2, c):
    """A1: Z_e over (a, b) = ++, +-, -+, --."""
    g = 1.0 + c
    ip = g + x[PP] * di[PP] + x[PM] * di[PM]     # i side open or singly held, s_i = +
    im = g + x[MP] * di[MP] + x[MM] * di[MM]
    jp = g + x[PP] * dj[PP] + x[MP] * dj[MP]
    jm = g + x[PM] * dj[PM] + x[MM] * dj[MM]
    return (ip * jp + K2 * x[PP] * di[PP] * dj[PP] * dc[PP],
            ip * jm + K2 * x[PM] * di[PM] * dj[PM] * dc[PM],
            im * jp + K2 * x[MP] * di[MP] * dj[MP] * dc[MP],
            im * jm + K2 * x[MM] * di[MM] * dj[MM] * dc[MM])


def edge_objective(z):
    """A2: (J_e, u_i, u_j) of one edge table."""
    pp, pm, mp, mm = map(math.log, z)
    return 0.25 * (pp + mm - pm - mp), 0.25 * (pp + pm - mp - mm), 0.25 * (pp + mp - pm - mm)


def field_table(y, d=(1.0, 1.0)):
    return 1.0 + y[0] * d[0], 1.0 + y[1] * d[1]


def effective_objective(inst, tables, units):
    """A2 for the whole system."""
    J, h = [], [0.5 * math.log(f[0] / f[1]) for f in units]
    for (i, j), z in zip(inst.edges, tables):
        Je, ui, uj = edge_objective(z)
        J.append(Je)
        h[i] += ui
        h[j] += uj
    return J, h


def product_law(n, edges, tables, units):
    """Unnormalised product of edge and unit tables for all 2^n spin states.

    Bit i of the index is set when s_i = +1. Spins are added one at a time as
    the new top bit, so each step is a few elementwise list products.
    """
    into = [{} for _ in range(n)]       # into[k][j] = (Z(-,-), Z(+,-), Z(-,+), Z(+,+)) over (s_j, s_k)
    for (i, j), (pp, pm, mp, mm) in zip(edges, tables):
        top = max(pp, pm, mp, mm)       # scale only: keeps long products in range
        pp, pm, mp, mm = pp / top, pm / top, mp / top, mm / top
        if i < j:
            into[j][i] = (mm, pm, mp, pp)
        else:
            into[i][j] = (mm, mp, pm, pp)
    law = [1.0]
    for k in range(n):
        up, down = [units[k][0]], [units[k][1]]
        for j in range(k):
            entry = into[k].get(j)
            if entry is None:
                up, down = up + up, down + down
            else:
                mm, pm, mp, pp = entry
                down = [v * mm for v in down] + [v * pm for v in down]
                up = [v * mp for v in up] + [v * pp for v in up]
        law = list(map(mul, law, down)) + list(map(mul, law, up))
    return law


def normalise(weights):
    total = math.fsum(weights)
    return [w / total for w in weights]


class Target:
    """p*, its ground states and the measures taken against it."""

    def __init__(self, inst):
        self.n = inst.n
        log_w = [0.0]
        neighbours = [[] for _ in range(inst.n)]
        for (i, j), J in zip(inst.edges, inst.J):
            neighbours[max(i, j)].append((min(i, j), J))
        for k in range(inst.n):
            local = [inst.h[k] + math.fsum(J if s >> j & 1 else -J for j, J in neighbours[k])
                     for s in range(1 << k)]
            log_w = [w - f for w, f in zip(log_w, local)] + [w + f for w, f in zip(log_w, local)]
        best = max(log_w)
        self.p = normalise([math.exp(w - best) for w in log_w])
        self.ground = [s for s, w in enumerate(log_w) if best - w <= GROUND_TOL]
        self._ground_set = set(self.ground)
        rest = [w for s, w in enumerate(log_w) if s not in self._ground_set]
        self.gap = best - max(rest) if rest else None
        self.p_ground = math.fsum(self.p[s] for s in self.ground)
        self.blank_bits_lost = math.log2(self.p_ground * (1 << inst.n) / len(self.ground))

    def measure(self, weights):
        """(total variation, bits lost, mode in G) of an unnormalised law."""
        total = sum(weights)
        tv = 0.5 * sum(map(abs, map(sub, map((1.0 / total).__mul__, weights), self.p)))
        held = math.fsum(weights[s] for s in self.ground) / total
        mode = weights.index(max(weights))
        return tv, -math.log2(held / self.p_ground), mode in self._ground_set


# --------------------------------------------------------------------------
# Model A: the microstate chain (A4)
# --------------------------------------------------------------------------

EMPTY, FOREIGN, ARM_P, ARM_M, BRIDGED = 0, 1, 2, 3, 16


class MicroChain:
    """Every microstate, its weight and its moves, straight from the definitions.

    A state is an integer: n spin bits, n field-pocket bits, then five bits for
    each edge. The edge code is side_i + 4 * side_j, or BRIDGED. ARM_P and ARM_M
    name the label of the arm's far end: b' on the i side, a' on the j side.
    """

    def __init__(self, inst, x, y, di=None, dj=None, dc=None, d=None):
        m = len(inst.edges)
        self.inst, self.x, self.y = inst, x, y
        self.di = di or [ONES4] * m
        self.dj = dj or [ONES4] * m
        self.dc = dc or [ONES4] * m
        self.d = d or [(1.0, 1.0)] * inst.n
        self.weight = {}
        for spins in range(1 << inst.n):
            partial = [(spins, 1.0)]
            for i in range(inst.n):
                side = 0 if spins >> i & 1 else 1
                bound = y[i][side] * self.d[i][side]
                if bound > 0:
                    bit = 1 << (inst.n + i)
                    partial += [(code | bit, w * bound) for code, w in partial]
            for e in range(m):
                options = self._edge_options(e, spins)
                shift = self._shift(e)
                partial = [(code | o << shift, w * v) for code, w in partial for o, v in options]
                if len(self.weight) + len(partial) > MAX_CHAIN_STATES:
                    raise CaseError("the microstate chain is too large to enumerate here")
            self.weight.update(partial)

    def _shift(self, e):
        return 2 * self.inst.n + 5 * e

    def _species(self, e, spins):
        i, j = self.inst.edges[e]
        a = 0 if spins >> i & 1 else 1
        b = 0 if spins >> j & 1 else 1
        return a, b

    def _side_loads(self, e, spins):
        """Binding weight of every way to hold one side: {code: load}."""
        a, b = self._species(e, spins)
        left = {ARM_P + t: self.x[e][2 * a + t] * self.di[e][2 * a + t] for t in (0, 1)}
        right = {ARM_P + t: self.x[e][2 * t + b] * self.dj[e][2 * t + b] for t in (0, 1)}
        for side in (left, right):
            side[FOREIGN] = self.inst.c
        return ({k: v for k, v in left.items() if v > 0}, {k: v for k, v in right.items() if v > 0})

    def _edge_options(self, e, spins):
        left, right = self._side_loads(e, spins)
        left[EMPTY] = right[EMPTY] = 1.0
        options = [(p + 4 * q, v * w) for p, v in left.items() for q, w in right.items()]
        a, b = self._species(e, spins)
        s = 2 * a + b
        if self.x[e][s] > 0:
            options.append((BRIDGED, self.inst.K2 * self.x[e][s]
                            * self.di[e][s] * self.dj[e][s] * self.dc[e][s]))
        return options

    def moves(self, state):
        """Yield (next state, rate) for R1, R1', R2, R3 and R4."""
        inst, k = self.inst, self.inst.k
        spins = state & ((1 << inst.n) - 1)
        blocked = state >> inst.n & ((1 << inst.n) - 1)
        for e, (i, j) in enumerate(inst.edges):
            shift = self._shift(e)
            code = state >> shift & 31
            base = state & ~(31 << shift)
            a, b = self._species(e, spins)
            s = 2 * a + b
            if code == BRIDGED:
                blocked |= 1 << i | 1 << j
                yield base | (ARM_P + b) << shift, k["k_close"] / (inst.K2 * self.dj[e][s] * self.dc[e][s])
                yield base | 4 * (ARM_P + a) << shift, k["k_close"] / (inst.K2 * self.di[e][s] * self.dc[e][s])
                continue
            p, q = code & 3, code >> 2
            left, right = self._side_loads(e, spins)
            if p == EMPTY:
                for t, load in left.items():
                    yield base | (t + 4 * q) << shift, k["k_off"] * load
            else:
                blocked |= 1 << i
                yield base | 4 * q << shift, k["k_off"]
            if q == EMPTY:
                for t, load in right.items():
                    yield base | (p + 4 * t) << shift, k["k_off"] * load
            else:
                blocked |= 1 << j
                yield base | p << shift, k["k_off"]
            if (p == ARM_P + b and q == EMPTY) or (q == ARM_P + a and p == EMPTY):
                yield base | BRIDGED << shift, k["k_close"]
        for i in range(inst.n):
            bit = 1 << (inst.n + i)
            side = 0 if spins >> i & 1 else 1
            load = self.y[i][side] * self.d[i][side]
            if state & bit:
                yield state ^ bit, k["k_h"]
            elif load > 0:
                yield state ^ bit, k["k_h"] * load
            if not blocked >> i & 1:
                yield state ^ 1 << i, k["k_flip"]

    def spin_marginal(self):
        sums = [[] for _ in range(1 << self.inst.n)]
        mask = (1 << self.inst.n) - 1
        for state, w in self.weight.items():
            sums[state & mask].append(w)
        return normalise([math.fsum(v) for v in sums])

    def report(self, exact_marginal):
        out, transitions = {}, 0
        for state in self.weight:
            row = dict(self.moves(state))
            transitions += len(row)
            out[state] = row
        unpaired, residual = 0, 0.0
        for a, row in out.items():
            for b, forward in row.items():
                backward = out.get(b, {}).get(a)
                if backward is None:
                    unpaired += 1
                elif a < b:
                    ab, ba = self.weight[a] * forward, self.weight[b] * backward
                    residual = max(residual, abs(ab - ba) / max(ab, ba))
        marginal = self.spin_marginal()
        return {"states": len(self.weight), "transitions": transitions, "unpaired": unpaired,
                "detailed_balance_residual": residual,
                "communicating_classes": communicating_classes(out),
                "marginal_max_error": max(abs(p - q) for p, q in zip(marginal, exact_marginal))}


def communicating_classes(out):
    """Number of strongly connected components (Kosaraju, iterative)."""
    order, seen = [], set()
    for root in out:
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(out[root]))]
        while stack:
            node, successors = stack[-1]
            for nxt in successors:
                if nxt in out and nxt not in seen:
                    seen.add(nxt)
                    stack.append((nxt, iter(out[nxt])))
                    break
            else:
                order.append(node)
                stack.pop()
    back = {node: [] for node in out}
    for node, row in out.items():
        for nxt in row:
            if nxt in back:
                back[nxt].append(node)
    seen.clear()
    count = 0
    for root in reversed(order):
        if root in seen:
            continue
        count += 1
        seen.add(root)
        todo = [root]
        while todo:
            for prev in back[todo.pop()]:
                if prev not in seen:
                    seen.add(prev)
                    todo.append(prev)
    return count


# --------------------------------------------------------------------------
# Relaxation times (A5 and heat-bath Glauber)
# --------------------------------------------------------------------------

def smallest_tridiagonal(alpha, beta, bound):
    """Smallest eigenvalue of a symmetric tridiagonal matrix, by Sturm bisection."""
    low, high = -bound, bound
    squares = [0.0] + [b * b for b in beta]
    while True:
        mid = 0.5 * (low + high)
        if mid <= low or mid >= high or high - low <= 1e-17 * bound:
            return mid
        q, below = 1.0, False
        for a, b2 in zip(alpha, squares):
            q = a - mid - (b2 / q if q else b2 / 1e-300)
            if q < 0:
                below = True
                break
        if below:
            high = mid
        else:
            low = mid


def spectral_gap(size, apply, null, bound):
    """Smallest non-zero eigenvalue of a symmetric positive semidefinite matrix.

    `null` spans its kernel and `bound` is at least its norm. Lanczos with full
    reorthogonalisation from a random start; it runs until the value has stopped
    moving over several checks or the space is exhausted.
    """
    if size == 2:
        v = [null[1], -null[0]]
        return sum(map(mul, v, apply(v))) / sum(map(mul, v, v))
    rng = random.Random(size)

    def orthogonalise(v, basis):
        for _ in range(2):
            for b in basis:
                overlap = -sum(map(mul, v, b))
                v = [p + overlap * q for p, q in zip(v, b)]
        return v

    norm = math.sqrt(sum(map(mul, null, null)))
    basis = [[v / norm for v in null]]
    v = orthogonalise([rng.gauss(0, 1) for _ in range(size)], basis)
    norm = math.sqrt(sum(map(mul, v, v)))
    v = [p / norm for p in v]
    alpha, beta, last, steady = [], [], None, 0
    while True:
        basis.append(v)
        w = apply(v)
        alpha.append(sum(map(mul, v, w)))
        w = orthogonalise(w, basis)
        norm = math.sqrt(sum(map(mul, w, w)))
        done = len(basis) == size or norm <= 1e-12 * bound
        if done or len(alpha) % 8 == 0:
            value = smallest_tridiagonal(alpha, beta, bound)
            if done:
                return value
            if last is not None and abs(value - last) <= 1e-12 * abs(value) + 1e-15 * bound:
                steady += 1
                if steady == 4:
                    return value
            else:
                steady = 0
            last = value
        beta.append(norm)
        v = [p / norm for p in w]


def flip_relaxation_time(n, rates, law):
    """One over the gap of a reversible single-flip chain. rates[i][s] flips spin i in state s."""
    size = 1 << n
    exits = [math.fsum(rates[i][s] for i in range(n)) for s in range(size)]
    links = []
    for i in range(n):
        partner = itemgetter(*[s ^ 1 << i for s in range(size)])
        links.append((partner, [-math.sqrt(p * q) for p, q in zip(rates[i], partner(rates[i]))]))

    def apply(v):
        out = list(map(mul, exits, v))
        for partner, strength in links:
            out = [o + g * u for o, g, u in zip(out, strength, partner(v))]
        return out

    return 1.0 / spectral_gap(size, apply, [math.sqrt(p) for p in law], 2.0 * max(exits))


def slow_flip_rates(inst, x, units, tables):
    """A5, with every factor at 1."""
    size, g = 1 << inst.n, 1.0 + inst.c
    rates = []
    for i in range(inst.n):
        row = []
        for s in range(size):
            r = inst.k["k_flip"] / units[i][0 if s >> i & 1 else 1]
            for e, (p, q) in enumerate(inst.edges):
                if i not in (p, q):
                    continue
                a, b = 0 if s >> p & 1 else 1, 0 if s >> q & 1 else 1
                far = x[e][b] + x[e][2 + b] if i == p else x[e][2 * a] + x[e][2 * a + 1]
                r *= (g + far) / tables[e][2 * a + b]
            row.append(r)
        rates.append(row)
    return rates


def glauber_rates(inst, target):
    """Heat bath on p*, attempt rate k_flip per spin."""
    p, k = target.p, inst.k["k_flip"]
    return [[k * p[s ^ 1 << i] / (p[s] + p[s ^ 1 << i]) for s in range(1 << inst.n)]
            for i in range(inst.n)]


# --------------------------------------------------------------------------
# Perturbations (P1, P2, calibration, sweep)
# --------------------------------------------------------------------------

def polynomial_roots(coeffs, low, high):
    """Real roots in [low, high], ascending. coeffs run from the constant term up."""
    def value(x):
        total = 0.0
        for coefficient in reversed(coeffs):
            total = total * x + coefficient
        return total

    if len(coeffs) <= 1:
        return []
    turns = polynomial_roots([k * c for k, c in enumerate(coeffs)][1:], low, high)
    knots, roots = [low] + turns + [high], []
    for a, b in zip(knots, knots[1:]):
        fa, fb = value(a), value(b)
        if fa == 0:
            roots.append(a)
        elif fa * fb < 0:
            roots.append(bisect(lambda x: value(x) * (1 if fb > 0 else -1), a, b))
    if value(high) == 0:
        roots.append(high)
    return sorted(set(roots))


def bisect(f, low, high):
    """The crossing of a function that is negative at low and not negative at high."""
    while True:
        mid = 0.5 * (low + high)
        if mid <= low or mid >= high:
            return high
        if f(mid) < 0:
            low = mid
        else:
            high = mid


def calibrate_edge(J, K2, c, first, second):
    """Smallest common load in (0, 1] whose J_e is J, or None.

    `first` and `second` are (d_i, d_j, d_c) of the rail's two species. On a rail
    the single-arm terms factor out of J_e, which leaves
        4 |J_e| = sum over the two species of ln(1 + K2 x d_i d_j d_c / ((g + x d_i)(g + x d_j))).
    Each term rises up to x = g / sqrt(d_i d_j) and falls after it.
    """
    g, goal = 1.0 + c, 4.0 * abs(J)
    (a1, b1, c1), (a2, b2, c2) = first, second
    k1, k2 = K2 * a1 * b1 * c1, K2 * a2 * b2 * c2

    def excess(x):
        return (math.log1p(k1 * x / ((g + a1 * x) * (g + b1 * x)))
                + math.log1p(k2 * x / ((g + a2 * x) * (g + b2 * x))) - goal)

    peaks = sorted((g / math.sqrt(a1 * b1), g / math.sqrt(a2 * b2)))
    near, far = min(1.0, peaks[0]), min(1.0, peaks[1])
    slack = 1e-14 * goal                  # a target exactly on the ceiling is in reach
    if excess(near) >= 0:
        return bisect(excess, 0.0, near)  # both terms rise here, so this is the first crossing
    if excess(near) >= -slack:
        return near
    if far > near:                        # one term rises and one falls: isolate roots of a quartic
        q1 = (g * g, g * (a1 + b1), a1 * b1)
        q2 = (g * g, g * (a2 + b2), a2 * b2)
        n1, n2 = (q1[0], q1[1] + k1, q1[2]), (q2[0], q2[1] + k2, q2[2])
        ratio = math.exp(goal)
        coeffs = [0.0] * 5
        for p in range(3):
            for q in range(3):
                coeffs[p + q] += n1[p] * n2[q] - ratio * q1[p] * q2[q]
        roots = polynomial_roots(coeffs, near, far)
        if roots:
            return roots[0]
        if excess(far) >= -slack:
            return far
    return None                           # past both peaks J_e only falls


def percentile(values, percent):
    """Nearest rank, in integers so that q N is never rounded."""
    ordered = sorted(values)
    return ordered[-(-percent * len(ordered) // 100) - 1]


def tolerance_value(sigmas, passes):
    """Largest grid sigma at which, and below which, the criterion holds."""
    best = 0.0
    for sigma, ok in sorted(zip(sigmas, passes)):
        if not ok:
            break
        best = sigma
    return best


class Draw:
    """The standard normals of one draw."""

    def __init__(self, main, second, edges, units):
        self.dose_edges = [[main.gauss(0, 1) for _ in range(4)] for _ in range(edges)]
        self.dose_units = [[main.gauss(0, 1) for _ in range(2)] for _ in range(units)]
        self.energy = self._block(main, edges, units)
        self.error = self._block(second, edges, units)

    @staticmethod
    def _block(rng, edges, units):
        return ([[[rng.gauss(0, 1) for _ in range(3)] for _ in range(4)] for _ in range(edges)],
                [[rng.gauss(0, 1) for _ in range(2)] for _ in range(units)])


class Perturbed:
    """Everything the protocol reports for one perturbed case."""

    def __init__(self, inst, target, spec):
        self.inst, self.target = inst, target
        if any(J == 0 for J in inst.J):
            raise CaseError("calibration of a zero coupling is not defined")
        self.dose_sigma = number(need(spec, "dose_sigma", "perturbation"), "dose_sigma", low=0)
        self.sigma = number(need(spec, "energy_sigma_kcal", "perturbation"), "energy_sigma_kcal", low=0)
        self.draws = integer(need(spec, "draws", "perturbation"), "draws", 1)
        self.seed = integer(need(spec, "seed", "perturbation"), "seed", 0)
        self.errors = need(spec, "calibration_error_kcal", "perturbation")
        self.grid = need(spec, "sigma_grid", "perturbation")
        for name, values in (("calibration_error_kcal", self.errors), ("sigma_grid", self.grid)):
            if not isinstance(values, list):
                raise CaseError(f"{name}: expected a list")
            for v in values:
                number(v, name, low=0)
            if len({float(v) for v in values}) != len(values):
                raise CaseError(f"{name}: repeated value")
        self.x, self.y = compile_loads(inst)
        self.rails = [rail(J) for J in inst.J]

    def factors(self, block, sigma, extra=None, m=0.0):
        """Factors of the rail species of each edge, and of both field ligands.

        Species off the rail have zero load in every kind of dosing, so their
        factors never enter a weight. Their normals are still drawn.
        """
        scale, more = sigma / RT, m / RT
        edges, units = block
        if extra is None:
            return ([[tuple([math.exp(g * scale) for g in row[s]]) for s in pair]
                     for row, pair in zip(edges, self.rails)],
                    [[math.exp(g * scale) for g in row] for row in units])
        return ([[tuple([math.exp(g * scale + r * more) for g, r in zip(row[s], err[s])]) for s in pair]
                 for row, err, pair in zip(edges, extra[0], self.rails)],
                [[math.exp(g * scale + r * more) for g, r in zip(row, err)]
                 for row, err in zip(units, extra[1])])

    def tables(self, x, factors):
        """Edge tables for rail loads x[e] = (load of first species, load of second)."""
        out = []
        for pair, loads, (first, second) in zip(self.rails, x, factors[0]):
            full, di, dj, dc = [0.0] * 4, list(ONES4), list(ONES4), list(ONES4)
            for s, load, (p, q, r) in zip(pair, loads, (first, second)):
                full[s], di[s], dj[s], dc[s] = load, p, q, r
            out.append(edge_table(full, di, dj, dc, self.inst.K2, self.inst.c))
        return out

    def outcome(self, draw, x, y, factors):
        """Apply the draw's P1 error to the doses and measure the resulting law."""
        s = self.dose_sigma
        dosed_x = [[load * math.exp(s * g[k]) for load, k in zip(loads, pair)]
                   for loads, g, pair in zip(x, draw.dose_edges, self.rails)]
        dosed_y = [[load * math.exp(s * v) for load, v in zip(loads, g)]
                   for loads, g in zip(y, draw.dose_units)]
        units = [field_table(loads, d) for loads, d in zip(dosed_y, factors[1])]
        return self.target.measure(product_law(self.inst.n, self.inst.edges,
                                               self.tables(dosed_x, factors), units))

    def calibrate(self, believed):
        """Doses solved from the believed factors, and the number of edges out of reach."""
        inst, x, missed = self.inst, [], 0
        for J, (first, second) in zip(inst.J, believed[0]):
            load = calibrate_edge(J, inst.K2, inst.c, first, second)
            if load is None:
                load, missed = 1.0, missed + 1
            x.append((load, load))
        wanted = list(inst.h)
        for (i, j), z in zip(inst.edges, self.tables(x, believed)):
            _, ui, uj = edge_objective(z)
            wanted[i] -= ui
            wanted[j] -= uj
        y = [[load / d for load, d in zip(compile_field_loads(h), ds)]
             for h, ds in zip(wanted, believed[1])]
        return x, y, missed

    def run(self):
        def series():
            return {"tv": [], "bits_lost": [], "mode_in_ground_states": []}

        def record(where, outcome):
            for key, value in zip(("tv", "bits_lost", "mode_in_ground_states"), outcome):
                where[key].append(value)

        plain, perfect, missed = series(), series(), []
        # A calibration error is keyed by the number as the case writes it.
        noisy = {json.dumps(m): dict(series(), couplings_out_of_reach=[]) for m in self.errors}
        sweep = [series() for _ in self.grid]
        nominal_x = [[row[s] for s in pair] for row, pair in zip(self.x, self.rails)]
        main, second = random.Random(self.seed), random.Random(self.seed + ERROR_STREAM)
        for _ in range(self.draws):
            draw = Draw(main, second, len(self.inst.edges), self.inst.n)
            true = self.factors(draw.energy, self.sigma)
            uncalibrated = self.outcome(draw, nominal_x, self.y, true)
            record(plain, uncalibrated)
            x, y, count = self.calibrate(true)
            record(perfect, self.outcome(draw, x, y, true))
            missed.append(count)
            for m in self.errors:
                believed = self.factors(draw.energy, self.sigma, draw.error, m)
                x, y, count = self.calibrate(believed)
                block = noisy[json.dumps(m)]
                record(block, self.outcome(draw, x, y, true))
                block["couplings_out_of_reach"].append(count)
            for sigma, where in zip(self.grid, sweep):
                record(where, uncalibrated if sigma == self.sigma else
                       self.outcome(draw, nominal_x, self.y, self.factors(draw.energy, sigma)))
        return {"uncalibrated": plain, "calibrated": perfect, "calibrated_with_error": noisy,
                "couplings_out_of_reach": missed, "tolerance": self.tolerance(sweep)}

    def tolerance(self, sweep):
        out = {"sigma": list(self.grid),
               "median_tv": [percentile(s["tv"], 50) for s in sweep],
               "p95_tv": [percentile(s["tv"], 95) for s in sweep],
               "median_bits_lost": [percentile(s["bits_lost"], 50) for s in sweep],
               "p95_bits_lost": [percentile(s["bits_lost"], 95) for s in sweep],
               "mode_share": [sum(s["mode_in_ground_states"]) / self.draws for s in sweep]}
        for name, measure, median, high in (("sampling_tolerance", "tv", 0.05, 0.10),
                                            ("search_tolerance", "bits_lost", 1.0, 3.3)):
            out[name] = tolerance_value(self.grid, [
                a <= median and b <= high
                for a, b in zip(out["median_" + measure], out["p95_" + measure])])
        return out


# --------------------------------------------------------------------------
# Model A: the command
# --------------------------------------------------------------------------

def solve_ising(case):
    inst = Instance(case)
    target = Target(inst)
    x, y = compile_loads(inst)
    tables = [edge_table(row, ONES4, ONES4, ONES4, inst.K2, inst.c) for row in x]
    units = [field_table(loads) for loads in y]
    law = normalise(product_law(inst.n, inst.edges, tables, units))
    tv, bits, mode = target.measure(law)
    J, h = effective_objective(inst, tables, units)
    result = {"id": inst.id, "exact_marginal": law, "target_marginal": target.p,
              "tv": tv, "bits_lost": bits, "ground_states": target.ground, "gap": target.gap,
              "blank_bits_lost": target.blank_bits_lost, "mode_in_ground_states": mode,
              "effective_J": J, "effective_h": h,
              "coupling_ceiling": coupling_ceiling(inst.K2, inst.c)}
    if len(inst.edges) <= 3:
        result["chain"] = MicroChain(inst, x, y).report(law)
    if inst.n <= 10:
        result["relaxation"] = {
            "slow_flip": {"relaxation_time": flip_relaxation_time(
                inst.n, slow_flip_rates(inst, x, units, tables), law)},
            "glauber": {"relaxation_time": flip_relaxation_time(
                inst.n, glauber_rates(inst, target), target.p)}}
    spec = need(case, "perturbation", "case")
    if spec is not None:
        result["perturbed"] = Perturbed(inst, target, spec).run()
    need(case, "stochastic", "case")  # 6A's part; required by the format, not used here
    return result


# --------------------------------------------------------------------------
# Model F
# --------------------------------------------------------------------------

class Operator:
    """One selection operator with its passes."""

    def __init__(self, case):
        self.kind = need(case, "operator", "case")
        passes = need(case, "passes", "case")
        self.digestions = integer(need(passes, "digestions", "passes"), "digestions", 1)
        self.challenges = integer(need(passes, "rechallenges", "passes"), "rechallenges", 1)
        if self.kind == "depletion":
            if self.digestions != 1:
                raise CaseError("depletion: digestions must be 1")
            spec = need(case, "depletion", "case")
            self.s = number(need(spec, "per_site_survival", "depletion"), "per_site_survival", low=0, high=1)
            self.r = number(need(spec, "base_recovery", "depletion"), "base_recovery", low=0, high=1)
        elif self.kind == "closure":
            spec = need(case, "closure", "case")
            a = number(need(spec, "seal_exposure", "closure"), "seal_exposure", low=0)
            wrong = number(need(spec, "discrimination", "closure"), "discrimination", low=1)
            gap = need(spec, "open_discrimination", "closure")
            self.q_matched = -math.expm1(-a)
            self.q_mismatched = -math.expm1(-a / wrong)
            self.q_open = 0.0 if gap is None else -math.expm1(-a / number(gap, "open_discrimination", low=1))
            c = number(need(spec, "circle_recovery", "closure"), "circle_recovery", low=0, high=1)
            leak = number(need(spec, "linear_leak", "closure"), "linear_leak", low=0, high=c)
            anyway = number(spec.get("closed_anyway", 0.0), "closed_anyway", low=0, high=1)
            c, leak = c ** self.digestions, leak ** self.digestions
            # One-challenge survival is floor + slope * (product of q over the sites).
            self.floor = leak * (1.0 - anyway) + c * anyway
            self.slope = (c - leak) * (1.0 - anyway)
        else:
            raise CaseError(f"operator: unknown kind {self.kind!r}")

    def survival(self, matched, mismatched, opened):
        if self.kind == "depletion":
            once = self.r * self.s ** (mismatched + opened)
        else:
            once = self.floor + self.slope * (self.q_matched ** matched
                                              * self.q_mismatched ** mismatched * self.q_open ** opened)
        return once ** self.challenges

    def expansion(self):
        """Survival after all challenges as a sum of (coefficient, factor if matched, factor if open).

        Each term is a product over sites, so its mean over independent sites is
        a product of means. Every term is non-negative, so nothing cancels.
        """
        R = self.challenges
        if self.kind == "depletion":
            return [(self.r ** R, 1.0, self.s ** R)]
        return [(math.comb(R, t) * self.floor ** (R - t) * self.slope ** t,
                 self.q_matched ** t, self.q_open ** t) for t in range(R + 1)]


def solve_funnel(case):
    if need(case, "schema", "case") != FUNNEL_SCHEMA:
        raise CaseError(f"case: schema must be {FUNNEL_SCHEMA}")
    operator = Operator(case)
    sites = integer(need(case, "sites", "case"), "sites", 1)
    rows, target, others = [], [], []
    for item in need(case, "classes", "case"):
        name = need(item, "name", "class")
        counts = [integer(need(item, k, name), k, 0) for k in ("matched", "mismatched", "open")]
        if sum(counts) != sites:
            raise CaseError(f"{name}: site counts do not add up to {sites}")
        prior = number(need(item, "prior", name), "prior", low=0)
        survival = operator.survival(*counts)
        rows.append({"name": name, "survival_exact": survival})
        (target if name == "target" else others).append((prior, survival))
    if len(target) != 1:
        raise CaseError("classes: exactly one class must be named 'target'")
    mass = math.fsum(p for p, _ in others)
    kept = math.fsum(p * s for p, s in others)
    return {"id": need(case, "id", "case"), "classes": rows,
            "odds_enrichment": target[0][1] / (kept / mass) if kept > 0 else None}


# --------------------------------------------------------------------------
# F5: reading out a Model A instance
# --------------------------------------------------------------------------

def solve_readout(case):
    if need(case, "schema", "case") != READOUT_SCHEMA:
        raise CaseError(f"case: schema must be {READOUT_SCHEMA}")
    ising = need(case, "ising", "case")
    if need(ising, "perturbation", "ising") is not None:
        raise CaseError("ising: a readout case has no perturbation")
    inst, operator = Instance(ising), Operator(case)
    replicas = number(need(case, "replicas", "case"), "replicas", low=0)
    miss = number(need(case, "miss_probability", "case"), "miss_probability", above=0, high=1)
    depths = need(case, "reads", "case")
    if not isinstance(depths, list):
        raise CaseError("reads: expected a list")
    for depth in depths:
        number(depth, "reads", low=0)
    if any(J == 0 for J in inst.J):
        raise CaseError("a zero coupling is neither satisfied nor unsatisfied")
    ground = Target(inst).ground
    x, y = compile_loads(inst)
    tables = [edge_table(row, ONES4, ONES4, ONES4, inst.K2, inst.c) for row in x]
    units = [field_table(loads) for loads in y]
    # Chance that an edge is matched, over (a, b) = ++, +-, -+, --.
    snapshot = [[inst.K2 * load / z for load, z in zip(row, table)] for row, table in zip(x, tables)]
    ideal = [[1.0 if species in rail(J) else 0.0 for species in range(4)] for J in inst.J]
    # product_law drops one scale per edge, so divide it out here and keep it in `scale`.
    law = product_law(inst.n, inst.edges, tables, units)
    total = math.fsum(law)
    p_ground = math.fsum(law[s] for s in ground) / total
    need_log = -math.log(miss)

    def variant(matched):
        kept_ground, kept_all = [], []
        for coefficient, if_matched, if_open in operator.expansion():
            site = [[m * if_matched + (1.0 - m) * if_open for m in row] for row in matched]
            scale, factors = coefficient, []
            for table, row in zip(tables, site):
                product = [z * f for z, f in zip(table, row)]
                scale *= max(product) / max(table)
                factors.append(product)
            if scale == 0:
                continue
            term = product_law(inst.n, inst.edges, factors, units)
            kept_ground.append(scale * math.fsum(term[s] for s in ground))
            kept_all.append(scale * math.fsum(term))
        g, everything = math.fsum(kept_ground) / total, math.fsum(kept_all) / total
        share = g / everything if everything > 0 else None
        survivors = replicas * g
        rows = []
        for depth in depths:
            expected = None if share is None else depth * share
            rows.append({"reads": depth, "expected_ground_reads": expected,
                         "found": share is not None and survivors >= need_log and expected >= need_log})
        return {"p_ground": p_ground, "ground_survival": g / p_ground, "ground_share_after": share,
                "expected_ground_survivors": survivors, "reads": rows}

    return {"id": need(case, "id", "case"), "snapshot": variant(snapshot), "ideal_quench": variant(ideal)}


# --------------------------------------------------------------------------

COMMANDS = {"ising": solve_ising, "funnel": solve_funnel, "readout": solve_readout}


def main(argv):
    if len(argv) != 4 or argv[1] not in COMMANDS:
        print("usage: oracle.py {ising|funnel|readout} CASE.json OUT.json", file=sys.stderr)
        return 2
    try:
        with open(argv[2], encoding="utf-8") as handle:
            case = json.load(handle)
        result = COMMANDS[argv[1]](case)
    except (CaseError, json.JSONDecodeError) as error:
        print(f"refused: {error}", file=sys.stderr)
        return 2
    with open(argv[3], "w", encoding="utf-8") as handle:
        json.dump(result, handle, allow_nan=False, indent=1)
        handle.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
