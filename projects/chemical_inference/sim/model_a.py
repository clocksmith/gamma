"""Model A, exact part (PROTOCOL.md, Model A). Standard library only.

Conventions
  spin value   index a = 1 for s = +1, a = 0 for s = -1, so a is also the bit of the state index.
  spin pair    index 2 * a + b for (s_i, s_j), so ++ = 3, +- = 2, -+ = 1, -- = 0.
  state index  bit i is set when s_i = +1.

An `Edge` carries the numbers a perturbed system needs. Unperturbed, both sides of a species
have the same load x and the bridged weight is K2 * x. Perturbed, the two sides differ, the
bridged weight has its own factor, and every edge pocket can also hold a foreign arm that
cannot bridge (`cross`).
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

PAIRS = (3, 2, 1, 0)  # ++, +-, -+, --
TIE = 1e-9  # two log weights closer than this are the same level


@dataclass
class Edge:
    i: int
    j: int
    side_i: list[float]  # load of the first arm of B(e, a, b) on pocket (i, e, a), by pair index
    side_j: list[float]  # load of the second arm of B(e, a, b) on pocket (j, e, b), by pair index
    bridge: list[float]  # weight of the bridged edge, by pair index
    cross: float = 0.0  # load of foreign arms on each edge pocket

    def hold_i(self, a: int) -> float:
        """Total load on the i pocket: X_i(e, a) plus foreign arms."""
        return self.side_i[2 * a] + self.side_i[2 * a + 1] + self.cross

    def hold_j(self, b: int) -> float:
        return self.side_j[b] + self.side_j[2 + b] + self.cross

    def z(self, a: int, b: int) -> float:
        return (1.0 + self.hold_i(a)) * (1.0 + self.hold_j(b)) + self.bridge[2 * a + b]


@dataclass
class System:
    """Everything the microstate weight depends on."""
    n: int
    edges: list[Edge]
    fields: list[list[float]]  # fields[i][a] = y(i, a)
    k2: float
    at: list[list[int]] = field(init=False)  # edge numbers at each unit

    def __post_init__(self):
        self.at = [[] for _ in range(self.n)]
        for number, edge in enumerate(self.edges):
            self.at[edge.i].append(number)
            self.at[edge.j].append(number)


def foreign_load(crosstalk: float, n_edges: int) -> float:
    """Load of foreign arms on each edge pocket.

    Filler tops every bridge species up to load 1, so the bath carries 4 * |E| of arm load
    whatever the couplings are: two species per edge, two arms each.
    """
    return crosstalk * 4.0 * n_edges


def ceiling(k2: float, cross: float = 0.0) -> float:
    """Largest realisable |J|. Doses stop at 1, and the coupling still rises there."""
    return 0.5 * math.log1p(k2 / (2.0 + cross) ** 2)


def edge_dose(coupling: float, k2: float, cross: float = 0.0) -> float:
    """The smaller load x with K2 x / (1 + cross + x)^2 = exp(2|J|) - 1 (claim A3)."""
    eta, base = math.expm1(2.0 * abs(coupling)), 1.0 + cross
    if eta * (1.0 + base) ** 2 > k2:
        raise ValueError(f"|J| = {abs(coupling)} is above the ceiling {ceiling(k2, cross):.6f} for K2 = {k2}")
    return 2.0 * eta * base * base / ((k2 - 2.0 * eta * base) + math.sqrt(k2 * (k2 - 4.0 * eta * base)))


def field_dose(h: float) -> list[float]:
    """Loads [y(-), y(+)] for one unit."""
    y = math.expm1(2.0 * abs(h))
    return [0.0, y] if h > 0 else [y, 0.0]


def edge_loads(coupling: float, k2: float, cross: float = 0.0) -> list[float]:
    """The four bridge loads x(e, a, b) by pair index."""
    x = edge_dose(coupling, k2, cross)
    return [x, 0.0, 0.0, x] if coupling > 0 else [0.0, x, x, 0.0]


def nominal_cross(case: dict) -> float:
    """The case's foreign load c."""
    return foreign_load(case["crosstalk"], len(case["edges"]))


def compile_case(case: dict) -> System:
    """Coordinate-local doses (claim A3).

    The foreign load on each pocket is fixed by the number of edges, so the compiler allows for it.
    """
    k2, cross = float(case["K2"]), nominal_cross(case)
    edges = []
    for i, j, coupling in case["edges"]:
        x = edge_loads(coupling, k2, cross)
        edges.append(Edge(i, j, list(x), list(x), [k2 * v for v in x], cross))
    return System(case["n"], edges, [field_dose(h) for h in case["fields"]], k2)


# ------------------------------------------------------------------ marginals

def doubled(start: float, back: dict[int, tuple[float, float]], k: int) -> list[float]:
    """start + the sum over m < k of back[m][spin m], for all 2^k settings of the first k spins."""
    local = [start]
    for m in range(k):
        if m in back:
            minus, plus = back[m]
            local = [v + minus for v in local] + [v + plus for v in local]
        else:
            local = local + local
    return local


def neighbours(k: int, a: int, pair_terms: list[tuple[int, int, list[float]]], place: dict[int, int]) -> dict[int, tuple[float, float]]:
    """Terms joining spin k at value a to the spins in `place`, by their position there."""
    back: dict[int, tuple[float, float]] = {}
    for i, j, term in pair_terms:
        if j == k and i in place:
            slot, minus, plus = place[i], term[a], term[2 + a]
        elif i == k and j in place:
            slot, minus, plus = place[j], term[2 * a], term[2 * a + 1]
        else:
            continue
        old = back.get(slot, (0.0, 0.0))
        back[slot] = (old[0] + minus, old[1] + plus)
    return back


def log_table(n: int, pair_terms: list[tuple[int, int, list[float]]], unit_terms: list[list[float]]) -> list[float]:
    """Sum of pair and unit terms for all 2^n states.

    Adds one spin at a time. The sum over the new spin's neighbours is itself built by
    doubling, so the cost is a few times 2^n, not 2^n times the number of edges.
    """
    total = [0.0]
    for k in range(n):
        place = {m: m for m in range(k)}
        total = [t + v for a in (0, 1) for t, v in zip(total, doubled(unit_terms[k][a], neighbours(k, a, pair_terms, place), k))]
    return total


def normalise(logs: list[float]) -> list[float]:
    top = max(logs)
    weights = [math.exp(v - top) for v in logs]
    z = math.fsum(weights)
    return [w / z for w in weights]


def log_terms(system: System) -> tuple[list[tuple[int, int, list[float]]], list[list[float]]]:
    """ln Z_e(a, b) for each edge and ln F_i(a) for each unit."""
    pairs = [(e.i, e.j, [math.log(e.z(a, b)) for a in (0, 1) for b in (0, 1)]) for e in system.edges]
    return pairs, [[math.log1p(y[0]), math.log1p(y[1])] for y in system.fields]


def log_weights(system: System) -> list[float]:
    """ln of prod_e Z_e(s_i, s_j) * prod_i F_i(s_i) (claim A1)."""
    return log_table(system.n, *log_terms(system))


def target_logs(case: dict) -> list[float]:
    """sum J s s + sum h s for every state. The energy is minus this."""
    pairs = [(i, j, [c, -c, -c, c]) for i, j, c in case["edges"]]
    return log_table(case["n"], pairs, [[-h, h] for h in case["fields"]])


def effective_objective(system: System) -> tuple[list[float], list[float]]:
    """J_e and h_i of claim A2, for any loads."""
    couplings, h = [], [0.5 * (math.log1p(y[1]) - math.log1p(y[0])) for y in system.fields]
    for e in system.edges:
        mm, mp, pm, pp = (math.log(e.z(a, b)) for a in (0, 1) for b in (0, 1))
        couplings.append(0.25 * (pp + mm - pm - mp))
        h[e.i] += 0.25 * (pp + pm - mp - mm)
        h[e.j] += 0.25 * (pp + mp - pm - mm)
    return couplings, h


# ------------------------------------------------------------------- measures

def total_variation(p: list[float], q: list[float]) -> float:
    return 0.5 * math.fsum(abs(a - b) for a, b in zip(p, q))


def ground_states(logs: list[float]) -> list[int]:
    top = max(logs)
    return [s for s, v in enumerate(logs) if v >= top - TIE]


def bits_lost(p: list[float], target: list[float], ground: list[int]) -> float:
    """-log2(p(G) / p*(G)). Negative when p puts more mass on G than the target does."""
    return -math.log2(math.fsum(p[s] for s in ground) / math.fsum(target[s] for s in ground))


def mode_in(p: list[float], ground: list[int]) -> bool:
    """Whether the most probable state is in G. States within TIE in log weight count as tied."""
    return max(p[s] for s in ground) >= max(p) * math.exp(-TIE)


def gap(logs: list[float]) -> float | None:
    """Energy from the ground states to the next level. None when every state is a ground state."""
    top = max(logs)
    rest = [v for v in logs if v < top - TIE]
    return top - max(rest) if rest else None


def blank_bits_lost(target: list[float], ground: list[int]) -> float:
    """Bits lost by the uniform law, an unprogrammed system."""
    return -math.log2(len(ground) / len(target) / math.fsum(target[s] for s in ground))
