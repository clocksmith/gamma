"""Frozen paired scorer. Run python3 judge/score.py rows.json verdict.json.

All effects and accuracies are fractions. A positive primary effect favors C.
A positive retention change means C did worse. Every seed has equal weight.
Exact decimal arithmetic keeps ties and inclusive cutoffs independent of rounding.
"""
from decimal import Decimal
from fractions import Fraction as F
from math import comb, isfinite
from pathlib import Path
from statistics import median
import argparse
import json
import sys

import numpy as np

KINDS = ("labels", "image")
N = 48
EFFECT = F(2, 100)
ALPHA = F(25, 1000)
SLICES = {
    "early": np.s_[:, :3],
    "last_step": np.s_[:, -1],
    "first_four_tasks": np.s_[:4, :],
    "second_four_tasks": np.s_[4:, :],
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def unique_fields(pairs):
    result = {}
    for name, value in pairs:
        check(name not in result, f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def invalid_constant(value):
    raise ValueError(f"non-finite JSON constant {value}")


def number(value, path):
    check(type(value) in (int, float, Decimal) and isfinite(float(value)),
          f"{path} must be a finite number")
    # Support ordinary floats in direct calls to score(), too.
    return F(str(value)) if type(value) is float else F(value)


def array(arm, field, shape, path):
    name = f"{path}.{field}"
    values = np.asarray(arm.get(field), dtype=object)
    check(values.shape == shape, f"{name} must have shape {shape}")
    for i, raw in enumerate(values.flat):
        x = number(raw, name)
        check(x >= 0 and (field != "accuracy" or x <= 1),
              f"{name} contains an out-of-range value")
        values.flat[i] = x
    return values


def mean(values):
    return sum(values, F(0)) / len(values)


def arm_summary(arm, path):
    check(type(arm) is dict, f"{path} must be an object")
    check(arm.get("reversible") is True, f"{path}.reversible must be true")
    for field, target in (("edits", 96), ("gradient_examples", 24576)):
        check(type(arm.get(field)) is int and arm[field] == target,
              f"{path}.{field} must be integer {target}")
    step = number(arm.get("max_step"), f"{path}.max_step")
    check(0 < step <= F(1, 16), f"{path}.max_step must be in (0, 0.0625]")
    curve = array(arm, "curve", (8, 12), path)
    accuracy = array(arm, "accuracy", (8, 12), path)
    retention = array(arm, "retention", (8,), path)
    result = {"loss": mean(curve.flat), "accuracy": mean(accuracy.flat),
              "retention": mean(retention.flat)}
    for label, selection in SLICES.items():
        result[label] = mean(curve[selection].flat)
    return result


def tail(wins, n):
    return F(sum(comb(n, k) for k in range(wins, n + 1)), 2 ** n)


def median_ci(values):
    # X_(r) through X_(n+1-r), largest r preserving >=95% two-sided coverage.
    n = len(values)
    rank = max(r for r in range(1, n // 2 + 1) if tail(n + 1 - r, n) <= F(1, 40))
    ordered = sorted(values)
    return {"lower": ordered[rank - 1], "upper": ordered[-rank],
            "ranks_1_based": [rank, n + 1 - rank],
            "coverage_at_least": 1 - 2 * tail(n + 1 - rank, n)}


def summarize(pairs):
    n = len(pairs)
    effects = [1 - c["loss"] / b["loss"] for b, c in pairs]
    retention = [c["retention"] / b["retention"] - 1 for b, c in pairs]
    wins = sum(e > 0 for e in effects)
    ties = effects.count(0)
    p = tail(wins, n)
    reduction, worsening = median(effects), median(retention)
    gates = {"median_reduction_at_least_0.02": reduction >= EFFECT,
             "p_at_most_0.025": p <= ALPHA,
             "median_retention_worsening_at_most_0.02": worsening <= EFFECT}
    diagnostics = {}
    for label in SLICES:
        values = [1 - c[label] / b[label] for b, c in pairs if b[label] > 0]
        diagnostics[label] = {
            "mean_loss_B": mean([b[label] for b, _ in pairs]),
            "mean_loss_C": mean([c[label] for _, c in pairs]),
            "median_relative_reduction": median(values) if len(values) == n else None,
            "zero_baselines": n - len(values),
        }
    return {
        "pass": all(gates.values()), "gates": gates, "n": n,
        "median_relative_reduction": reduction,
        "median_ci95": median_ci(effects),
        "sign_test": {"wins": wins, "ties": ties, "losses": n - wins - ties,
                      "nonwins": n - wins, "p_one_sided": p},
        "median_retention_worsening": worsening,
        "retention_worsening_ci95": median_ci(retention),
        "means": {arm: {field: mean([pair[i][field] for pair in pairs])
                        for field in ("loss", "accuracy", "retention")}
                  for i, arm in enumerate(("B", "C"))},
        "diagnostics": diagnostics,
    }


def score(rows):
    check(type(rows) is list and len(rows) == 2 * N, "expected a list of 96 rows")
    grouped = {kind: [] for kind in KINDS}
    seen = set()
    for i, row in enumerate(rows):
        path = f"rows[{i}]"
        check(type(row) is dict and row.get("kind") in KINDS,
              f"{path} needs kind labels or image")
        seed = row.get("seed")
        check(type(seed) is int and seed not in seen, f"{path} requires a unique integer seed")
        seen.add(seed)
        grouped[row["kind"]].append((path, row))
    check(all(len(group) == N for group in grouped.values()), "expected 48 rows of each kind")
    results = {}
    for kind, group in grouped.items():
        pairs = []
        for path, row in group:
            b, c = (arm_summary(row.get(arm), f"{path}.{arm}") for arm in ("B", "C"))
            for field in ("loss", "retention"):
                check(b[field] > 0, f"{path}.B mean {field} is zero, relative effect undefined")
            pairs.append((b, c))
        results[kind] = summarize(pairs)
    return {"pass": all(r["pass"] for r in results.values()),
            "valid": True, "errors": [], "kinds": results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rows", type=Path)
    parser.add_argument("verdict", type=Path)
    args = parser.parse_args()
    if args.rows.resolve() == args.verdict.resolve():
        parser.error("use distinct input and output paths")
    try:
        rows = json.loads(args.rows.read_text(encoding="utf-8"), parse_float=Decimal,
                          parse_constant=invalid_constant, object_pairs_hook=unique_fields)
        verdict = score(rows)
        output = json.dumps(verdict, default=float, allow_nan=False, indent=2)
    except (OSError, ValueError, TypeError, OverflowError, RecursionError) as exc:
        verdict = {"pass": False, "valid": False, "errors": [str(exc)], "kinds": {}}
        output = json.dumps(verdict, indent=2)
    args.verdict.write_text(output + "\n", encoding="utf-8")
    return 0 if verdict["valid"] else 2


if __name__ == "__main__":
    sys.exit(main())
