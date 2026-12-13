#!/usr/bin/env python3
"""Score a developmental v10 optimizer revisit. No blind or v11 inputs.

python3 -B score.py train.json validation.json predictions.jsonl fits.jsonl results.jsonl
All decisions use YES iff margin > 0. Fit qualification uses step 25 only.
Validation comparisons always use archived raw predictions at cutoff zero.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys


TRAIN_TASKS = ("intake", "appeal", "release")
VAL_TASKS = TRAIN_TASKS + ("intake+appeal",)
BASELINES = ("base", "rank4", "icl4", "icl8")
ARMS = ("continued", "schedule", "svd", "both")
STEPS = (0, 3, 25)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(items):
    out = {}
    for key, value in items:
        require(key not in out, f"duplicate JSON key {key!r}")
        out[key] = value
    return out


def nonfinite(value):
    raise ValueError(f"nonfinite number {value}")


def decode(raw):
    return json.loads(raw, object_pairs_hook=unique_keys, parse_constant=nonfinite)


def parse_lines(raw, source):
    rows = []
    for lineno, line in enumerate(raw.splitlines(), 1):
        try:
            rows.append(decode(line))
        except ValueError as exc:
            raise ValueError(f"{source} line {lineno}: {exc}") from exc
    return rows


def index_pairs(data, split):
    """Map every task to a list of (YES id, NO id) tuples in pair order."""
    tasks, count = (TRAIN_TASKS, 4) if split == "train" else (VAL_TASKS, 8)
    require(type(data) is dict and data.keys() == set(tasks), f"invalid {split} tasks")
    out = {}
    seen = set()
    for task in tasks:
        rows = data[task]
        prefix = f"{split} {task}: "
        require(type(rows) is list and len(rows) == 2 * count, prefix + "wrong item count")
        pairs = [{} for _ in range(count)]
        for row in rows:
            require(type(row) is dict and row.keys() == {"id", "pair", "gold", "flags", "matches"},
                    prefix + "invalid keys")
            uid, pair, gold = row["id"], row["pair"], row["gold"]
            require(type(pair) is int and 0 <= pair < count, prefix + "invalid pair")
            require(uid in (f"{split}-{task}-{2 * pair}", f"{split}-{task}-{2 * pair + 1}"),
                    prefix + "id does not match task and pair")
            require(uid not in seen, prefix + "duplicate id")
            seen.add(uid)
            require(gold in ("YES", "NO") and gold not in pairs[pair],
                    prefix + "invalid or duplicate gold within pair")
            require(type(row["flags"]) is str and row["flags"].strip(), prefix + "invalid flags")
            matches = row["matches"]
            names = task.split("+")
            require(type(matches) is list and len(matches) == len(names) and
                    all(type(m) is list and len(m) == 2 and m[0] == name
                        and type(m[1]) is int and m[1] >= 0 for m, name in zip(matches, names)),
                    prefix + "invalid matches")
            pairs[pair][gold] = uid
        require(all(len(p) == 2 for p in pairs), prefix + "incomplete pair")
        out[task] = [(p["YES"], p["NO"]) for p in pairs]
    return out


def index_scores(rows, groups, source):
    fit = source == "fits"
    arms = BASELINES if source == "predictions" else ARMS
    fields = {"id", "arm", "margin", "step"} if fit else {"id", "arm", "margin"}
    ids = {uid for pairs in groups.values() for pair in pairs for uid in pair}
    scores = {(arm, step): {} for arm in arms for step in (STEPS if fit else (None,))}
    for line, row in enumerate(rows, 1):
        prefix = f"{source} line {line}: "
        require(type(row) is dict and row.keys() == fields, prefix + "invalid keys")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        step = row.get("step")
        require(type(uid) is str and uid in ids, prefix + "unknown id")
        require(arm in arms, prefix + "unknown arm")
        require(not fit or (type(step) is int and step in STEPS), prefix + "invalid step")
        target = scores[arm, step]
        require(uid not in target, prefix + "duplicate score")
        require(type(margin) in (int, float), prefix + "expected numeric margin")
        try:
            margin = float(margin)
        except OverflowError:
            raise ValueError(prefix + "margin out of range") from None
        require(math.isfinite(margin), prefix + "nonfinite margin")
        target[uid] = margin
    for (arm, step), values in scores.items():
        require(len(values) == len(ids),
                f"{source} {arm} step {step}: missing {len(ids) - len(values)} scores")
    return scores


def bce(pairs, values):
    """Mean softplus(-y * margin), scaled before summing to avoid overflow."""
    n = 2 * len(pairs)
    losses = []
    for pos, neg in pairs:
        for z in (-values[pos], values[neg]):
            losses.append((max(z, 0.0) + math.log1p(math.exp(-abs(z)))) / n)
    return math.fsum(losses)


def outcomes(pairs, values):
    return [(values[p] > 0, values[n] <= 0) for p, n in pairs]


def metrics(pairs, values):
    votes = outcomes(pairs, values)
    correct = sum(yes + no for yes, no in votes)
    ordered = sum(values[p] > values[n] for p, n in pairs)
    tied = sum(values[p] == values[n] for p, n in pairs)
    # A completed pair occupies the half-open interval [NO, YES).
    # A global maximum occurs at a left endpoint if any interval is nonempty.
    ceiling = max(sum(values[n] <= t < values[p] for p, n in pairs)
                  for t in {values[n] for _, n in pairs})
    return {
        "cases": 2 * len(pairs),
        "pairs": len(pairs),
        "correct": correct,
        "accuracy": correct / (2 * len(pairs)),
        "complete_pairs": sum(yes and no for yes, no in votes),
        "ordered": ordered,
        "tied": tied,
        "reversed": len(pairs) - ordered - tied,
        "increasing_ceiling": ceiling,
    }


def compare(pairs, current, reference):
    changes = list(zip(outcomes(pairs, current), outcomes(pairs, reference)))
    corrected = sum(now and not old for a, b in changes for now, old in zip(a, b))
    lost = sum(old and not now for a, b in changes for now, old in zip(a, b))
    gained_pairs = sum(all(a) and not all(b) for a, b in changes)
    lost_pairs = sum(all(b) and not all(a) for a, b in changes)
    return {
        "corrected": corrected,
        "lost": lost,
        "correct_gain": corrected - lost,
        "pairs_gained": gained_pairs,
        "pairs_lost": lost_pairs,
        "complete_gain": gained_pairs - lost_pairs,
    }


def fit_report(groups, scores, arm):
    report = {}
    for step in STEPS:
        values = scores[arm, step]
        tasks = {}
        for task, pairs in groups.items():
            result = metrics(pairs, values)
            result["bce"] = bce(pairs, values)
            result["qualified"] = result["bce"] < .35 and result["ordered"] == 4
            tasks[task] = result
        report[str(step)] = tasks
    return report


def validation_report(groups, values, refs):
    """Overall ceiling uses one threshold shared by all four streams."""
    overall = [pair for pairs in groups.values() for pair in pairs]
    report = {}
    for task, pairs in [*groups.items(), ("overall", overall)]:
        result = metrics(pairs, values)
        for arm in ("base", "rank4"):
            result["vs_" + arm] = compare(pairs, values, refs[arm])
        if task != "overall":
            best = max(sum(sum(pair) for pair in outcomes(pairs, refs[a]))
                       for a in ("icl4", "icl8"))
            result["best_icl_correct"] = best
            result["matches_best_icl_accuracy"] = result["correct"] >= best
            result["plus_2_vs_rank4"] = result["vs_rank4"]["complete_gain"] >= 2
        report[task] = result
    return report


def evaluate(train, validation, predictions, fits, results):
    train_groups = index_pairs(train, "train")
    val_groups = index_pairs(validation, "validation")
    archived = index_scores(predictions, val_groups, "predictions")
    fit_values = index_scores(fits, train_groups, "fits")
    val_values = index_scores(results, val_groups, "results")
    refs = {arm: archived[arm, None] for arm in BASELINES}
    arms = {}
    for arm in ARMS:
        fit = fit_report(train_groups, fit_values, arm)
        val = validation_report(val_groups, val_values[arm, None], refs)
        arms[arm] = {
            "fit": fit,
            "validation": val,
            "training_criterion": all(fit["25"][t]["qualified"] for t in TRAIN_TASKS),
            "generalization_criterion": all(
                val[t]["plus_2_vs_rank4"] and val[t]["matches_best_icl_accuracy"]
                for t in VAL_TASKS
            ),
        }
    return {
        "scope": "v10_development_only",
        "blind_locked": True,
        "v11_qualified": False,
        "archived_margins": refs,
        "archived": {a: validation_report(val_groups, refs[a], refs) for a in BASELINES},
        "arms": arms,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    names = ("train", "validation", "predictions", "fits", "results")
    for name in names:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        inputs, hashes = [], {}
        for name in names:
            raw = getattr(args, name).read_bytes()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            text = raw.decode("utf-8")
            inputs.append(decode(text) if name in ("train", "validation")
                          else parse_lines(text, name))
        report = evaluate(*inputs)
        report["input_sha256"] = hashes
        print(json.dumps(report, allow_nan=False, sort_keys=True, indent=2))
    except (ValueError, OSError, RecursionError) as exc:
        print(f"score.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
