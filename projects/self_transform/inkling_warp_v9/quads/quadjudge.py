#!/usr/bin/env python3
"""Evaluate the fp/q/rank1 validation screen from key.json and preds.json.

An invalid file or malformed quad exits 2. A valid screen exits 0 and
reports its gate result in JSON. This tool never releases a holdout.
"""

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
import sys

VARIANTS = ("direct", "implied", "omitted", "distractor")
BASES = ("fp", "q")
ARMS = BASES + ("rank1",)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(fields):
    obj = {}
    for name, value in fields:
        require(name not in obj, f"duplicate JSON field {name!r}")
        obj[name] = value
    return obj


def read_json(path):
    with open(path, encoding="utf-8") as source:
        return json.load(source, parse_float=Decimal, object_pairs_hook=unique_object)


def number(value):
    return (type(value) is int or
            (type(value) is float and math.isfinite(value)) or
            (type(value) is Decimal and value.is_finite()))


def nonblank(value):
    return type(value) is str and bool(value.strip())


def validate(key, preds):
    require(type(key) is list and key, "key must be a nonempty array")
    groups, gold = {}, {}
    for i, row in enumerate(key):
        tag = f"key[{i}]"
        require(type(row) is dict and row.keys() == {"id", "quad", "variant", "gold", "answers", "why"},
                f"{tag} requires exactly id, quad, variant, gold, answers, why")
        uid, quad, variant = row["id"], row["quad"], row["variant"]
        require(nonblank(uid) and uid not in gold, f"{tag} invalid or duplicate id")
        require(type(quad) is int, f"{tag} quad must be an integer")
        group = groups.setdefault(quad, {})
        require(variant in VARIANTS and variant not in group, f"{tag} invalid or repeated variant")
        yes = variant in ("omitted", "distractor")
        require(row["gold"] == ("YES" if yes else "NO"), f"{tag} gold inconsistent with variant")
        answers = row["answers"]
        require(type(answers) is list and len(answers) == (2 if yes else 1) and
                all(number(x) for x in answers) and (not yes or answers[0] != answers[1]),
                f"{tag} expected {'two distinct finite numeric witnesses' if yes else 'one finite numeric answer'}")
        require(nonblank(row["why"]), f"{tag} invalid why")
        group[variant] = uid
        gold[uid] = yes
    for quad, members in groups.items():
        require(len(members) == 4, f"quad {quad} lacks a variant")

    expected = len(key) * len(ARMS)
    require(type(preds) is list and len(preds) == expected, f"preds must contain {expected} rows")
    predictions = {a: {} for a in ARMS}
    for i, row in enumerate(preds):
        tag = f"preds[{i}]"
        require(type(row) is dict and row.keys() == {"id", "arm", "margin"},
                f"{tag} requires exactly id, arm, margin")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        require(nonblank(uid) and uid in gold, f"{tag} unknown id")
        require(arm in ARMS, f"{tag} unknown arm")
        require(uid not in predictions[arm], f"{tag} duplicate (id, arm)")
        require(number(margin), f"{tag} margin must be a finite number")
        predictions[arm][uid] = margin > 0
    return groups, gold, predictions


def score(key, preds):
    groups, gold, predictions = validate(key, preds)
    quads = sorted(groups)
    ids = [groups[q][v] for q in quads for v in VARIANTS]
    n, m = len(ids), len(quads)
    arms, complete = {}, {}
    for a, pred in predictions.items():
        right = {uid for uid in ids if pred[uid] == gold[uid]}
        wrong_yes = [uid for uid in ids if pred[uid] and not gold[uid]]
        wrong_no = [uid for uid in ids if not pred[uid] and gold[uid]]
        complete[a] = {q for q in quads if all(uid in right for uid in groups[q].values())}
        variants = {}
        for v in VARIANTS:
            correct = sum(groups[q][v] in right for q in quads)
            variants[v] = {"items": m, "correct": correct, "errors": m - correct,
                           "accuracy": correct / m}
        arms[a] = {
            "correct": len(right), "errors": n - len(right), "accuracy": len(right) / n,
            "wrong_yes": len(wrong_yes), "wrong_yes_ids": wrong_yes,
            "wrong_no": len(wrong_no), "wrong_no_ids": wrong_no,
            "bidirectional_errors": bool(wrong_yes and wrong_no),
            "variants": variants, "complete_quads": len(complete[a]),
            "complete_quad_ids": sorted(complete[a]), "complete_quad_rate": len(complete[a]) / m,
        }

    comparisons = {}
    for a in BASES:
        accuracy = Fraction(arms[a]["correct"], n)
        in_range = Fraction(1, 5) <= accuracy <= Fraction(3, 5)
        gain = arms["rank1"]["correct"] - arms[a]["correct"]
        lift = Fraction(gain, n)
        gained = sorted(complete["rank1"] - complete[a])
        lost = sorted(complete[a] - complete["rank1"])
        net = len(gained) - len(lost)
        comparisons[a] = {
            "baseline_accuracy_in_range": in_range,
            "baseline_bidirectional_errors": arms[a]["bidirectional_errors"],
            "net_correct": gain, "item_lift_pp": float(100 * lift),
            "item_lift_pass": lift >= Fraction(1, 5),
            "gained_complete_quad_ids": gained, "lost_complete_quad_ids": lost,
            "net_complete_quads": net, "complete_quad_lift_pp": 100 * net / m,
            "pass": in_range and arms[a]["bidirectional_errors"] and lift >= Fraction(1, 5),
        }
    return {
        "items": n, "quads": m,
        "wrong_yes_definition": "predicted YES when gold was NO",
        "wrong_no_definition": "predicted NO when gold was YES",
        "arms": arms, "rank1_vs_baseline": comparisons,
        "screen": {
            "required_quads": 16, "quad_count_pass": m == 16,
            "baseline_accuracy_range_inclusive": [0.2, 0.6],
            "min_item_lift_pp": 20,
            "pass": m == 16 and all(c["pass"] for c in comparisons.values()),
        },
        "holdout_release_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("preds")
    args = parser.parse_args()
    try:
        result = score(read_json(args.key), read_json(args.preds))
    except (OSError, ValueError, InvalidOperation, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(result, sys.stdout, sort_keys=True, allow_nan=False)
    print()


if __name__ == "__main__":
    main()
