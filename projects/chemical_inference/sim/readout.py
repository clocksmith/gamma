"""Readout of a Model A instance through a selection operator (PROTOCOL.md, claim F5). Standard library only.

Each edge is one site. In the ideal quench a satisfied edge is matched and any other is open. In
the snapshot an edge is matched only if bridged at that instant. The pattern of matched sites
belongs to the molecule: it is fixed before the first challenge and every copy inherits it.
"""
from __future__ import annotations

import math

import model_a
import model_f


def matched_law(chances: list[float]) -> list[float]:
    """Law of the number of matched sites when site k is matched with probability chances[k], independently."""
    law = [1.0]
    for p in chances:
        law = [a * (1.0 - p) + b * p for a, b in zip(law + [0.0], [0.0] + law)]
    return law


def state_survival(case: dict, chance: list[list[float]]) -> list[float]:
    """Survival of a molecule in each spin state. chance[e][pair] is the probability that edge e is matched."""
    edges, n = case["ising"]["edges"], case["ising"]["n"]
    size = len(edges)
    by_count = [model_f.survival(case, {"matched": m, "mismatched": 0, "open": size - m}) for m in range(size + 1)]
    return [math.sumprod(matched_law([row[2 * (s >> i & 1) + (s >> j & 1)] for (i, j, _), row in zip(edges, chance)]), by_count) for s in range(1 << n)]


def report(case: dict, p: list[float], ground: list[int], survival: list[float]) -> dict:
    need = -math.log(case["miss_probability"])
    p_ground = math.fsum(p[s] for s in ground)
    kept = math.fsum(p[s] * survival[s] for s in ground)
    everything = math.fsum(a * b for a, b in zip(p, survival))
    share = kept / everything if everything > 0.0 else None
    survivors = case["replicas"] * kept
    return {
        "p_ground": p_ground, "ground_survival": kept / p_ground, "ground_share_after": share, "expected_ground_survivors": survivors,
        "reads": [{"reads": reads, "expected_ground_reads": reads * share if share is not None else 0.0,
                   "found": share is not None and survivors >= need and reads * share >= need} for reads in case["reads"]],
    }


def run(case: dict) -> dict:
    model_f.check(case)
    system = model_a.compile_case(case["ising"])
    p = model_a.normalise(model_a.log_weights(system))
    ground = model_a.ground_states(model_a.target_logs(case["ising"]))
    pairs = [(a, b) for a in (0, 1) for b in (0, 1)]
    bridged = [[e.bridge[2 * a + b] / e.z(a, b) for a, b in pairs] for e in system.edges]
    satisfied = [[1.0 if (coupling > 0) == (a == b) and coupling != 0.0 else 0.0 for a, b in pairs] for _, _, coupling in case["ising"]["edges"]]
    return {name: report(case, p, ground, state_survival(case, chance)) for name, chance in (("snapshot", bridged), ("ideal_quench", satisfied))}
