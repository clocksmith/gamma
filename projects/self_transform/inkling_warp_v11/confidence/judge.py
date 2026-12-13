#!/usr/bin/env python3
"""Score a fit-only intercept on historical v11 development validation.

PYTHONPATH=.. python3 -B judge.py ../data.json fit.jsonl ../facts/margins.jsonl ../ceilings/bounds.json
"""
import argparse
import json
import math
from pathlib import Path
import sys

import judge_facts
import score
from score import require


def read_facts(rows, id_to_task, split):
    """Validate exact question coverage using only IDs and question counts."""
    slots = {uid: range(judge_facts.NQ[task]) for uid, task in id_to_task.items()}
    try:
        return judge_facts.index_facts(rows, slots)
    except ValueError as exc:
        detail = str(exc).replace("expected a validation id", f"expected a {split} id")
        raise ValueError(f"{split} facts: {detail}") from exc


def aggregate(task, logits):
    gap = judge_facts.signed_margin(task, logits)
    try:
        finite = math.isfinite(float(gap))
    except OverflowError:
        finite = False
    require(finite, f"{task}: aggregate margin out of range")
    return gap


def calibrate(fit_ids, fit_rows):
    """Input has only id -> task and id/question margins. No case labels."""
    facts = read_facts(fit_rows, fit_ids, "fit")
    gaps = {t: [] for t in score.TASKS}
    for uid, task in fit_ids.items():
        gaps[task].append(float(aggregate(task, facts[uid])))
    intercepts = {}
    for task, margins in gaps.items():
        require(len(margins) == 48, f"{task}: expected 48 fit margins")
        intercepts[task] = score.fit_intercept(margins)
        require(math.isfinite(intercepts[task]), f"{task}: nonfinite intercept")
    return intercepts


def check_ceiling(task, bounds, pairs, facts):
    """Confirm the supplied exact ceiling by enumerating hard signature rules.

    It suffices to consider YES outputs for signatures that appear on a
    positive case. Assigning YES to any other signature cannot help.
    """
    require(type(bounds) is dict and type(bounds.get("facts")) is dict,
            f"{task}: missing facts bound")
    supplied = bounds["facts"].get("complete")
    require(type(supplied) is int and 0 <= supplied <= len(pairs),
            f"{task}: invalid facts.complete")

    def signature(uid):
        return "".join("1" if m > 0 else "0" for m in facts[uid])

    edges = [[signature(n), signature(p)] for p, n in pairs]
    if "edges" in bounds["facts"]:
        require(bounds["facts"]["edges"] == edges, f"{task}: mismatched fact edges")
    positive = sorted({p for n, p in edges})
    masks = {sig: 1 << i for i, sig in enumerate(positive)}
    encoded = [(masks.get(n, 0), masks[p]) for n, p in edges]
    exact = max(sum(1 for n, p in encoded if rule & p and not (rule & n))
                for rule in range(1 << len(positive)))
    require(supplied == exact, f"{task}: facts.complete is inconsistent with validation facts")
    return supplied


def evaluate_task(task, pairs, facts, intercept, bounds):
    baseline = check_ceiling(task, bounds, pairs, facts)
    margins = []
    corrected, broken = [], []
    cutoff = -intercept if intercept else 0.0
    for pos, neg in pairs:
        p, n = aggregate(task, facts[pos]), aggregate(task, facts[neg])
        margins.append((p, n))
        for uid, m, yes in ((pos, p, True), (neg, n, False)):
            before, after = (m > 0) == yes, (m > cutoff) == yes
            if before != after:
                (corrected if after else broken).append(uid)
    raw = score.metrics(margins)
    calibrated = score.metrics(margins, intercept)
    return {
        "fit_cases": 48,
        "validation_pairs": len(pairs),
        "intercept": intercept,
        "cutoff": cutoff,
        "raw": raw,
        "calibrated": calibrated,
        "corrected_ids": corrected,
        "broken_ids": broken,
        "hard_fact_ceiling": baseline,
        "gain_over_ceiling": calibrated["complete_pairs"] - baseline,
        "beats_ceiling": calibrated["complete_pairs"] > baseline,
    }


def evaluate(data, fit_rows, val_rows, bounds):
    groups, _ = score.index_data(data)
    require(type(bounds) is dict and bounds.keys() == set(score.TASKS), "invalid bounds tasks")
    json.dumps(bounds, allow_nan=False)
    fit_ids = {row["id"]: row["task"] for row in data if row["split"] == "fit"}
    intercepts = calibrate(fit_ids, fit_rows)
    val_ids = {row["id"]: row["task"] for row in data if row["split"] == "val"}
    val = read_facts(val_rows, val_ids, "validation")
    tasks = {}
    for task in score.TASKS:
        pairs = [(pair["YES"], pair["NO"]) for _, pair in sorted(groups[task, "val"].items())]
        tasks[task] = evaluate_task(task, pairs, val, intercepts[task], bounds[task])
    ceiling = sum(t["hard_fact_ceiling"] for t in tasks.values())
    wins = sum(t["beats_ceiling"] for t in tasks.values())
    totals = {
        "validation_pairs": sum(t["validation_pairs"] for t in tasks.values()),
        "hard_fact_ceiling": ceiling,
        "tasks_above_ceiling": wins,
    }
    for key in ("raw", "calibrated"):
        totals[key] = {m: sum(t[key][m] for t in tasks.values())
                       for m in ("correct", "complete_pairs", "ordered", "tied", "reversed")}
    gain = totals["calibrated"]["complete_pairs"] - ceiling
    totals["gain_over_ceiling"] = gain
    return {
        "scope": "historical_development_validation",
        "blind_locked": True,
        "training_authorized": False,
        "fit_labels_used_for_calibration": False,
        "tasks": tasks,
        "totals": totals,
        "control_gate_passed": gain > 0 and wins >= 2,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "fit", "validation", "bounds"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(score.decode(args.data.read_text(encoding="utf-8")),
                          score.read_lines(args.fit), score.read_lines(args.validation),
                          score.decode(args.bounds.read_text(encoding="utf-8")))
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"judge.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
