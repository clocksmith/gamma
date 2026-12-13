#!/usr/bin/env python3
"""Development-only v10 diagnostic at step 25.

Each task-specific offset uses only that arm's eight unlabeled fit logits and
the known class balance. The joint stream always uses zero. No arm is selected.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys

TRAIN_TASKS = ("intake", "appeal", "release")
JOINT = "intake+appeal"
VAL_TASKS = TRAIN_TASKS + (JOINT,)
ARCHIVE = ("base", "rank4", "icl4", "icl8")
REFERENCE = ("continued", "schedule", "svd", "both")
CONTROLS = ("profile", "paired")
STEPS = (0, 3, 25)
STEP = 25
SOURCES = ("train", "validation", "predictions", "reference_fits",
           "reference_results", "fits", "results")


def require(ok, why):
    if not ok:
        raise ValueError(why)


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


def tanh_sum(xs, b):
    """Sum of tanh half-margins, rescaled by a positive factor near saturation.

    With balanced labels the BCE derivative vanishes iff this sum is zero.
    When four positive and four negative terms saturate, their leading ±1s
    cancel. Use tanh(v/2) = sign(v) * (1 - 2/(exp(abs(v))+1)) and factor
    out the largest exponential tail before deciding which way to bisect.
    """
    v = [m + b for m in xs]
    total = math.fsum(math.tanh(x * .5) for x in v)
    if (abs(total) < 1e-7 and sum(x > 0 for x in v) == len(v) // 2
            and sum(x < 0 for x in v) == len(v) // 2):
        nearest = min(abs(x) for x in v)
        return math.fsum(-math.copysign(math.exp(nearest - abs(x)) /
                                       (1 + math.exp(-abs(x))), x) for x in v)
    return total


def offset(margins):
    xs = sorted(margins)
    lo, hi = -xs[-1], -xs[0]
    while lo < hi:
        mid = lo / 2 + hi / 2 if lo < 0 < hi else lo + (hi - lo) / 2
        if mid <= lo or mid >= hi:
            break
        value = tanh_sum(xs, mid)
        if value == 0:
            return mid or 0.0
        if value < 0:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda x: abs(tanh_sum(xs, x))) or 0.0


def index_logits(rows, groups, source, arms, fit=False):
    """Check every endpoint and retain only the prespecified evaluation step."""
    ids = {uid for pairs in groups.values() for pair in pairs for uid in pair}
    blocks = {(arm, step): {} for arm in arms for step in (STEPS if fit else (STEP,))}
    fields = {"id", "arm", "margin", "step"} if fit else {"id", "arm", "margin"}
    for i, row in enumerate(rows, 1):
        prefix = f"{source} line {i}: "
        require(type(row) is dict and row.keys() == fields, prefix + "wrong fields")
        uid, arm, m = row["id"], row["arm"], row["margin"]
        step = row.get("step", STEP)
        require(type(uid) is str and uid in ids, prefix + "unknown id or wrong split")
        require(arm in arms, prefix + "unexpected arm")
        require(type(step) is int and step in STEPS, prefix + "unexpected step")
        block = blocks[arm, step]
        require(uid not in block, prefix + "duplicate logit")
        require(type(m) in (float, int), prefix + "nonnumeric margin")
        try:
            m = float(m)
        except OverflowError:
            raise ValueError(prefix + "margin out of range") from None
        require(math.isfinite(m), prefix + "nonfinite margin")
        block[uid] = m
    for (arm, step), block in blocks.items():
        require(block.keys() == ids, f"{source} {arm} step {step}: incomplete logits")
    return {arm: blocks[arm, STEP] for arm in arms}


def bce(pairs, logits, b):
    """Stable mean binary cross-entropy, evaluated directly from the logits."""
    parts = []
    n = 2 * len(pairs)
    for pos, neg in pairs:
        for uid, sign in ((pos, -1), (neg, 1)):
            z = sign * (logits[uid] + b)
            if z == math.inf:
                parts.append(sign * (logits[uid] / n + b / n))
            else:
                parts.append((max(0.0, z) + math.log1p(math.exp(-abs(z)))) / n)
    return math.fsum(parts)


def metrics(pairs, logits, b=0.0, fit=False):
    # Comparing each raw margin to -b preserves strict equality at the cutoff.
    votes = [(logits[p] > -b, logits[n] <= -b) for p, n in pairs]
    correct = sum(int(p) + int(n) for p, n in votes)
    result = {
        "cases": 2 * len(pairs),
        "pairs": len(pairs),
        "correct": correct,
        "accuracy": correct / (2 * len(pairs)),
        "complete_pairs": sum(p and n for p, n in votes),
        "ordered": sum(logits[p] > logits[n] for p, n in pairs),
        "tied": sum(logits[p] == logits[n] for p, n in pairs),
    }
    if fit:
        result["bce"] = bce(pairs, logits, b)
    return result


def pool(rows):
    total = {k: sum(row[k] for row in rows)
             for k in ("pairs", "cases", "correct", "complete_pairs", "ordered", "tied")}
    total["accuracy"] = total["correct"] / total["cases"]
    return total


def fit_report(groups, logits):
    report = {}
    for t, pairs in groups.items():
        # Discard labeling and pair membership before solving the intercept.
        margins = sorted(logits[uid] for pair in pairs for uid in pair)
        b = offset(margins)
        report[t] = {"offset": b, "raw": metrics(pairs, logits, fit=True),
                     "adjusted": metrics(pairs, logits, b, fit=True)}
    return report


def validation_report(groups, logits, offsets, continued, continued_offsets):
    report = {}
    for t, pairs in groups.items():
        b, ref_b = offsets[t], continued_offsets[t]
        adjusted = metrics(pairs, logits, b)
        ref = metrics(pairs, continued, ref_b)
        corrected, broken = [], []
        for p, n in pairs:
            for uid, gold in ((p, True), (n, False)):
                now = (logits[uid] > -b) == gold
                before = (continued[uid] > -ref_b) == gold
                if now != before:
                    (corrected if now else broken).append(uid)
        report[t] = {
            "offset": b,
            "raw": metrics(pairs, logits),
            "adjusted": adjusted,
            "vs_continued_adjusted": {
                "complete_gain": adjusted["complete_pairs"] - ref["complete_pairs"],
                "correct_gain": adjusted["correct"] - ref["correct"],
                "corrected_ids": sorted(corrected),
                "broken_ids": sorted(broken),
            },
        }
    for key, tasks in (("single_total", TRAIN_TASKS), ("overall", VAL_TASKS)):
        report[key] = {kind: pool([report[t][kind] for t in tasks])
                       for kind in ("raw", "adjusted")}
        comparisons = [report[t]["vs_continued_adjusted"] for t in tasks]
        report[key]["vs_continued_adjusted"] = {
            "complete_gain": sum(row["complete_gain"] for row in comparisons),
            "correct_gain": sum(row["correct_gain"] for row in comparisons),
            "corrected_ids": sorted(uid for row in comparisons for uid in row["corrected_ids"]),
            "broken_ids": sorted(uid for row in comparisons for uid in row["broken_ids"]),
        }
    return report


def qualify(arm, best_icl):
    fit, val = arm["fit"], arm["validation"]
    fit_checks = {
        t: {"bce_below_0_35": fit[t]["adjusted"]["bce"] < .35,
            "ordered_4_of_4": fit[t]["adjusted"]["ordered"] == 4}
        for t in TRAIN_TASKS
    }
    gains = {t: val[t]["vs_continued_adjusted"]["complete_gain"] for t in VAL_TASKS}
    total_gain = sum(gains[t] for t in TRAIN_TASKS)
    correct = val["single_total"]["adjusted"]["correct"]
    transfer_checks = {
        "single_complete_gain_at_least_3": total_gain >= 3,
        "no_single_complete_decline": all(gains[t] >= 0 for t in TRAIN_TASKS),
        "single_correct_at_least_best_icl_sum": correct >= sum(best_icl.values()),
        "no_joint_complete_decline": gains[JOINT] >= 0,
    }
    fit_ok = all(all(row.values()) for row in fit_checks.values())
    transfer_ok = all(transfer_checks.values())
    return {
        "fit_checks": fit_checks,
        "transfer_checks": transfer_checks,
        "complete_gains": gains,
        "single_complete_gain": total_gain,
        "single_correct": correct,
        "best_icl_sum": sum(best_icl.values()),
        "fit_gate": fit_ok,
        "transfer_gate": transfer_ok,
        "qualified": fit_ok and transfer_ok,
    }


def evaluate(train, validation, predictions, reference_fits, reference_results, fits, results):
    train_pairs = index_pairs(train, "train")
    val_pairs = index_pairs(validation, "validation")
    archive = index_logits(predictions, val_pairs, "predictions", ARCHIVE)
    fit_values = index_logits(reference_fits, train_pairs, "reference_fits", REFERENCE, True)
    fit_values.update(index_logits(fits, train_pairs, "fits", CONTROLS, True))
    val_values = index_logits(reference_results, val_pairs, "reference_results", REFERENCE)
    val_values.update(index_logits(results, val_pairs, "results", CONTROLS))

    archived = {a: {t: metrics(pairs, logits) for t, pairs in val_pairs.items()}
                for a, logits in archive.items()}
    best_icl = {t: max(archived[a][t]["correct"] for a in ("icl4", "icl8"))
                for t in TRAIN_TASKS}
    arms, offsets = {}, {}
    for a, logits in fit_values.items():
        fit = fit_report(train_pairs, logits)
        arms[a] = {"fit": fit}
        offsets[a] = {t: fit[t]["offset"] for t in TRAIN_TASKS}
        offsets[a][JOINT] = 0.0
    for a, logits in val_values.items():
        arms[a]["validation"] = validation_report(
            val_pairs, logits, offsets[a], val_values["continued"], offsets["continued"])
    return {
        "scope": "v10_development_only",
        "blind_locked": True,
        "training_authorized": False,
        "step": STEP,
        "archived": archived,
        "best_icl_correct": best_icl,
        "arms": arms,
        "qualification": {a: qualify(arms[a], best_icl) for a in CONTROLS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in SOURCES:
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        inputs, hashes = [], {}
        for name in SOURCES:
            raw = getattr(args, name).read_bytes()
            hashes[name] = hashlib.sha256(raw).hexdigest()
            text = raw.decode("utf-8")
            inputs.append(decode(text) if name in ("train", "validation")
                          else parse_lines(text, name))
        report = evaluate(*inputs)
        report["input_sha256"] = hashes
        print(json.dumps(report, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"score_offset.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
