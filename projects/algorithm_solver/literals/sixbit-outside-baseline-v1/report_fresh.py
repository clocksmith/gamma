#!/usr/bin/env python3
"""Score the frozen prospective sample by its preregistered rank strata."""
import argparse
import json
from pathlib import Path
from statistics import median

from summarize import evidence, interrupted, read_outcomes


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_dir", type=Path)
    parser.add_argument("--manifest", type=Path, default=Path(__file__).with_name("fresh-manifest.json"))
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_bytes())
    inventory = {entry["id"]: entry for entry in manifest if entry["included"]}
    config, runs = read_outcomes(args.run_dir)
    if set(runs) != set(inventory):
        raise ValueError("The fresh run must cover all included package groups")
    report = {}
    for label in ("full_rank", "lower_rank"):
        cases = []
        for name, info in inventory.items():
            if (info["rank"] == info["alphabet"]) != (label == "full_rank"):
                continue
            row = runs[name]
            budget = info["alphabet"]
            scores = {engine: [evidence(row[engine], k, bits=engine == "bits") for k in (budget - 1, budget)]
                      for engine in ("bits", "outside")}
            terminations = {engine: interrupted(row[engine]) for engine in scores}
            timing = None
            if all(s[-1] == "checked_yes" for s in scores.values()) and set(terminations.values()) == {"completed"}:
                elapsed = (row["bits"]["end_to_end_seconds"], row["outside"]["wall_seconds"])
                timing = {"bits": elapsed[0], "outside": elapsed[1], "ratio_outside_over_bits": elapsed[1] / elapsed[0]}
            cases.append({"id": name, "package": info["package"], "budgets": [budget - 1, budget],
                          "scores": scores, "termination": terminations, "paired_timing": timing})
        checked = {engine: sum(s.startswith("checked_") for case in cases for s in case["scores"][engine])
                   for engine in ("bits", "outside")}
        ratios = [case["paired_timing"]["ratio_outside_over_bits"] for case in cases if case["paired_timing"]]
        report[label] = {"groups": len(cases), "checked": checked, "completed_same_yes_pairs": len(ratios),
                         "median_outside_over_bits": median(ratios) if len(ratios) >= 3 else None,
                         "groups_in_detail": cases}
    print(json.dumps(report, indent=2))
