"""Relaxation of reversible chains, and claim A5. Standard library only.

A reversible generator L with stationary law p becomes symmetric after scaling by sqrt(p). Its
lowest eigenvalue is 0 with eigenvector sqrt(p). The next one is the spectral gap, found here
by the Lanczos method with the zero mode projected out. Relaxation time = 1 / gap.
"""
from __future__ import annotations

import math
from operator import itemgetter

from model_a import System, log_weights, normalise


class FlipChain:
    """Single-flip chain on 2^n states. rates[i][s] is the rate of flipping spin i in state s."""

    def __init__(self, p: list[float], rates: list[list[float]]):
        self.p = p
        self.root = [math.sqrt(v) for v in p]
        size = len(p)
        self.diagonal = [math.fsum(column) for column in zip(*rates)]
        self.swap = [itemgetter(*[s ^ (1 << i) for s in range(size)]) for i in range(len(rates))]
        self.off = [[math.sqrt(a * b) for a, b in zip(row, swap(row))] for row, swap in zip(rates, self.swap)]
        self.balance_error = max(
            abs(p[s] * row[s] - p[s ^ (1 << i)] * row[s ^ (1 << i)]) / max(p[s] * row[s], 1e-300)
            for i, row in enumerate(rates) for s in range(size)
        )

    def apply(self, x: list[float]) -> list[float]:
        """Minus the symmetrised generator."""
        y = [d * v for d, v in zip(self.diagonal, x)]
        for off, swap in zip(self.off, self.swap):
            y = [a - o * v for a, o, v in zip(y, off, swap(x))]
        return y


class SparseChain:
    """The same interface for an explicit chain given as rows of {target: rate}."""

    def __init__(self, weights: list[float], rows: list[dict[int, float]]):
        z = math.fsum(weights)
        self.p = [w / z for w in weights]
        self.root = [math.sqrt(v) for v in self.p]
        self.diagonal = [math.fsum(row.values()) for row in rows]
        self.off = [[(v, math.sqrt(rate * rows[v][u])) for v, rate in row.items()] for u, row in enumerate(rows)]

    def apply(self, x: list[float]) -> list[float]:
        return [d * v - sum(o * x[k] for k, o in row) for d, v, row in zip(self.diagonal, x, self.off)]


def _project(x: list[float], root: list[float]) -> list[float]:
    share = math.sumprod(x, root)
    return [v - share * r for v, r in zip(x, root)]


def _lowest(alpha: list[float], beta: list[float]) -> float:
    """Smallest eigenvalue of a symmetric tridiagonal matrix, by bisection on the Sturm count."""
    radius = [abs(a) + abs(b) for a, b in zip([0.0] + beta, beta + [0.0])]
    low = min(a - r for a, r in zip(alpha, radius))
    high = max(a + r for a, r in zip(alpha, radius))
    for _ in range(200):
        middle = 0.5 * (low + high)
        if middle in (low, high):
            break
        d, below = 1.0, False
        for k, a in enumerate(alpha):
            d = a - middle - (beta[k - 1] ** 2 / d if k else 0.0)
            if d < 0.0:
                below = True
                break
            d = d or 1e-300
        if below:
            high = middle
        else:
            low = middle
    return 0.5 * (low + high)


def spectral_gap(chain, tolerance: float = 1e-9, limit: int = 4000) -> float:
    """Smallest non-zero eigenvalue of minus the generator."""
    size = len(chain.p)
    # A start vector with weight on every mode; a fixed irrational rotation keeps it reproducible.
    v = _project([math.sin(1.0 + 2.399963 * k) for k in range(size)], chain.root)
    norm = math.sqrt(math.sumprod(v, v))
    v = [x / norm for x in v]
    before = [0.0] * size
    alpha: list[float] = []
    beta: list[float] = []
    last = math.inf
    for step in range(1, limit + 1):
        w = chain.apply(v)
        a = math.sumprod(w, v)
        alpha.append(a)
        b_before = beta[-1] if beta else 0.0
        w = _project([x - a * y - b_before * z for x, y, z in zip(w, v, before)], chain.root)
        b = math.sqrt(math.sumprod(w, w))
        if b < 1e-13 * max(alpha):
            return _lowest(alpha, beta)
        if step % 25 == 0:
            now = _lowest(alpha, beta)
            if abs(now - last) <= tolerance * abs(now):
                return now
            last = now
        beta.append(b)
        before, v = v, [x / b for x in w]
    raise RuntimeError(f"no convergence in {limit} steps")


def integrated_time(chain, observable: list[float]) -> float:
    """2 * integral of the stationary autocorrelation of `observable`, by conjugate gradients.

    The continuous-time version of 1 + 2 * sum of correlations.
    """
    mean = math.sumprod(chain.p, observable)
    f = [(v - mean) * r for v, r in zip(observable, chain.root)]
    x, r = [0.0] * len(f), list(f)
    d, rr = list(r), math.sumprod(r, r)
    goal = rr * 1e-24
    start = rr
    if start == 0.0:
        return 0.0
    for _ in range(20 * len(f)):
        q = chain.apply(d)
        a = rr / math.sumprod(d, q)
        x = [u + a * v for u, v in zip(x, d)]
        r = _project([u - a * v for u, v in zip(r, q)], chain.root)
        new = math.sumprod(r, r)
        if new <= goal:
            break
        d = [u + new / rr * v for u, v in zip(r, d)]
        rr = new
    return 2.0 * math.sumprod(f, x) / start


def slow_flip_rates(system: System, k_flip: float) -> list[list[float]]:
    """r_i(s) of claim A5."""
    out = []
    for i in range(system.n):
        row = []
        parts = []
        for number in system.at[i]:
            e = system.edges[number]
            if e.i == i:
                parts.append((e.j, [[(1.0 + e.hold_j(b)) / e.z(a, b) for b in (0, 1)] for a in (0, 1)]))
            else:
                parts.append((e.i, [[(1.0 + e.hold_i(b)) / e.z(b, a) for b in (0, 1)] for a in (0, 1)]))
        for s in range(1 << system.n):
            a = s >> i & 1
            rate = k_flip / (1.0 + system.fields[i][a])
            for other, table in parts:
                rate *= table[a][s >> other & 1]
            row.append(rate)
        out.append(row)
    return out


def glauber_rates(p: list[float], n: int, k_flip: float) -> list[list[float]]:
    """Heat-bath single-flip dynamics: each spin is resampled at rate k_flip."""
    return [[k_flip * p[s ^ (1 << i)] / (p[s] + p[s ^ (1 << i)]) for s in range(1 << n)] for i in range(n)]


def compare(system: System, k_flip: float, energy: list[float]) -> dict:
    """Claim A5 against Glauber dynamics on the same instance, both with attempt rate k_flip per spin.

    `slowest_tau` is the largest integrated autocorrelation time among the energy, every spin and
    every edge product. `slowest_tau_updates` counts the heat-bath updates a digital sampler spends
    in that time, for comparison with tau_events.
    """
    p = normalise(log_weights(system))
    states = range(1 << system.n)
    signs = [[1.0 if s >> i & 1 else -1.0 for s in states] for i in range(system.n)]
    watched = [energy] + signs + [[a * b for a, b in zip(signs[e.i], signs[e.j])] for e in system.edges]
    out: dict = {}
    for name, rates in (("slow_flip", slow_flip_rates(system, k_flip)), ("glauber", glauber_rates(p, system.n, k_flip))):
        chain = FlipChain(p, rates)
        taus = [integrated_time(chain, f) for f in watched]
        out[name] = {"relaxation_time": 1.0 / spectral_gap(chain), "energy_tau": taus[0], "slowest_tau": max(taus), "balance_error": chain.balance_error}
    for name in ("energy_tau", "slowest_tau"):
        out["glauber"][f"{name}_updates"] = out["glauber"][name] * system.n * k_flip
    out["relaxation_ratio"] = out["slow_flip"]["relaxation_time"] / out["glauber"]["relaxation_time"]
    return out
