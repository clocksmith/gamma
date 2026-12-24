"""Closed-form readout funnel for Chemical Inference (PROTOCOL.md, Model F).

Pure standard library. These are the reference formulas the ledger uses. 6A's
stochastic simulator and 6B's independent oracle must agree with them on the
frozen cases, or one of the three is wrong.

A molecule (one replica) has N sites. After relaxation each site is one of:
  matched     the intended partner is bound
  mismatched  a wrong partner is bound
  open        nothing is bound (an unsatisfied constraint)

Two selection operators are modelled.

Per-site depletion: every exposed (mismatched or open) site is captured or
cut independently, so a molecule with u exposed sites survives with
probability base_recovery * per_site_survival ** u.

Closure: every site must be sealed for the molecule to become a closed
circle. Closed circles survive digestion with probability circle_recovery,
everything else with probability linear_leak. A molecule may also close by a
route that ignores its sites, with probability closed_anyway.
"""
from __future__ import annotations

import math
import random
from dataclasses import dataclass

AVOGADRO = 6.02214076e23


def replicas(concentration_molar: float, volume_litre: float) -> float:
    """Number of scaffold molecules, each one an independent replica."""
    return concentration_molar * volume_litre * AVOGADRO


# ---------------------------------------------------------------- depletion

def depletion_survival(exposed_sites: int, per_site_survival: float, base_recovery: float = 1.0) -> float:
    if not 0.0 < per_site_survival <= 1.0:
        raise ValueError("per_site_survival must be in (0, 1]")
    return base_recovery * per_site_survival ** exposed_sites


def depletion_adjacent_enrichment(per_site_survival: float) -> float:
    """Survival ratio between u and u + 1 exposed sites."""
    return 1.0 / per_site_survival


def depletion_yield_at_enrichment(adjacent_enrichment: float, target_exposed_sites: int) -> float:
    """Target yield when its own exposed sites are hit too: E ** -u_min."""
    return adjacent_enrichment ** (-target_exposed_sites)


def depletion_enrichment_cap(target_exposed_sites: int, yield_floor: float) -> float:
    """Largest adjacent enrichment that keeps target yield at or above yield_floor."""
    if target_exposed_sites == 0:
        return math.inf
    return math.exp(-math.log(yield_floor) / target_exposed_sites)


# ------------------------------------------------------------------ closure

@dataclass(frozen=True)
class Closure:
    """Sealing and digestion parameters for one pass.

    seal_exposure is occupancy * sealing rate * time for a matched site (dimensionless).
    discrimination is (occupancy * rate) of a matched site over a mismatched site.
    open_discrimination is the same ratio for a site with no partner bound.
    """
    seal_exposure: float
    discrimination: float
    open_discrimination: float = math.inf
    circle_recovery: float = 1.0
    linear_leak: float = 0.0
    closed_anyway: float = 0.0

    def __post_init__(self) -> None:
        if self.discrimination < 1.0 or self.open_discrimination < 1.0:
            raise ValueError("a discrimination below 1 would favour the wrong site")
        if not 0.0 <= self.linear_leak <= self.circle_recovery <= 1.0:
            raise ValueError("need 0 <= linear_leak <= circle_recovery <= 1")
        if not 0.0 <= self.closed_anyway <= 1.0:
            raise ValueError("closed_anyway is a probability")

    def q_match(self) -> float:
        return -math.expm1(-self.seal_exposure)

    def q_mismatch(self) -> float:
        return -math.expm1(-self.seal_exposure / self.discrimination)

    def q_open(self) -> float:
        if math.isinf(self.open_discrimination):
            return 0.0
        return -math.expm1(-self.seal_exposure / self.open_discrimination)

    def closed_probability(self, matched: int, mismatched: int = 0, open_sites: int = 0) -> float:
        by_sites = self.q_match() ** matched * self.q_mismatch() ** mismatched * self.q_open() ** open_sites
        return self.closed_anyway + (1.0 - self.closed_anyway) * by_sites

    def survival(self, matched: int, mismatched: int = 0, open_sites: int = 0, digest_passes: int = 1) -> float:
        """Survival after one sealing step and digest_passes digestions.

        Repeating only the digestion squares the leak of unclosed molecules. It does
        nothing to a decoy that was sealed by mistake: that circle is covalent.
        """
        closed = self.closed_probability(matched, mismatched, open_sites)
        return self.circle_recovery ** digest_passes * closed + self.linear_leak ** digest_passes * (1.0 - closed)


def exposure_for_yield(sites: int, target_yield: float, circle_recovery: float = 1.0, linear_leak: float = 0.0) -> float:
    """Seal exposure at which an all-matched target of `sites` sites has the given yield."""
    if not linear_leak < target_yield < circle_recovery:
        raise ValueError("target_yield must lie strictly between linear_leak and circle_recovery")
    closed = (target_yield - linear_leak) / (circle_recovery - linear_leak)
    q_match = closed ** (1.0 / sites)
    return -math.log1p(-q_match)


def odds_enrichment(target_survival: float, decoys: list[tuple[float, float]]) -> float:
    """Posterior odds over prior odds for the target.

    decoys is a list of (prior fraction, survival). Equals target survival over the
    prior-weighted mean decoy survival.
    """
    weight = sum(fraction for fraction, _ in decoys)
    if weight <= 0.0:
        raise ValueError("decoys must carry positive prior weight")
    mean_decoy = sum(fraction * survival for fraction, survival in decoys) / weight
    return math.inf if mean_decoy == 0.0 else target_survival / mean_decoy


# ------------------------------------------------------------ search budget

def resolvable_bits(replica_count: float, total_yield: float, total_enrichment: float, reads: float, miss_probability: float = 1e-3) -> dict[str, float]:
    """Largest b such that a target with prior 2**-b is still found.

    Two conditions, both with miss probability at most `miss_probability`:
      molecules  at least one target molecule survives:  N * 2**-b * Y >= L
      reads      at least one read is the target:        R * p_post   >= L
    with L = ln(1 / miss_probability). Silicon then checks the read candidates.
    """
    need = math.log(1.0 / miss_probability)
    molecule_bits = math.log2(replica_count * total_yield / need) if replica_count * total_yield > need else 0.0
    if reads <= need or total_enrichment <= 0.0:
        read_bits = 0.0
    elif math.isinf(total_enrichment):
        read_bits = math.inf
    else:
        read_bits = max(0.0, math.log2(total_enrichment * (reads - need) / need))
    return {"molecule_bits": molecule_bits, "read_bits": read_bits, "bits": min(molecule_bits, read_bits)}


def digital_seconds(bits: float, cost_per_candidate: float, rate_per_second: float) -> float:
    """Seconds for a digital system to evaluate 2**bits candidates one by one.

    This is the naive matched method (the same independent restarts). A stronger
    algorithm for the task is a better baseline and must be named beside it.
    """
    return 2.0 ** bits * cost_per_candidate / rate_per_second


# ------------------------------------------------------- stochastic check

def simulate_closure_survival(closure: Closure, matched: int, mismatched: int, open_sites: int, molecules: int, seed: int, digest_passes: int = 1) -> float:
    """Monte Carlo estimate of Closure.survival, molecule by molecule."""
    rng = random.Random(seed)
    q = [closure.q_match()] * matched + [closure.q_mismatch()] * mismatched + [closure.q_open()] * open_sites
    survived = 0
    for _ in range(molecules):
        closed = all(rng.random() < p for p in q)
        keep = closure.circle_recovery if closed else closure.linear_leak
        if all(rng.random() < keep for _ in range(digest_passes)):
            survived += 1
    return survived / molecules
