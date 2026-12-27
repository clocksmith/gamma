"""Score the cost of a matched, silicon-verified digital deliverable.

Schema c_verified/v1 takes one matched workload per JSON object:

  schema: "c_verified/v1"
  contract: {instance_id, verifier_id, output_encoding, target_ids}
  chemical, gpu: {B_reuse, M_cand, p_retry, ram_output_ids, costs}

The contract IDs name the frozen input, SiliconVerify and canonical encoding.
Both sides must declare exactly target_ids in RAM on success. An attempt that
does not deliver that entire set is a retry and earns zero credit. Each target
counts once per deliverable. M_cand is the mean number of decoded candidates
that go through SiliconVerify per paid attempt, including duplicates and
rejects. p_retry is the fraction of paid attempts that must be retried. Costs
are unconditional mean totals per paid attempt (including failed attempts),
except C_fab_prep, which is the total prep cost shared over B_reuse attempts.

Every costs mapping contains exactly the entries in COST_TERMS, each with
usd and wall_plug_j (the two Gate B axes automated here; see ../GOALS.md#gates
for the full Gate A / Gate B rules and other dimensions). C_readout and
C_sil_check are totals at the supplied M_cand. Include any fixed/setup,
transfer and final RAM delivery costs in the applicable term. For
GPU-inapplicable stages supply explicit zeros. No credit is given for raw
molecular populations, internal flips, or unverified output.

score_comparison evaluates modeled evidence only. score_replay derives M_cand
and p_retry from actual candidate and RAM transcripts and reruns a supplied
SiliconVerify(state_id, instance_id). Both return a JSON-compatible mapping.
"""
import argparse
import json
import math
from pathlib import Path


SCHEMA = "c_verified/v1"
GATE = 10.0
COST_TERMS = (
    "C_fab_prep",
    "C_cal",
    "C_drive_anneal",
    "C_enrich",
    "C_readout",
    "C_sil_check",
)
UNITS = ("usd", "wall_plug_j")
CONTRACT_FIELDS = ("instance_id", "verifier_id", "output_encoding", "target_ids")
SIDE_FIELDS = ("B_reuse", "M_cand", "p_retry", "ram_output_ids", "costs")
SIDES = ("chemical", "gpu")


def _fields(value, expected, path):
    if not isinstance(value, dict):
        raise ValueError(f"{path} must be an object")
    missing = set(expected) - value.keys()
    extra = value.keys() - set(expected)
    if missing or extra:
        raise ValueError(f"{path}: missing {sorted(missing)}, unexpected {sorted(extra)}")


def _number(value, path, low=0, high=math.inf):
    if type(value) not in (int, float):
        raise ValueError(f"{path} must be a number")
    try:
        result = float(value)
    except OverflowError:
        raise ValueError(f"{path} must be finite") from None
    if not math.isfinite(result) or not low <= result <= high:
        raise ValueError(f"{path} must be finite and in [{low}, {high}]")
    return result


def _label(value, path):
    if not isinstance(value, str) or not value or value.strip() != value:
        raise ValueError(f"{path} must be a nonempty canonical string")
    return value


def _ids(value, path, unique=True):
    if not isinstance(value, list):
        raise ValueError(f"{path} must be an array of canonical state IDs")
    ids = [_label(item, path) for item in value]
    if unique and len(set(ids)) != len(ids):
        raise ValueError(f"{path} contains duplicate state IDs")
    return ids


def _target(contract):
    _fields(contract, CONTRACT_FIELDS, "contract")
    for field in CONTRACT_FIELDS[:-1]:
        _label(contract[field], f"contract.{field}")
    target = set(_ids(contract["target_ids"], "contract.target_ids"))
    if not target:
        raise ValueError("contract.target_ids must contain at least one state")
    return target


def _score_side(row, target, side):
    _fields(row, SIDE_FIELDS, side)
    delivered = set(_ids(row["ram_output_ids"], f"{side}.ram_output_ids"))
    if delivered != target:
        raise ValueError(f"{side}.ram_output_ids must equal contract.target_ids")
    reuse = _number(row["B_reuse"], f"{side}.B_reuse", low=1)
    candidates = _number(row["M_cand"], f"{side}.M_cand")
    retry = _number(row["p_retry"], f"{side}.p_retry", high=1)
    expected = len(target) * (1 - retry)
    if candidates < expected and not math.isclose(candidates, expected, rel_tol=1e-12):
        raise ValueError(f"{side}.M_cand cannot be below expected delivered outputs")

    _fields(row["costs"], COST_TERMS, f"{side}.costs")
    totals = dict.fromkeys(UNITS, 0.0)
    for term in COST_TERMS:
        path = f"{side}.costs.{term}"
        costs = row["costs"][term]
        _fields(costs, UNITS, path)
        for unit in UNITS:
            amount = _number(costs[unit], f"{path}.{unit}")
            totals[unit] += amount / reuse if term == "C_fab_prep" else amount

    for unit, total in totals.items():
        if not math.isfinite(total) or total <= 0:
            raise ValueError(f"{side} must have positive finite total in {unit}")
    per_solution = {}
    for unit, total in totals.items():
        value = total / expected if expected else None
        if value is not None and (not math.isfinite(value) or value <= 0):
            raise ValueError(f"{side} cost per verified solution is out of range in {unit}")
        per_solution[unit] = value
    return {
        "B_reuse": reuse,
        "M_cand": candidates,
        "p_retry": retry,
        "unique_verified_per_success": len(target),
        "expected_verified_per_attempt": expected,
        "cost_per_attempt": totals,
        "C_verified": per_solution,
    }


def evaluate_gate(ratios):
    """Apply canonical Gate B arithmetic screen from GOALS.md#gates."""
    passing_units = [unit for unit in UNITS if ratios[unit] is not None and ratios[unit] >= GATE]
    return {
        "passing_units": passing_units,
        "meets_10x_any_unit": bool(passing_units),
        "meets_10x_dual_unit": len(passing_units) == len(UNITS),
    }


def score_comparison(payload):
    """Validate a modeled JSON row and compute GPU/chemical ratios in both units."""
    _fields(payload, ("schema", "contract", *SIDES), "input")
    if payload["schema"] != SCHEMA:
        raise ValueError(f"schema must be {SCHEMA!r}")
    target = _target(payload["contract"])
    scores = {side: _score_side(payload[side], target, side) for side in SIDES}
    ratios = {}
    for unit in UNITS:
        chemical = scores["chemical"]["C_verified"][unit]
        gpu = scores["gpu"]["C_verified"][unit]
        ratio = None if gpu is None else 0.0 if chemical is None else gpu / chemical
        if ratio is not None and not math.isfinite(ratio):
            raise ValueError(f"GPU/chemical advantage overflows in {unit}")
        ratios[unit] = ratio
    return {
        "schema": SCHEMA,
        "evidence": "modeled",
        "contract": {**payload["contract"], "target_ids": sorted(target)},
        **scores,
        "gpu_over_chemical": ratios,
        **evaluate_gate(ratios),
    }


def _replay_attempt(trial, target, checked, path):
    _fields(trial, ("candidates", "ram_outputs", "retry"), path)
    candidates = _ids(trial["candidates"], f"{path}.candidates", unique=False)
    ram = set(_ids(trial["ram_outputs"], f"{path}.ram_outputs"))
    retry = trial["retry"]
    if type(retry) is not bool:
        raise ValueError(f"{path}.retry must be a boolean")
    verified = {state for state in candidates if checked(state)}
    if retry and ram:
        raise ValueError(f"{path} publishes RAM outputs on retry")
    if not retry and (ram != target or not ram <= verified):
        raise ValueError(f"{path} did not deliver the exact silicon-verified target to RAM")
    return len(candidates), int(retry)


def score_replay(payload, silicon_verify):
    """Score candidate/RAM transcripts, deriving yield from a shared verifier.

    Side fields are B_reuse, costs and attempts. Each attempt supplies
    candidates (including rejects and duplicates), ram_outputs and retry.
    Targets are validated by silicon_verify even when every attempt retries.
    Supplied costs use the same boundaries as score_comparison.
    """
    _fields(payload, ("schema", "contract", *SIDES), "input")
    if payload["schema"] != SCHEMA:
        raise ValueError(f"schema must be {SCHEMA!r}")
    contract = payload["contract"]
    target = _target(contract)

    def checked(state):
        result = silicon_verify(state, contract["instance_id"])
        if type(result) not in (bool, int) or result not in (0, 1):
            raise ValueError("SiliconVerify must return bool or 0/1")
        return bool(result)

    if not all(checked(state) for state in sorted(target)):
        raise ValueError("contract.target_ids contains a state rejected by SiliconVerify")
    row = {"schema": SCHEMA, "contract": contract}
    for side in SIDES:
        raw = payload[side]
        _fields(raw, ("B_reuse", "costs", "attempts"), side)
        attempts = raw["attempts"]
        if not isinstance(attempts, list) or not attempts:
            raise ValueError(f"{side}.attempts must be a nonempty array")
        candidates = retries = 0
        for index, trial in enumerate(attempts):
            count, retry = _replay_attempt(trial, target, checked, f"{side}.attempts[{index}]")
            candidates += count
            retries += retry
        row[side] = {
            "B_reuse": raw["B_reuse"],
            "costs": raw["costs"],
            "ram_output_ids": sorted(target),
            "M_cand": candidates / len(attempts),
            "p_retry": retries / len(attempts),
        }
    return {**score_comparison(row), "evidence": "replayed"}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key {key!r}")
        result[key] = value
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("input", type=Path, help="modeled comparison JSON")
    args = parser.parse_args()
    try:
        payload = json.loads(args.input.read_text(encoding="utf-8"), object_pairs_hook=_object)
        result = score_comparison(payload)
    except (OSError, ValueError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
