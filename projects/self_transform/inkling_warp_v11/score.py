#!/usr/bin/env python3
"""Score four paired tasks using fit and validation records only.

Usage: python3 score.py data.json margins.jsonl
The JSON report goes to stdout. Invalid input produces exit 2 and no report.
"""
import argparse
import json
import math
from pathlib import Path
import sys


TASKS = ("S1", "S2", "S3", "S4")
PAIR_COUNTS = {"fit": 24, "val": 16}
ARMS = ("fp16", "q16", "icl4", "icl8")
DATA_KEYS = {"id", "task", "split", "pair", "text", "gold", "cell"}
MARGIN_KEYS = {"id", "arm", "margin"}


def require(valid, message):
    if not valid:
        raise ValueError(message)


def no_duplicate_keys(items):
    obj = {}
    for key, value in items:
        require(key not in obj, f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def invalid_number(token):
    raise ValueError(f"nonfinite number {token}")


def decode(text):
    return json.loads(text, object_pairs_hook=no_duplicate_keys,
                      parse_constant=invalid_number)


def read_lines(path):
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            try:
                yield decode(line)
            except ValueError as exc:
                raise ValueError(f"margins line {number}: {exc}") from exc


def nonblank(value):
    return type(value) is str and bool(value.strip())


def valid_id(value):
    return type(value) is int or nonblank(value)


def index_data(rows):
    """Index pairs locally to (task, split). IDs are unique across all rows."""
    require(type(rows) is list, "data must be a JSON array")
    groups = {(t, s): {} for t in TASKS for s in PAIR_COUNTS}
    expected = set()
    seen = set()
    for i, row in enumerate(rows, 1):
        prefix = f"data record {i}: "
        require(type(row) is dict and row.keys() == DATA_KEYS, prefix + "invalid keys")
        uid, task, split = row["id"], row["task"], row["split"]
        pair, gold = row["pair"], row["gold"]
        require(valid_id(uid), prefix + "invalid id")
        require(uid not in seen, prefix + "duplicate id")
        seen.add(uid)
        require(task in TASKS, prefix + "invalid task")
        require(split in ("fit", "val"), prefix + "invalid split")
        require(type(pair) is int, prefix + "pair must be an integer")
        require(gold in ("YES", "NO"), prefix + "invalid gold")
        require(nonblank(row["text"]) and nonblank(row["cell"]),
                prefix + "text and cell must be nonblank strings")
        labels = groups[task, split].setdefault(pair, {})
        require(gold not in labels, prefix + "duplicate label in pair")
        labels[gold] = uid
        for arm in (ARMS if split == "val" else ("q16",)):
            expected.add((uid, arm))
    for (task, split), pairs in groups.items():
        require(len(pairs) == PAIR_COUNTS[split], f"{task} {split}: wrong pair count")
        require(all(len(labels) == 2 for labels in pairs.values()),
                f"{task} {split}: incomplete pair")
    return groups, expected


def index_margins(rows, expected):
    scores = {}
    for i, row in enumerate(rows, 1):
        prefix = f"margins line {i}: "
        require(type(row) is dict and row.keys() == MARGIN_KEYS, prefix + "invalid keys")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        require(valid_id(uid) and arm in ARMS, prefix + "invalid id or arm")
        key = uid, arm
        require(key in expected, prefix + "unexpected id or arm for split")
        require(key not in scores, prefix + "duplicate id and arm")
        require(type(margin) in (int, float), prefix + "margin must be numeric")
        try:
            score = float(margin)
        except OverflowError:
            raise ValueError(prefix + "margin out of range") from None
        require(math.isfinite(score), prefix + "nonfinite margin")
        scores[key] = score
    require(len(scores) == len(expected),
            f"missing {len(expected) - len(scores)} required margins")
    return scores


def log_sigmoid(z):
    return min(z, 0.0) - math.log1p(math.exp(-abs(z)))


def fit_intercept(margins):
    """Fit the balanced logistic intercept at fixed slope +1.

    The likelihood equation is sum(sigmoid(m+b)) = N/2. Move the top
    half to the right as complementary probabilities. Scaling both sides
    by their largest term preserves comparisons even in saturated tails.
    """
    xs = sorted(margins)
    n = len(xs) // 2
    require(n > 0 and len(xs) == 2 * n and all(math.isfinite(x) for x in xs),
            "intercept requires finite scores for balanced pairs")

    def equation(b):
        lower = [log_sigmoid(x + b) for x in xs[:n]]
        upper = [log_sigmoid(-(x + b)) for x in xs[n:]]
        scale = max(lower[-1], upper[0])
        return math.fsum([math.exp(z - scale) for z in lower] +
                         [-math.exp(z - scale) for z in upper])

    lo, hi = -xs[-1], -xs[0]
    while lo < hi:
        mid = (lo / 2 + hi / 2 if lo < 0 < hi else lo + (hi - lo) / 2)
        if mid <= lo or mid >= hi:
            break
        delta = equation(mid)
        if delta == 0:
            return mid or 0.0
        if delta < 0:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda b: abs(equation(b))) or 0.0


def metrics(pairs, intercept=0.0):
    """Each entry is (gold YES margin, gold NO margin).

    YES iff m > t for increasing or m < t for decreasing. If a threshold
    completes any pairs, it can move to the nearest completed NO score
    without losing those pairs. Testing all NO scores therefore suffices.
    A common intercept moves the zero cutoff but preserves ranks and ceilings.
    """
    cutoff = -intercept
    yes_to_no = sum(p <= cutoff for p, n in pairs)
    no_to_yes = sum(n > cutoff for p, n in pairs)
    ordered = sum(p > n for p, n in pairs)
    tied = sum(p == n for p, n in pairs)
    candidates = {n for p, n in pairs}
    return {
        "correct": 2 * len(pairs) - yes_to_no - no_to_yes,
        "yes_to_no": yes_to_no,
        "no_to_yes": no_to_yes,
        "complete_pairs": sum(n <= cutoff < p for p, n in pairs),
        "ordered": ordered,
        "tied": tied,
        "reversed": len(pairs) - ordered - tied,
        "increasing_ceiling": max(sum(n <= t < p for p, n in pairs)
                                  for t in candidates),
        "decreasing_ceiling": max(sum(p < t <= n for p, n in pairs)
                                  for t in candidates),
    }


def score(data, margins):
    groups, expected = index_data(data)
    scores = index_margins(margins, expected)
    tasks = {}
    for task in TASKS:
        fit = [scores[uid, "q16"] for pair in groups[task, "fit"].values()
               for uid in pair.values()]
        intercept = fit_intercept(fit)
        val = groups[task, "val"].values()
        pairs = {arm: [(scores[row["YES"], arm], scores[row["NO"], arm])
                       for row in val] for arm in ARMS}
        arms = {arm: metrics(pairs[arm]) for arm in ARMS}
        arms["q16_intercept"] = metrics(pairs["q16"], intercept)
        best_icl = max(arms[a]["complete_pairs"] for a in ("icl4", "icl8"))
        checks = {}
        for arm in ("fp16", "q16"):
            checks[arm + "_ordered_le_10"] = arms[arm]["ordered"] <= 10
            checks[arm + "_increasing_ceiling_le_9"] = arms[arm]["increasing_ceiling"] <= 9
        checks["max_icl_complete_le_10"] = best_icl <= 10
        tasks[task] = {
            "fit_pairs": PAIR_COUNTS["fit"],
            "val_pairs": PAIR_COUNTS["val"],
            "q16_intercept": intercept,
            "fit_expected_yes": math.fsum(math.exp(log_sigmoid(m + intercept))
                                          for m in sorted(fit)),
            "arms": arms,
            "max_icl_complete": best_icl,
            "checks": checks,
            "passed": all(checks.values()),
        }
    return {"blind_locked": True,
            "eligible_to_train": all(task["passed"] for task in tasks.values()),
            "tasks": tasks}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("data", type=Path)
    parser.add_argument("margins", type=Path)
    args = parser.parse_args()
    try:
        result = score(decode(args.data.read_text(encoding="utf-8")),
                       read_lines(args.margins))
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"score.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
