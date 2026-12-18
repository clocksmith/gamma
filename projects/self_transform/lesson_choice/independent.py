"""Recount the locked lesson choices using the plain and demonstration gaps.

python3 -I -B independent.py READOUTS_EVIDENCE PHASE PROBES.jsonl POLICY.json
"""
import argparse
from fractions import Fraction
import json
import math
from pathlib import Path
import re


ID = re.compile(r"(j[0-9]{2})-[0-9]{2}")
LEARNERS = {"A", "B", "AB"}


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    result = dict(pairs)
    check(len(pairs) == len(result), "Repeated JSON key")
    return result


def finite(token):
    number = float(token)
    check(math.isfinite(number), "Nonfinite number")
    return number


def parse(text):
    return json.loads(text, object_pairs_hook=unique, parse_float=finite, parse_constant=finite)


def lines(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = parse(line)
            check(isinstance(row, dict), f"Expected a JSON object in {path.name}")
            yield row


def request_id(row):
    rid = row.get("id")
    check(isinstance(rid, str) and ID.fullmatch(rid), "Invalid request ID")
    return rid


def partition(rows, evaluation):
    check(len(rows) == 240, "Expected 240 requests")
    groups = [(rows, 20)] if evaluation else [(rows[:96], 8), (rows[96:], 12)]
    jobs, words = {}, {}
    for group, count in groups:
        order = {}
        for row in group:
            rid = request_id(row)
            check(rid not in words, f"Repeated request {rid}")
            for key in ("question", "item"):
                check(isinstance(row.get(key), str) and row[key].strip(), f"Invalid {key} in {rid}")
            words[rid] = set(re.findall(r"[a-z0-9]+", row["item"].lower()))
            job = rid.split("-")[0]
            check(job not in jobs, f"Job {job} appears in both teaching groups")
            order.setdefault(job, []).append(rid)
        check(len(order) == count and all(len(ids) == 12 for ids in order.values()),
              "Incorrect number of jobs or requests per job")
        jobs.update(order)
    return jobs, words


def votes(rows, expected, demonstrations=False):
    """Check exact key coverage, including lesson order and prompt deduplication."""
    result = {}
    for row in rows:
        rid = request_id(row)
        key = rid
        if demonstrations:
            lessons = row.get("lessons")
            check(isinstance(lessons, list) and lessons and all(isinstance(x, str) for x in lessons),
                  f"Invalid lessons for {rid}")
            key = (rid, tuple(lessons))
        check(key in expected, f"Unexpected record {key}")
        check(key not in result, f"Duplicate record {key}")
        gap = row.get("gap")
        check(type(gap) in (int, float), f"Invalid gap for {key}")
        result[key] = "Yes" if gap > 0 else "No"
    check(result.keys() == expected, "Missing votes")
    return result


def nearest(query, support, words):
    def similarity(i):
        a, b = words[query], words[support[i]]
        return Fraction(len(a & b), len(a | b) or 1), i

    return support[max(range(len(support)), key=similarity)]


def paths(jobs, words, base, feedback, policies, evaluation):
    check(isinstance(policies, dict) and policies.keys() == jobs.keys(), "Policy jobs differ")
    requested = {}
    for job, ids in jobs.items():
        support = ids[:6]
        last = support[-1]
        wrong = [s for s in support if base[s] != feedback[s]]
        right = [s for s in support if base[s] == feedback[s]]
        correction = wrong[-1] if wrong else last
        confirmation = right[-1] if right else last
        picked = policies[job]
        check(isinstance(picked, dict) and picked.keys() == LEARNERS, f"Invalid policies for {job}")
        check(all(x in (correction, confirmation) for x in picked.values()),
              f"Policy chose a noncandidate in {job}")
        constants = {"correction": correction, "confirmation": confirmation, "last": last}
        for rid in ids[6:]:
            choices = {key: (value,) for key, value in (constants | picked).items()}
            if evaluation:
                choices["nearest"] = (nearest(rid, support, words),)
                choices["all"] = tuple(support)
            requested[rid] = choices
    return requested


def recount(root, phase, probes, policy):
    evaluation = phase == "evaluation"
    stem = "test" if evaluation else "teach"
    jobs, words = partition(list(lines(root / f"{stem}.jsonl")), evaluation)
    base = votes(lines(root / stem / "local/local.jsonl"), words.keys())
    labels = parse((root / f"{stem}.json").read_text(encoding="utf-8"))
    check(isinstance(labels, dict) and labels.keys() == words.keys(), "Label IDs differ")
    check(all(y in ("Yes", "No") for y in labels.values()), "Invalid label")
    feedback = {s: labels[s] for ids in jobs.values() for s in ids[:6]}
    policies = parse(policy.read_text(encoding="utf-8"))
    requested = paths(jobs, words, base, feedback, policies, evaluation)
    expected = {(rid, lessons) for rid, arm in requested.items() for lessons in arm.values()}
    observed = votes(lines(probes), expected, demonstrations=True)
    by_job = {}
    for job, ids in jobs.items():
        later = ids[6:]
        counts = {"plain": sum(base[r] == labels[r] for r in later)}
        for key in requested[later[0]]:
            counts[key] = sum(observed[r, requested[r][key]] == labels[r] for r in later)
        by_job[job] = counts
    return {"by_job": by_job}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("phase", choices=("teaching", "evaluation"))
    parser.add_argument("probes", type=Path)
    parser.add_argument("policy", type=Path)
    args = parser.parse_args()
    print(json.dumps(recount(args.root, args.phase, args.probes, args.policy), sort_keys=True))
