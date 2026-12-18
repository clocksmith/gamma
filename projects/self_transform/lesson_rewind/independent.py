"""Independently check and grade the recorded two-job interventions.

python3 -I -B independent.py REQUESTS.json SUPPORT.json TEACH.json LIVE.jsonl COLD.jsonl
"""
from collections import Counter
import json
import math
from pathlib import Path
import re
import sys


KINDS = ("full", "reduced", "partner", "restored")
DIGESTS = ("text", "ids", "hidden", "logits")


def check(ok, reason):
    if not ok:
        raise ValueError(reason)


def unique(pairs):
    obj = dict(pairs)
    check(len(obj) == len(pairs), "Duplicate JSON key")
    return obj


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique)


def vote(gap):
    check(type(gap) in (int, float) and math.isfinite(gap), "Expected a finite signed gap")
    return "Yes" if gap > 0 else "No"


def identity(row):
    check(isinstance(row, dict), "Expected an item record")
    rid = row.get("id")
    check(isinstance(rid, str) and len(rid) > 3, "Invalid item ID")
    check(isinstance(row.get("item"), str) and row["item"].strip(), f"Missing item for {rid}")
    return rid


def design(requests, support, labels):
    check(isinstance(requests, list) and len(requests) == 120, "Expected 120 later requests")
    first, counts, seen = {}, Counter(), set()
    for row in requests:
        rid = identity(row)
        check(isinstance(row.get("question"), str) and row["question"].strip(),
              f"Missing question for {rid}")
        check(rid not in seen, f"Repeated later request {rid}")
        seen.add(rid)
        job = rid[:3]
        first.setdefault(job, rid)
        counts[job] += 1
    check(len(first) == 20 and set(counts.values()) == {6}, "Incorrect later job coverage")
    check(isinstance(support, dict) and support.keys() == first.keys(), "Support jobs differ")
    check(isinstance(labels, dict) and all(v in ("Yes", "No") for v in labels.values()),
          "Invalid teaching key")

    full, reduced = {}, {}
    removed_corrections = 0
    for index, (job, rid) in enumerate(first.items()):
        lessons = support[job]
        check(isinstance(lessons, list) and len(lessons) == 6, f"{job} needs six lessons")
        ids = []
        for row in lessons:
            sid = identity(row)
            check(sid[:3] == job and sid not in seen, f"Wrong or repeated support ID {sid}")
            check(sid in labels and row.get("label") == labels[sid], f"Wrong label for {sid}")
            correction = vote(row.get("gap")) != labels[sid]
            if len(ids) == index % 5:
                removed_corrections += correction
            seen.add(sid)
            ids.append(sid)
        full[rid] = ids
        reduced[rid] = [sid for i, sid in enumerate(ids) if i != index % 5]
    check(labels.keys() == seen, "Teaching key does not cover exactly the 240 items")
    return full, reduced, removed_corrections


def sequence(ids):
    for a, b in zip(ids[::2], ids[1::2], strict=True):
        yield "full", a
        yield "full", b
        for target, partner in ((a, b), (b, a)):
            yield "reduced", target
            yield "partner", partner
            yield "restored", target


def relevant(path):
    with path.open(encoding="utf-8") as source:
        for line in source:
            row = parse(line)
            check(isinstance(row, dict), "Expected log object")
            if row.get("kind") in KINDS:
                yield row


def verify(path, expected, full, reduced):
    results = {}
    for row, (kind, rid) in zip(relevant(path), expected, strict=True):
        check((row["kind"], row.get("id")) == (kind, rid), f"Expected {kind} for {rid}")
        lessons = reduced[rid] if kind == "reduced" else full[rid]
        check(row.get("lessons") == lessons, f"{rid} wrong lessons for {kind}")
        state = row.get("state")
        check(isinstance(state, dict), f"{rid} missing state")
        for field in DIGESTS:
            value = state.get(field)
            check(isinstance(value, str) and re.fullmatch("[0-9a-f]{64}", value),
                  f"{rid} invalid {field} digest")
        n = state.get("tokens")
        check(type(n) is int and 0 < n <= 1024, f"{rid} invalid token count")
        vote(state.get("gap"))
        results[kind, rid] = {k: state[k] for k in (*DIGESTS, "tokens", "gap")}
    return results


def recount(requests, support, labels, live_path, cold_path):
    full, reduced, removed = design(requests, support, labels)
    ids = list(full)
    live = verify(live_path, sequence(ids), full, reduced)
    cold = verify(cold_path, (("reduced", rid) for rid in ids), full, reduced)
    original, after = [], []
    changes = gap_changes = 0
    for rid in ids:
        initial, altered = live["full", rid], live["reduced", rid]
        check(live["partner", rid] == initial, f"{rid} changed as partner")
        check(live["restored", rid] == initial, f"{rid} restoration mismatch")
        check(cold["reduced", rid] == altered, f"{rid} cold replay mismatch")
        check(initial["text"] != altered["text"] and initial["ids"] != altered["ids"],
              f"{rid} deletion left the prompt unchanged")
        before_vote, after_vote = vote(initial["gap"]), vote(altered["gap"])
        original.append(before_vote == labels[rid])
        after.append(after_vote == labels[rid])
        changes += before_vote != after_vote
        gap_changes += initial["gap"] != altered["gap"]

    def pairs(correct):
        return sum(a and b for a, b in zip(correct[::2], correct[1::2], strict=True))

    return {
        "full_correct": sum(original),
        "reduced_correct": sum(after),
        "full_pairs_correct": pairs(original),
        "reduced_pairs_correct": pairs(after),
        "repairs": sum(new and not old for old, new in zip(original, after, strict=True)),
        "losses": sum(old and not new for old, new in zip(original, after, strict=True)),
        "changed": changes,
        "removed_corrections": removed,
        "full_gap_changes": gap_changes,
    }


if __name__ == "__main__":
    if len(sys.argv) != 6:
        raise SystemExit(__doc__)
    inputs = [parse(Path(arg).read_bytes()) for arg in sys.argv[1:4]]
    report = recount(*inputs, Path(sys.argv[4]), Path(sys.argv[5]))
    print(json.dumps(report, sort_keys=True))
