#!/usr/bin/env python3
"""Historical v10 joint ablation. No fitting or threshold selection.

python3 score_joint.py validation.json predictions.jsonl ablation.jsonl
All fixed decisions use YES iff margin > 0. Threshold family entry zero
has threshold null, denoting any finite threshold below the minimum score.
"""
import argparse
import json
import math
from pathlib import Path
import sys


JOINT = "intake+appeal"
TASKS = ("intake", "appeal", "release", JOINT)
ARCHIVE = ("base", "rank4", "icl4", "icl8")
CONTROLS = ("A", "B", "R", "AA", "AR", "BB", "BR", "RR")
ARMS = ("base", "AB", "BA") + CONTROLS


def require(condition, message):
    if not condition:
        raise ValueError(message)


def decode(text):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), "duplicate JSON key")
        return obj

    def invalid_number(s):
        raise ValueError(f"nonfinite number {s}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid_number)


def read_lines(path):
    with path.open(encoding="utf-8") as stream:
        for line, text in enumerate(stream, 1):
            try:
                row = decode(text)
            except ValueError as exc:
                raise ValueError(f"{path.name} line {line}: {exc}") from exc
            yield row


def validate_data(data):
    require(type(data) is dict and data.keys() == set(TASKS), "wrong validation tasks")
    seen, pairs = set(), {}
    for task in TASKS:
        rows = data[task]
        require(type(rows) is list and len(rows) == 16, f"{task}: expected 16 items")
        labels = {}
        for row in rows:
            require(type(row) is dict and row.keys() == {"id", "pair", "gold", "flags", "matches"},
                    f"{task}: wrong record fields")
            uid, pair, gold = row["id"], row["pair"], row["gold"]
            require(type(pair) is int and 0 <= pair < 8, f"{task}: invalid pair")
            require(uid in (f"validation-{task}-{2 * pair}", f"validation-{task}-{2 * pair + 1}"),
                    f"{task}: unexpected id")
            require(uid not in seen, f"{task}: duplicate id")
            seen.add(uid)
            require(gold in ("YES", "NO") and (pair, gold) not in labels,
                    f"{task}: invalid pair labels")
            labels[pair, gold] = uid
            require(type(row["flags"]) is str and row["flags"].strip(), f"{task}: invalid flags")
            names, matches = task.split("+"), row["matches"]
            require(type(matches) is list and len(matches) == len(names) and
                    all(type(m) is list and len(m) == 2 and m[0] == name and
                        type(m[1]) is int and m[1] >= 0 for m, name in zip(matches, names)),
                    f"{task}: invalid matches")
        if task == JOINT:
            pairs = {i: (labels[i, "YES"], labels[i, "NO"]) for i in range(8)}
    return seen, pairs


def index_logits(rows, ids, arms, source):
    values = {arm: {} for arm in arms}
    for i, row in enumerate(rows, 1):
        prefix = f"{source} line {i}: "
        require(type(row) is dict and row.keys() == {"id", "arm", "margin"},
                prefix + "wrong fields")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        require(type(uid) is str and uid in ids, prefix + "unexpected id")
        require(arm in arms, prefix + "unexpected arm")
        require(uid not in values[arm], prefix + "duplicate id and arm")
        require(type(margin) in (float, int), prefix + "nonnumeric margin")
        try:
            finite = math.isfinite(margin)
        except OverflowError:
            finite = False
        require(finite, prefix + "nonfinite or out-of-range margin")
        values[arm][uid] = margin
    for arm, block in values.items():
        require(block.keys() == ids, f"{source} {arm}: incomplete id coverage")
    return values


def decisions(pairs, yes):
    right, complete = set(), []
    for i, (p, n) in pairs.items():
        if p in yes:
            right.add(p)
        if n not in yes:
            right.add(n)
        if p in yes and n not in yes:
            complete.append(i)
    return right, sorted(complete)


def patterns(pairs, scores, original):
    """Enumerate the whole family, moving tied observations as a block."""
    family = []
    for i, threshold in enumerate([None] + sorted(set(scores.values()))):
        yes = {uid for uid in scores if threshold is None or scores[uid] > threshold}
        right, complete = decisions(pairs, yes)
        family.append({
            "pattern": i,
            "threshold": threshold,
            "yes_ids": sorted(yes),
            "correct": len(right),
            "complete_pairs": len(complete),
            "corrected_ids": sorted(right - original),
            "lost_ids": sorted(original - right),
        })
    return family


def threshold_summary(family):
    keep = [r for r in family if not r["lost_ids"]]
    summary = {}
    for field, subset, key in (("correct", keep, "best_correct_no_loss"),
                               ("complete_pairs", keep, "best_complete_no_loss"),
                               ("complete_pairs", family, "max_complete_ignoring_losses")):
        best = max((r[field] for r in subset), default=None)
        summary[key] = best
        summary[key + "_patterns"] = [r["pattern"] for r in subset if r[field] == best]
    return summary


def fix_witness(family, uid):
    """Select one minimizing witness, breaking ties by ascending pattern index."""
    row = min((r for r in family if uid in r["corrected_ids"]),
              key=lambda r: (len(r["lost_ids"]), r["pattern"]))
    return {"minimum_losses": len(row["lost_ids"]), "lost_ids": row["lost_ids"],
            "pattern": row["pattern"]}


def arm_report(pairs, scores, original, base_family):
    yes = {uid for uid, m in scores.items() if m > 0}
    right, complete = decisions(pairs, yes)
    corrected, lost = sorted(right - original), sorted(original - right)
    distances = [len(yes.symmetric_difference(r["yes_ids"])) for r in base_family]
    nearest = min(distances)
    tied = sorted(i for i, (p, n) in pairs.items() if scores[p] == scores[n])
    ordered = sum(scores[p] > scores[n] for p, n in pairs.values())
    return {
        "correct": len(right),
        "accuracy": len(right) / len(scores),
        "ordered": ordered,
        "tied": len(tied),
        "tied_pair_ids": tied,
        "reversed": len(pairs) - ordered - len(tied),
        "complete_pairs": len(complete),
        "complete_pair_ids": complete,
        "complete_ids": sorted(uid for i in complete for uid in pairs[i]),
        "yes_ids": sorted(yes),
        "corrected_ids": corrected,
        "lost_ids": lost,
        "corrected": len(corrected),
        "lost": len(lost),
        "min_hamming_to_base_threshold": nearest,
        "nearest_base_patterns": [i for i, d in enumerate(distances) if d == nearest],
        "base_threshold_fix_costs": {uid: fix_witness(base_family, uid) for uid in corrected},
        "increasing_complete_ceiling": max(
            r["complete_pairs"] for r in patterns(pairs, scores, original)),
    }


def compare_ab(arms):
    ab = arms["AB"]
    fixed = set(ab["corrected_ids"])
    cover, match, ties, identical = [], [], [], []
    for a in CONTROLS:
        alt = arms[a]
        if not alt["lost"] and fixed.issubset(alt["corrected_ids"]):
            cover.append(a)
        if alt["correct"] >= ab["correct"] and alt["complete_pairs"] >= ab["complete_pairs"]:
            match.append(a)
        if alt["correct"] == ab["correct"] and alt["complete_pairs"] == ab["complete_pairs"]:
            ties.append(a)
        if alt["yes_ids"] == ab["yes_ids"]:
            identical.append(a)
    clean = bool(fixed) and not ab["lost"]
    unique = clean and not cover
    return {
        "ab_has_fix_and_zero_losses": clean,
        "zero_loss_covering_counterexamples": sorted(cover),
        "matching_or_better_counterexamples": sorted(match),
        "accuracy_and_completion_ties": sorted(ties),
        "identical_prediction_sets": sorted(identical),
        "unique_to_mixture": unique,
        "strong_unique_to_mixture": unique and not match,
    }


def numeric_check(ab, ba):
    def difference(x, y):
        diff = abs(x - y)
        # Opposite finite floats near their limits can overflow subtraction.
        if type(diff) is float and math.isinf(diff):
            return abs(int(x) - int(y))
        return diff

    def sign(x):
        return (x > 0) - (x < 0)

    diffs = {uid: difference(ab[uid], ba[uid]) for uid in ab}
    changes = sorted(uid for uid in ab if (ab[uid] > 0) != (ba[uid] > 0))
    return {
        "max_abs_logit_difference": max(diffs.values()),
        "sign_changes": len(changes),
        "sign_change_ids": changes,
        "ternary_sign_change_ids": sorted(uid for uid in ab if sign(ab[uid]) != sign(ba[uid])),
    }


def evaluate(data, predictions, ablation):
    all_ids, pairs = validate_data(data)
    joint = {uid for pair in pairs.values() for uid in pair}
    archived = index_logits(predictions, all_ids, ARCHIVE, "predictions")
    values = index_logits(ablation, joint, ARMS, "ablation")
    for control, ref in (("base", "base"), ("AB", "rank4")):
        require(all(values[control][uid] == archived[ref][uid] for uid in joint),
                f"{control} differs from archived {ref} on joint cases")

    base = values["base"]
    original, _ = decisions(pairs, {uid for uid in joint if base[uid] > 0})
    family = patterns(pairs, base, original)
    bounds = threshold_summary(family)
    bounds["patterns"] = family
    bounds["tied_blocks"] = [
        {"margin": m, "ids": sorted(uid for uid in joint if base[uid] == m)}
        for m in sorted(set(base.values())) if sum(v == m for v in base.values()) > 1
    ]
    arms = {a: arm_report(pairs, values[a], original, family) for a in ARMS}
    archive = {a: arm_report(pairs, {uid: archived[a][uid] for uid in joint}, original, family)
               for a in ARCHIVE}
    return {
        "scope": "historical_v10_joint_only",
        "blind_locked": True,
        "training_authorized": False,
        "items": len(joint),
        "pairs": len(pairs),
        "archived": archive,
        "arms": arms,
        "base_thresholds": bounds,
        "ab_vs_ba": numeric_check(values["AB"], values["BA"]),
        "criteria": compare_ab(arms),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("validation", "predictions", "ablation"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = evaluate(decode(args.validation.read_text(encoding="utf-8")),
                          read_lines(args.predictions), read_lines(args.ablation))
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"score_joint.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
