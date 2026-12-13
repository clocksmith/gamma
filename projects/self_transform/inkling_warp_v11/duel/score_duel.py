#!/usr/bin/env python3
"""Score five separate development groups, with no pooling or holdout gate.

python3 score_duel.py manifest.json fits.jsonl results.jsonl
YES iff margin > 0. Both adapter checks use raw step-25 predictions.
"""
import argparse
import json
import math
from pathlib import Path
import sys

GROUPS = ("solo-S2", "solo-S4", "binding-S2", "binding-S4", "binding-S1")
ADAPTERS = ("svd_lora", "plain_lora")
COMMON = ("fp16", "q16", "icl4", "icl8", "ridge", "contrast")
PAIR_COUNTS = {"fit": 24, "val": 16}
STEPS = (0, 25)


def controls(group):
    return COMMON + (("facts",) if group.startswith("solo-")
                     else ("role_ridge", "role_contrast", "focused"))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def decode(text):
    def unique(items):
        obj = dict(items)
        require(len(obj) == len(items), "duplicate JSON key")
        return obj

    def invalid(value):
        raise ValueError(f"nonfinite value {value}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=invalid)


def read_lines(path):
    with path.open(encoding="utf-8") as stream:
        for i, text in enumerate(stream, 1):
            try:
                row = decode(text)
            except ValueError as exc:
                raise ValueError(f"{path.name} line {i}: {exc}") from exc
            yield row


def index_manifest(rows):
    require(type(rows) is list, "expected a manifest array")
    groups = {(g, s): [{} for _ in range(n)] for g in GROUPS for s, n in PAIR_COUNTS.items()}
    seen = set()
    for i, row in enumerate(rows, 1):
        prefix = f"manifest row {i}: "
        require(type(row) is dict and row.keys() == {"group", "id", "pair", "split", "gold"},
                prefix + "wrong fields")
        g, uid, split = row["group"], row["id"], row["split"]
        pair, gold = row["pair"], row["gold"]
        require(g in GROUPS and split in ("fit", "val"), prefix + "bad group or split")
        require(type(uid) is str and uid.strip(), prefix + "bad id")
        require((g, uid) not in seen, prefix + "duplicate id in group")
        seen.add((g, uid))
        require(type(pair) is int and 0 <= pair < PAIR_COUNTS[split], prefix + "bad pair index")
        labels = groups[g, split][pair]
        require(gold in ("YES", "NO") and gold not in labels, prefix + "bad pair labels")
        labels[gold] = uid
    out = {}
    for key, pairs in groups.items():
        require(all(len(pair) == 2 for pair in pairs), f"{key}: incomplete pair coverage")
        out[key] = [(p["YES"], p["NO"]) for p in pairs]
    return out


def index_logits(rows, pairs, split):
    fit = split == "fit"
    ids = {g: {uid for pair in pairs[g, split] for uid in pair} for g in GROUPS}
    values = {(g, a, step): {} for g in GROUPS
              for a in (ADAPTERS if fit else ADAPTERS + controls(g))
              for step in (STEPS if fit else (None,))}
    fields = {"group", "id", "arm", "margin"}
    if fit:
        fields.add("step")
    for i, row in enumerate(rows, 1):
        prefix = f"{split} line {i}: "
        require(type(row) is dict and row.keys() == fields, prefix + "wrong fields")
        g, uid, arm = row["group"], row["id"], row["arm"]
        step, m = row.get("step"), row["margin"]
        require(g in GROUPS, prefix + "unknown group")
        require(type(uid) is str and uid in ids[g], prefix + "unknown id or wrong split")
        require(not fit or (type(step) is int and step in STEPS), prefix + "wrong step")
        require(type(arm) is str and (g, arm, step) in values, prefix + "unexpected arm")
        block = values[g, arm, step]
        require(uid not in block, prefix + "duplicate prediction")
        require(type(m) in (int, float), prefix + "margin must be numeric")
        try:
            finite = math.isfinite(m)
        except OverflowError:
            finite = False
        require(finite, prefix + "margin must be finite and in range")
        block[uid] = m
    for (g, a, step), values_by_id in values.items():
        require(values_by_id.keys() == ids[g], f"{g} {a} {step}: missing {split} predictions")
    if fit:
        for g in GROUPS:
            require(values[g, "svd_lora", 0] == values[g, "plain_lora", 0],
                    f"{g}: step-0 fit margins differ")
    return values


def tanh_sum(xs, b):
    """Sign of the balanced logistic derivative, including saturated tails."""
    v = [x + b for x in xs]
    total = math.fsum(math.tanh(x / 2) for x in v)
    half = len(v) // 2
    if abs(total) < 1e-7 and sum(x > 0 for x in v) == sum(x < 0 for x in v) == half:
        # The leading signs cancel. Scale the remaining exponential tails
        # together so asymmetric saturated observations remain distinguishable.
        nearest = min(abs(x) for x in v)
        return math.fsum(-math.copysign(math.exp(nearest - abs(x)) /
                                       (1 + math.exp(-abs(x))), x) for x in v)
    return total


def fit_offset(margins):
    """Only the 48 fit scores and known balance enter the intercept."""
    xs = sorted(float(m) for m in margins)
    require(len(xs) == 48 and all(math.isfinite(x) for x in xs), "expected 48 fit logits")
    lo, hi = -xs[-1], -xs[0]
    while lo < hi:
        mid = lo / 2 + hi / 2 if lo < 0 < hi else lo + (hi - lo) / 2
        if mid <= lo or mid >= hi:
            break
        residual = tanh_sum(xs, mid)
        if residual == 0:
            return mid or 0.0
        if residual < 0:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda b: abs(tanh_sum(xs, b))) or 0.0


def bce(pairs, logits):
    losses = [max(x, 0.0) + math.log1p(math.exp(-abs(x)))
              for p, n in pairs for x in (-logits[p], logits[n])]
    # Divide before summation. For extreme inputs normalize to avoid
    # intermediate overflow at the maximum representable finite value.
    maximum = max(losses)
    if maximum > sys.float_info.max / 2:
        return maximum * (math.fsum(x / maximum for x in losses) / len(losses))
    return math.fsum(x / len(losses) for x in losses)


def right_ids(pairs, logits, b):
    return {uid for p, n in pairs for uid, yes in ((p, True), (n, False))
            if (logits[uid] > -b) == yes}


def metrics(pairs, logits, b=0.0, reference=None):
    right = right_ids(pairs, logits, b)
    values = [(logits[p], logits[n]) for p, n in pairs]
    ordered = sum(p > n for p, n in values)
    tied = sum(p == n for p, n in values)
    # Completion at threshold t occupies [n,p). A maximum across pairs
    # occurs at a negative item's score, including ties at the left end.
    ceiling = max(sum(n <= t < p for p, n in values) for t in {n for _, n in values})
    out = {
        "cases": 2 * len(pairs),
        "pairs": len(pairs),
        "correct": len(right),
        "accuracy": len(right) / (2 * len(pairs)),
        "complete_pairs": sum(n <= -b < p for p, n in values),
        "ordered": ordered,
        "tied": tied,
        "reversed": len(pairs) - ordered - tied,
        "increasing_ceiling": ceiling,
    }
    if reference is None:
        out["bce"] = bce(pairs, logits)
    else:
        out["corrected_ids"] = sorted(right - reference)
        out["broken_ids"] = sorted(reference - right)
    return out


def benchmarks(group, val):
    untrained = controls(group) + ("q16_offset",)

    def maximum(arms, field):
        best = max(val[a][field] for a in arms)
        return {"value": best, "arms": [a for a in arms if val[a][field] == best]}

    return {
        "q16_ordered": val["q16"]["ordered"],
        "base_increasing_ceiling": maximum(("fp16", "q16"), "increasing_ceiling"),
        "offset_icl_correct": maximum(("q16_offset", "icl4", "icl8"), "correct"),
        "untrained_arms": list(untrained),
        "untrained_complete": maximum(untrained, "complete_pairs"),
        "untrained_correct": maximum(untrained, "correct"),
    }


def qualify(end, raw, refs):
    fit_checks = {"bce_below_0_35": end["bce"] < .35, "ordered_at_least_22": end["ordered"] >= 22}
    trained = all(fit_checks.values())
    gains = {
        "ordered_vs_q16": raw["ordered"] - refs["q16_ordered"],
        "complete_vs_base_ceiling": raw["complete_pairs"] - refs["base_increasing_ceiling"]["value"],
        "correct_vs_offset_icl": raw["correct"] - refs["offset_icl_correct"]["value"],
        "complete_vs_untrained": raw["complete_pairs"] - refs["untrained_complete"]["value"],
        "correct_vs_untrained": raw["correct"] - refs["untrained_correct"]["value"],
    }
    signal_checks = {
        "training_pass": trained,
        "ordered_gain_at_least_4": gains["ordered_vs_q16"] >= 4,
        "complete_gain_at_least_3": gains["complete_vs_base_ceiling"] >= 3,
        "correct_gain_at_least_6": gains["correct_vs_offset_icl"] >= 6,
    }
    signal = all(signal_checks.values())
    strong_checks = {
        "development_signal": signal,
        "strictly_more_complete": gains["complete_vs_untrained"] > 0,
        "strictly_more_correct": gains["correct_vs_untrained"] > 0,
    }
    return {
        "training_checks": fit_checks,
        "training_pass": trained,
        "gains": gains,
        "signal_checks": signal_checks,
        "development_signal": signal,
        "stronger_checks": strong_checks,
        "stronger_control": all(strong_checks.values()),
    }


def score_group(g, pairs, fit_values, val_values):
    train_pairs, val_pairs = pairs[g, "fit"], pairs[g, "val"]
    fit = {a: {str(step): metrics(train_pairs, fit_values[g, a, step]) for step in STEPS}
           for a in ADAPTERS}
    reference = right_ids(val_pairs, val_values[g, "q16", None], 0.0)
    val = {a: metrics(val_pairs, val_values[g, a, None], reference=reference)
           for a in ADAPTERS + controls(g)}
    for a, step in (("q16", 0), ("svd_lora", 25), ("plain_lora", 25)):
        fit_arm = "svd_lora" if a == "q16" else a
        b = fit_offset(fit_values[g, fit_arm, step].values())
        val[a + "_offset"] = {
            "offset": b,
            "fit_step": step,
            **metrics(val_pairs, val_values[g, a, None], b, reference),
        }
    refs = benchmarks(g, val)
    return {
        "fit": fit,
        "validation": val,
        "benchmarks": refs,
        "qualification": {a: qualify(fit[a]["25"], val[a], refs) for a in ADAPTERS},
    }


def evaluate(manifest, fits, results):
    pairs = index_manifest(manifest)
    fit_values = index_logits(fits, pairs, "fit")
    val_values = index_logits(results, pairs, "val")
    return {
        "scope": "development_only",
        "blind_locked": True,
        "holdout_qualified": False,
        "qualification_threshold": "raw_adapter_margin_gt_zero",
        "groups": {g: score_group(g, pairs, fit_values, val_values) for g in GROUPS},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("manifest", "fits", "results"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = evaluate(decode(args.manifest.read_text(encoding="utf-8")),
                          read_lines(args.fits), read_lines(args.results))
        print(json.dumps(report, indent=2, allow_nan=False))
    except (ValueError, OSError, ArithmeticError, RecursionError) as exc:
        print(f"score_duel.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
