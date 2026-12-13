#!/usr/bin/env python3
"""Score the fixed 64-class development panel.

python3 route_score.py panel.json roster.json predictions.jsonl > verdict.json
All differences are BF01 minus the comparator. Only the eight named controls
enter Holm adjustment and the quality gate. No arm is selected.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re
import sys


PRIMARY = "BF01"
CONTROLS = ("adam4", "adam8", "warm4", "warm8", "rr4", "rr8", "half4", "byte8")
CLASSES = 64
PER_CLASS = 16
N = CLASSES * PER_CLASS
MIN_PP = 5
ALPHA = Fraction(1, 40)
HEX = re.compile("[0-9A-Fa-f]{64}")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode(text):
    def unique(pairs):
        result = dict(pairs)
        require(len(result) == len(pairs), "duplicate JSON key")
        return result

    def invalid(token):
        raise ValueError(f"nonfinite number {token}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def read_predictions(path):
    with path.open(encoding="utf-8") as stream:
        for i, line in enumerate(stream, 1):
            try:
                record = decode(line)
            except ValueError as exc:
                raise ValueError(f"predictions line {i}: {exc}") from exc
            yield record


def class_id(x):
    return type(x) is int and 0 <= x < CLASSES


def check_panel(panel):
    require(type(panel) is dict and type(panel.get("assess")) is list, "expected assess array")
    require(len(panel["assess"]) == N, f"assess must contain {N} rows")
    indices, labels = [], []
    seen, digests = set(), set()
    counts = [0] * CLASSES
    for i, row in enumerate(panel["assess"], 1):
        prefix = f"assess row {i}: "
        require(type(row) is list and len(row) == 3, prefix + "expected a triple")
        source, gold, digest = row
        require(type(source) is int and source >= 0, prefix + "invalid source index")
        require(source not in seen, prefix + "duplicate source index")
        require(class_id(gold), prefix + "invalid class")
        require(type(digest) is str and HEX.fullmatch(digest), prefix + "invalid SHA-256")
        require(digest.lower() not in digests, prefix + "duplicate sentence digest")
        seen.add(source)
        digests.add(digest.lower())
        indices.append(source)
        labels.append(gold)
        counts[gold] += 1
    require(counts == [PER_CLASS] * CLASSES, "expected 16 items per class")
    return indices, labels


def check_roster(roster):
    require(type(roster) is dict and roster.keys() == {"arms", "primary", "controls"},
            "wrong roster fields")
    require(roster["primary"] == PRIMARY, "primary must be BF01")
    arms, controls = roster["arms"], roster["controls"]
    require(type(arms) is list and all(type(a) is str and a.strip() for a in arms),
            "invalid arm names")
    require(len(set(arms)) == len(arms), "duplicate roster arm")
    require(type(controls) is list and len(controls) == len(CONTROLS) and
            all(type(a) is str for a in controls) and set(controls) == set(CONTROLS),
            "wrong control family")
    require({PRIMARY, *CONTROLS} <= set(arms), "roster omits primary or control")
    return tuple(arms)


def read_correctness(rows, arms, indices, labels):
    right = {}
    for line, row in enumerate(rows, 1):
        prefix = f"predictions line {line}: "
        require(type(row) is dict and row.keys() == {"arm", "indices", "predicted"},
                prefix + "wrong fields")
        name, order, preds = row["arm"], row["indices"], row["predicted"]
        require(type(name) is str and name in arms, prefix + "unexpected arm")
        require(name not in right, prefix + "duplicate arm")
        require(type(order) is list and all(type(k) is int for k in order) and order == indices,
                prefix + "indices must match the assessment panel in order")
        require(type(preds) is list and len(preds) == N and all(class_id(v) for v in preds),
                prefix + "expected 1024 integer predictions in [0,63]")
        right[name] = [pred == gold for pred, gold in zip(preds, labels)]
    require(right.keys() == set(arms), "predictions do not cover the roster")
    return right


def summarize(labels, right):
    per_class = [0] * CLASSES
    for gold, correct in zip(labels, right):
        per_class[gold] += correct
    count = sum(per_class)
    return {"correct": count, "count": N, "accuracy": count / N,
            "per_class_correct": per_class}


def sign_p(won, lost):
    """Exact upper tail for Binomial(won+lost, 1/2). No differences gives 1."""
    n = won + lost
    return Fraction(sum(math.comb(n, k) for k in range(won, n + 1)), 1 << n)


def holm(p_values):
    """Step-down adjusted p-values, as rationals through the final comparison."""
    ranked = sorted(p_values, key=lambda a: (p_values[a], a))
    running = Fraction(0)
    adjusted = {}
    for i, name in enumerate(ranked):
        running = max(running, (len(ranked) - i) * p_values[name])
        adjusted[name] = min(Fraction(1), running)
    return adjusted


def comparison(primary, opponent, primary_right, opponent_right):
    corrected = sum(a and not b for a, b in zip(primary_right, opponent_right))
    broken = sum(b and not a for a, b in zip(primary_right, opponent_right))
    deltas = [a - b for a, b in zip(primary["per_class_correct"], opponent["per_class_correct"])]
    won, lost = sum(d > 0 for d in deltas), sum(d < 0 for d in deltas)
    p = sign_p(won, lost)
    diff = Fraction(100 * (corrected - broken), N)
    return {
        "corrected": corrected,
        "broken": broken,
        "accuracy_difference_pp": float(diff),
        "classes_won": won,
        "classes_tied": CLASSES - won - lost,
        "classes_lost": lost,
        "non_tied_classes": won + lost,
        "one_sided_sign_p": float(p),
        "one_sided_sign_p_exact": str(p),
        "gain_at_least_5pp": diff >= MIN_PP,
    }, p


def evaluate(panel, roster, predictions):
    indices, labels = check_panel(panel)
    arms = check_roster(roster)
    right = read_correctness(predictions, arms, indices, labels)
    metrics = {a: summarize(labels, right[a]) for a in arms}
    contrasts, p_values = {}, {}
    for a in arms:
        if a == PRIMARY:
            continue
        contrasts[a], p_values[a] = comparison(metrics[PRIMARY], metrics[a], right[PRIMARY], right[a])
        contrasts[a]["in_holm_family"] = a in CONTROLS
    adjusted = holm({a: p_values[a] for a in CONTROLS})
    for a in CONTROLS:
        p = adjusted[a]
        contrasts[a].update({
            "holm_adjusted_p": float(p),
            "holm_adjusted_p_exact": str(p),
            "holm_at_most_0_025": p <= ALPHA,
            "control_pass": contrasts[a]["gain_at_least_5pp"] and p <= ALPHA,
        })
    return {
        "scope": "development_only",
        "primary": PRIMARY,
        "controls": list(CONTROLS),
        "class_count": CLASSES,
        "items_per_class": PER_CLASS,
        "comparison_direction": "BF01 minus comparator",
        "sign_test": "One-sided exact binomial upper tail on class wins, excluding tied classes",
        "quality_gate_criteria": {"minimum_accuracy_gain_pp_per_control": MIN_PP,
                                  "maximum_holm_adjusted_p_per_control": float(ALPHA)},
        "arms": metrics,
        "comparisons": contrasts,
        "quality_gate": all(contrasts[a]["control_pass"] for a in CONTROLS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "roster", "predictions"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        verdict = evaluate(decode(args.panel.read_text(encoding="utf-8")),
                           decode(args.roster.read_text(encoding="utf-8")),
                           read_predictions(args.predictions))
        print(json.dumps(verdict, sort_keys=True, indent=2, allow_nan=False))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"route_score.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
