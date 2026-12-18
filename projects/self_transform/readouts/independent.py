"""Independently check routing before grading the recorded binary answers.

Usage: python3 -I -B independent.py truth.json decisions.json
"""
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys


METHODS = ("A", "B", "C", "D", "E", "F0", "FB", "FC", "FD", "FE")
FIELDS = {"id", "gap", "local", "calibrated", "peer", "scores", "adopt", "selected"}
REQUEST = re.compile(r"(j(?:0[1-9]|[1-3][0-9]|40))-[0-9]+")
BATCHES, WIDTH, CALLS = 12, 20, 5


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def finite_float(token):
    number = float(token)
    require(math.isfinite(number), "Nonfinite JSON number")
    return number


def read_json(path):
    return json.loads(Path(path).read_bytes(), object_pairs_hook=unique_object,
                      parse_constant=finite_float, parse_float=finite_float)


def bit(x):
    return type(x) is int and x in (0, 1)


def number(x):
    return type(x) is int or (type(x) is float and math.isfinite(x))


def check_row(row, index):
    require(isinstance(row, dict) and FIELDS <= row.keys(), f"Missing fields at row {index}")
    rid = row["id"]
    match = REQUEST.fullmatch(rid) if isinstance(rid, str) else None
    require(match, f"Invalid request ID at row {index}")
    for field in ("local", "peer", "calibrated"):
        require(bit(row[field]), f"{rid} invalid {field} vote")
    gap = row["gap"]
    require(number(gap) and row["local"] == int(gap > 0), f"{rid} inconsistent local gap")
    for field, valid in (("scores", number), ("adopt", bit), ("selected", bit)):
        mapping = row[field]
        require(isinstance(mapping, dict) and mapping.keys() == set(METHODS),
                f"{rid} wrong methods in {field}")
        for method in METHODS:
            require(valid(mapping[method]), f"{rid} invalid {field} for {method}")
    require(row["scores"]["A"] == -abs(gap), f"{rid} inconsistent A score")
    return match.group(1)


def reconstruct(rows):
    """Return the reselected IDs. Never use a submitted selection for scoring."""
    require(isinstance(rows, list) and len(rows) == BATCHES * WIDTH, "Wrong request count")
    jobs = [check_row(row, i) for i, row in enumerate(rows)]
    require(len({r["id"] for r in rows}) == len(rows), "Repeated request ID")
    require(len(set(jobs)) == WIDTH, "Wrong number of evaluation jobs")
    chosen = {m: set() for m in METHODS}
    for start in range(0, len(rows), WIDTH):
        batch = rows[start:start + WIDTH]
        require(set(jobs[start:start + WIDTH]) == set(jobs), f"Job coverage at row {start}")
        for method in METHODS:
            def rank(row):
                priority = abs(row["gap"]) if method == "A" else -row["scores"][method]
                return priority, row["id"]

            expected = {r["id"] for r in sorted(batch, key=rank)[:CALLS]}
            for row in batch:
                rid = row["id"]
                require(row["selected"][method] == int(rid in expected),
                        f"{rid} incorrect selection for {method}")
            chosen[method].update(expected)
    return jobs, chosen


def grade(rows, jobs, chosen, truth):
    require(isinstance(truth, dict) and truth.keys() == {r["id"] for r in rows},
            "Grade IDs differ from decision IDs")
    require(all(y in ("Yes", "No") for y in truth.values()), "Invalid reference vote")
    target = [int(truth[row["id"]] == "Yes") for row in rows]

    def correct(field):
        return [int(r[field] == y) for r, y in zip(rows, target, strict=True)]

    local, calibrated, peer = map(correct, ("local", "calibrated", "peer"))

    def results(method, gated):
        return [p if row["id"] in chosen[method] and (not gated or row["adopt"][method])
                else base for row, p, base in zip(rows, peer, local, strict=True)]

    references = {"A-always": results("A", False), "F0-gated": results("F0", True)}

    def paired(current, reference):
        changes = Counter(a - b for a, b in zip(current, reference, strict=True))
        return {"wins": changes[1], "losses": changes[-1], "ties": changes[0]}

    def outcome(current):
        changes = paired(current, local)
        by_job = dict.fromkeys(sorted(set(jobs)), 0)
        for job, new, old in zip(jobs, current, local, strict=True):
            by_job[job] += new - old
        return {
            "correct": sum(current),
            "repairs": changes["wins"],
            "losses": changes["losses"],
            "net": sum(current) - sum(local),
            "by_job": by_job,
            "paired": {name: paired(current, ref) for name, ref in references.items()},
        }

    methods = {}
    for m in METHODS:
        calls = [i for i, row in enumerate(rows) if row["id"] in chosen[m]]
        always = outcome(results(m, False))
        methods[m] = {
            "calls": len(calls),
            "local_errors_touched": sum(1 - local[i] for i in calls),
            "possible_repairs": always["repairs"],
            "possible_losses": always["losses"],
            "declined": sum(1 - rows[i]["adopt"][m] for i in calls),
            "always": always,
            "gated": outcome(results(m, True)),
        }
    comparison = paired(peer, local)
    return {
        "requests": len(rows),
        "jobs": len(set(jobs)),
        "local": {"correct": sum(local)},
        "calibrated": {"correct": sum(calibrated)},
        "peer": {"correct": sum(peer), "repairs": comparison["wins"],
                 "regressions": comparison["losses"]},
        "methods": methods,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    decisions = read_json(sys.argv[2])
    job_order, selection = reconstruct(decisions)
    summary = grade(decisions, job_order, selection, read_json(sys.argv[1]))
    print(json.dumps(summary, sort_keys=True, allow_nan=False))
