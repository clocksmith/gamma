"""Model F, the selection funnel, molecule by molecule (PROTOCOL.md, Model F). Standard library only.

The simulation follows each molecule through every challenge: sites seal or not, then each
digestion keeps or destroys the molecule. The closed forms below are written from the
protocol's definitions, separately from ledger/funnel.py, and the tests compare the two.
"""
from __future__ import annotations

import math
import random

import stats

KINDS = ("matched", "mismatched", "open")


def seal_probabilities(closure: dict) -> dict[str, float]:
    """q = 1 - exp(-a / D) for each kind of site. A null open discrimination means an open site never seals."""
    exposure, open_d = closure["seal_exposure"], closure.get("open_discrimination")
    return {"matched": -math.expm1(-exposure), "mismatched": -math.expm1(-exposure / closure["discrimination"]),
            "open": 0.0 if open_d is None else -math.expm1(-exposure / open_d)}


def survival(case: dict, sites: dict) -> float:
    """Exact survival of one class through all passes."""
    digestions, challenges = case["passes"]["digestions"], case["passes"]["rechallenges"]
    if case["operator"] == "closure":
        setting, q = case["closure"], seal_probabilities(case["closure"])
        anyway = setting.get("closed_anyway", 0.0)
        closed = anyway + (1.0 - anyway) * math.prod(q[kind] ** sites[kind] for kind in KINDS)
        once = closed * setting["circle_recovery"] ** digestions + (1.0 - closed) * setting["linear_leak"] ** digestions
    else:
        setting = case["depletion"]
        once = setting["base_recovery"] * setting["per_site_survival"] ** (sites["mismatched"] + sites["open"])
    return once ** challenges


def simulate(case: dict, sites: dict, rng: random.Random) -> int:
    """Number of survivors among `molecules` molecules of one class."""
    uniform, molecules = rng.random, case["molecules"]
    digestions, challenges = range(case["passes"]["digestions"]), range(case["passes"]["rechallenges"])
    survivors = 0
    if case["operator"] == "closure":
        q = seal_probabilities(case["closure"])
        seals = [q[kind] for kind in KINDS for _ in range(sites[kind])]
        circle, linear, anyway = case["closure"]["circle_recovery"], case["closure"]["linear_leak"], case["closure"].get("closed_anyway", 0.0)
        for _ in range(molecules):
            for _ in challenges:  # every challenge starts from a fresh, unsealed copy
                keep = circle
                if not anyway or uniform() >= anyway:  # not closed by the route that ignores the sites
                    for p in seals:
                        if uniform() >= p:  # one unsealed site leaves the molecule linear
                            keep = linear
                            break
                for _ in digestions:
                    if uniform() >= keep:
                        break
                else:
                    continue
                break
            else:
                survivors += 1
        return survivors
    base = case["depletion"]["base_recovery"]
    escapes = [case["depletion"]["per_site_survival"]] * (sites["mismatched"] + sites["open"])
    for _ in range(molecules):
        for _ in challenges:
            if uniform() >= base:
                break
            for p in escapes:
                if uniform() >= p:  # one capture is enough to lose the molecule
                    break
            else:
                continue
            break
        else:
            survivors += 1
    return survivors


def odds_enrichment(survivals: list[float], priors: list[float], target: int) -> float | None:
    """Posterior odds of the target over prior odds. None when no decoy survives."""
    decoys = [(w, s) for k, (w, s) in enumerate(zip(priors, survivals)) if k != target]
    mean = math.fsum(w * s for w, s in decoys) / math.fsum(w for w, _ in decoys)
    return survivals[target] / mean if mean > 0.0 else None


def check(case: dict) -> None:
    if case["operator"] not in ("closure", "depletion"):
        raise ValueError(f"unknown operator {case['operator']}")
    if case["operator"] == "depletion" and case["passes"]["digestions"] != 1:
        raise ValueError("depletion is defined for one digestion per challenge")
    if min(case["passes"].values()) < 1:
        raise ValueError("passes start at 1")
    if case["operator"] == "closure":
        setting = case["closure"]
        if not 0.0 <= setting["linear_leak"] <= setting["circle_recovery"] <= 1.0:
            raise ValueError("need 0 <= linear_leak <= circle_recovery <= 1")
        if setting["discrimination"] < 1.0 or (setting.get("open_discrimination") or 1.0) < 1.0:
            raise ValueError("a discrimination is at least 1")


def check_classes(case: dict) -> None:
    for sites in case["classes"]:
        if sum(sites[kind] for kind in KINDS) != case["sites"]:
            raise ValueError(f"class {sites['name']} does not have {case['sites']} sites")


def run(case: dict) -> dict:
    check(case)
    check_classes(case)
    molecules, rows = case["molecules"], []
    for number, sites in enumerate(case["classes"]):
        exact = survival(case, sites)
        survivors = simulate(case, sites, random.Random(case["seed"] + 1_000_003 * number))
        rows.append({
            "name": sites["name"], "survival_exact": exact, "survivors": survivors, "molecules": molecules,
            "binomial_tail": stats.binomial_tail(survivors, molecules, exact),
        })
    target = next((k for k, sites in enumerate(case["classes"]) if sites["name"] == "target"), None)
    out: dict = {"classes": rows}
    if target is not None and len(rows) > 1:
        priors = [sites["prior"] for sites in case["classes"]]
        out["odds_enrichment"] = odds_enrichment([row["survival_exact"] for row in rows], priors, target)
    return out
