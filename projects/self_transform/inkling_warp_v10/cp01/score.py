#!/usr/bin/env python3
"""Usage: python3 score.py data.json scores.jsonl

Run the CP01 training eligibility screen. Invalid input exits 2. A valid
screen exits 0 and emits JSON. The blind set remains locked in all cases.
"""

import argparse
import json
import math
import sys

TASKS = ("S1", "S2", "S3", "S4")
ARMS = {"fit": ("q16",), "val": ("fp16", "q16", "heuristic")}
PAIRS = 16
N = 2 * PAIRS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(items):
    result = {}
    for key, value in items:
        require(key not in result, f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def decode(text):
    return json.loads(text, object_pairs_hook=unique_object)


def nonblank(value):
    return type(value) is str and bool(value.strip())


def validate(data, scores):
    require(type(data) is list and len(data) == len(TASKS) * 2 * N,
            f"data must be an array of {len(TASKS) * 2 * N} records")
    groups = {(task, split): {} for task in TASKS for split in ARMS}
    gold, expected = {}, set()
    for i, row in enumerate(data):
        loc = f"data[{i}]"
        require(type(row) is dict and row.keys() == {"id", "task", "split", "pair", "text", "gold"},
                f"{loc} requires exactly id, task, split, pair, text, gold")
        uid, task, split, pair = row["id"], row["task"], row["split"], row["pair"]
        require(nonblank(uid) and uid not in gold, f"{loc} invalid or duplicate id")
        require(task in TASKS and split in ("fit", "val"), f"{loc} unknown task or split")
        require(type(pair) is int and nonblank(row["text"]), f"{loc} invalid pair or text")
        require(row["gold"] in ("YES", "NO"), f"{loc} invalid gold")
        gold[uid] = row["gold"] == "YES"
        groups[task, split].setdefault(pair, []).append(uid)
        expected.update((uid, arm) for arm in ARMS[split])

    for (task, split), groups_by_pair in groups.items():
        require(len(groups_by_pair) == PAIRS, f"{task}.{split} must have {PAIRS} pairs")
        for p, ids in groups_by_pair.items():
            require(len(ids) == 2 and gold[ids[0]] != gold[ids[1]],
                    f"{task}.{split} pair {p} must have one YES and one NO")

    margins = {}
    for line, row in enumerate(scores, 1):
        loc = f"scores line {line}"
        require(type(row) is dict and row.keys() == {"id", "arm", "margin"},
                f"{loc} requires exactly id, arm, margin")
        key = (row["id"], row["arm"])
        require(all(nonblank(x) for x in key) and key in expected, f"{loc} unexpected id or arm")
        require(key not in margins, f"{loc} duplicate id and arm")
        x = row["margin"]
        require(type(x) in (int, float) and math.isfinite(x), f"{loc} margin must be finite")
        margins[key] = float(x)
    missing = expected.difference(margins)
    require(not missing, f"{len(missing)} missing scores")
    return groups, gold, margins


def fit_intercept(margins):
    """Unpenalized logistic fit with fixed slope 1 and equal counts of YES and NO.

    At the optimum, the sum of YES probabilities is half the sample count.
    Equivalently the lower half's YES mass equals the upper half's NO mass.
    Center between the two median margins and scale both masses by exp(half_gap)
    algebraically to avoid underflow on well-separated scores.
    """
    values = sorted(margins)
    half = len(values) // 2
    left, right = values[half - 1], values[half]
    center = -(left / 2 + right / 2)
    half_gap = right / 2 - left / 2
    lower = [x - left for x in values[:half]]
    upper = [right - x for x in values[half:]]

    def mass(relative, delta):
        return math.fsum(math.exp(x + delta) / (1 + math.exp(x + delta - half_gap))
                         for x in relative)

    # At +log(2*half), even the largest lower term alone outweighs
    # all upper terms. The reverse holds at the negative endpoint.
    bound = math.log(2 * half)
    lo, hi = -bound, bound
    for _ in range(100):
        delta = (lo + hi) / 2
        diff = mass(lower, delta) - mass(upper, -delta)
        if diff == 0 or delta in (lo, hi):
            break
        if diff > 0:
            hi = delta
        else:
            lo = delta
    return center + delta


def arm_report(pairs, gold, margins, arm, offset=0.0):
    ids = sorted(uid for members in pairs.values() for uid in members)
    wrong = {uid for uid in ids if (margins[uid, arm] + offset > 0) != gold[uid]}
    complete = sorted(p for p, members in pairs.items() if wrong.isdisjoint(members))
    correct = len(ids) - len(wrong)
    wrong_yes = sum(gold[uid] for uid in wrong)
    return {
        "correct": correct, "accuracy": correct / len(ids),
        "wrong_yes": wrong_yes, "wrong_no": len(wrong) - wrong_yes,
        "complete_pairs": len(complete), "complete_pair_ids": complete,
    }


def baseline_pass(row):
    return (30 * N <= 100 * row["correct"] <= 55 * N and
            row["wrong_yes"] >= 4 and row["wrong_no"] >= 4)


def score(data, scores):
    groups, gold, margins = validate(data, scores)
    tasks = {}
    for task in TASKS:
        fit, val = groups[task, "fit"], groups[task, "val"]
        offset = fit_intercept(margins[uid, "q16"] for pair in fit.values() for uid in pair)
        reports = {a: arm_report(val, gold, margins, a) for a in ARMS["val"]}
        reports["q16_offset"] = arm_report(val, gold, margins, "q16", offset)
        gain = reports["q16_offset"]["correct"] - reports["q16"]["correct"]
        gates = {
            "fp16": baseline_pass(reports["fp16"]),
            "q16": baseline_pass(reports["q16"]),
            "heuristic_below_60_pct": 100 * reports["heuristic"]["correct"] < 60 * N,
            "offset_gain_at_most_5_pp": 100 * gain <= 5 * N,
        }
        tasks[task] = {
            "validation_items": N, "validation_pairs": PAIRS, "arms": reports,
            "q16_fit_intercept": offset, "offset_gain_pp": 100 * gain / N,
            "gates": gates, "eligible_to_train": all(gates.values()),
        }
    return {
        "wrong_yes_definition": "gold YES, predicted NO",
        "wrong_no_definition": "gold NO, predicted YES",
        "tasks": tasks, "eligible_to_train": all(t["eligible_to_train"] for t in tasks.values()),
        "blind_locked": True,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data")
    parser.add_argument("scores")
    args = parser.parse_args()
    try:
        with open(args.data, encoding="utf-8") as source:
            data = decode(source.read())
        with open(args.scores, encoding="utf-8") as source:
            report = score(data, (decode(line) for line in source))
    except (ValueError, OverflowError, OSError, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(report, sys.stdout, allow_nan=False, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
