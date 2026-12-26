"""Recompute the frozen Inkling pilot from its private receipts."""

import argparse
import hashlib
import json
import re
from pathlib import Path


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    return [json.loads(line) for line in path.read_bytes().splitlines()]


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def unique(entries, kind):
    (event,) = [entry for entry in entries if entry["kind"] == kind]
    return event


def selection(result, labels):
    logits = result["logits"]
    assert len(logits) == len(labels)
    winner = labels[max(range(len(logits)), key=logits.__getitem__)]
    assert result["selected"] == winner
    return winner


def verify_graphs(tasks):
    for task in tasks:
        if task["steps"] == 0:
            continue
        prompt = task["prompt"]
        raw_rules = re.findall(r"^([A-H]) (\w+) -> ([A-H])$", prompt, re.MULTILINE)
        rules = {(state, action): outcome for state, action, outcome in raw_rules}
        assert len(rules) == len(raw_rules) == 8
        state = re.search(r"^Initial state: ([A-H])$", prompt, re.MULTILINE)[1]
        actions = re.search(r"^Actions: ([a-z ]+)$", prompt, re.MULTILINE)[1].split()
        assert len(actions) == 4
        assert f"Give the state after {task['steps']} actions" in prompt
        for action in actions[: task["steps"]]:
            state = rules[state, action]
        assert state == task["expected"]


def verify(root):
    freeze = read(root / "freeze.json")
    assert freeze["devSha256"] == digest(root / "dev.json")
    assert freeze["heldoutSha256"] == digest(root / "heldout.json")
    tasks = read(root / "heldout.json")
    verify_graphs([*read(root / "dev.json"), *tasks])
    measure = rows(root / "mechanical-r2.jsonl")
    detail = rows(root / "fresh-and-pilot.jsonl")
    initial_base = unique(measure, "base")
    assert initial_base["logits"] == unique(detail, "base")["logits"]
    initial_edited = unique(measure, "positive")
    assert initial_edited["logits"] == unique(detail, "fresh-process-edited")["logits"]
    mechanical = unique(measure, "passed")
    fresh = unique(detail, "fresh-process-passed")
    assert mechanical["noise"] == 0 and fresh["diff"] == 0
    report = read(root / "matched-pilot.json")
    assert report["contract"] == freeze
    sealed = unique(detail, "selected-before-holdout")
    roster = read(root / "sealed-selection.json")
    assert roster == report["outcome"]
    seal_index = detail.index(sealed)
    assert all(event["kind"] != "holdout-score" for event in detail[:seal_index])
    for strategy, winner in roster.items():
        assert sealed[strategy] == winner
        candidates = [
            event
            for event in detail[:seal_index]
            if event["kind"] == "development-candidate"
            and event["strategy"] == strategy
        ]
        consumed = sum(row["tokens"] for event in candidates for row in event["rows"])
        if strategy == "inkling":
            consumed += sum(
                event["proposal"]["tokens"]
                for event in detail[:seal_index]
                if event["kind"] == "inkling-proposal"
            )
        assert consumed == winner["spent"] <= freeze["strategyTokenPositions"]
        assert len(candidates) == winner["tested"]
        best = min(
            candidates, key=lambda row: (-row["correct"], -row["margin"], row["index"])
        )
        assert (best["index"], best["artifact"]) == (
            winner["winner"],
            winner["artifact"],
        )

    measured = {}
    for event in detail[seal_index + 1 :]:
        if event["kind"] != "holdout-score":
            continue
        key = event["key"]
        assert key not in measured
        results = [selection(result, "ABCDEFGH") for result in event["rows"]]
        outcomes = [
            result == task["expected"]
            for task, result in zip(tasks, results, strict=True)
        ]
        counts = {}
        for steps in (4, 1, 0):
            group = [
                correct
                for task, correct in zip(tasks, outcomes, strict=True)
                if task["steps"] == steps
            ]
            counts[str(steps)] = {"correct": sum(group), "total": len(group)}
        assert counts == event["counts"] == report["heldoutScores"][key]
        measured[key] = outcomes
    assert len(measured) == 6
    pairs = {}
    for mode in ("intact", "zero-messages"):
        tested = measured[f"inkling-{mode}"]
        for comparison in ("base", "fixed"):
            compare = measured[f"{comparison}-{mode}"]
            table = {}
            for steps in (4, 1, 0):
                paired = [
                    (a, b)
                    for task, a, b in zip(tasks, tested, compare, strict=True)
                    if task["steps"] == steps
                ]
                table[str(steps)] = {
                    "inkling_only": paired.count((True, False)),
                    "comparator_only": paired.count((False, True)),
                }
            pairs[f"{mode}:inkling-vs-{comparison}"] = table
    return {
        "mechanical": mechanical,
        "fresh_reload": fresh,
        "selection": roster,
        "scores": report["heldoutScores"],
        "paired_outcomes": pairs,
        "sealed_config_sha256": digest(root / "freeze.json"),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("receipt_directory", type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.receipt_directory), sort_keys=True, indent=2))
