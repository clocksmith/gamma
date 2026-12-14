#!/usr/bin/env python3
"""Score BF01 and FQ01 on a development panel with one 16-comparison Holm family.

python3 joint_score.py panel.json roster.json predictions.jsonl additional.jsonl
Requires the unchanged route_score.py beside this file.
"""
import argparse
import json
from pathlib import Path
import sys

import route_score as base


PRIMARIES = (base.PRIMARY, "FQ01")
ADDITIONAL = ("FQ01", "FQ_raw", "E8")


def evaluate(panel, roster, predictions, additional):
    indices, labels = base.check_panel(panel)
    original = base.check_roster(roster)
    base.require(set(original).isdisjoint(ADDITIONAL), "new arm already in original roster")
    right = base.read_correctness(predictions, original, indices, labels)
    try:
        extra = base.read_correctness(additional, ADDITIONAL, indices, labels)
    except ValueError as exc:
        raise ValueError(f"additional file: {exc}") from exc
    right.update(extra)
    metrics = {a: base.summarize(labels, right[a]) for a in original + ADDITIONAL}

    comparisons = {p: {} for p in PRIMARIES}
    family = {}
    for primary in PRIMARIES:
        for competitor in metrics:
            if competitor == primary:
                continue
            row, raw_p = base.comparison(metrics[primary], metrics[competitor],
                                         right[primary], right[competitor])
            row["in_holm_family"] = competitor in base.CONTROLS
            comparisons[primary][competitor] = row
            if row["in_holm_family"]:
                family[primary, competitor] = raw_p

    # Rank both primaries' control contrasts together, retaining exact
    # rational values for both the step-down calculation and the gate.
    adjusted = base.holm(family)
    for (primary, control), p in adjusted.items():
        row = comparisons[primary][control]
        row.update({
            "holm_adjusted_p": float(p),
            "holm_adjusted_p_exact": str(p),
            "holm_at_most_0_025": p <= base.ALPHA,
            "control_pass": row["gain_at_least_5pp"] and p <= base.ALPHA,
        })
    quality = {primary: all(comparisons[primary][a]["control_pass"] for a in base.CONTROLS)
               for primary in PRIMARIES}
    return {
        "scope": "development_only",
        "primaries": list(PRIMARIES),
        "controls": list(base.CONTROLS),
        "class_count": base.CLASSES,
        "items_per_class": base.PER_CLASS,
        "comparison_direction": "Named primary minus comparator",
        "sign_test": "One-sided exact binomial upper tail on class wins, excluding tied classes",
        "holm_family_size": len(family),
        "quality_gate_criteria": {
            "minimum_accuracy_gain_pp_per_control": base.MIN_PP,
            "maximum_holm_adjusted_p_per_control": float(base.ALPHA),
        },
        "arms": metrics,
        "comparisons": comparisons,
        "quality_gate": quality,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("panel", "roster", "predictions", "additional"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        report = evaluate(base.decode(args.panel.read_text(encoding="utf-8")),
                          base.decode(args.roster.read_text(encoding="utf-8")),
                          base.read_predictions(args.predictions),
                          base.read_predictions(args.additional))
        print(json.dumps(report, indent=2, sort_keys=True, allow_nan=False))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"joint_score.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
