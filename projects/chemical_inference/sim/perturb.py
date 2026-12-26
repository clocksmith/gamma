"""Perturbed Model A systems, calibration and tolerance (PROTOCOL.md, Perturbations).

Order of random numbers, fixed so another seat can reproduce each draw. One random.Random(seed)
serves all draws. Each draw takes gauss(0, 1) values in this order and always takes all of them,
including those for species whose load is zero:
  P1  for each edge in case order, for (a, b) in ++, +-, -+, --: one value;
      then for each unit: y(+), y(-);
  P2  for each edge in case order, for (a, b) in ++, +-, -+, --: d_i, d_j, d_c;
      then for each unit: the ligand for +, the ligand for -.
Errors in measured constants come from a second stream, random.Random(seed + 1000000), in P2's
order, so they do not shift the draws above. The sweep and every error size rescale the same values.

The foreign load is the same on every edge pocket whatever a draw does. The compiler and the
calibration dose no bridge above 1; the dosing error then acts on that dose and may pass 1.
"""
from __future__ import annotations

import math
import random

from model_a import (PAIRS, Edge, System, bits_lost, edge_loads, effective_objective, field_dose, ground_states, log_weights,
                     mode_in, nominal_cross, normalise, target_logs, total_variation)

RT = 0.593  # kcal/mol
SAMPLING_LIMITS = (0.05, 0.10)  # median and 95th percentile of total variation
SEARCH_LIMITS = (1.0, 3.3)  # median and 95th percentile of bits lost


def binding_normals(rng: random.Random, n_edges: int, n: int) -> dict:
    edges = []
    for _ in range(n_edges):
        rows: list[list[float]] = [[] for _ in range(4)]
        for pair in PAIRS:
            rows[pair] = [rng.gauss(0.0, 1.0) for _ in range(3)]
        edges.append(rows)
    return {"edge": edges, "field": [[rng.gauss(0.0, 1.0) for _ in range(2)][::-1] for _ in range(n)]}


def dosing_normals(rng: random.Random, n_edges: int, n: int) -> dict:
    edges = []
    for _ in range(n_edges):
        row = [0.0] * 4
        for pair in PAIRS:
            row[pair] = rng.gauss(0.0, 1.0)
        edges.append(row)
    return {"edge": edges, "field": [[rng.gauss(0.0, 1.0) for _ in range(2)][::-1] for _ in range(n)]}


def scaled(normals, sigma: float):
    """exp(sigma * g) throughout a nested list."""
    if isinstance(normals, dict):
        return {key: scaled(value, sigma) for key, value in normals.items()}
    if isinstance(normals, list):
        return [scaled(value, sigma) for value in normals]
    return math.exp(sigma * normals)


def product(first, second):
    if isinstance(first, dict):
        return {key: product(first[key], second[key]) for key in first}
    if isinstance(first, list):
        return [product(a, b) for a, b in zip(first, second)]
    return first * second


def build(case: dict, doses: dict, binding: dict) -> System:
    """The system that results when these doses meet these binding factors.

    A dose is a load as the unperturbed design would count it.
    """
    k2, cross = float(case["K2"]), nominal_cross(case)
    edges = []
    for (i, j, _), row, d in zip(case["edges"], doses["edge"], binding["edge"]):
        edges.append(Edge(i, j, [x * f[0] for x, f in zip(row, d)], [x * f[1] for x, f in zip(row, d)],
                          [k2 * x * f[0] * f[1] * f[2] for x, f in zip(row, d)], cross))
    return System(case["n"], edges, product(doses["field"], binding["field"]), k2)


def nominal_doses(case: dict) -> dict:
    k2, cross = float(case["K2"]), nominal_cross(case)
    return {"edge": [edge_loads(c, k2, cross) for _, _, c in case["edges"]], "field": [field_dose(h) for h in case["fields"]]}


def roots(coefficients: list[float], low: float, high: float) -> list[float]:
    """Real roots in (low, high] where a polynomial changes sign, lowest power first.

    The derivative's roots cut the range into stretches where the polynomial is monotone.
    """
    if len(coefficients) < 2:
        return []

    def value(x: float) -> float:
        total = 0.0
        for c in reversed(coefficients):
            total = total * x + c
        return total

    cuts = [low] + roots([k * c for k, c in enumerate(coefficients)][1:], low, high) + [high]
    found = []
    for left, right in zip(cuts, cuts[1:]):
        rising = value(right) > value(left)
        if value(right) == 0.0:
            found.append(right)
            continue
        if value(left) == 0.0 or (value(left) > 0.0) == (value(right) > 0.0):
            continue
        while True:
            middle = 0.5 * (left + right)
            if middle in (left, right):
                break
            if (value(middle) < 0.0) == rising:
                left = middle
            else:
                right = middle
        found.append(right)
    return found


def solve_edge(coupling: float, k2: float, d: list[list[float]], cross: float) -> tuple[float, bool]:
    """Common load of the edge's two species, and whether J_e reaches its target.

    The load is the smallest in (0, 1] at which J_e equals the target, or 1 if there is none.
    With A = (m + d_i x)(m + d_j x), m = 1 + cross and w = K2 d_i d_j d_c for each species,
    exp(4 |J_e|) = (1 + w1 x / A1)(1 + w2 x / A2), which is a quartic in x. J_e can have two
    peaks when the species differ, so the root is isolated, not assumed to lie on one slope.
    """
    if coupling == 0.0:
        return 0.0, True
    goal, m = math.exp(4.0 * abs(coupling)), 1.0 + cross
    held, bridged = [], []
    for pair in (3, 0) if coupling > 0 else (2, 1):
        di, dj, dc = d[pair]
        held.append([m * m, m * (di + dj), di * dj])
        bridged.append([m * m, m * (di + dj) + k2 * di * dj * dc, di * dj])

    def times(p: list[float], q: list[float]) -> list[float]:
        out = [0.0] * 5
        for i, u in enumerate(p):
            for j, v in enumerate(q):
                out[i + j] += u * v
        return out

    found = roots([goal * u - v for u, v in zip(times(*held), times(*bridged))], 0.0, 1.0)
    return (found[0], True) if found else (1.0, False)


def calibrate(case: dict, binding: dict) -> tuple[dict, int]:
    """Doses re-solved for these binding factors, and the number of couplings out of reach.

    Field ligands absorb the field that the edges leave over. A bridge dose depends on its own edge only, a field dose on the unit's
    own field and edges. The dosing error is not known here.
    """
    k2, cross = float(case["K2"]), nominal_cross(case)
    solved = [solve_edge(c, k2, d, cross) for (_, _, c), d in zip(case["edges"], binding["edge"])]
    doses = {"edge": [[x, 0.0, 0.0, x] if c > 0 else [0.0, x, x, 0.0] for (_, _, c), (x, _) in zip(case["edges"], solved)],
             "field": [[0.0, 0.0] for _ in range(case["n"])]}
    _, leftover = effective_objective(build(case, doses, binding))
    doses["field"] = [[y / f for y, f in zip(field_dose(h - extra), d)] for h, extra, d in zip(case["fields"], leftover, binding["field"])]
    return doses, sum(1 for _, reached in solved if not reached)


def quantile(values: list[float], percent: int) -> float:
    """Nearest rank: the value at position ceil(percent * N / 100), in integer arithmetic."""
    return sorted(values)[-(-percent * len(values) // 100) - 1]


def largest_passing(sigmas: list[float], passes: list[bool]) -> float:
    """The largest sigma at which, and below which, everything passes. 0 when the smallest fails."""
    best = 0.0
    for sigma, ok in sorted(zip(sigmas, passes)):
        if not ok:
            break
        best = sigma
    return best


class Tally:
    """Fidelity over draws, for one way of choosing doses."""

    def __init__(self, target: list[float], ground: list[int]):
        self.target, self.ground = target, ground
        self.tv: list[float] = []
        self.bits: list[float] = []
        self.mode: list[bool] = []

    def add(self, system: System) -> None:
        p = normalise(log_weights(system))
        self.tv.append(total_variation(p, self.target))
        self.bits.append(bits_lost(p, self.target, self.ground))
        self.mode.append(mode_in(p, self.ground))

    def lists(self) -> dict:
        return {"tv": self.tv, "bits_lost": self.bits, "mode_in_ground_states": self.mode}


def sweep_report(sigmas: list[float], tallies: list[Tally]) -> dict:
    out: dict = {"sigma": list(sigmas)}
    for name, key in (("tv", "tv"), ("bits_lost", "bits")):
        out[f"median_{name}"] = [quantile(getattr(t, key), 50) for t in tallies]
        out[f"p95_{name}"] = [quantile(getattr(t, key), 95) for t in tallies]
    out["mode_share"] = [sum(t.mode) / len(t.mode) for t in tallies]
    for name, measure, (median, p95) in (("sampling_tolerance", "tv", SAMPLING_LIMITS), ("search_tolerance", "bits_lost", SEARCH_LIMITS)):
        out[name] = largest_passing(sigmas, [a <= median and b <= p95 for a, b in zip(out[f"median_{measure}"], out[f"p95_{measure}"])])
    return out


def perturbed(case: dict) -> dict:
    """Fidelity over draws for the three kinds of dosing, and the uncalibrated sweep."""
    setting = case["perturbation"]
    logs = target_logs(case)
    target, ground = normalise(logs), ground_states(logs)
    nominal = nominal_doses(case)
    size = (len(case["edges"]), case["n"])
    rng, measuring = random.Random(setting["seed"]), random.Random(setting["seed"] + 1_000_000)
    plain, known = Tally(target, ground), Tally(target, ground)
    believed = {m: Tally(target, ground) for m in setting["calibration_error_kcal"]}
    sweep = [Tally(target, ground) for _ in setting["sigma_grid"]]
    missed: list[int] = []
    missed_believed: dict[float, list[int]] = {m: [] for m in believed}
    for _ in range(setting["draws"]):
        dosing = scaled(dosing_normals(rng, *size), setting["dose_sigma"])
        normals, errors = binding_normals(rng, *size), binding_normals(measuring, *size)
        binding = scaled(normals, setting["energy_sigma_kcal"] / RT)
        dosed = product(nominal, dosing)
        plain.add(build(case, dosed, binding))
        doses, out_of_reach = calibrate(case, binding)
        missed.append(out_of_reach)
        known.add(build(case, product(doses, dosing), binding))
        for m, tally in believed.items():
            doses, out_of_reach = calibrate(case, product(binding, scaled(errors, m / RT)))
            missed_believed[m].append(out_of_reach)
            tally.add(build(case, product(doses, dosing), binding))
        for sigma, tally in zip(setting["sigma_grid"], sweep):
            tally.add(build(case, dosed, scaled(normals, sigma / RT)))
    return {
        "uncalibrated": plain.lists(), "calibrated": known.lists(),
        "calibrated_with_error": {str(m): {**tally.lists(), "couplings_out_of_reach": missed_believed[m]} for m, tally in believed.items()},
        "couplings_out_of_reach": missed,
        "tolerance": sweep_report(setting["sigma_grid"], sweep),
    }
