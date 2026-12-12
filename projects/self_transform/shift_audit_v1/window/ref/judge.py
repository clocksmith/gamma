"""Independent scoring and sliding-window Huber oracle for Bike.

Run python3 ref/judge.py results.json verdict.json from the window directory.
Rejections are written to the verdict file and return exit status 1.
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
from statistics import median

import numpy as np
from scipy.linalg import cho_factor, cho_solve, solve


NAMES = tuple(f"bike_{i:02d}" for i in range(1, 13))
BASELINES = ("exact", "woodbury")
ARMS = ("dual",) + BASELINES
GATES = {"audit": Fraction(5, 4), "total": Fraction(11, 10)}


def _huber(residual):
    absolute = np.abs(residual)
    quadratic = np.minimum(absolute, 0.2)
    return float(np.sum(0.5 * quadratic**2 + 0.2 * (absolute - quadratic)))


def oracle(X, y, p, b):
    """Rebuild each training window and score the next batch before observing it.

    The fixed predictor retains the first window's Cholesky preconditioner.
    Every subsequent window takes one step with exact quadratic line search.
    """
    for size in (p, b):
        if isinstance(size, bool) or not isinstance(size, (int, np.integer)) or size < 1:
            raise ValueError("p and b must be positive integers")
    p, b = int(p), int(b)
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    width = p * b
    if X.ndim != 2 or X.shape[1] == 0 or y.shape != (len(X),) or len(X) < width:
        raise ValueError("Invalid feature, target or prefix dimensions")
    if not np.isfinite(X).all() or not np.isfinite(y).all():
        raise ValueError("Nonfinite input to oracle")
    ridge = 10.0 * np.eye(X.shape[1])
    live_loss = fixed_loss = 0.0
    for start in range(width, len(X), b):
        prev = slice(start - width, start)
        train = X[prev]
        A = ridge + train.T @ train
        B = train.T @ y[prev]
        live = solve(A, B, assume_a="pos")
        if start == width:
            initial = cho_factor(A)
            fixed = live.copy()
        else:
            g = B - A @ fixed
            v = cho_solve(initial, g)
            denom = v @ (A @ v)
            if denom != 0.0:
                fixed += ((g @ v) / denom) * v
        now = slice(start, start + b)
        live_loss += _huber(y[now] - X[now] @ live)
        fixed_loss += _huber(y[now] - X[now] @ fixed)
    if not (math.isfinite(live_loss) and math.isfinite(fixed_loss)):
        raise ValueError("Nonfinite Huber loss")
    return live_loss, fixed_loss


def _fields(obj, fields, path):
    if type(obj) is not dict or set(obj) != set(fields):
        raise ValueError(f"{path} must contain exactly {', '.join(fields)}")


def _number(value, path):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{path} must be finite numeric")
    return float(value)


def _timings(values, path):
    if type(values) is not list or len(values) != 7 or any(type(v) is not int or v <= 0 for v in values):
        raise ValueError(f"{path} needs seven positive integers")


def _case(row, index):
    _fields(row, ("name", "truth", "fixed", "common_ns", "arms"), f"row {index}")
    name = row["name"]
    if name not in NAMES:
        raise ValueError(f"Invalid bike name at row {index}")
    truth = _number(row["truth"], name + ".truth")
    fixed = _number(row["fixed"], name + ".fixed")
    if min(truth, fixed) < 0:
        raise ValueError(name + " has a negative loss")
    outcome = truth <= 0.98 * fixed
    tolerance = 1e-7 * max(1.0, abs(truth))
    common = row["common_ns"]
    _timings(common, name + ".common_ns")
    _fields(row["arms"], ARMS, name + ".arms")

    times = {kind: {} for kind in GATES}
    checks = {}
    errors = []
    for arm in ARMS:
        path = f"{name}.{arm}"
        entry = row["arms"][arm]
        fields = ["decision", "lower", "ns"]
        if arm == "dual":
            fields.append("upper")
        _fields(entry, fields, path)
        if type(entry["decision"]) is not bool:
            raise ValueError(path + ".decision must be boolean")
        correct = entry["decision"] == outcome
        if not correct:
            errors.append(path + " incorrect decision")
        lower = _number(entry["lower"], path + ".lower")
        valid = lower <= truth + tolerance
        if not valid:
            errors.append(path + " invalid lower bound")
        if arm == "dual" and entry["upper"] is not None:
            upper = _number(entry["upper"], path + ".upper")
            if upper < truth - tolerance:
                valid = False
                errors.append(path + " invalid upper bound")
        checks[arm] = {"correct": correct, "valid_bound": valid}
        samples = entry["ns"]
        _timings(samples, path + ".ns")
        times["audit"][arm] = median(samples)
        times["total"][arm] = median([t + c for t, c in zip(samples, common)])

    case = {"name": name, "outcome": outcome, "checks": checks,
            "fallback": row["arms"]["dual"]["upper"] is None}
    for kind, ns in times.items():
        fastest = min(BASELINES, key=ns.get)
        ratio = ns[fastest] / ns["dual"]
        if not math.isfinite(ratio) or ratio <= 0:
            raise ValueError(name + " speedup outside floating point range")
        case[kind] = {"median_ns": ns, "fastest": fastest, "speedup": ratio}
    return case, errors


def _summary(cases, kind):
    ratios = []
    for case in cases:
        timing = case[kind]
        ns = timing["median_ns"]
        ratios.append(Fraction(ns[timing["fastest"]], ns["dual"]))
    # Avoid rounding at the gate for the mean of the 6th and 7th ratios.
    middle = median(ratios)
    return {"count": len(ratios), "median": float(middle),
            "geomean": math.exp(math.fsum(math.log(r) for r in ratios) / len(ratios)),
            "worst": float(min(ratios)), "worst_case": cases[ratios.index(min(ratios))]["name"],
            "wins": sum(r > 1 for r in ratios), "ties": sum(r == 1 for r in ratios),
            "threshold": float(GATES[kind]), "pass": middle >= GATES[kind]}


def _reject(reason):
    return {"pass": False, "errors": [reason], "domains": {}}


def score(rows):
    """Check all bounds and decisions. Either outcome may occur zero times."""
    if type(rows) is not list or len(rows) != len(NAMES):
        return _reject("Expected 12 bike cases")
    by_name, errors = {}, []
    try:
        for i, row in enumerate(rows):
            case, failures = _case(row, i)
            name = case["name"]
            if name in by_name:
                return _reject("Duplicate name " + name)
            by_name[name] = case
            errors.extend(failures)
        cases = [by_name[name] for name in NAMES]
        yes = sum(c["outcome"] for c in cases)
        report = {"count": len(cases), "true": yes, "false": len(cases)-yes,
                  "fallbacks": sum(c["fallback"] for c in cases), "cases": cases}
        report["arms"] = {
            a: {key: sum(c["checks"][a][key] for c in cases)
                for key in ("correct", "valid_bound")}
            for a in ARMS
        }
        for kind in GATES:
            result = report[kind] = _summary(cases, kind)
            if not result["pass"]:
                errors.append(f"{kind} median speedup below {result['threshold']}")
        return {"pass": not errors, "errors": errors, "domains": {"bike": report}}
    except (ValueError, OverflowError) as exc:
        return _reject(str(exc))


def _unique(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError("Duplicate JSON key " + key)
        obj[key] = value
    return obj


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("results", type=Path)
    parser.add_argument("verdict", type=Path)
    args = parser.parse_args()
    if args.results.resolve() == args.verdict.resolve():
        parser.error("Use separate paths for results and verdict")
    try:
        result = score(json.loads(args.results.read_text(encoding="utf-8"), object_pairs_hook=_unique))
    except (ValueError, OSError, RecursionError) as exc:
        result = _reject(str(exc))
    args.verdict.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
