"""Reconstruct the first vote-changing request per job and check both reversals.

python3 -I -B check_toggle.py SUPPORT.json REQUESTS.json POLICY.json PLAIN.jsonl \
    PROBES.jsonl LABELS.json LIVE.jsonl COLD.jsonl
"""
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys


KINDS = ("full", "reduced", "partner", "restored")
HASHES = ("text", "ids", "hidden", "logits")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def rows(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = parse(line)
            check(isinstance(row, dict), f"Expected an object in {path.name}")
            yield row


def gap(row):
    value = row.get("gap")
    check(type(value) in (float, int) and math.isfinite(value), "Invalid gap")
    return value


def vote(value):
    return "Yes" if value > 0 else "No"


def item_id(row):
    check(isinstance(row, dict), "Invalid item")
    rid = row.get("id")
    check(isinstance(rid, str) and re.fullmatch("j[0-9]{2}-[0-9]{2}", rid), "Invalid ID")
    check(isinstance(row.get("item"), str) and row["item"].strip(), f"Missing item {rid}")
    return rid


def index_inputs(support, requests, policy):
    check(isinstance(requests, list) and len(requests) == 120, "Expected 120 requests")
    later = [item_id(r) for r in requests]
    check(len(set(later)) == len(later), "Duplicate request")
    check(all(isinstance(r.get("question"), str) and r["question"].strip() for r in requests),
          "Missing question")
    jobs = [rid[:3] for rid in later[:20]]
    check(len(set(jobs)) == 20 and Counter(r[:3] for r in later) == dict.fromkeys(jobs, 6),
          "Incorrect request order or job coverage")
    for source in (support, policy):
        check(isinstance(source, dict) and source.keys() == set(jobs), "Job IDs differ")
    lessons = {}
    for job in jobs:
        records = support[job]
        check(isinstance(records, list) and len(records) == 6, f"Wrong support size for {job}")
        ids = [item_id(r) for r in records]
        check(len(set(ids)) == 6 and all(s[:3] == job and s not in later for s in ids),
              f"Incorrect support IDs for {job}")
        picks = policy[job]
        check(isinstance(picks, dict) and all(picks.get(k) in ids for k in ("A", "B", "AB")),
              f"Invalid policy IDs for {job}")
        lessons[job] = ids
    return jobs, later, lessons


def read_gaps(plain_path, probe_path, later, lessons, policy):
    plain = {}
    for row in rows(plain_path):
        rid = row.get("id")
        check(isinstance(rid, str) and rid not in plain, "Missing or duplicate plain ID")
        plain[rid] = gap(row)
    expected = set(later).union(*lessons.values())
    check(plain.keys() == expected and len(plain) == 240, "Plain IDs differ")
    probes = {}
    for row in rows(probe_path):
        rid, ids = row.get("id"), row.get("lessons")
        check(rid in later, f"Unrecognized probe request {rid}")
        check(isinstance(ids, list) and ids and all(s in lessons[rid[:3]] for s in ids)
              and len(set(ids)) == len(ids), f"Invalid probe lessons for {rid}")
        key = rid, tuple(ids)
        check(key not in probes, f"Repeated measurement {key}")
        probes[key] = gap(row)
    check(len(probes) == 418, "Expected 418 distinct probes")
    full = {}
    for rid in later:
        key = rid, (policy[rid[:3]]["AB"],)
        check(key in probes, f"Missing AB measurement for {rid}")
        full[rid] = probes[key]
    return plain, full


def choose(jobs, later, plain, full):
    """Keep first-appearance order even when the first flips occur out of order."""
    flips = [rid for rid in later if vote(plain[rid]) != vote(full[rid])]
    earliest = {}
    for rid in flips + later:
        earliest.setdefault(rid[:3], rid)
    return [earliest[job] for job in jobs], len(flips)


def sequence(ids):
    for a, b in zip(ids[::2], ids[1::2], strict=True):
        yield "full", a
        yield "full", b
        for target, partner in ((a, b), (b, a)):
            yield "reduced", target
            yield "partner", partner
            yield "restored", target


def states(path, expected, policy, plain, full):
    actual = (row for row in rows(path) if row.get("kind") in KINDS)
    result = {}
    for (kind, rid), row in zip(expected, actual, strict=True):
        check((row["kind"], row.get("id")) == (kind, rid), f"Expected {kind} {rid}")
        reduced = kind == "reduced"
        ids = [] if reduced else [policy[rid[:3]]["AB"]]
        check(row.get("lessons") == ids, f"Wrong lessons for {kind} {rid}")
        state = row.get("state")
        check(isinstance(state, dict), f"Missing state for {kind} {rid}")
        for name in HASHES:
            value = state.get(name)
            check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value),
                  f"Invalid {name} digest for {kind} {rid}")
        n = state.get("tokens")
        check(type(n) is int and n > 0, f"Invalid token count for {kind} {rid}")
        check(gap(state) == (plain if reduced else full)[rid],
              f"Gap differs from original measurement for {kind} {rid}")
        result[kind, rid] = {k: state[k] for k in (*HASHES, "tokens", "gap")}
    return result


def verify(ids, live, cold):
    for rid in ids:
        start, removed = live["full", rid], live["reduced", rid]
        check(start["text"] != removed["text"] and start["ids"] != removed["ids"],
              f"Deletion failed to change both text and token IDs for {rid}")
        check(live["partner", rid] == start, f"Partner changed for {rid}")
        check(live["restored", rid] == start, f"Restoration failed for {rid}")
        check(cold["reduced", rid] == removed, f"Cold replay differs for {rid}")


def score(ids, available, live, labels, support, plain):
    check(isinstance(labels, dict) and labels.keys() == plain.keys()
          and all(y in ("Yes", "No") for y in labels.values()), "Invalid label coverage")
    for lessons in support.values():
        for lesson in lessons:
            sid = lesson["id"]
            check(lesson.get("label") == labels[sid] and gap(lesson) == plain[sid],
                  f"Support differs from original record for {sid}")
    before, after = [], []
    for rid in ids:
        before.append(vote(live["full", rid]["gap"]) == labels[rid])
        after.append(vote(live["reduced", rid]["gap"]) == labels[rid])
    check(len(before) == len(after) == 20, "Expected 40 scored answers")
    repairs = sum(not old and new for old, new in zip(before, after, strict=True))
    losses = sum(old and not new for old, new in zip(before, after, strict=True))

    def pairs(correct):
        return sum(a and b for a, b in zip(correct[::2], correct[1::2], strict=True))

    return {
        "jobs": len(ids),
        "changes_available": available,
        "changed": repairs + losses,
        "repairs_on_removal": repairs,
        "losses_on_removal": losses,
        "full_correct": sum(before),
        "plain_correct": sum(after),
        "full_pairs_correct": pairs(before),
        "plain_pairs_correct": pairs(after),
    }


def main(support_path, requests_path, policy_path, plain_path, probes_path, labels_path,
         live_path, cold_path):
    support, requests, policy = (parse(p.read_bytes()) for p in
                                 (support_path, requests_path, policy_path))
    jobs, later, lessons = index_inputs(support, requests, policy)
    plain, full = read_gaps(plain_path, probes_path, later, lessons, policy)
    ids, available = choose(jobs, later, plain, full)
    live = states(live_path, sequence(ids), policy, plain, full)
    cold = states(cold_path, (("reduced", rid) for rid in ids), policy, plain, full)
    verify(ids, live, cold)
    result = score(ids, available, live, parse(labels_path.read_bytes()), support, plain)
    print(json.dumps(result, sort_keys=True))


if __name__ == "__main__":
    if len(sys.argv) != 9:
        raise SystemExit(__doc__)
    main(*map(Path, sys.argv[1:]))
