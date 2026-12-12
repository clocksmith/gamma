"""Score ordered, held-out cases. Usage: python3 score.py cases.json policies.json verdict.json

A valid run exits zero even when a performance gate fails. Read 'overall_pass'.
transitions.json, beside the verdict, contains only aggregated event counts.
"""
import argparse
import json
from pathlib import Path
import re

import numpy as np

LANGUAGES = ("en", "de", "es")
SPECIALISTS = ("de", "es")
ARMS = ("base",) + tuple(
    f"{lang}_{kind}" for lang in SPECIALISTS for kind in ("fixed", "program", "adapter")
)
SENTENCES, CONTEXTS, LABELS = 384, 729, 27
BLOCK_SIZE, RESAMPLES, TAIL, SEED = 12, 20_000, 0.0125, 20261212


def unique_keys(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON object key")
        result[key] = value
    return result


def check_keys(obj, expected, field):
    if type(obj) is not dict or set(obj) != set(expected):
        raise ValueError(f"{field} must contain exactly {', '.join(expected)}")


def integers(values, limit, field):
    if type(values) is not list or any(
        type(v) is not int or not 0 <= v < limit for v in values
    ):
        raise ValueError(f"{field} must be a list of integers from 0 to {limit-1}")
    return values


def validate(cases, policies):
    check_keys(cases, LANGUAGES, "cases")
    check_keys(policies, ARMS, "policies")
    for arm in ARMS:
        if len(integers(policies[arm], LABELS, arm)) != CONTEXTS:
            raise ValueError(f"{arm} must have {CONTEXTS} predictions")
    for lang in LANGUAGES:
        rows = cases[lang]
        if type(rows) is not list or len(rows) != SENTENCES:
            raise ValueError(f"{lang} requires {SENTENCES} ordered sentences")
        seen = set()
        for index, row in enumerate(rows):
            name = f"{lang}[{index}]"
            check_keys(row, ("id", "x", "y"), name)
            uid = row["id"]
            if type(uid) is not str or not re.fullmatch(r"[a-fA-F0-9]{64}", uid):
                raise ValueError(f"invalid id at {name}")
            if uid.lower() in seen:
                raise ValueError(f"duplicate sentence id at {name}")
            seen.add(uid.lower())
            x = integers(row["x"], CONTEXTS, name + ".x")
            y = integers(row["y"], LABELS, name + ".y")
            if len(x) != len(y) or len(x) < 40:
                raise ValueError(f"expected equal lengths >= 40 at {name}")


def tally(rows, predictions):
    # Each block is a contiguous group in input order. Do not shuffle or sort.
    sizes = np.array([len(row["x"]) for row in rows], dtype=np.int64)
    block_totals = sizes.reshape(-1, BLOCK_SIZE).sum(axis=1)
    starts = np.cumsum(block_totals) - block_totals
    x = np.concatenate([row["x"] for row in rows])
    y = np.concatenate([row["y"] for row in rows])
    total = len(y)
    freq = np.bincount(x * LABELS + y, minlength=CONTEXTS * LABELS)
    indices = np.flatnonzero(freq)
    contexts, targets = np.divmod(indices, LABELS)
    base = predictions["base"][contexts]
    base_hits = base == targets
    base_correct = int(freq[indices][base_hits].sum())
    scores, blocks, transitions = {}, {}, {}
    for arm, policy in predictions.items():
        hits = policy[x] == y
        blocks[arm] = np.add.reduceat(hits.astype(np.int64), starts)
        correct = int(blocks[arm].sum())
        pred = policy[contexts]
        same = pred == base
        # A prediction differing from base can never be jointly correct.
        categories = (
            (~same & (pred == targets)),
            (~same & base_hits),
            (~same & ~base_hits & (pred != targets)),
            same,
        )
        counts = freq[indices]
        groups = np.column_stack([counts * cat for cat in categories])
        corrected, regressed, wrong_to_wrong, unchanged = map(int, groups.sum(axis=0))
        if (corrected + regressed + wrong_to_wrong + unchanged != total or
                corrected - regressed != correct - base_correct):
            raise RuntimeError("inconsistent paired counts")
        scores[arm] = {
            "correct": correct, "total": total, "accuracy": correct / total,
            "accuracy_pct": 100 * correct / total,
            "delta_vs_base_pp": 100 * (corrected - regressed) / total,
            "corrected": corrected, "regressed": regressed,
            "wrong_to_wrong": wrong_to_wrong, "unchanged": unchanged,
        }
        transitions[arm] = np.column_stack((contexts, targets, base, pred, groups)).tolist()
    return scores, block_totals, blocks, transitions


def paired_comparison(weights, sampled_totals, a, b, total, threshold_bp, require_positive):
    diff = a - b
    net = int(diff.sum())
    draws = 100.0 * (weights @ diff) / sampled_totals
    lower, upper = np.quantile(draws, [TAIL, 1 - TAIL], method="linear")
    # Exact rational comparisons, including at the allowed regression boundaries.
    point_ok = net * 10_000 >= threshold_bp * total
    lower_ok = bool(lower > 0)
    return {
        "net_correct": net, "total": total, "delta_pp": 100 * net / total,
        "minimum_pp": threshold_bp / 100, "point_pass": point_ok,
        "lower_pp": float(lower), "upper_pp": float(upper),
        "require_positive_lower": require_positive,
        "lower_positive": lower_ok,
        "pass": point_ok and (not require_positive or lower_ok),
    }


def evaluate(cases, policies):
    validate(cases, policies)
    predictions = {name: np.asarray(policies[name], dtype=np.int64) for name in ARMS}
    report = {
        "metric": "Top-1 micro accuracy, pooling all positions per language",
        "paired_counts": "Against base. Unchanged means identical predicted label.",
        "bootstrap": {
            "method": "Sample nonoverlapping contiguous blocks in source order with replacement. Recompute pooled micro differences on the same blocks for both arms.",
            "block_sentences": BLOCK_SIZE, "blocks_per_draw": SENTENCES // BLOCK_SIZE,
            "resamples": RESAMPLES, "quantiles": [TAIL, 1 - TAIL], "interpolation": "linear",
            "seed": SEED, "generator": "PCG64", "language_order": list(LANGUAGES),
        },
        "scores": {}, "gates": {lang: {} for lang in SPECIALISTS},
        "transitions_file": "transitions.json",
    }
    transitions = {
        "columns": ["context", "true_target", "base_prediction", "arm_prediction",
                    "corrected", "regressed", "wrong_to_wrong", "unchanged"],
        "by_language": {},
    }
    rng = np.random.Generator(np.random.PCG64(SEED))
    for lang in LANGUAGES:
        scores, totals, blocks, paired = tally(cases[lang], predictions)
        report["scores"][lang] = scores
        transitions["by_language"][lang] = paired
        n = len(totals)
        selected = rng.integers(0, n, size=(RESAMPLES, n), dtype=np.int64)
        weights = np.zeros_like(selected)
        np.add.at(weights, (np.arange(RESAMPLES)[:, None], selected), 1)
        sampled_totals = weights @ totals
        for spec in SPECIALISTS:
            program = f"{spec}_program"
            comparisons = (
                (("base", 100, True), (f"{spec}_fixed", 25, True),
                 (f"{spec}_adapter", -50, False))
                if spec == lang else (("base", -100, False),)
            )
            report["gates"][spec][lang] = {
                ref: paired_comparison(
                    weights, sampled_totals, blocks[program], blocks[ref],
                    int(totals.sum()), minimum_bp, positive
                )
                for ref, minimum_bp, positive in comparisons
            }
    report["program_pass"] = {
        spec: all(c["pass"] for group in tests.values() for c in group.values())
        for spec, tests in report["gates"].items()
    }
    report["overall_pass"] = all(report["program_pass"].values())
    return report, transitions


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("cases", "policies", "verdict"):
        parser.add_argument(field, type=Path)
    args = parser.parse_args()
    sidecar = args.verdict.with_name("transitions.json")
    paths = [args.cases, args.policies, args.verdict, sidecar]
    if len({p.resolve() for p in paths}) != len(paths):
        parser.error("use distinct input, verdict and transitions.json paths")
    try:
        data = [json.loads(p.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
                for p in paths[:2]]
        report, transitions = evaluate(*data)
        sidecar.write_text(json.dumps(transitions, separators=(",", ":"), allow_nan=False)
                           + "\n", encoding="utf-8")
        args.verdict.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n",
                                encoding="utf-8")
    except (OSError, ValueError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
