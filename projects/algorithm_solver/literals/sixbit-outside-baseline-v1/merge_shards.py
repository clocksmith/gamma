#!/usr/bin/env python3
"""Check and combine the disjoint shards of a complete matched panel."""
import argparse
import json
from pathlib import Path

from summarize import read_outcomes, summary

MATCHED_KEYS = ("mode", "arm", "hardware", "python", "seconds", "memory_mib", "inputs", "binary_sha256")


def write_json(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n")


def merge(inputs, out):
    parts = [read_outcomes(path) for path in inputs]
    config = {key: parts[0][0][key] for key in MATCHED_KEYS}
    shards = set()
    affinity = set()
    rows = {}
    decisions = {}
    for part, runs in parts:
        if any(part[key] != config[key] for key in MATCHED_KEYS):
            raise ValueError("Conflicting solver, input or hardware identity")
        if part["shard"] in shards or len(part["cpu_affinity"]) != 1 or tuple(part["cpu_affinity"]) in affinity:
            raise ValueError("Shards must be unique and run on separate single CPUs")
        if len(runs) != part["corpora"] or part["shards"] != len(parts):
            raise ValueError("Incomplete shard")
        shards.add(part["shard"])
        affinity.add(tuple(part["cpu_affinity"]))
        for case, record in runs.items():
            if case in rows:
                raise ValueError("A corpus appeared in more than one shard")
            row_affinity = record["bits"].get("cpu_affinity")
            if row_affinity and row_affinity != part["cpu_affinity"]:
                raise ValueError("The BITS worker changed its CPU affinity")
            rows[case] = {**record, "cpu_affinity": part["cpu_affinity"]}
        for question in part["decisions"]:
            key, case = question["decision_id"], question["corpus_id"]
            if key in decisions or case not in runs:
                raise ValueError("Unmatched or duplicate budget decision")
            decisions[key] = question
    if len(rows) != 73 or len(decisions) != 225:
        raise ValueError("The combined panel must cover exactly 73 corpora and 225 questions")
    config["corpora"] = len(rows)
    config["decisions"] = sorted(decisions.values(), key=lambda q: (q["corpus_id"], q["budget_k"]))
    config["hardware"].pop("node", None)
    config["shard_cpus"] = sorted(core for cores in affinity for core in cores)
    rows = dict(sorted(rows.items()))
    results = summary(config, rows)
    if results["scopes"]["all"]["pair"].get("checked_contradiction"):
        raise ValueError("Independently checked answers contradict each other")
    out.mkdir(parents=True, exist_ok=False)
    write_json(out / "config.json", config)
    write_json(out / "summary.json", results)
    (out / "runs.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows.values()))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("shards", nargs="+", type=Path)
    args = parser.parse_args()
    merge(args.shards, args.out)
