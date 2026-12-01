#!/usr/bin/env python3
"""Count paired checked answers, solver-only answers, and interruptions separately."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path


def read_outcomes(run_dir):
    config = json.loads((run_dir / "config.json").read_bytes())
    with (run_dir / "runs.jsonl").open() as records:
        runs = {r["case"]: r for line in records if (r := json.loads(line))}
    return config, runs


def evidence(result, budget, *, bits):
    dictionary = result.get("dictionary")
    if dictionary and len(dictionary) <= budget and (not bits or result.get("checked_dictionary")):
        return "checked_yes"
    lower = result.get("checked_lower_bound")
    if lower is not None and lower > budget:
        return "checked_no"
    if bits:
        interval = result.get("solver_reported_interval")
        if interval and interval[0] > budget:
            return "solver_no"
    else:
        lower = result.get("reported_lower_bound")
        if lower is not None and lower > budget:
            return "solver_no"
        if lower is not None and lower <= budget:
            return "solver_yes"
    return "open"


def interrupted(result):
    if result.get("timed_out"):
        return "timeout"
    if result.get("resource_failure") == "memory" or "memory limit" in (result.get("scip_status") or ""):
        return "memory_limit"
    if result.get("exit", 0) not in (0, None):
        return "process_error"
    return "completed"


def summary(config, runs):
    grouped = defaultdict(list)
    for question in config["decisions"]:
        if question["corpus_id"] in runs:
            grouped[question["corpus_id"]].append(question)
    scopes = {}
    cases = []
    for name, questions in grouped.items():
        run = runs[name]
        strata = ["all", "hard" if name.startswith("H") else "ordinary" if name.startswith("O") else name]
        rows = []
        observed = {engine: interrupted(run[engine]) for engine in ("bits", "outside")}
        for question in questions:
            k = question["budget_k"]
            b = evidence(run["bits"], k, bits=True)
            o = evidence(run["outside"], k, bits=False)
            bc, oc = b.startswith("checked_"), o.startswith("checked_")
            if bc and oc:
                pair = "both_checked" if b == o else "checked_contradiction"
            elif bc:
                pair = "bits_only_checked"
            elif oc:
                pair = "outside_only_checked"
            else:
                pair = "neither_checked"
            incompatible = b != "open" and o != "open" and b.split("_")[-1] != o.split("_")[-1]
            rows.append({"decision_id": question["decision_id"], "bits": b, "outside": o, "pair": pair,
                         "verdict_disagreement": incompatible})
        counts = Counter(row["pair"] for row in rows)
        shares = counts["both_checked"] > 0 and not (counts["bits_only_checked"] or counts["outside_only_checked"] or counts["checked_contradiction"])
        time = {
            "bits": run["bits"].get("end_to_end_seconds", run["bits"].get("wall_seconds")),
            "outside": run["outside"].get("wall_seconds"),
        }
        timing = time if shares and set(observed.values()) == {"completed"} else None
        for stratum in strata:
            scope = scopes.setdefault(stratum, {"groups": 0, "questions": 0, "bits": Counter(), "outside": Counter(),
                                               "pair": Counter(), "groups_with_checked_advantage": Counter(),
                                               "termination": {"bits": Counter(), "outside": Counter()},
                                               "same_answer_timing_groups": 0, "verdict_disagreements": 0})
            scope["groups"] += 1
            scope["questions"] += len(rows)
            scope["pair"].update(counts)
            for engine in ("bits", "outside"):
                scope[engine].update(row[engine] for row in rows)
                scope["termination"][engine][observed[engine]] += 1
                scope["groups_with_checked_advantage"][engine] += bool(counts[f"{engine}_only_checked"])
            scope["same_answer_timing_groups"] += timing is not None
            scope["verdict_disagreements"] += sum(r["verdict_disagreement"] for r in rows)
        cases.append({"corpus_id": name, "questions": rows, "termination": observed,
                      "end_to_end_seconds": time, "same_checked_set_times": timing})
    return {"planned_groups": config["corpora"], "planned_questions": len(config["decisions"]),
            "completed_groups": len(cases), "complete": len(cases) == config["corpora"], "scopes": scopes,
            "groups": cases}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    args = parser.parse_args()
    print(json.dumps(summary(*read_outcomes(args.run_dir)), indent=2))
