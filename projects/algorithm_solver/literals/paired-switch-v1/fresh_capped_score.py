"""Independently score the frozen, four-arm forced-call development diagnostic."""

from __future__ import annotations

import argparse
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
from statistics import median


SO = "score_only"
SI = "joint"
COPY = "joint_output_only"
ORD = "ordinary"
ARMS = (SO, SI, COPY, ORD)
CONTROLS = (COPY, SO, ORD)
DESIGN_KEYS = (
    "model_id", "reserved_token_id", "family_budget_seconds", "max_new_tokens", "teacher_demo_tokens",
    "setup_steps", "verifier_timeout_seconds", "seed", "norm_cap_multiplier",
)
FAILURE_STATUSES = {
    "fail", "refusal", "syntax_or_load_error", "missing_entrypoint", "timeout",
    "runtime_crash", "binding_violation", "budget_timeout",
}


class InvalidComparison(ValueError):
    """The receipts do not establish a valid measurement for this gate."""


def require(condition, message):
    if not condition:
        raise InvalidComparison(message)


def integer(value, minimum=0):
    return type(value) is int and value >= minimum


def number(value, minimum=0):
    return type(value) in (int, float) and math.isfinite(value) and value >= minimum


def digest(value):
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{64}", value) is not None


def count_matches(rows):
    """Every record is one matched four-arm case, including failed attempts."""
    paired = {}
    for control in CONTROLS:
        outcomes = {k: [] for k in ("joint_only", "control_only", "both", "neither")}
        for row in rows:
            pair = row["solved"][SI], row["solved"][control]
            bucket = {(True, False): "joint_only", (False, True): "control_only",
                      (True, True): "both", (False, False): "neither"}[pair]
            outcomes[bucket].append(row["problem_id"])
        paired[control] = {
            "counts": {k: len(v) for k, v in outcomes.items()},
            "problem_ids": outcomes,
            "net": len(outcomes["joint_only"]) - len(outcomes["control_only"]),
        }
    joint_alone = [
        row["problem_id"] for row in rows
        if row["solved"][SI] and not (row["solved"][SO] or row["solved"][ORD])
    ]
    return {
        "n": len(rows),
        "solves": {arm: sum(row["solved"][arm] for row in rows) for arm in ARMS},
        "verifier_status_counts": {
            arm: dict(Counter(row["status"][arm] for row in rows)) for arm in ARMS
        },
        "paired_against": paired,
        "joint_only_against_score_only_and_ordinary": {"count": len(joint_alone), "problem_ids": joint_alone},
        "joint_only_against_all_controls": [
            row["problem_id"] for row in rows
            if row["solved"][SI] and not any(row["solved"][arm] for arm in CONTROLS)
        ],
    }


def gate(rows):
    overall = count_matches(rows)
    by_family = {
        family: count_matches([row for row in rows if row["family"] == family])
        for family in sorted({row["family"] for row in rows})
    }
    causal_wins = overall["paired_against"][COPY]["counts"]["joint_only"]
    if causal_wins == 0:
        verdict = "PARK_ZERO_CAUSAL_WINS"
    elif not overall["joint_only_against_all_controls"]:
        verdict = "REVIEW_MIXED"
    else:
        verdict = "PROCEED_TO_DEV_PREDICTOR"
    return {
        "valid": True, "verdict": verdict, "eligible_for_rung3": False,
        "overall": overall, "by_family": by_family, "cases": rows,
    }


def check_attempt(cell, arm, problem, budget_ns, freeze):
    pid = problem["problem_id"]
    label = f"{pid}/{arm}"
    require(cell["problem_id"] == pid and cell["family"] == problem["family"], f"{label}: case mismatch")
    total = len(problem["public_cases"]) + len(problem["hidden_cases"])
    require(integer(cell["total_cases"], 1) and cell["total_cases"] == total, f"{label}: verifier case count")
    require(integer(cell["passed_cases"]) and cell["passed_cases"] <= total, f"{label}: invalid passed count")
    require(integer(cell["runtime_helper_calls"]), f"{label}: invalid execution count")
    status = cell["verifier_status"]
    require(status == "pass" or status in FAILURE_STATUSES, f"{label}: unknown status {status!r}")
    if status != "budget_timeout":
        verifier = cell["verifier"]
        require(verifier["status"] == status and verifier["passed"] is (status == "pass"),
                f"{label}: raw verifier differs from reported status")
        for key in ("total_cases", "passed_cases", "runtime_helper_calls"):
            require(verifier[key] == cell[key], f"{label}: {key} differs from raw verifier")
    require((cell["passed_cases"] == total) == (status == "pass"), f"{label}: incomplete verifier pass")
    passed = status == "pass" and cell["runtime_helper_calls"] > 0 and bool(cell["generated_continuation"].strip())
    require(cell["continuation_passed"] is passed, f"{label}: failed solve criterion or incorrect pass flag")
    completed = cell["completed_at_ns"]
    if status == "budget_timeout":
        require(completed is None, f"{label}: budget timeout recorded as completed")
    else:
        require(integer(completed, 1) and completed <= budget_ns, f"{label}: result outside arm deadline")
    require(integer(cell["generated_tokens"]) and cell["generated_tokens"] <= freeze["max_new_tokens"],
            f"{label}: generation token limit")
    require(len(cell["generated_token_ids"]) == cell["generated_tokens"], f"{label}: token tally")
    return passed


def validate_setup(family, arms, freeze, make_summary, issues):
    setup = {arm: arms[arm]["setup"] for arm in ARMS}
    available = set()
    for arm, state in setup.items():
        if state.get("output_row_sha256") is None and "budget_exhausted_in" in state:
            require(all(c["verifier_status"] == "budget_timeout" for c in arms[arm]["cells"]),
                    f"{family}/{arm}: results after setup exhaustion")
            continue
        available.add(arm)
        if arm == ORD:
            continue
        require(digest(state["corpus_sha256"]) and integer(state["actual_steps"])
                and state["actual_steps"] == freeze["setup_steps"], f"{family}/{arm}: missing setup evidence")
        require(digest(state["output_row_sha256"]) and number(state["input_delta_l2"]),
                f"{family}/{arm}: invalid deployed rows")
        if arm != SI:
            require(state["input_delta_l2"] == 0, f"{family}/{arm}: control input row changed")
    for arm in (SO, COPY):
        if SI in available and arm in available:
            for field in ("corpus_sha256", "forward_passes", "backward_passes", "tokens_processed", "loss_position_counts"):
                require(setup[arm][field] == setup[SI][field], f"{family}/{arm}: unmatched setup {field}")
    if SI in available:
        state = setup[SI]
        cap, anchor = state["cap_l2"], state["base_input_l2"]
        token_ids, norms = state["signature_token_ids"], state["signature_token_norms_l2"]
        require(len(set(token_ids)) == len(token_ids) == len(norms) > 0
                and all(integer(t) for t in token_ids) and all(number(n) for n in norms)
                and median(norms) == anchor, f"{family}: invalid cap reference")
        require(number(cap) and cap > 0 and math.isclose(cap, anchor * freeze["norm_cap_multiplier"], rel_tol=1e-9),
                f"{family}: cap differs from frozen signature norm rule")
        require(0 < state["input_delta_l2"] <= cap and state["projection_steps"] == freeze["setup_steps"]
                and number(state["projection_max_post_l2"]) and state["projection_max_post_l2"] <= cap,
                f"{family}: input norm or projection count outside frozen contract")
    if COPY in available and SI in available:
        if setup[SI]["output_row_sha256"] != setup[COPY]["output_row_sha256"]:
            issues.append(f"{family}: copied output row differs from joint output row")
    if ORD not in available:
        return
    summary = setup[ORD]["summary_text"]
    require(isinstance(summary, str) and summary.strip() and summary == make_summary(),
            f"{family}: ordinary arm did not retain the frozen generated summary")


def replay_pass(problem, arm, cell, freeze):
    """Offline replay of positive results; the timed verifier determines deadline eligibility."""
    from fresh_capped_families import FRESH_FORCED_CALL_SPECS
    from verifier import HELPER_TOKEN_SYMBOL, SingleBindRegistry, verify_candidate

    pid = problem["problem_id"]
    spec = FRESH_FORCED_CALL_SPECS[pid]
    helper = problem["helper_name"]
    alias = arm != ORD
    symbol = HELPER_TOKEN_SYMBOL if alias else helper
    expected = spec["pre_call_code"] + symbol + spec["forced_call_args"] + cell["generated_continuation"]
    require(cell["candidate_source"] == expected, f"{pid}/{arm}: saved candidate differs from generated source")
    binding = SingleBindRegistry().bind_once(helper, freeze["reserved_token_id"]) if alias else None
    verdict = verify_candidate(
        expected, problem["entry_point"], problem["public_cases"] + problem["hidden_cases"],
        helper_name=helper, binding=binding, arm_uses_alias=alias,
        timeout_seconds=freeze["verifier_timeout_seconds"],
    )
    require(verdict["status"] == "pass" and verdict["passed_cases"] == cell["passed_cases"]
            and verdict["runtime_helper_calls"] == cell["runtime_helper_calls"],
            f"{pid}/{arm}: timed verifier pass did not reproduce ({verdict['status']})")


def inspect_receipt(receipt, freeze, freeze_hash, problems, call_specs, construct_summary, replay):
    require(receipt["freeze_sha256"] == freeze_hash, "raw receipt has different freeze SHA-256")
    require(receipt["model_id"] == freeze["model_id"] and receipt["model_sha256"] == freeze["model_sha256"]
            and bool(freeze["model_sha256"]), "checkpoint differs from freeze")
    for key in DESIGN_KEYS:
        require(receipt["design"][key] == freeze[key], f"design differs from freeze: {key}")
    gpu = receipt["gpu_lease"]
    require(gpu["lease_held_for_full_run"] is True and gpu["exclusive_maintained_throughout_run"] is True
            and gpu["mid_run_intrusions"] == [] and integer(gpu["watchdog_polls"], 1),
            "GPU exclusivity evidence missing")
    expected = freeze["families"]
    require(isinstance(expected, dict) and len(expected) == 3, "expected three frozen development families")
    ids = [pid for family_ids in expected.values() for pid in family_ids]
    require(all(len(family_ids) == 3 for family_ids in expected.values()) and len(set(ids)) == 9,
            "expected three distinct cases per family")
    by_id = {problem["problem_id"]: problem for problem in problems}
    require(len(problems) == 9 and set(by_id) == set(ids), "frozen IDs differ from fresh development pack")
    actual = {item["family"]: item for item in receipt["families"]}
    require(len(receipt["families"]) == 3 and set(actual) == set(expected), "missing or duplicate receipt family")
    budget_ns = round(freeze["family_budget_seconds"] * 1_000_000_000)
    require(integer(budget_ns, 1), "invalid frozen budget")
    rows, issues, replayed = [], [], []
    for family, family_ids in expected.items():
        item = actual[family]
        arms = item["arms"]
        require(set(arms) == set(ARMS), f"{family}: missing or unexpected arm")
        validate_setup(family, arms, freeze, lambda: construct_summary(item["helper_name"]), issues)
        for arm, result in arms.items():
            require(integer(result["budget_ns"], 1) and result["budget_ns"] == budget_ns,
                    f"{family}/{arm}: different allowance")
            phases = result["phase_ns"]
            require(bool(phases) and all(integer(x) for x in phases.values())
                    and integer(result["elapsed_ns"], 1) and sum(phases.values()) == result["elapsed_ns"],
                    f"{family}/{arm}: incomplete elapsed-time accounting")
            require([cell["problem_id"] for cell in result["cells"]] == family_ids,
                    f"{family}/{arm}: missing, reordered or duplicated case")
        # The runner physically shares these operations. Both consumers must pay the measured costs in full.
        for arm in ARMS:
            phases = arms[arm]["phase_ns"]
            common = phases.get("resident_model_setup")
            require(integer(common, 1) and common == receipt["resident_model_setup_ns"],
                    f"{family}/{arm}: model setup charge mismatch")
            if arm != ORD:
                require(integer(phases.get("teacher_corpus"), 1)
                        and phases["teacher_corpus"] == arms[SI]["phase_ns"].get("teacher_corpus"),
                        f"{family}/{arm}: teacher corpus charge mismatch")
        require(arms[SI]["phase_ns"].get("fit") == arms[COPY]["phase_ns"].get("fit"),
                f"{family}: copied control charged a different fit time")
        for index, pid in enumerate(family_ids):
            prob = by_id[pid]
            require(prob["family"] == family and prob["helper_name"] == item["helper_name"],
                    f"{pid}: fresh family or helper mismatch")
            cells = {arm: arms[arm]["cells"][index] for arm in ARMS}
            solved = {}
            for arm, cell in cells.items():
                solved[arm] = check_attempt(cell, arm, prob, budget_ns, freeze)
                completed = cell["completed_at_ns"]
                require(completed is None or completed <= arms[arm]["elapsed_ns"],
                        f"{pid}/{arm}: completed time outside measured elapsed time")
                if solved[arm]:
                    replay(prob, arm, cell, freeze)
                    replayed.append([pid, arm])
            joint, copy = cells[SI], cells[COPY]
            for key in ("pre_call_logits_sha256", "pre_call_ids_sha256", "output_row_sha256"):
                if not digest(joint[key]) or joint[key] != copy[key]:
                    issues.append(f"{pid}: joint vs copied-output {key} missing or unequal")
            prefix_hashes = set()
            for arm, cell in cells.items():
                if cell["verifier_status"] == "budget_timeout" and not cell.get("forced_token_ids"):
                    continue
                require(cell["forced_call_args"] == call_specs[pid]["forced_call_args"],
                        f"{pid}/{arm}: operands differ from frozen fixture")
                forced = cell["forced_token_ids"]
                require(isinstance(forced, list) and bool(forced) and all(integer(t) for t in forced)
                        and forced.count(freeze["reserved_token_id"]) == int(arm != ORD),
                        f"{pid}/{arm}: forced-call tokens missing or invalid")
                prefix_hash = cell["prefix_ids_sha256"]
                require(digest(prefix_hash), f"{pid}/{arm}: missing switch transcript")
                prefix_hashes.add(prefix_hash)
                if arm != ORD:
                    require(forced[0] == freeze["reserved_token_id"], f"{pid}/{arm}: incorrect forced operator")
            require(len(prefix_hashes) <= 1, f"{pid}: arms received different switch transcripts")
            if joint.get("forced_token_ids") != copy.get("forced_token_ids"):
                issues.append(f"{pid}: copied output arm used different forced token IDs")
            for arm in (SI, SO, COPY):
                cell, state = cells[arm], arms[arm]["setup"]
                if cell["verifier_status"] != "budget_timeout":
                    require(cell["output_row_sha256"] == state["output_row_sha256"]
                            and cell["input_delta_l2"] == state["input_delta_l2"],
                            f"{pid}/{arm}: deployed rows differ from fit receipt")
                    require(digest(cell["exposure_sha256"]) and integer(cell["exposure_tokens"], 1),
                            f"{pid}/{arm}: compact prompt receipt missing")
                    if cell["exposure_sha256"] != joint["exposure_sha256"]:
                        issues.append(f"{pid}/{arm}: unmatched compact exposure")
            ordinary = cells[ORD]
            if ordinary["verifier_status"] != "budget_timeout":
                summary = arms[ORD]["setup"]["summary_text"]
                require(ordinary["exposure_sha256"] == hashlib.sha256(summary.encode()).hexdigest()
                        and integer(ordinary["exposure_tokens"], 1), f"{pid}: summary exposure mismatch")
            rows.append({"family": family, "problem_id": pid, "solved": solved,
                         "status": {arm: c["verifier_status"] for arm, c in cells.items()}})
    result = gate(rows)
    result["offline_replayed_passes"] = replayed
    if issues:
        result.update(valid=False, verdict="INVALID_COMPARISON", issues=issues)
    return result


def score_files(freeze_path, receipt_path):
    try:
        freeze_bytes = freeze_path.read_bytes()
        freeze = json.loads(freeze_bytes)
        freeze_hash = hashlib.sha256(freeze_bytes).hexdigest()
        here = Path(__file__).resolve().parent
        for name in ("fresh_capped_score.py", "fresh_capped_families.py", "helpers.py", "verifier.py"):
            observed = hashlib.sha256((here / name).read_bytes()).hexdigest()
            require(observed == freeze["source_sha256"][name], f"offline scorer source differs from freeze: {name}")
        from fresh_capped_families import (
            FRESH_FORCED_CALL_SPECS, FRESH_PROBLEMS, construct_summary, fresh_helper_bindings,
        )

        receipt = json.loads(receipt_path.read_bytes())
        with fresh_helper_bindings():
            result = inspect_receipt(receipt, freeze, freeze_hash, FRESH_PROBLEMS, FRESH_FORCED_CALL_SPECS,
                                     construct_summary, replay_pass)
        result["freeze_sha256"] = freeze_hash
        return result
    except (ValueError, TypeError, KeyError, AttributeError, OSError) as exc:
        return {"valid": False, "verdict": "INVALID_COMPARISON", "eligible_for_rung3": False,
                "issues": [str(exc)]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--freeze", required=True, type=Path)
    parser.add_argument("--receipt", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    result = score_files(args.freeze, args.receipt)
    output = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.write_text(output)
    else:
        print(output, end="")
    return 0 if result["valid"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
