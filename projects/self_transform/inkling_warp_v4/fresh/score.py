"""Score an entire paired evaluation. Usage: python3 score.py cases.json predictions.jsonl"""

import argparse
import json
from math import comb
from pathlib import Path
import re


ARMS = ("base", "lift", "format")
RANGES = tuple(f"range-{i:02d}" for i in range(1, 17))
RETENTION = tuple(f"retention-{i:02d}" for i in range(1, 9))
IDS = RANGES + RETENTION


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def invalid_constant(token):
    raise ValueError(f"invalid JSON constant {token}")


def decode(text, where):
    try:
        return json.loads(text, object_pairs_hook=unique_object, parse_constant=invalid_constant)
    except ValueError as exc:
        raise ValueError(f"{where}: {exc}") from exc


def require(condition, message):
    if not condition:
        raise ValueError(message)


def read_cases(text):
    cases = decode(text, "cases")
    require(isinstance(cases, list), "cases must be an array")
    answers = {}
    for i, case in enumerate(cases):
        require(isinstance(case, dict), f"case {i} must be an object")
        cid = case.get("id")
        require(cid in IDS, f"unexpected case ID {cid!r}")
        require(cid not in answers, f"duplicate case {cid}")
        require(case.get("task") == cid.split("-")[0], f"{cid}: task mismatch")
        expected = case.get("expected")
        require(isinstance(expected, str), f"{cid}: expected must be a string")
        messages = case.get("messages")
        require(isinstance(messages, list) and len(messages) >= 2 and
                all(isinstance(m, dict) and isinstance(m.get("role"), str) and
                    isinstance(m.get("content"), str) for m in messages) and
                messages[1]["role"] == "user", f"{cid}: invalid messages")
        if cid in RANGES:
            data = decode(messages[1]["content"], f"{cid} user content")
            require(isinstance(data, dict), f"{cid}: user content must encode an object")
            start, size = data.get("offset"), data.get("storedBytes")
            require(type(start) is int and start >= 0 and type(size) is int and size > 0,
                    f"{cid}: invalid offset or storedBytes")
            require(expected == f"bytes={start}-{start + size - 1}",
                    f"{cid}: expected range inconsistent with user content")
        else:
            require(re.fullmatch(r"-?[0-9]+", expected), f"{cid}: invalid integer answer")
        answers[cid] = expected
    missing = sorted(set(IDS) - answers.keys())
    require(not missing, f"missing cases {missing}")
    return answers


def read_predictions(lines):
    predictions = {}
    for i, line in enumerate(lines, 1):
        source = f"prediction line {i}"
        row = decode(line, source)
        require(isinstance(row, dict), f"{source}: object required")
        cid, arm, text = row.get("id"), row.get("arm"), row.get("text")
        require(cid in IDS and arm in ARMS, f"{source}: invalid ID or arm")
        require(isinstance(text, str), f"{source}: text must be a string")
        require((cid, arm) not in predictions, f"{source}: duplicate {cid}/{arm}")
        predictions[cid, arm] = text
    missing = [f"{cid}/{arm}" for cid in IDS for arm in ARMS if (cid, arm) not in predictions]
    require(not missing, f"missing predictions {missing}")
    return predictions


def range_metrics(text, expected):
    # Parse the entire response. Invalid model JSON is a miss, not a bad dataset.
    try:
        exact = json.loads(text) == expected
    except (ValueError, RecursionError):
        exact = False
    start, end = expected[len("bytes="):].split("-")
    digits = iter(re.findall(r"\d+", text))
    ordered = start in digits and end in digits
    return exact, ordered


def compare(base, arm):
    fixed = sorted(arm - base)
    lost = sorted(base - arm)
    n = len(fixed) + len(lost)
    # Conditional on discordant pairs, test improvement over the baseline.
    p = sum(comb(n, k) for k in range(len(fixed), n + 1)) / 2**n
    return {"fixed_ids": fixed, "lost_ids": lost, "p_one_sided": p}


def score(cases_text, prediction_lines):
    expected = read_cases(cases_text)
    predictions = read_predictions(prediction_lines)
    hits = {}
    for arm in ARMS:
        exact, ordered = set(), set()
        for cid in RANGES:
            is_exact, has_endpoints = range_metrics(predictions[cid, arm], expected[cid])
            if is_exact:
                exact.add(cid)
            if has_endpoints:
                ordered.add(cid)
        retained = {cid for cid in RETENTION if predictions[cid, arm].strip() == expected[cid]}
        hits[arm] = {"exact": exact, "ordered_endpoints": ordered, "retained": retained}

    report = {"n_range": len(RANGES), "n_retention": len(RETENTION), "arms": {}}
    for arm, metrics in hits.items():
        counts = {metric: len(successes) for metric, successes in metrics.items()}
        if arm != "base":
            counts["vs_base"] = {name: compare(hits["base"][name], successes)
                                 for name, successes in metrics.items()}
        report["arms"][arm] = counts
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    try:
        with args.predictions.open(encoding="utf-8") as lines:
            report = score(args.cases.read_text(encoding="utf-8"), lines)
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
