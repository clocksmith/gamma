#!/usr/bin/env python3
"""Evaluate a development-only fact control. No training or unsealing.

Usage: python3 judge_facts.py data.json margins.jsonl facts/margins.jsonl
Both the hard fact cutoff and signed decision cutoff use strict > 0.
Only the hard decisions enter the control gate.
"""
import argparse
from fractions import Fraction
from itertools import product
import json
import math
from pathlib import Path
import sys

import score
from score import require


NQ = {"S1": 2, "S2": 4, "S3": 3, "S4": 4}
BASELINES = ("q16", "icl4", "icl8")


def truth(task, cell):
    if task == "S3":
        require(cell in ("0", "1", "2", "3"), "invalid S3 level")
        return tuple(i < int(cell) for i in range(3))
    width = NQ[task]
    valid_length = 1 <= len(cell) <= width if task == "S4" else len(cell) == width
    require(valid_length and set(cell) <= {"0", "1"}, f"invalid {task} binary cell")
    return tuple(bit == "1" for bit in cell.ljust(width, "0"))


def decision(task, bits):
    if task == "S1":
        return bits[0] != bits[1]
    if task == "S2":
        return sum(bits) == 2
    if task == "S3":
        verified, frozen, dual = bits
        return bool(verified and (not frozen or dual))
    if task == "S4":
        return sum(bits) % 2 == 1
    raise ValueError("unknown task")


# Include every assignment, even those impossible under the gold cell encoding.
ASSIGNMENTS = {
    task: [(bits, decision(task, bits)) for bits in product((False, True), repeat=n)]
    for task, n in NQ.items()
}


def signed_margin(task, logits):
    """Best YES assignment score minus best NO assignment score.

    Use exact sums of the supplied binary floats. Shared large terms must not
    create an artificial tie when the distinguishing term is small.
    """
    values = tuple(Fraction(m) for m in logits)
    best = {True: None, False: None}
    for bits, label in ASSIGNMENTS[task]:
        total = sum(m for bit, m in zip(bits, values) if bit)
        if best[label] is None or total > best[label]:
            best[label] = total
    return best[True] - best[False]


def index_facts(rows, targets):
    facts = {uid: [None] * len(bits) for uid, bits in targets.items()}
    for i, row in enumerate(rows, 1):
        prefix = f"facts line {i}: "
        require(type(row) is dict and row.keys() == {"id", "q", "margin"},
                prefix + "invalid keys")
        uid, question, margin = row["id"], row["q"], row["margin"]
        require(score.valid_id(uid) and uid in facts, prefix + "expected a validation id")
        require(type(question) is int and 0 <= question < len(facts[uid]),
                prefix + "invalid question index")
        require(facts[uid][question] is None, prefix + "duplicate id and question")
        require(type(margin) in (int, float), prefix + "margin must be numeric")
        try:
            margin = float(margin)
        except OverflowError:
            raise ValueError(prefix + "margin out of range") from None
        require(math.isfinite(margin), prefix + "nonfinite margin")
        facts[uid][question] = margin
    missing = sum(values.count(None) for values in facts.values())
    require(missing == 0, f"missing {missing} required fact margins")
    return facts


def evaluate_task(task, pairs, targets, facts, direct):
    errors = [0] * NQ[task]
    all_correct = rescued = zero_margins = hard_yes_on_zero = 0
    hard_pairs, signed_pairs = [], []
    for pair in pairs:
        hard, signed = [], []
        for gold in ("YES", "NO"):
            uid = pair[gold]
            values = facts[uid]
            predicted = tuple(m > 0 for m in values)
            right = predicted == targets[uid]
            for i, bit in enumerate(predicted):
                errors[i] += bit != targets[uid][i]
            hard_yes = decision(task, predicted)
            margin = signed_margin(task, values)
            require(margin == 0 or (margin > 0) == hard_yes,
                    "inconsistent hard decision and signed margin")
            all_correct += right
            rescued += not right and hard_yes == (gold == "YES")
            zero_margins += margin == 0
            hard_yes_on_zero += margin == 0 and hard_yes
            hard.append(hard_yes)
            signed.append(margin)
        hard_pairs.append(hard)
        signed_pairs.append(signed)
    n = 2 * len(pairs)
    hard = {
        "correct": sum(int(p) + int(not m) for p, m in hard_pairs),
        "complete_pairs": sum(p and not m for p, m in hard_pairs),
    }
    hard["accuracy"] = hard["correct"] / n
    signed = score.metrics(signed_pairs)
    signed["accuracy"] = signed["correct"] / n
    signed["zero_margins"] = zero_margins
    signed["hard_yes_on_zero_margin"] = hard_yes_on_zero
    baselines, gains = {}, {}
    for arm in BASELINES:
        results = score.metrics([(direct[p["YES"], arm], direct[p["NO"], arm])
                                 for p in pairs])
        baselines[arm] = {key: results[key] for key in ("correct", "complete_pairs")}
        gains[arm] = {key: hard[key] - count for key, count in baselines[arm].items()}
    return {
        "cases": n,
        "pairs": len(pairs),
        "hard": hard,
        "fact_errors_by_question": errors,
        "all_facts_correct": all_correct,
        "erroneous_facts_correct_decision": rescued,
        "baselines": baselines,
        "gains": gains,
        "plus_3_vs_q16": gains["q16"]["complete_pairs"] >= 3,
        "signed_margin": signed,
    }


def evaluate(data, margins, fact_rows):
    groups, expected = score.index_data(data)
    targets = {}
    for i, row in enumerate(data, 1):
        bits = truth(row["task"], row["cell"])
        require(decision(row["task"], bits) == (row["gold"] == "YES"),
                f"data record {i}: gold disagrees with cell")
        if row["split"] == "val":
            targets[row["id"]] = bits
    direct = score.index_margins(margins, expected)
    facts = index_facts(fact_rows, targets)
    tasks = {
        t: evaluate_task(t, groups[t, "val"].values(), targets, facts, direct)
        for t in score.TASKS
    }
    passed = sum(result["plus_3_vs_q16"] for result in tasks.values())
    return {
        "blind_locked": True,
        "training_authorized": False,
        "tasks_with_plus_3": passed,
        "control_gate_passed": passed >= 2,
        "tasks": tasks,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("margins", type=Path)
    parser.add_argument("facts", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(score.decode(args.data.read_text(encoding="utf-8")),
                          score.read_lines(args.margins), score.read_lines(args.facts))
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"judge_facts.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
