"""Exact event-by-event simulation of Model A (Gillespie's direct method). Standard library only.

One edge is a number: left + 4 * right for the occupants of its two pockets, or BRIDGED. An
occupant is 0 empty, 1 or 2 an own arm whose far spin is - or +, 3 a foreign arm. The moves out
of every edge state for every spin pair are tabulated once.

Samples are read at fixed intervals of simulated time. Reading every k events instead would
sample p times the exit rate, not p.
"""
from __future__ import annotations

import math
import random
from bisect import bisect_right
from itertools import accumulate

import stats
from model_a import System
from perturb import quantile

BRIDGED = 16
KEYS = 17


def edge_moves(edge, pair: int, local: int, kinetics: dict) -> list[tuple[float, int, int, int]]:
    """(rate, new local state, change in pockets held at i, change at j)."""
    k_off, k_close = kinetics["k_off"], kinetics["k_close"]
    a, b = pair >> 1, pair & 1
    if local == BRIDGED:
        w = edge.bridge[pair]
        if w == 0.0:  # no such molecule, so this state never occurs
            return []
        return [(k_close * edge.side_i[pair] / w, 1 + b, 0, -1), (k_close * edge.side_j[pair] / w, 4 * (1 + a), -1, 0)]
    left, right = local & 3, local >> 2
    moves = []
    if left:
        moves.append((k_off, 4 * right, -1, 0))
    else:
        for occupant, load in ((1, edge.side_i[2 * a]), (2, edge.side_i[2 * a + 1]), (3, edge.cross)):
            moves.append((k_off * load, occupant + 4 * right, 1, 0))
    if right:
        moves.append((k_off, left, 0, -1))
    else:
        for occupant, load in ((1, edge.side_j[b]), (2, edge.side_j[2 + b]), (3, edge.cross)):
            moves.append((k_off * load, left + 4 * occupant, 0, 1))
    if edge.bridge[pair] > 0.0:
        if left == 1 + b and not right:
            moves.append((k_close, BRIDGED, 0, 1))
        elif right == 1 + a and not left:
            moves.append((k_close, BRIDGED, 1, 0))
    return [m for m in moves if m[0] > 0.0]


class Simulator:
    def __init__(self, system: System, kinetics: dict, rng: random.Random):
        self.system, self.kinetics, self.rng = system, kinetics, rng
        self.tables = []
        for e in system.edges:
            table = []
            for pair in range(4):
                for local in range(KEYS):
                    moves = edge_moves(e, pair, local, kinetics)
                    ends = list(accumulate(m[0] for m in moves))
                    table.append((ends[-1] if ends else 0.0, ends, [(m[1] + KEYS * pair, m[2], m[3]) for m in moves]))
            self.tables.append(table)
        self.bind = [[kinetics["k_h"] * y for y in row] for row in system.fields]
        self.events = self.flips = 0
        self.time = 0.0
        self.reset(0)

    def reset(self, state: int) -> None:
        """These spins, every pocket empty."""
        s = self.system
        self.state = state
        self.keys = [KEYS * (2 * (state >> e.i & 1) + (state >> e.j & 1)) for e in s.edges]
        self.held = [0] * s.n
        self.bound = [0] * s.n
        self.rates = ([t[k][0] for t, k in zip(self.tables, self.keys)]
                      + [self.bind[i][state >> i & 1] for i in range(s.n)]
                      + [self.kinetics["k_flip"]] * s.n)

    def advance(self, samples: int = 0, spacing: float = 0.0, until: frozenset | None = None) -> list[int]:
        """Collect `samples` spin states `spacing` apart in time, or run until the spins enter `until`."""
        uniform, log = self.rng.random, math.log
        rates, keys, held, bound = self.rates, self.keys, self.held, self.bound
        tables, bind, at = self.tables, self.bind, self.system.at
        ends_i = [e.i for e in self.system.edges]
        ends_j = [e.j for e in self.system.edges]
        n_edges, n = len(keys), self.system.n
        flips_from = n_edges + n
        k_h, k_flip = self.kinetics["k_h"], self.kinetics["k_flip"]
        state, clock, events, flips = self.state, 0.0, 0, 0
        out: list[int] = []
        due = spacing
        while until is None or state not in until:
            cumulative = list(accumulate(rates))
            total = cumulative[-1]
            step = -log(1.0 - uniform()) / total
            if until is None:
                while clock + step >= due:
                    out.append(state)
                    if len(out) == samples:
                        # Waiting times have no memory, so the next call may draw a fresh one from here.
                        self.state, self.events, self.flips = state, self.events + events, self.flips + flips
                        self.time += due
                        return out
                    due += spacing
            clock += step
            pick = uniform() * total
            k = bisect_right(cumulative, pick)
            if k >= len(rates):  # pick rounded up to the total
                continue
            events += 1
            if k < n_edges:
                _, ends, moves = tables[k][keys[k]]
                inner = bisect_right(ends, pick - (cumulative[k - 1] if k else 0.0))
                key, di, dj = moves[inner if inner < len(moves) else -1]
                keys[k] = key
                rates[k] = tables[k][key][0]
                if di:
                    i = ends_i[k]
                    held[i] += di
                    rates[flips_from + i] = 0.0 if held[i] else k_flip
                else:
                    j = ends_j[k]
                    held[j] += dj
                    rates[flips_from + j] = 0.0 if held[j] else k_flip
            elif k < flips_from:
                i = k - n_edges
                if bound[i]:
                    bound[i] = 0
                    held[i] -= 1
                    rates[k] = bind[i][state >> i & 1]
                else:
                    bound[i] = 1
                    held[i] += 1
                    rates[k] = k_h
                rates[flips_from + i] = 0.0 if held[i] else k_flip
            else:
                i = k - flips_from
                flips += 1
                state ^= 1 << i
                up = state >> i & 1
                rates[n_edges + i] = bind[i][up]
                for number in at[i]:
                    shift = 2 * KEYS if ends_i[number] == i else KEYS
                    keys[number] += shift if up else -shift
                    rates[number] = tables[number][keys[number]][0]
        self.state, self.events, self.flips = state, self.events + events, self.flips + flips
        self.time += clock
        return out


def spin_signs(system: System) -> list[list[int]]:
    """s_i for each unit and state."""
    return [[1 if s >> i & 1 else -1 for s in range(1 << system.n)] for i in range(system.n)]


def edge_signs(system: System) -> list[list[int]]:
    """s_i s_j for each edge and state."""
    return [[1 if (s >> e.i & 1) == (s >> e.j & 1) else -1 for s in range(1 << system.n)] for e in system.edges]


def pilot(sim: Simulator, energy: list[float], signs: list[list[int]], samples: int = 40000) -> dict:
    """Autocorrelation times, in simulated time, of the energy and of the slowest of energy and `signs`.

    The spacing is halved or doubled until the slowest one spans about 4 to 20 samples.
    """
    n = sim.system.n
    sim.reset(sim.rng.randrange(1 << n))
    spacing = 1.0 / (n * sim.kinetics["k_flip"])
    for _ in range(40):
        sim.advance(samples // 10, spacing)  # also serves as burn-in
        series = sim.advance(samples // 5, spacing)
        slowest = max(stats.autocorrelation_time([table[s] for s in series]) for table in [energy] + signs)
        if slowest < 4.0:
            spacing /= 2.0
        elif slowest > 20.0:
            spacing *= 2.0
        else:
            break
    series = sim.advance(samples, spacing)
    tau_energy = stats.autocorrelation_time([energy[s] for s in series]) * spacing
    tau_edges = max(stats.autocorrelation_time([row[s] for s in series]) for row in signs) * spacing
    return {"energy": tau_energy, "slowest": max(tau_energy, tau_edges)}


def stochastic(system: System, kinetics: dict, setting: dict, energy: list[float], exact: list[float], ground: list[int], spacing_taus: float = 3.0, passages: int = 1000) -> dict:
    """The stochastic part of a Model A result."""
    spins, edges = spin_signs(system), edge_signs(system)
    seed, wanted = setting["seed"], setting["samples"]
    sim = Simulator(system, kinetics, random.Random(seed))
    tau = pilot(sim, energy, spins + edges)
    sim.advance(1, 20.0 * tau["slowest"])
    sim.events = sim.flips = 0
    sim.time = 0.0
    spacing = spacing_taus * tau["slowest"]
    series = sim.advance(wanted, spacing)
    counts = [0] * (1 << system.n)
    for s in series:
        counts[s] += 1
    per_time = sim.events / sim.time
    # A check against this seat's own marginal. The gate uses the other seat's.
    order = sorted(range(len(exact)), key=exact.__getitem__, reverse=True)
    statistic, freedom = stats.pooled_chi_square([counts[s] for s in order], [wanted * exact[s] for s in order])

    def largest_z(rows: list[list[int]]) -> float:
        scores = []
        for row in rows:
            seen, true = math.sumprod(counts, row) / wanted, math.sumprod(exact, row)
            scores.append(abs(seen - true) / math.sqrt((1.0 - true * true) / wanted))
        return max(scores)

    walker = Simulator(system, kinetics, random.Random(seed + 1_000_003))
    goal, first = frozenset(ground), []
    for _ in range(passages):
        walker.reset(walker.rng.randrange(1 << system.n))
        walker.events = 0
        walker.advance(until=goal)
        first.append(walker.events)
    return {
        "samples": wanted, "sample_spacing_time": spacing, "events": sim.events, "flips": sim.flips,
        "events_per_flip": sim.events / sim.flips,
        "tau_time": tau["slowest"], "tau_events": tau["slowest"] * per_time, "energy_tau_events": tau["energy"] * per_time,
        "state_counts": counts,
        "first_passage_events": {"runs": passages, "mean": math.fsum(first) / passages, "median": quantile(first, 50), "p95": quantile(first, 95)},
        "self_check": {
            "chi_square": statistic, "degrees_of_freedom": freedom, "p_value": stats.chi_square_tail(statistic, freedom),
            "largest_spin_z": largest_z(spins), "largest_edge_z": largest_z(edges),
        },
    }
