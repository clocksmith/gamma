"""The explicit microstate chain of Model A, for small cases (claims A1 and A4).

States are listed from the definition of a microstate, transitions from reactions R1 to R4,
and the two are then compared. Nothing here uses the closed form it is checking.

One edge is `(left, right)` or `BRIDGED`. A side is EMPTY, 0 or 1 for an arm of its own
species with that value of the far spin, or FOREIGN for an arm that cannot bridge.
"""
from __future__ import annotations

import itertools
import math

from model_a import System

EMPTY, FOREIGN, BRIDGED = "-", "x", "bridged"


def side_options(loads: tuple[float, float], cross: float) -> list[tuple[object, float]]:
    """Occupants of one edge pocket and their weights."""
    options: list[tuple[object, float]] = [(EMPTY, 1.0)]
    options += [(far, loads[far]) for far in (0, 1) if loads[far] > 0.0]
    if cross > 0.0:
        options.append((FOREIGN, cross))
    return options


def edge_options(edge, a: int, b: int) -> list[tuple[object, float]]:
    left = side_options((edge.side_i[2 * a], edge.side_i[2 * a + 1]), edge.cross)
    right = side_options((edge.side_j[b], edge.side_j[2 + b]), edge.cross)
    options: list[tuple[object, float]] = [((l, r), wl * wr) for l, wl in left for r, wr in right]
    if edge.bridge[2 * a + b] > 0.0:
        options.append((BRIDGED, edge.bridge[2 * a + b]))
    return options


def microstates(system: System) -> dict[tuple, float]:
    """Every microstate of non-zero weight, as (spins, edges, field pockets) -> weight."""
    out = {}
    for spins in itertools.product((0, 1), repeat=system.n):
        per_edge = [edge_options(e, spins[e.i], spins[e.j]) for e in system.edges]
        per_unit = [[(0, 1.0)] + ([(1, y[a])] if y[a] > 0.0 else []) for y, a in zip(system.fields, spins)]
        for chosen in itertools.product(*per_edge, *per_unit):
            weight = 1.0
            for _, w in chosen:
                weight *= w
            split = len(system.edges)
            out[spins, tuple(c for c, _ in chosen[:split]), tuple(c for c, _ in chosen[split:])] = weight
    return out


def transitions(system: System, kinetics: dict, state: tuple) -> list[tuple[tuple, float]]:
    """Moves out of one microstate by reactions R1 to R4."""
    spins, edges, bound = state
    k_off, k_h, k_close, k_flip = (kinetics[k] for k in ("k_off", "k_h", "k_close", "k_flip"))
    moves = []

    def put(number, value):
        return spins, edges[:number] + (value,) + edges[number + 1:], bound

    for number, e in enumerate(system.edges):
        a, b = spins[e.i], spins[e.j]
        pair = 2 * a + b
        now = edges[number]
        if now == BRIDGED:
            # R2 reverse. Letting go of one arm undoes that arm's share of the bridged weight.
            moves.append((put(number, (b, EMPTY)), k_close * e.side_i[pair] / e.bridge[pair]))
            moves.append((put(number, (EMPTY, a)), k_close * e.side_j[pair] / e.bridge[pair]))
            continue
        left, right = now
        if left == EMPTY:
            for value, load in side_options((e.side_i[2 * a], e.side_i[2 * a + 1]), e.cross)[1:]:
                moves.append((put(number, (value, right)), k_off * load))
        else:
            moves.append((put(number, (EMPTY, right)), k_off))
        if right == EMPTY:
            for value, load in side_options((e.side_j[b], e.side_j[2 + b]), e.cross)[1:]:
                moves.append((put(number, (left, value)), k_off * load))
        else:
            moves.append((put(number, (left, EMPTY)), k_off))
        if (left == b and right == EMPTY) or (left == EMPTY and right == a):
            if e.bridge[pair] > 0.0:
                moves.append((put(number, BRIDGED), k_close))
    for i in range(system.n):
        if bound[i]:
            moves.append(((spins, edges, bound[:i] + (0,) + bound[i + 1:]), k_h))
        elif system.fields[i][spins[i]] > 0.0:
            moves.append(((spins, edges, bound[:i] + (1,) + bound[i + 1:]), k_h * system.fields[i][spins[i]]))
        if not bound[i] and all(_side(system, edges, number, i) == EMPTY for number in system.at[i]):
            moves.append(((spins[:i] + (1 - spins[i],) + spins[i + 1:], edges, bound), k_flip))
    return moves


def _side(system: System, edges: tuple, number: int, unit: int):
    now = edges[number]
    if now == BRIDGED:
        return BRIDGED
    return now[0] if system.edges[number].i == unit else now[1]


def strong_components(successors: list[list[int]]) -> int:
    """Number of communicating classes (Kosaraju, without recursion)."""
    size = len(successors)
    before: list[list[int]] = [[] for _ in range(size)]
    for u, row in enumerate(successors):
        for v in row:
            before[v].append(u)
    seen, order = [False] * size, []
    for root in range(size):
        if seen[root]:
            continue
        seen[root] = True
        stack = [(root, iter(successors[root]))]
        while stack:
            node, rest = stack[-1]
            for v in rest:
                if not seen[v]:
                    seen[v] = True
                    stack.append((v, iter(successors[v])))
                    break
            else:
                order.append(node)
                stack.pop()
    done, count = [False] * size, 0
    for root in reversed(order):
        if done[root]:
            continue
        count += 1
        done[root] = True
        stack = [root]
        while stack:
            for v in before[stack.pop()]:
                if not done[v]:
                    done[v] = True
                    stack.append(v)
    return count


class Chain:
    """The generator over listed microstates."""

    def __init__(self, system: System, kinetics: dict):
        listed = microstates(system)
        self.states = list(listed)
        self.weights = list(listed.values())
        self.index = {state: k for k, state in enumerate(self.states)}
        self.n = system.n
        self.rates: list[dict[int, float]] = []
        self.escaped = 0  # moves that leave the listed microstates; must stay 0
        for state in self.states:
            row: dict[int, float] = {}
            for target, rate in transitions(system, kinetics, state):
                k = self.index.get(target)
                if k is None:
                    self.escaped += 1
                else:
                    row[k] = row.get(k, 0.0) + rate
            self.rates.append(row)

    def spin_marginal(self) -> list[float]:
        parts: list[list[float]] = [[] for _ in range(1 << self.n)]
        for (spins, _, _), weight in zip(self.states, self.weights):
            parts[sum(a << i for i, a in enumerate(spins))].append(weight)
        sums = [math.fsum(p) for p in parts]
        z = math.fsum(sums)
        return [s / z for s in sums]

    def report(self, marginal: list[float]) -> dict:
        unpaired, residual = 0, 0.0
        for u, row in enumerate(self.rates):
            for v, rate in row.items():
                back = self.rates[v].get(u)
                if back is None:
                    unpaired += 1
                    continue
                there, here = self.weights[u] * rate, self.weights[v] * back
                residual = max(residual, abs(there - here) / max(there, here))
        return {
            "states": len(self.states),
            "transitions": sum(len(row) for row in self.rates),
            "escaped": self.escaped,
            "unpaired": unpaired,
            "detailed_balance_residual": residual,
            "communicating_classes": strong_components([list(row) for row in self.rates]),
            "marginal_max_error": max(abs(a - b) for a, b in zip(self.spin_marginal(), marginal)),
        }

    def stationary(self) -> list[float]:
        """Stationary law from the rates alone, by GTH elimination (no subtractions). Small chains only."""
        size = len(self.states)
        q = [[row.get(v, 0.0) for v in range(size)] for row in self.rates]
        for k in range(size - 1, 0, -1):
            out = math.fsum(q[k][:k])
            for u in range(k):
                q[u][k] /= out
                if q[u][k]:
                    factor = q[u][k]
                    for v in range(k):
                        if v != u:
                            q[u][v] += factor * q[k][v]
        pi = [1.0] + [0.0] * (size - 1)
        for k in range(1, size):
            pi[k] = math.fsum(pi[u] * q[u][k] for u in range(k))
        z = math.fsum(pi)
        return [v / z for v in pi]
