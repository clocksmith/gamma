#!/usr/bin/env python3
"""Score a frozen eight-arm, 32-pair evaluation.

Usage: python3 judge.py key.json preds.json > verdict.json
A valid evaluation exits 0 even when a gate fails. Invalid input exits 2.
Only prespecified sine comparisons enter Holm correction. This scorer
does not authorize selection of any arm.
"""

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
import sys

PAIRS = 32
TOTAL = 2 * PAIRS
ARMS = ("q", "translation", "rotation", "sine", "sineOnly", "lora", "steer", "retrieve")
PRIMARY = ("q", "translation", "rotation", "lora", "steer", "retrieve")
ORACLE = ("translation", "rotation", "sine", "sineOnly")
ALPHA = Fraction(1, 40)
EDGE = Fraction(1, 20)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(items):
    result = {}
    for name, value in items:
        require(name not in result, f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def read_json(path):
    with open(path, encoding="utf-8") as source:
        # Preserve the sign of small nonzero margins, even below float range.
        return json.load(source, object_pairs_hook=unique_object, parse_float=Decimal)


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def validate(key, preds):
    require(type(key) is list and len(key) == TOTAL, f"key must be an array of {TOTAL} rows")
    gold = {}
    pairs = [[] for _ in range(PAIRS)]
    for i, row in enumerate(key):
        tag = f"key[{i}]"
        require(type(row) is dict and row.keys() == {"id", "pair", "gold", "why"},
                f"{tag} requires exactly id, pair, gold, why")
        uid, pair = row["id"], row["pair"]
        require(nonblank(uid) and uid not in gold, f"{tag} invalid or duplicate id")
        require(type(pair) is int and 0 <= pair < PAIRS, f"{tag} invalid pair")
        require(row["gold"] in ("YES", "NO"), f"{tag} invalid gold")
        require(nonblank(row["why"]), f"{tag} invalid why")
        gold[uid] = row["gold"] == "YES"
        pairs[pair].append(uid)
    for p, ids in enumerate(pairs):
        require(len(ids) == 2 and gold[ids[0]] != gold[ids[1]],
                f"pair {p} needs two opposite labels")
        ids.sort()

    expected = TOTAL * len(ARMS)
    require(type(preds) is list and len(preds) == expected,
            f"preds must be an array of {expected} rows")
    predictions = {arm: {} for arm in ARMS}
    for i, row in enumerate(preds):
        tag = f"preds[{i}]"
        require(type(row) is dict and row.keys() == {"id", "arm", "margin"},
                f"{tag} requires exactly id, arm, margin")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        require(nonblank(uid) and uid in gold, f"{tag} unknown id")
        require(arm in ARMS, f"{tag} unknown arm")
        require(uid not in predictions[arm], f"{tag} duplicate (id, arm)")
        require(type(margin) is int or (type(margin) in (float, Decimal) and math.isfinite(margin)),
                f"{tag} margin must be a finite number")
        predictions[arm][uid] = margin > 0
    # Distinct valid rows filling the entire Cartesian product guarantee coverage.
    return gold, pairs, predictions


def sign_p(wins, losses):
    """Exact one-sided P(Binomial(wins+losses, 1/2) >= wins), discarding ties."""
    n = wins + losses
    return Fraction(sum(math.comb(n, k) for k in range(wins, n + 1)), 2**n)


def holm(p_values):
    adjusted = {}
    running = Fraction(0)
    for rank, arm in enumerate(sorted(p_values, key=p_values.get)):
        running = max(running, (len(p_values) - rank) * p_values[arm])
        adjusted[arm] = min(Fraction(1), running)
    return adjusted


def score(key, preds):
    gold, pairs, pred = validate(key, preds)
    ids = [uid for pair in pairs for uid in pair]
    right = {a: {uid for uid in ids if pred[a][uid] == gold[uid]} for a in ARMS}
    base = right["q"]
    errors = TOTAL - len(base)
    headroom = {
        "q_accuracy": len(base) / TOTAL,
        "q_errors": errors,
        "pass": Fraction(3, 10) <= Fraction(len(base), TOTAL) <= Fraction(11, 20)
                and errors >= 24,
    }
    counts = {a: [sum(uid in right[a] for uid in pair) for pair in pairs] for a in ARMS}
    arms = {}
    discordance = {}
    for a in ARMS:
        fixes = [uid for uid in ids if uid in right[a] and uid not in base]
        losses = [uid for uid in ids if uid in base and uid not in right[a]]
        complete = [p for p, correct in enumerate(counts[a]) if correct == 2]
        arms[a] = {
            "correct": len(right[a]), "errors": TOTAL - len(right[a]),
            "accuracy": len(right[a]) / TOTAL,
            "fixes_vs_q": len(fixes), "fix_ids": fixes,
            "losses_vs_q": len(losses), "loss_ids": losses,
            "complete_pairs": len(complete), "complete_pair_indices": complete,
            "correct_by_pair": counts[a],
            "net_correct_vs_q_by_pair": [x - y for x, y in zip(counts[a], counts["q"])],
        }
        if a != "sine":
            changed = [p for p, pair in enumerate(pairs)
                       if any(pred[a][uid] != pred["sine"][uid] for uid in pair)]
            discordance[a] = {
                "pairs": len(changed), "pair_indices": changed,
                "upper_97_5_if_zero": 1 - float(ALPHA)**(1 / PAIRS) if not changed else None,
            }

    comparisons = {}
    raw = {}
    for a in PRIMARY:
        diff = [x - y for x, y in zip(counts["sine"], counts[a])]
        wins = sum(d > 0 for d in diff)
        losses = sum(d < 0 for d in diff)
        raw[a] = sign_p(wins, losses)
        edge = Fraction(sum(diff), TOTAL)
        comparisons[a] = {
            "net_correct_sine_minus_arm_by_pair": diff,
            "wins": wins, "losses": losses, "ties": PAIRS - wins - losses,
            "sign_p": float(raw[a]), "accuracy_edge_pp": float(100 * edge),
            "edge_pass": edge >= EDGE,
        }
    adjusted = holm(raw)
    for a in PRIMARY:
        row = comparisons[a]
        row["holm_p"] = float(adjusted[a])
        row["holm_pass"] = adjusted[a] <= ALPHA
        row["pass"] = row["holm_pass"] and row["edge_pass"]
    primary_pass = all(row["pass"] for row in comparisons.values())
    recovered = [uid for uid in ids if uid not in base and any(uid in right[a] for a in ORACLE)]
    return {
        "items": TOTAL, "pairs": PAIRS, "pair_array_order": "pair index 0 through 31",
        "headroom": headroom, "arms": arms,
        "primary": {
            "candidate": "sine", "family_alpha": float(ALPHA), "min_accuracy_edge_pp": 5,
            "comparisons": comparisons, "all_comparisons_pass": primary_pass,
            "pass_with_headroom": primary_pass and headroom["pass"],
        },
        "prediction_discordance_vs_sine": discordance,
        "oracle": {
            "arms": list(ORACLE), "q_errors": errors,
            "recovered": len(recovered), "recovered_ids": recovered,
            "fraction": len(recovered) / errors if errors else None,
            "above_one_sixth": 6 * len(recovered) > errors if errors else None,
        },
        "selection_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key")
    parser.add_argument("preds")
    args = parser.parse_args()
    try:
        verdict = score(read_json(args.key), read_json(args.preds))
    except (OSError, ValueError, InvalidOperation, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(verdict, sys.stdout, allow_nan=False, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
