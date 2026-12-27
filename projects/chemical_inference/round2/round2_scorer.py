"""Score matched distribution fidelity and Gate B arithmetic.

A distribution must specify every output bin, including zero-mass bins. An
axis compares the same RAM deliverable on both platforms using one unit and
one predeclared direction. Evidence eligibility records supplied provenance
and blockers. It does not independently establish the quality of measurements.
"""
from collections.abc import Mapping
import math

from projects.chemical_inference.full_ledger import scorer as verified

AXES = ("usd", "wall_plug_j", "scalability", "throughput", "latency", "quality")
EVIDENCE_STATUSES = {"modeled", "assumed", "extrapolated", "unverified", "measured", "reported", "exact"}
QUALIFIED_STATUSES = {"measured", "reported", "exact"}
EXPECTED_DIRECTION = {
    "usd": "lower",
    "wall_plug_j": "lower",
    "throughput": "higher",
    "latency": "lower",
}


def _number(value, label, *, strictly_positive=False):
    if type(value) not in (float, int):
        raise ValueError(f"{label} must be numeric")
    try:
        number = float(value)
    except OverflowError:
        raise ValueError(f"{label} must be finite") from None
    if not math.isfinite(number) or number < 0 or (strictly_positive and number == 0):
        raise ValueError(f"{label} must be finite and {'positive' if strictly_positive else 'nonnegative'}")
    return number


def _label(value, name):
    if not isinstance(value, str) or not value or value != value.strip():
        raise ValueError(f"{name} must be a nonempty canonical string")
    return value


def _distribution(mapping, label):
    if not isinstance(mapping, Mapping) or not mapping:
        raise ValueError(f"{label} must be a nonempty bin-to-probability mapping")
    distribution = {
        _label(key, f"{label} bin"): _number(value, f"{label}.{key}")
        for key, value in mapping.items()
    }
    if any(value > 1 for value in distribution.values()):
        raise ValueError(f"{label} bins must be probabilities")
    if not math.isclose(math.fsum(distribution.values()), 1, rel_tol=0, abs_tol=1e-12):
        raise ValueError(f"{label} must sum to one")
    return distribution


def score_fidelity(reference, observed, *, max_tv, max_kl_nats):
    """Return TV and KL(reference || observed) for one matched distribution."""
    maximum_tv = _number(max_tv, "max_tv")
    maximum_kl = _number(max_kl_nats, "max_kl_nats")
    if maximum_tv > 1:
        raise ValueError("max_tv may not exceed one")
    target = _distribution(reference, "reference")
    actual = _distribution(observed, "observed")
    if target.keys() != actual.keys():
        raise ValueError("reference and observed must cover exactly the same bins")

    tv = math.fsum(abs(p - actual[bin_id]) for bin_id, p in target.items()) / 2
    missing_support = sorted(bin_id for bin_id, p in target.items() if p > 0 and actual[bin_id] == 0)
    kl = None if missing_support else max(0.0, math.fsum(
        p * (math.log(p) - math.log(actual[bin_id]))
        for bin_id, p in target.items() if p > 0
    ))
    return {
        "total_variation": tv,
        "kl_reference_to_observed_nats": kl,
        "missing_reference_support": missing_support,
        "max_tv": maximum_tv,
        "max_kl_nats": maximum_kl,
        "meets_fidelity_arithmetic": tv <= maximum_tv and kl is not None and kl <= maximum_kl,
    }


def score_readout(read_cost_usd, read_budget_usd_per_deliverable, delivered_equivalents):
    """Price one paid read against a budget for the same validated deliverable."""
    cost = _number(read_cost_usd, "read_cost_usd")
    budget = _number(read_budget_usd_per_deliverable, "read_budget_usd_per_deliverable",
                     strictly_positive=True)
    equivalents = _number(delivered_equivalents, "delivered_equivalents")
    required = cost / budget
    per_deliverable = cost / equivalents if equivalents else None
    if not math.isfinite(required) or (per_deliverable is not None and not math.isfinite(per_deliverable)):
        raise ValueError("readout result is out of range")
    return {
        "read_cost_usd": cost,
        "read_budget_usd_per_deliverable": budget,
        "delivered_equivalents": equivalents,
        "required_deliverable_equivalents_per_read": required,
        "minimum_whole_deliverables_per_read": math.ceil(required),
        "usd_per_deliverable": per_deliverable,
        "meets_read_budget_arithmetic": per_deliverable is not None and per_deliverable <= budget,
    }


def _qualified_evidence(evidence):
    if evidence is None:
        return False
    if not isinstance(evidence, Mapping) or set(evidence) != {"status", "source", "unverified_inputs"}:
        raise ValueError("evidence requires status, source and unverified_inputs")
    status = evidence["status"]
    if not isinstance(status, str) or status not in EVIDENCE_STATUSES:
        raise ValueError("invalid evidence status")
    missing = evidence["unverified_inputs"]
    if not isinstance(missing, list):
        raise ValueError("unverified_inputs must be a list")
    for item in missing:
        _label(item, "unverified input")
    _label(evidence["source"], "evidence source")
    return status in QUALIFIED_STATUSES and not missing


def _compare_axis(axis, values, deliverable_id):
    fields = {"deliverable_id", "definition", "unit", "direction", "chemical", "gpu"}
    if not isinstance(values, Mapping) or set(values) != fields:
        raise ValueError(f"{axis} comparison requires {sorted(fields)}")
    if values["deliverable_id"] != deliverable_id:
        raise ValueError(f"{axis} must use the matched deliverable")
    _label(values["definition"], f"{axis} definition")
    unit = _label(values["unit"], f"{axis} unit")
    if axis in verified.UNITS and unit != axis:
        raise ValueError(f"{axis} must be expressed in its canonical unit")
    direction = values["direction"]
    if direction not in ("lower", "higher") or EXPECTED_DIRECTION.get(axis, direction) != direction:
        raise ValueError(f"{axis} has an invalid direction")
    chemical = _number(values["chemical"], f"{axis} chemical", strictly_positive=True)
    gpu = _number(values["gpu"], f"{axis} gpu", strictly_positive=True)
    advantage = gpu / chemical if direction == "lower" else chemical / gpu
    if not math.isfinite(advantage):
        raise ValueError(f"{axis} advantage is out of range")
    return advantage


def score_gate_b(deliverable_id, *, ledger=None, axes=None, evidence=None):
    """Reuse full-ledger exact-set scoring and screen any declared matched axis.

    For a histogram or other delivery mode, use explicit matched comparisons
    in axes. Every axis's definition must name the shared end-to-end boundary
    and matching condition. Evidence entries apply to both comparator arms.
    """
    _label(deliverable_id, "deliverable_id")
    additional = {} if axes is None else axes
    sources = {} if evidence is None else evidence
    if not isinstance(additional, Mapping) or set(additional) - set(AXES):
        raise ValueError("axes must use registered comparison names")
    if not isinstance(sources, Mapping):
        raise ValueError("evidence must be an axis-to-source mapping")

    if ledger is None:
        ratios = {}
    else:
        base = verified.score_comparison(ledger)
        if base["contract"]["instance_id"] != deliverable_id:
            raise ValueError("ledger must use the matched deliverable")
        ratios = base["gpu_over_chemical"]
    if set(ratios) & set(additional):
        raise ValueError("cannot override an axis scored by the canonical ledger")
    ratios.update({axis: _compare_axis(axis, values, deliverable_id)
                   for axis, values in additional.items()})
    if not ratios or set(sources) - ratios.keys():
        raise ValueError("declare at least one comparison and evidence only for compared axes")

    qualified = {axis for axis in ratios if _qualified_evidence(sources.get(axis))}
    monetary_energy = verified.evaluate_gate({axis: ratios.get(axis) for axis in verified.UNITS})
    passing = [axis for axis in AXES if ratios.get(axis) is not None and ratios[axis] >= verified.GATE]
    return {
        "deliverable_id": deliverable_id,
        "advantage": ratios,
        "passing_units": passing,
        "meets_10x_any_unit": bool(passing),
        "meets_10x_dual_unit": monetary_energy["meets_10x_dual_unit"],
        "evidence_qualified_axes": [axis for axis in AXES if axis in qualified],
        "evidence_qualified_passing_axes": [axis for axis in passing if axis in qualified],
    }
