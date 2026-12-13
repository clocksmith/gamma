#!/usr/bin/env python3
"""Offline scorer for two specialists. Exit 0 for pass, 1 for fail, 2 for invalid."""
import json
import re
import sys
from fractions import Fraction
from math import comb

TASKS = ("strict-range-string", "tensor-byte-range")
ARMS = ("base", "lora", "trajectory")
RETENTION = "retention"
RANGE = re.compile(r"bytes=([0-9]+)-([0-9]+)")


class Invalid(ValueError):
    pass


def unique_object(pairs):
    obj = {}
    for key, val in pairs:
        if key in obj:
            raise Invalid("duplicate JSON key")
        obj[key] = val
    return obj


def reject_constant(_):
    raise Invalid("invalid JSON constant")


def parse(data):
    # json.loads otherwise silently accepts NaN, Infinity and repeated keys.
    return json.loads(data, object_pairs_hook=unique_object, parse_constant=reject_constant)


def load_json(data, location):
    try:
        return parse(data)
    except (ValueError, RecursionError):
        raise Invalid(f"{location}: invalid JSON or duplicate key") from None


def require(test, message):
    if not test:
        raise Invalid(message)


def identifier(value):
    return isinstance(value, str) and bool(value.strip())


def read_cases(path):
    with open(path, encoding="utf-8") as f:
        rows = load_json(f.read(), "cases")
    require(isinstance(rows, list), "cases must be an array")
    groups = {task: {} for task in (*TASKS, RETENTION)}
    seen = set()
    for i, row in enumerate(rows, 1):
        loc = f"case {i}"
        require(isinstance(row, dict) and set(row) == {"id", "task", "messages", "expected"},
                f"{loc}: incorrect fields")
        key, task, messages, expected = (row[k] for k in ("id", "task", "messages", "expected"))
        require(identifier(key) and key not in seen, f"{loc}: invalid or duplicate ID")
        require(task in (*TASKS, RETENTION), f"{loc}: unknown task")
        require(isinstance(messages, list) and messages and all(
            isinstance(msg, dict) and identifier(msg.get("role"))
            and isinstance(msg.get("content"), str) for msg in messages),
            f"{loc}: invalid chat messages")
        require(isinstance(expected, str), f"{loc}: expected must be a string")
        if task in TASKS:
            require(RANGE.fullmatch(expected), f"{loc}: invalid expected range")
        seen.add(key)
        groups[task][key] = expected
    require(all(len(groups[t]) == 24 for t in TASKS) and len(groups[RETENTION]) == 8,
            "need 24 cases per specialist and 8 shared retention cases")
    return groups


def read_predictions(path, cases):
    needed = {(task, arm, key) for task in TASKS for arm in ARMS
              for key in (*cases[task], *cases[RETENTION])}
    predictions = {}
    with open(path, encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            loc = f"prediction line {i}"
            row = load_json(line, loc)
            require(isinstance(row, dict) and set(row) == {"id", "task", "arm", "text"}
                    and all(isinstance(v, str) for v in row.values()),
                    f"{loc}: incorrect fields or non-string values")
            index = (row["task"], row["arm"], row["id"])
            require(index in needed, f"{loc}: invalid task, arm or ID")
            require(index not in predictions, f"{loc}: duplicate prediction")
            predictions[index] = row["text"]
    require(len(predictions) == len(needed),
            f"missing {len(needed) - len(predictions)} predictions")
    return predictions


def primary(text, expected):
    raw = text.strip()
    try:
        decoded = parse(raw)
    except (ValueError, RecursionError):
        decoded = None
    start, end = RANGE.fullmatch(expected).groups()
    runs = iter(re.findall(r"[0-9]+", raw))
    return {
        "exact": isinstance(decoded, str) and decoded == expected,
        "valid_bare_range": isinstance(decoded, str) and bool(RANGE.fullmatch(decoded)),
        "unquoted_raw_range": bool(RANGE.fullmatch(raw)),
        "ordered_endpoints": start in runs and end in runs,
    }


def sign_p(wins, losses):
    n = wins + losses
    return Fraction(sum(comb(n, k) for k in range(wins, n + 1)), 2 ** n)


def holm(p_values):
    adjusted = {}
    floor = Fraction(0)
    for i, key in enumerate(sorted(p_values, key=p_values.get)):
        floor = max(floor, min(Fraction(1), (len(p_values) - i) * p_values[key]))
        adjusted[key] = floor
    return adjusted


def compare(candidate, reference):
    better, worse = sorted(candidate - reference), sorted(reference - candidate)
    return {"corrections": better, "regressions": worse, "net": len(better) - len(worse)}


def summarize(task, cases, predictions):
    exact = {}
    retained = {}
    counts = {}
    for arm in ARMS:
        results = {key: primary(predictions[task, arm, key], expected)
                   for key, expected in cases[task].items()}
        exact[arm] = {key for key, metrics in results.items() if metrics["exact"]}
        retained[arm] = {key for key, expected in cases[RETENTION].items()
                         if predictions[task, arm, key].strip() == expected.strip()}
        counts[arm] = {metric: sum(r[metric] for r in results.values())
                       for metric in next(iter(results.values()))}
        counts[arm]["retention_exact"] = len(retained[arm])
    comparisons = {}
    for a, b in (("trajectory", "base"), ("lora", "base"), ("trajectory", "lora")):
        comparisons[f"{a}_vs_{b}"] = {
            "primary": compare(exact[a], exact[b]),
            "retention": compare(retained[a], retained[b])
        }
    delta = comparisons["trajectory_vs_base"]["primary"]
    wins, losses = len(delta["corrections"]), len(delta["regressions"])
    p = sign_p(wins, losses)
    return {
        "counts": counts, "comparisons": comparisons,
        "trajectory_vs_base_sign_test": {
            "wins": wins, "losses": losses, "ties": 24 - wins - losses,
            "one_sided_p": float(p)
        }
    }, p


def score(cases, predictions):
    reports, p_values = {}, {}
    for task in TASKS:
        reports[task], p_values[task] = summarize(task, cases, predictions)
    for task, p in holm(p_values).items():
        report = reports[task]
        report["trajectory_vs_base_sign_test"]["holm_adjusted_p"] = float(p)
        trajectory = report["comparisons"]["trajectory_vs_base"]
        gain = trajectory["primary"]["net"]
        lora_gain = report["comparisons"]["lora_vs_base"]["primary"]["net"]
        checks = {
            "trajectory_exact_at_least_10": report["counts"]["trajectory"]["exact"] >= 10,
            "trajectory_net_at_least_2": gain >= 2,
            "holm_p_at_most_0.025": p <= Fraction(1, 40),
            "lora_net_at_least_2": lora_gain >= 2,
            "trajectory_net_at_least_half_lora_net": 2 * gain >= lora_gain,
            "no_base_retention_loss": not trajectory["retention"]["regressions"]
        }
        report.update(checks=checks, passed=all(checks.values()))
    return {
        "passed": all(report["passed"] for report in reports.values()),
        "primary_n_per_task": 24, "shared_retention_n": 8,
        "metrics": {
            "exact": "Entire stripped output decodes as one JSON string equal to expected.",
            "valid_bare_range": "Entire stripped output decodes as one JSON string matching bytes=[0-9]+-[0-9]+.",
            "unquoted_raw_range": "Stripped raw text itself matches bytes=[0-9]+-[0-9]+.",
            "ordered_endpoints": "Two distinct complete ASCII digit runs in raw text match the expected literals in order.",
            "retention_exact": "Stripped text equals stripped expected without JSON decoding."
        },
        "inference": "One-sided paired sign tests on primary trajectory versus base, Holm-adjusted across both tasks. LoRA comparisons are descriptive.",
        "tasks": reports
    }


def main(argv):
    try:
        require(len(argv) == 2, "usage: score.py cases.json predictions.jsonl")
        cases = read_cases(argv[0])
        result = score(cases, read_predictions(argv[1], cases))
    except (Invalid, OSError, UnicodeError) as exc:
        message = str(exc) if isinstance(exc, Invalid) else "unable to read UTF-8 input"
        print(json.dumps({"passed": False, "error": message}))
        return 2
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
