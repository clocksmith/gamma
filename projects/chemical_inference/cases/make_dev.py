#!/usr/bin/env python3
"""Development cases for Chemical Inference (PROTOCOL.md, Cases).

    python3 cases/make_dev.py            write cases/dev/*.json
    python3 cases/make_dev.py --check    fail if the written cases are out of date

Development cases are open to every seat. Holdout cases are written by seat 6B
and do not come from this file. Standard library only; the only random source is
random.Random(seed).random(), which is stable across Python versions.
"""
from __future__ import annotations

import json
import math
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KINETICS = {"k_off": 1.0, "k_h": 1.0, "k_close": 10.0, "k_flip": 1.0}
PETERSEN_FIELD_SEED = 16
CUBE_FIELD_SEED = 18
CROSSTALK = 0.001
SIGMA_GRID = [0.01, 0.02, 0.05, 0.1, 0.15, 0.2, 0.25, 0.3, 0.35, 0.4]


def standard(draws: int, seed: int) -> dict:
    """The development perturbation. 0.25 kcal/mol is an assumed spread; it decides nothing."""
    return {"dose_sigma": 0.02, "energy_sigma_kcal": 0.25, "draws": draws, "seed": seed,
            "calibration_error_kcal": [0.05, 0.1], "sigma_grid": SIGMA_GRID}


def k33() -> list[tuple[int, int]]:
    return [(i, j) for i in range(3) for j in range(3, 6)]


def petersen() -> list[tuple[int, int]]:
    outer = [(i, (i + 1) % 5) for i in range(5)]
    spokes = [(i, i + 5) for i in range(5)]
    inner = [(5 + i, 5 + (i + 2) % 5) for i in range(5)]
    return [tuple(sorted(edge)) for edge in outer + spokes + inner]


def cube(dimension: int) -> list[tuple[int, int]]:
    return [(v, v | 1 << bit) for v in range(1 << dimension) for bit in range(dimension) if not v & 1 << bit]


def couplings(edges: list[tuple[int, int]], seed: int, low: float, high: float) -> list[list]:
    """Random sign, magnitude uniform in [low, high], rounded to three decimals."""
    rng = random.Random(seed)
    out = []
    for i, j in edges:
        magnitude = round(low + (high - low) * rng.random(), 3)
        sign = 1 if rng.random() < 0.5 else -1
        out.append([i, j, sign * magnitude])
    return out


def fields(n: int, seed: int, scale: float) -> list[float]:
    rng = random.Random(seed)
    return [round(scale * (2 * rng.random() - 1), 3) for _ in range(n)]


def nonzero_fields(n: int, seed: int, low: float = 0.05, high: float = 0.2) -> list[float]:
    """A field on every unit: random sign, magnitude uniform in [low, high]."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        magnitude = round(low + (high - low) * rng.random(), 3)
        out.append(magnitude if rng.random() < 0.5 else -magnitude)
    return out


def ceiling(k2: float, crosstalk: float, edge_count: int) -> float:
    """Largest coupling the compiler can reach: 1/2 ln(1 + K2 / (2 + c)^2), c = crosstalk * 4 |E|."""
    return 0.5 * math.log(1 + k2 / (2 + crosstalk * 4 * edge_count) ** 2)


def log_weights(case: dict) -> list[float]:
    """Log weight of every state under the target; bit i of the index is set when s_i = +1."""
    n = case["n"]
    out = []
    for index in range(1 << n):
        s = [1 if index >> i & 1 else -1 for i in range(n)]
        out.append(sum(c * s[i] * s[j] for i, j, c in case["edges"]) + sum(h * v for h, v in zip(case["fields"], s)))
    return out


def summary(case: dict) -> dict:
    """Ground states (ties within 1e-9), gap to the next level, and bits lost by the uniform blank."""
    weights = log_weights(case)
    top = max(weights)
    ground = [k for k, w in enumerate(weights) if w > top - 1e-9]
    rest = [w for w in weights if w <= top - 1e-9]
    log_z = top + math.log(sum(math.exp(w - top) for w in weights))
    p_ground = len(ground) * math.exp(top - log_z)
    return {"ground_states": ground, "gap": top - max(rest), "p_ground": p_ground,
            "blank_bits_lost": -math.log2(len(ground) / len(weights) / p_ground)}


def ising(case_id: str, n: int, edges: list[list], h: list[float], k2: float, crosstalk: float, perturbation: dict | None, stochastic: dict | None) -> dict:
    limit = ceiling(k2, crosstalk, len(edges))
    if any(abs(j) > limit for _, _, j in edges):
        raise ValueError(f"{case_id}: a coupling exceeds the ceiling {limit:.3f} for K2 = {k2}")
    return {"schema": "gamma.chemical_inference.case/v2", "id": case_id, "n": n, "edges": edges, "fields": h, "K2": k2, "crosstalk": crosstalk,
            "kinetics": KINETICS, "perturbation": perturbation, "stochastic": stochastic}


def readout(case_id: str, instance: dict, operator: str, settings: dict) -> dict:
    return {"schema": "gamma.chemical_inference.readout-case/v1", "id": case_id, "ising": instance, "operator": operator, operator: settings,
            "passes": {"digestions": 1, "rechallenges": 1}, "replicas": 1e12, "reads": [1e6, 1e9], "miss_probability": 1e-3}


def funnel(case_id: str, operator: str, sites: int, classes: list[dict], settings: dict, digestions: int = 1, rechallenges: int = 1) -> dict:
    return {"schema": "gamma.chemical_inference.funnel-case/v1", "id": case_id, "operator": operator, "sites": sites, "classes": classes,
            operator: settings, "passes": {"digestions": digestions, "rechallenges": rechallenges}, "molecules": 1000000, "seed": 128}


def klass(name: str, matched: int, mismatched: int, open_sites: int, prior: float) -> dict:
    return {"name": name, "matched": matched, "mismatched": mismatched, "open": open_sites, "prior": prior}


def build() -> dict[str, dict]:
    closure = {"seal_exposure": 1.7, "discrimination": 10000, "open_discrimination": None, "circle_recovery": 1.0, "linear_leak": 1e-6}
    leaky = dict(closure, linear_leak=1e-3)
    soft = {"seal_exposure": 1.2, "discrimination": 5, "open_discrimination": 40, "circle_recovery": 0.9, "linear_leak": 0.05}
    eight = [klass("target", 8, 0, 0, 1e-6), klass("one-mismatch", 7, 1, 0, 0.5), klass("one-open", 7, 0, 1, 0.499999)]
    frustrated = ising("readout-k33-frustrated", 6, couplings(k33(), 13, 0.5, 1.2), fields(6, 14, 0.2), 100.0, 0.0, None, None)
    ferromagnet = ising("readout-k33-ferromagnet", 6, [[i, j, 0.9] for i, j in k33()], nonzero_fields(6, 21), 100.0, 0.0, None, None)
    cases = [
        ising("dev-edge", 2, [[0, 1, 0.8]], [0.3, -0.2], 100.0, 0.0, None, {"samples": 20000, "seed": 1}),
        ising("dev-triangle-frustrated", 3, [[0, 1, -0.5], [1, 2, -0.5], [0, 2, -0.5]], [0.0, 0.0, 0.0], 100.0, 0.0, None, {"samples": 20000, "seed": 2}),
        ising("dev-k33", 6, couplings(k33(), 11, 0.2, 0.6), fields(6, 12, 0.2), 100.0, 0.0, None, {"samples": 20000, "seed": 3}),
        # Too small to be gated: the blank loses under 7 bits. Kept as the weakest development case.
        ising("dev-k33-noise", 6, couplings(k33(), 13, 0.5, 1.2), fields(6, 14, 0.2), 100.0, CROSSTALK, standard(2000, 4), None),
        # Shaped like gated holdout cases: a field on every unit, one ground state, a blank that loses 7 bits or more.
        ising("dev-petersen-noise", 10, couplings(petersen(), 15, 0.5, 1.2), nonzero_fields(10, PETERSEN_FIELD_SEED), 100.0, CROSSTALK, standard(2000, 5), None),
        ising("dev-cube4-noise", 16, couplings(cube(4), 17, 0.5, 1.2), nonzero_fields(16, CUBE_FIELD_SEED), 100.0, CROSSTALK, standard(500, 6), None),
        funnel("dev-closure-8", "closure", 8, eight, closure),
        funnel("dev-closure-8-leaky-two-digestions", "closure", 8, eight, leaky, digestions=2),
        funnel("dev-closure-8-rechallenged", "closure", 8, eight, leaky, rechallenges=2),
        funnel("dev-closure-soft", "closure", 6, [klass("target", 6, 0, 0, 0.01), klass("one-mismatch", 5, 1, 0, 0.5), klass("mismatch-and-open", 4, 1, 1, 0.49)], soft),
        funnel("dev-closure-frustrated-target", "closure", 8, [klass("target", 6, 0, 2, 1e-3), klass("three-open", 5, 0, 3, 0.5), klass("mismatch-two-open", 5, 1, 2, 0.499)], leaky),
        funnel("dev-depletion-frustrated-target", "depletion", 32, [klass("target", 28, 0, 4, 1e-3), klass("five-exposed", 27, 0, 5, 0.3), klass("eight-exposed", 24, 0, 8, 0.699)], {"per_site_survival": 0.5, "base_recovery": 1.0}),
        funnel("dev-closure-8-wrong-route", "closure", 8, eight, dict(closure, closed_anyway=1e-5)),
        readout("dev-readout-k33-depletion", frustrated, "depletion", {"per_site_survival": 0.5, "base_recovery": 1.0}),
        readout("dev-readout-k33-closure", frustrated, "closure", closure),
        readout("dev-readout-ferromagnet-closure", ferromagnet, "closure", closure),
    ]
    return {case["id"]: case for case in cases}


def main(argv: list[str]) -> int:
    outputs = {HERE / "dev" / f"{case_id}.json": json.dumps(case, indent=1) + "\n" for case_id, case in build().items()}
    if "--check" in argv:
        stale = [path.name for path, text in outputs.items() if not path.exists() or path.read_text() != text]
        extra = [path.name for path in (HERE / "dev").glob("*.json") if path not in outputs]
        if stale or extra:
            print("out of date: " + ", ".join(stale + extra))
            return 1
        print(f"{len(outputs)} development cases are current")
        return 0
    (HERE / "dev").mkdir(exist_ok=True)
    for path, text in outputs.items():
        path.write_text(text)
    print(f"wrote {len(outputs)} cases to cases/dev/")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
