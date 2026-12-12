"""Independent, pre-specified audit of the two-domain ridge experiment.

Use python3 ref/judge.py results.json verdict.json from the audit directory.
The CLI writes a JSON verdict and exits 0 on success or 1 on rejection.
"""
import argparse
import json
import math
from pathlib import Path
from statistics import median

import numpy as np
from scipy.linalg import solve


DOMAINS = ("mnist", "har")
BASELINES = ("exact", "prefix", "woodbury")
ARMS = ("dual",) + BASELINES
THRESHOLDS = {"audit": 1.25, "total": 1.10}


def oracle(X, y, p, b):
    """Return (live cumulative SSE, fixed cumulative SSE) after p batches."""
    for label, size in (("p", p), ("b", b)):
        if isinstance(size, bool) or not isinstance(size, (int, np.integer)) or size <= 0:
            raise ValueError(f"{label} must be a positive integer")
    p, b = int(p), int(b)
    X = np.asarray(X, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    if X.ndim != 2 or not X.shape[1] or y.shape != (len(X),) or p * b > len(X):
        raise ValueError("Invalid X, y, or prefix shape")
    if not (np.isfinite(X).all() and np.isfinite(y).all()):
        raise ValueError("Nonfinite input")

    start = p * b
    initial = X[:start]
    A0 = 10.0 * np.eye(X.shape[1]) + initial.T @ initial
    A = A0.copy()
    B = initial.T @ y[:start]
    live = solve(A, B, assume_a="pos")
    fixed = live.copy()
    truth_sse = fixed_sse = 0.0
    for j, i in enumerate(range(start, len(X), b), 1):
        block, target = X[i:i+b], y[i:i+b]
        residual = target - block @ live
        fixed_residual = target - block @ fixed
        truth_sse += float(residual @ residual)
        fixed_sse += float(fixed_residual @ fixed_residual)
        if i + b < len(X):
            A += block.T @ block
            B += block.T @ target
            live = solve(A, B, assume_a="pos")
            fixed += (p / (p + j)) * solve(A0, block.T @ fixed_residual, assume_a="pos")
    if not (math.isfinite(truth_sse) and math.isfinite(fixed_sse)):
        raise ValueError("Nonfinite oracle SSE")
    return truth_sse, fixed_sse


def _fields(obj, expected, path):
    if type(obj) is not dict or set(obj) != set(expected):
        raise ValueError(f"{path} must have exactly {', '.join(expected)}")


def _number(value, path):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{path} must be a finite number")
    return float(value)


def _times(times, path):
    if type(times) is not list or len(times) != 7 or any(type(t) is not int or t <= 0 for t in times):
        raise ValueError(f"{path} must contain seven positive integer timings")


def _case(row, index):
    _fields(row, ("name", "truth", "fixed", "arms", "common_ns"), f"row {index}")
    name = row["name"]
    if type(name) is not str or not name.startswith(("mnist_", "har_")):
        raise ValueError(f"row {index} has an invalid name")
    domain, suffix = name.split("_", 1)
    if not suffix.strip():
        raise ValueError(f"row {index} has an empty case identifier")
    truth = _number(row["truth"], f"{name}.truth")
    fixed = _number(row["fixed"], f"{name}.fixed")
    if min(truth, fixed) < 0:
        raise ValueError(f"{name} has negative SSE")
    outcome = truth <= 0.98 * fixed
    common = row["common_ns"]
    _times(common, f"{name}.common_ns")
    _fields(row["arms"], ARMS, f"{name}.arms")

    timings = {kind: {} for kind in THRESHOLDS}
    failures = []
    checks = {}
    for arm in ARMS:
        info = row["arms"][arm]
        path = f"{name}.{arm}"
        _fields(info, ("lower", "decision", "ns"), path)
        lower = _number(info["lower"], path + ".lower")
        if type(info["decision"]) is not bool:
            raise ValueError(f"{path}.decision must be boolean")
        checks[arm] = {
            "correct": info["decision"] == outcome,
            "valid_bound": lower <= truth + 1e-7 * max(1.0, abs(truth)),
        }
        if not checks[arm]["correct"]:
            failures.append(f"{path} incorrect decision")
        if not checks[arm]["valid_bound"]:
            failures.append(f"{path} invalid lower bound")
        times = info["ns"]
        _times(times, path + ".ns")
        timings["audit"][arm] = median(times)
        timings["total"][arm] = median([t + c for t, c in zip(times, common)])

    case = {"name": name, "outcome": outcome, "checks": checks}
    for kind, ns in timings.items():
        fastest = min(BASELINES, key=ns.get)
        speedup = ns[fastest] / ns["dual"]
        if not math.isfinite(speedup) or speedup <= 0:
            raise ValueError(f"{name} speedup out of range")
        case[kind] = {"median_ns": ns, "fastest": fastest, "speedup": speedup}
    return domain, case, failures


def _summary(cases, kind):
    ratios = [c[kind]["speedup"] for c in cases]
    middle = median(ratios)
    if not math.isfinite(middle):
        raise ValueError("Median speedup out of range")
    return {
        "median": middle,
        "geomean": math.exp(math.fsum(map(math.log, ratios)) / len(ratios)),
        "worst": min(ratios),
        "worst_case": cases[ratios.index(min(ratios))]["name"],
        "wins": sum(r > 1 for r in ratios),
        "ties": sum(r == 1 for r in ratios),
        "count": len(ratios),
        "threshold": THRESHOLDS[kind],
        "pass": middle >= THRESHOLDS[kind],
    }


def _reject(message):
    return {"pass": False, "errors": [message], "domains": {}}


def score(rows):
    """Validate all cases and gate the median of per-case paired speedups."""
    if type(rows) is not list or len(rows) != 24:
        return _reject("Expected a list of 24 cases")
    seen = set()
    groups = {d: [] for d in DOMAINS}
    errors = []
    try:
        for i, row in enumerate(rows):
            domain, case, failures = _case(row, i)
            if case["name"] in seen:
                return _reject("Duplicate name " + case["name"])
            seen.add(case["name"])
            groups[domain].append(case)
            errors.extend(failures)
        if any(len(cases) != 12 for cases in groups.values()):
            return _reject("Expected 12 cases per domain")
        positives = sum(c["outcome"] for cases in groups.values() for c in cases)
        if positives in (0, 24):
            errors.append("Expected both outcomes across the combined cases")

        domains = {}
        for domain, cases in groups.items():
            yes = sum(c["outcome"] for c in cases)
            report = {"count": len(cases), "true": yes, "false": len(cases) - yes, "cases": cases}
            report["arms"] = {
                arm: {key: sum(c["checks"][arm][key] for c in cases)
                      for key in ("correct", "valid_bound")}
                for arm in ARMS
            }
            for kind in THRESHOLDS:
                report[kind] = _summary(cases, kind)
                if not report[kind]["pass"]:
                    errors.append(f"{domain} {kind} median speedup below {THRESHOLDS[kind]}")
            domains[domain] = report
        return {"pass": not errors, "errors": errors, "domains": domains}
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
        parser.error("Use different input and output paths")
    try:
        result = score(json.loads(args.results.read_text(encoding="utf-8"), object_pairs_hook=_unique))
    except (ValueError, OSError, RecursionError) as exc:
        result = _reject(str(exc))
    args.verdict.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    return 0 if result["pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
