"""Independent CPU checks for the Triangle 6 Tracks 1 and 2 ledger.

This module does not import 6A's model. It checks pinned artifacts, reconstructs
paid-attempt accounting and tests sensitivity to assumptions about independent
draws, kinetics, disorder and concentration.
"""
from __future__ import annotations

from copy import deepcopy
from decimal import Decimal, localcontext
from hashlib import sha256
from itertools import product
from pathlib import Path
import argparse
import json
from projects.chemical_inference.full_ledger.scorer import evaluate_gate
import math
import re


SIZES = (80, 96, 128)
CATEGORIES = (64, 256)
LEAKAGE = (1e-6, 1e-5, 1e-4)
TERMS = ("C_fab_prep", "C_cal", "C_drive_anneal", "C_enrich", "C_readout", "C_sil_check")
UNITS = ("usd", "wall_plug_j")


def verify_file(path: Path, expected: str) -> bytes:
    """Return the exact SHA-pinned bytes. The caller can parse these directly."""
    if not re.fullmatch(r"[0-9a-f]{64}", expected):
        raise ValueError("expected a lowercase SHA-256 digest")
    data = path.read_bytes()
    actual = sha256(data).hexdigest()
    if actual != expected:
        raise ValueError(f"{path.name} SHA-256 mismatch: {actual} != {expected}")
    return data


def audited_accounting(payload: dict) -> dict:
    """Evaluate supplied ledgers independently using decimal accumulation."""
    target = set(payload["contract"]["target_ids"])
    if not target or len(target) != len(payload["contract"]["target_ids"]):
        raise ValueError("need a unique nonempty matched target set")
    result = {}
    with localcontext() as ctx:
        ctx.prec = 45
        for device in ("chemical", "gpu"):
            side = payload[device]
            output = side["ram_output_ids"]
            if len(output) != len(target) or set(output) != target:
                raise ValueError("RAM delivery does not match target set")
            reuse = Decimal(str(side["B_reuse"]))
            retry = Decimal(str(side["p_retry"]))
            paid_candidates = Decimal(str(side["M_cand"]))
            expected = len(target) * (1 - retry)
            if not (reuse >= 1 and 0 <= retry <= 1 and paid_candidates >= expected):
                raise ValueError("invalid paid-attempt accounting")
            by_unit = {}
            for unit in UNITS:
                amounts = [Decimal(str(side["costs"][term][unit])) for term in TERMS]
                if any(not value.is_finite() or value < 0 for value in amounts):
                    raise ValueError("invalid costs")
                total = amounts[0] / reuse + sum(amounts[1:])
                if total <= 0:
                    raise ValueError("expected a positive attempt cost")
                by_unit[unit] = total / expected if expected else None
            result[device] = by_unit
        ratios = {}
        for unit in UNITS:
            digital = result["gpu"][unit]
            chemical = result["chemical"][unit]
            ratios[unit] = None if digital is None else 0.0 if chemical is None else float(digital / chemical)
        return {
            "ratio": ratios,
            "chemical": {u: float(x) if x is not None else None for u, x in result["chemical"].items()},
            "gpu": {u: float(x) if x is not None else None for u, x in result["gpu"].items()},
            **evaluate_gate(ratios),
        }


def favorable_cost_ceiling(payload: dict) -> dict:
    """Chemistry advantage with free programming/calibration and perfect delivery."""
    favorable = deepcopy(payload)
    side = favorable["chemical"]
    side["p_retry"] = 0.0
    for stage in ("C_fab_prep", "C_cal"):
        side["costs"][stage] = dict.fromkeys(UNITS, 0.0)
    return audited_accounting(favorable)["ratio"]


def survivor_precision(prevalence: float, true_survival: float, false_survival: float) -> tuple[float, float]:
    """Bayes precision and total probability of reaching readout."""
    if any(not 0 <= x <= 1 for x in (prevalence, true_survival, false_survival)):
        raise ValueError("probabilities must be in [0, 1]")
    accepted = prevalence * true_survival
    total = accepted + (1 - prevalence) * false_survival
    return (accepted / total if total else 0.0), total


def hit_with_refresh(precision: float, reads: int, refresh: float = 1.0) -> float:
    """A stationary Markov draw repeats its parent or refreshes independently."""
    if not (0 <= precision <= 1 and 0 <= refresh <= 1 and reads >= 0):
        raise ValueError("invalid probability or read budget")
    if reads == 0 or precision == 1:
        return float(reads > 0)
    return -math.expm1(math.log1p(-precision) + (reads - 1) * math.log1p(-precision * refresh))


def supply_check(pool: int, routed_tasks: int, reads: int, survivor_fraction: float) -> dict:
    """Mean template capacity under an evenly allocated finite pool without copying."""
    if not (pool >= 0 and routed_tasks >= 1 and reads > 0 and 0 <= survivor_fraction <= 1):
        raise ValueError("invalid pool or allocation")
    demanded = routed_tasks * reads
    survivors = pool * survivor_fraction
    return {
        "demanded_reads": demanded, "expected_templates": survivors,
        "max_mean_independent_read_fraction": min(1.0, survivors / demanded),
        "starting_pool_needed_at_mean": demanded / survivor_fraction if survivor_fraction else None,
    }


def arrival_probability(seconds: float, mean_seconds: float, gates: int = 1) -> float:
    """Sequential equal-rate gates with fixed total mean, evaluated via Poisson tail."""
    if not (seconds >= 0 and mean_seconds > 0 and gates >= 1):
        raise ValueError("invalid kinetic scale")
    x = gates * seconds / mean_seconds
    if x == 0:
        return 0.0
    # Evaluate the lower incomplete gamma as a positive series when the
    # desired tail is small. Use the complement in the opposite region.
    if x < gates + 1:
        mass = math.exp(-x + gates * math.log(x) - math.lgamma(gates + 1))
        total = mass
        for k in range(gates + 1, gates + 10_000):
            mass *= x / k
            total += mass
            if mass <= math.ulp(total):
                break
        return min(1.0, total)
    head = math.fsum(math.exp(-x + k * math.log(x) - math.lgamma(k + 1))
                     for k in range(gates))
    return 1 - head


def concentration_ceiling(k: int, pool_molar: float, per_route_target_molar: float,
                          updates: int, association_m_inv_s: float, *,
                          species_per_site: int = 1) -> dict:
    """A shared pool caps individual species; a common logit offset cancels."""
    if not (k >= 2 and pool_molar > 0 and per_route_target_molar > 0 and updates >= 1
            and association_m_inv_s > 0 and species_per_site >= 1):
        raise ValueError("invalid concentration budget")
    per_species = pool_molar / (k * species_per_site)
    attainable = min(per_species, per_route_target_molar)
    return {
        "k": k, "species_per_site": species_per_site,
        "per_species_molar": per_species,
        "fraction_of_requested_rate": attainable / per_route_target_molar,
        "mean_serial_association_s": updates / (association_m_inv_s * attainable),
        "common_logit_offset_preserves_softmax": True,
    }


def centered_disorder_examples(k: int, sigma_kcal: float, rt_kcal: float = 0.616) -> dict:
    """An energy shift shared by all states leaves Gibbs probabilities invariant.

    For independent exchangeable offsets and initially uniform logits, symmetry
    fixes the expected mass per label at 1/K. The conditional single-lot masses
    can still move, as shown by the two worst sign patterns below.
    """
    if not (k >= 2 and sigma_kcal >= 0 and rt_kcal > 0):
        raise ValueError("invalid disorder settings")
    swing = 2 * sigma_kcal / rt_kcal
    return {
        "uniform": 1 / k,
        "shared_shift": 1 / k,
        "exchangeable_offset_mean": 1 / k,
        "target_favored": 1 / (1 + (k - 1) * math.exp(-swing)),
        "target_disfavored": math.exp(-swing) / (math.exp(-swing) + k - 1),
    }


def stress_grid() -> dict:
    binary = []
    for n, eps in product(SIZES, LEAKAGE):
        # Explicit proxy for the stress experiment. It is not an Ising witness.
        tau = 120 * 2 ** ((n - 64) / 12)
        capped = min(4 * tau, 900)
        ideal = 0.001 * 2 ** (-(n - 64) / 16)
        attenuation = math.exp(-n * (0.15 / 0.616) ** 2 / 2)
        pred = {}
        for gates in (1, 4, 16):
            prevalence = ideal * attenuation * arrival_probability(capped, tau, gates)
            precision, total = survivor_precision(prevalence, 0.70, eps)
            pred[str(gates)] = {
                "precision": precision, "survivor_fraction": total,
                "iid_hit": hit_with_refresh(precision, 32),
                "copied_10pct_refresh_hit": hit_with_refresh(precision, 32, 0.10),
                "copied_no_refresh_hit": hit_with_refresh(precision, 32, 0),
                "finite_pool": supply_check(1_000_000_000, 1_000_000, 32, total),
            }
        binary.append({"n": n, "leakage": eps, "tau_s": tau, "anneal_s": capped, "gates": pred})
    categorical = [
        concentration_ceiling(k, 1e-6, 20e-9, n, 1e6, species_per_site=multiplier)
        | {"n": n, "disorder": centered_disorder_examples(k, 0.15)}
        for n, k, multiplier in product(SIZES, CATEGORIES, (1, 4))
    ]
    return {"evidence": "CPU sensitivity; inputs are explicit scenarios", "binary": binary,
            "categorical": categorical}


def check_track_row(row: dict) -> dict:
    """Cross-check the declared funnel and chemical/GPU shape on one frozen row."""
    physics = row["physics"]
    payload = row["canonical_payload"]
    side = payload["chemical"]
    prevalence = physics["prefilter_pass_probability"]
    precision, survivor_fraction = survivor_precision(prevalence, 0.70, physics["leakage"])
    independent_hit = hit_with_refresh(precision, side["M_cand"])
    predicted_delivery = independent_hit * (1 - row["chemical"]["batch_retry"])
    checks = {
        "survivor_precision": (precision, physics["read_precision"]),
        "expected_delivery": (predicted_delivery, 1 - side["p_retry"]),
    }
    if "kernel" in row:
        n, k = row["n"], row["k"]
        ceiling = physics["concentration_ceiling_in_standard_units"]
        affinity = 10 * ceiling
        kernel = row["kernel"]
        dense = kernel["pair_model"] == "dense"
        terms = kernel["per_site_work"]["energy_adds"]
        degree = terms // k if dense else terms
        pair_channels = n * degree // 2 * (k**2 if dense else 1)
        checks |= {
            "pool_concentration": (physics["concentration_per_species"] * k, ceiling),
            "occupancy": (affinity / (1 + affinity), physics["equal_affinity_site_occupation"]),
            "productive_refresh": (
                arrival_probability(physics["anneal_seconds"], k / (0.1 * ceiling)),
                physics["productive_refresh_factor"],
            ),
            "pair_channels": (pair_channels, physics["pair_control_channels"]),
            "fp16_table_bytes_per_task": (2 * (n * k + pair_channels), kernel["FP16_table_bytes_per_task"]),
        }
    else:
        checks["kinetic_completion"] = (
            arrival_probability(physics["anneal_seconds"], physics["relaxation_seconds"]),
            physics["kinetic_completion"],
        )
    for field, (expected, reported) in checks.items():
        if not math.isclose(expected, reported, rel_tol=1e-10, abs_tol=3e-15):
            raise ValueError(f"N={row['n']} K={row['k']} {field}: {reported} != {expected}")
    return {"independent_hit": independent_hit, "survivor_fraction": survivor_fraction,
            "copied_10pct_refresh_hit": hit_with_refresh(precision, side["M_cand"], 0.1)}


def inspect_rows(data: dict) -> dict:
    """Reprice every independently parsed canonical payload in a model report."""
    rows = {}

    def visit(value: object, path: str) -> None:
        if isinstance(value, list):
            for index, nested in enumerate(value):
                visit(nested, f"{path}/{index}")
        elif isinstance(value, dict):
            if {"canonical_payload", "n", "k", "physics", "chemical"} <= value.keys():
                rows[f"{path}/canonical_payload"] = (
                    audited_accounting(value["canonical_payload"])
                    | {"funnel": check_track_row(value),
                       "free_programming_perfect_delivery_ceiling":
                           favorable_cost_ceiling(value["canonical_payload"])}
                )
                return
            if value.get("schema") == "c_verified/v1":
                rows[path] = audited_accounting(value)
                rows[path]["free_programming_perfect_delivery_ceiling"] = favorable_cost_ceiling(value)
                return
            for key, nested in value.items():
                visit(nested, f"{path}/{key}")

    visit(data, "")
    if not rows:
        raise ValueError("no c_verified/v1 rows found")
    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-sha", action="append", nargs=2, metavar=("PATH", "SHA256"), default=[])
    parser.add_argument("--reprice", action="append", nargs=2, metavar=("JSON_PATH", "SHA256"), default=[])
    args = parser.parse_args()
    result = {"assumption_stress": stress_grid(), "verified_sha256": {}, "replayed_inputs": {}}
    for filename, expected in args.check_sha:
        verify_file(Path(filename), expected)
        result["verified_sha256"][filename] = expected
    for filename, expected in args.reprice:
        data = verify_file(Path(filename), expected)
        result["replayed_inputs"][filename] = inspect_rows(json.loads(data))
        result["verified_sha256"][filename] = expected
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
