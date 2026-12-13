#!/usr/bin/env python3
"""Independent development diagnostics for fixed Walsh and quantized arms.

python3 score_signed.py manifest.json fits.jsonl results.jsonl predictions.jsonl retention.jsonl
Requires the unchanged score_duel.py alongside this script.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import sys

import score_duel as duel
from score_duel import require


WALSH = ("walsh512", "walsh1024", "walsh2048")
INT8 = {"int8_svd": "svd_lora", "int8_plain": "plain_lora"}
EXTRAS = tuple(INT8) + WALSH
KEEP_ARMS = ("q16",) + duel.ADAPTERS + EXTRAS
KEEP_IDS = tuple(f"keep-{i:02d}" for i in range(16))
FIELDS = {"group", "id", "arm", "margin"}


def check_row(row, fields, prefix):
    require(type(row) is dict and row.keys() == fields, prefix + "wrong fields")
    group, uid, arm, m = row["group"], row["id"], row["arm"], row["margin"]
    require(group in duel.GROUPS, prefix + "unexpected group")
    require(type(uid) is str and uid.strip(), prefix + "bad id")
    require(type(arm) is str, prefix + "invalid arm")
    require(type(m) in (int, float), prefix + "nonnumeric margin")
    try:
        finite = math.isfinite(m)
    except OverflowError:
        finite = False
    require(finite, prefix + "nonfinite or out-of-range margin")
    return group, uid, arm, m


def index_extras(rows, pairs):
    split_for = {(g, uid): s for (g, s), group_pairs in pairs.items()
                 for pair in group_pairs for uid in pair}
    blocks = {(g, a, s): {} for g in duel.GROUPS for a in EXTRAS
              for s in (("val",) if a in INT8 else ("fit", "val"))}
    for i, row in enumerate(rows, 1):
        prefix = f"predictions line {i}: "
        g, uid, a, m = check_row(row, FIELDS, prefix)
        require((g, uid) in split_for, prefix + "unknown group/id")
        key = g, a, split_for[g, uid]
        require(key in blocks, prefix + "unexpected arm or split")
        require(uid not in blocks[key], prefix + "duplicate prediction")
        blocks[key][uid] = m
    for (g, a, s), values in blocks.items():
        require(len(values) == 2 * len(pairs[g, s]), f"{g} {a} {s}: missing predictions")
    return blocks


def index_retention(rows):
    gold = {}
    blocks = {(g, a): {} for g in duel.GROUPS for a in KEEP_ARMS}
    for i, row in enumerate(rows, 1):
        prefix = f"retention line {i}: "
        g, uid, a, m = check_row(row, FIELDS | {"gold"}, prefix)
        require(uid in KEEP_IDS and a in KEEP_ARMS, prefix + "unexpected id or arm")
        require(uid not in blocks[g, a], prefix + "duplicate retention item")
        label = row["gold"]
        require(label in ("YES", "NO") and gold.setdefault(uid, label) == label,
                prefix + "invalid or conflicting retention gold")
        blocks[g, a][uid] = m
    for (g, a), values in blocks.items():
        require(len(values) == len(KEEP_IDS), f"{g} {a}: missing retention predictions")
        if a == "q16":
            require(values == blocks[duel.GROUPS[0], "q16"],
                    f"{g}: retention Q16 margins differ between groups")
    return gold, blocks


def compare_items(right, ref_right):
    wins, losses = right - ref_right, ref_right - right
    return {
        "wins": len(wins),
        "losses": len(losses),
        "corrected_ids": sorted(wins),
        "broken_ids": sorted(losses),
        "correct_delta": len(right) - len(ref_right),
    }


def compare_pairs(pairs, right, ref_right):
    def complete(items):
        return {i for i, (p, n) in enumerate(pairs) if p in items and n in items}

    now, before = complete(right), complete(ref_right)
    change = compare_items(right, ref_right)
    change.update({
        "gained_pair_ids": sorted(now - before),
        "lost_pair_ids": sorted(before - now),
        "complete_pairs_delta": len(now) - len(before),
        "local_edge": len(now) > len(before) and len(right) > len(ref_right),
    })
    return change


def retention_report(group, gold, blocks):
    right = {a: {uid for uid in KEEP_IDS
                 if (blocks[group, a][uid] > 0) == (gold[uid] == "YES")} for a in KEEP_ARMS}
    report = {}
    for arm in KEEP_ARMS:
        diff = compare_items(right[arm], right["q16"])
        report[arm] = {"cases": len(gold), "correct": len(right[arm]),
                       "accuracy": len(right[arm]) / len(gold), "breaks": diff["losses"], **diff}
    return report, right


def relative(current, reference):
    return {
        "current": current,
        "reference": reference,
        "delta": current - reference,
        "ratio": current / reference if reference else None,
        "at_least_98_percent": 100 * current >= 98 * reference if reference else None,
    }


def fidelity(logits, ref_logits, right, ref_right, pairs=None):
    differences = {uid: abs(Fraction(logits[uid]) - Fraction(ref_logits[uid])) for uid in logits}
    largest = max(differences.values())
    report = {
        "changed_ids": sorted(right ^ ref_right),
        "changed_logit_ids": sorted(uid for uid, d in differences.items() if d),
        "max_abs_logit_difference": int(largest) if largest.denominator == 1 else float(largest),
        "correct": relative(len(right), len(ref_right)),
        **compare_items(right, ref_right),
    }
    if pairs is not None:
        after = {i for i, (p, n) in enumerate(pairs) if p in right and n in right}
        before = {i for i, (p, n) in enumerate(pairs) if p in ref_right and n in ref_right}
        report["complete_pairs"] = relative(len(after), len(before))
        report["changed_complete_pair_ids"] = sorted(after ^ before)
        report["gained_pair_ids"] = sorted(after - before)
        report["lost_pair_ids"] = sorted(before - after)
    return report


def score_group(g, pairs, fit_values, val_values, extras, gold, keep):
    original = duel.score_group(g, pairs, fit_values, val_values)
    fit, val, qualification = original["fit"], original["validation"], original["qualification"]
    train_pairs, val_pairs = pairs[g, "fit"], pairs[g, "val"]
    ref_right = duel.right_ids(val_pairs, val_values[g, "q16", None], 0.0)
    fitted = {arm: qualification[arm]["training_pass"] for arm in duel.ADAPTERS}
    retention, keep_right = retention_report(g, gold, keep)
    right = {}
    for a in duel.ADAPTERS:
        logits = val_values[g, a, None]
        right[a] = duel.right_ids(val_pairs, logits, 0.0)
        right[a + "_offset"] = duel.right_ids(val_pairs, logits, val[a + "_offset"]["offset"])
    for a in EXTRAS:
        logits = extras[g, a, "val"]
        right[a] = duel.right_ids(val_pairs, logits, 0.0)
        val[a] = duel.metrics(val_pairs, logits, reference=ref_right)

    quantization = {}
    for a, raw in INT8.items():
        quantization[a] = {
            "reference_arm": raw,
            "validation": fidelity(extras[g, a, "val"], val_values[g, raw, None],
                                   right[a], right[raw], val_pairs),
            "retention": fidelity(keep[g, a], keep[g, raw], keep_right[a], keep_right[raw]),
        }

    comparisons = {}
    references = duel.ADAPTERS + tuple(a + "_offset" for a in duel.ADAPTERS)
    for a in WALSH:
        training = extras[g, a, "fit"]
        fit[a] = duel.metrics(train_pairs, training)
        b = duel.fit_offset(training.values())
        val[a + "_offset"] = {
            "offset": b, **duel.metrics(val_pairs, extras[g, a, "val"], b, ref_right)
        }
        comparisons[a] = {ref: compare_pairs(val_pairs, right[a], right[ref]) for ref in references}
        # The Walsh offset is diagnostic only. Use the original duel controls.
        q = duel.qualify(fit[a], val[a], original["benchmarks"])
        checks = {
            "all_four_local_edges": all(diff["local_edge"] for diff in comparisons[a].values()),
            "no_retention_breaks": retention[a]["breaks"] == 0,
            "stronger_control": q["stronger_control"],
        }
        qualification[a] = {**q, "strict_checks": checks, "strict_screen": all(checks.values())}

    return {
        **original,
        "raw_lora_fitted": fitted,
        "either_raw_lora_fitted": any(fitted.values()),
        "retention": retention,
        "quantization": quantization,
        "walsh_comparisons": comparisons,
    }


def evaluate(manifest, fits, results, predictions, retention):
    pairs = duel.index_manifest(manifest)
    fit_values = duel.index_logits(fits, pairs, "fit")
    val_values = duel.index_logits(results, pairs, "val")
    extras = index_extras(predictions, pairs)
    gold, keep = index_retention(retention)
    return {
        "scope": "development_only",
        "blind_locked": True,
        "holdout_qualified": False,
        "claim_authorized": False,
        "selected_arm": None,
        "qualification_threshold": "raw_margin_gt_zero",
        "groups": {g: score_group(g, pairs, fit_values, val_values, extras, gold, keep)
                   for g in duel.GROUPS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "fits", "results", "predictions", "retention"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = evaluate(duel.decode(args.manifest.read_text(encoding="utf-8")),
                          duel.read_lines(args.fits), duel.read_lines(args.results),
                          duel.read_lines(args.predictions), duel.read_lines(args.retention))
        print(json.dumps(report, allow_nan=False, indent=2))
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"score_signed.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
