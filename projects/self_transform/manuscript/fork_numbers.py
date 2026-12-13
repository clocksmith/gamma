"""Render only the verified fork logs and the frozen, label-free diagnostic."""

from pathlib import Path
import json


def fork_values():
    folder = Path("../inkling_warp_v6")

    def load(k):
        return json.loads((folder / (k + ".json")).read_text())

    audit, test, limit, cap = map(load, ["audit", "score", "disagreement", "ceiling"])
    rows = []
    out = {}
    for k, name in [
        ("base", "Instruction only"),
        ("prompt", "Four examples in context"),
        ("adapter", "Reset adapter"),
        ("online", "Cumulative adapter"),
        ("textFixed", "Offset, frozen strategy"),
        ("textEvolving", "Offset, evolving strategy"),
        ("fixed", "Swaps, frozen strategy"),
        ("evolving", "Swaps, evolving strategy"),
    ]:
        r = test["arms"][k]
        t = audit["arms"][k]
        assert t["correct"] == r["correct"] == sum(r["correct_by_policy"].values())
        assert t["after_fork"] == sum(r["correct_by_block"][2:])
        out["fork" + k] = r["correct"]
        rows.append(
            " & ".join(
                map(
                    str,
                    [
                        name,
                        r["correct_by_policy"]["refund"],
                        r["correct_by_policy"]["delivery"],
                        r["correct"],
                        r["fully_correct_pairs"],
                        t["after_fork"],
                        len(t["corrections"]),
                        len(t["regressions"]),
                    ],
                )
            )
            + r" \\"
        )
    assert not audit["passes"]
    out.update(
        forkrows="\n".join(rows),
        changes=len(audit["blocks_with_different_programs"]),
        labeldiff=len(audit["different_decisions"]),
        writes=audit["nonidentity"],
        externaleq=sum(
            48 - len(audit["arms"][k]["external_disagreements"])
            for k in ("fixed", "evolving")
        ),
        ontime=f"{audit['by_action']['exchange']['install']['verifiedMs']['median']:.2f}",
        offtime=f"{audit['by_action']['exchange']['revert']['verifiedMs']['median']:.2f}",
        edits_ms=f"{audit['arms']['evolving']['fit_ms']['median']:.2f}",
        menucap=limit["menu_vs_fixed"]["max_possible_gain"],
        menublocks=limit["menu_vs_fixed"]["possibly_changed_blocks"],
        menup=limit["menu_vs_fixed"]["raw_p_floor"],
        oracleblock=cap["summary"]["block_max"],
        reach_max=cap["summary"]["all"]["max"],
    )
    return out
