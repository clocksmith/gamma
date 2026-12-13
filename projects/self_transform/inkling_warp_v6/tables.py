"""Generate the score and timing tables from offline receipts."""

import json
from pathlib import Path


def load(name):
    return json.loads(Path(name + ".json").read_text())


score, audit = load("score"), load("audit")
print("""## Decisions

All eight arms use the same 48 held-out messages. A pair counts only
when both messages are correct. The final 40 follow two common blocks.
Gains and losses are relative to the zero-shot instruction.

| Method | Refund /24 | Delivery /24 | Total /48 | Pairs /24 | Last 40 | Fixed | Lost | FP | FN |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |""")
names = {
    "base": "Instruction",
    "prompt": "Four examples",
    "adapter": "Reset readout adapter",
    "online": "Cumulative readout adapter",
    "textFixed": "Offset, frozen",
    "textEvolving": "Offset, evolving",
    "fixed": "Swaps, frozen",
    "evolving": "Swaps, evolving",
}
for arm, name in names.items():
    v, t = score["arms"][arm], audit["arms"][arm]
    print(
        "| "
        + " | ".join(
            map(
                str,
                [
                    name,
                    v["correct_by_policy"]["refund"],
                    v["correct_by_policy"]["delivery"],
                    v["correct"],
                    v["fully_correct_pairs"],
                    t["after_fork"],
                    len(t["corrections"]),
                    len(t["regressions"]),
                    v["false_positives"],
                    v["false_negatives"],
                ],
            )
        )
        + " |"
    )
print("""
## Recorded costs

GPU timings cover scoring the 48 requests with a single target position
and include hidden-state readback. Four-shot does a fresh prefill. Device
loading, smoke checks, fitting and swaps are separate.

| Method | Input tokens | Total seconds | Median ms | Maximum ms |
| --- | ---: | ---: | ---: | ---: |""")
for arm in ["base", "prompt", "fixed", "evolving"]:
    r = audit["arms"][arm]
    m = r["inference_ms"]
    print(
        f"| {names[arm]} | {r['tokens']} | {m['total'] / 1000:.2f} | {m['median']:.1f} | {m['maximum']:.1f} |"
    )
print()
print(
    f"Obtaining the 48 support vectors took {audit['support_ms']['total'] / 1000:.2f} s once. "
    "Fitting on CPU then took the following times. Both swap arms also ran the scalar comparison."
)
print("""
| Method | Total fit ms | Median per block ms |
| --- | ---: | ---: |""")
for arm in ["fixed", "evolving", "adapter", "online"]:
    m = audit["arms"][arm]["fit_ms"]
    print(f"| {names[arm]} | {m['total']:.2f} | {m['median']:.2f} |")
print("""
These controls share a base feature capture. Adapters were evaluated on
the host. Their times exclude any GPU installation. Scores are forced
binary choices, so none of the times estimate open generation speed.

| Action | Count | Median dispatch ms | Median with verification ms | Max verified ms |
| --- | ---: | ---: | ---: | ---: |""")
for kind, stages in audit["by_action"].items():
    for k, ms in stages.items():
        m = ms["verifiedMs"]
        print(
            f"| {kind} {k} | {m['n']} | {ms['dispatchMs']['median']:.3f} | {m['median']:.3f} | {m['maximum']:.3f} |"
        )
