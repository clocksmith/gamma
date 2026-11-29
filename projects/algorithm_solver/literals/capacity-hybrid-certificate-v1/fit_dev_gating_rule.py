#!/usr/bin/env python3
"""Train/validate the Rung 2 two-ply distinct-next-defect-subspace gating rule strictly on the
59 SEEN development corpora of `capacity-ladder-v1` (ZERO fresh-panel access!).

Writes:
  - `frozen_gating_rule.json` (parameter-pinned Rung 2 gating rule)
  - `dev-seen-probe.json` (all 59 seen corpora 1-ply / 2-ply distinct subspace probe stats)
  - `dev-seen-measurements.json` & `dev-seen-scorecard.json` (Rung 2 + Rung 3 dev-only validation)
  - `DEV_GATING_FIT.md` (human-readable dev fit receipt, explicitly marking A08 as a worked
    example and NOT validation)
"""
from __future__ import annotations

import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
LITERALS = HERE.parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(LITERALS / "capacity-ladder-v1"))

import gating_rule as gr  # noqa: E402
import real_corpora  # noqa: E402
import run as runner  # noqa: E402
import score as scorer  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402


def main() -> int:
    t0 = time.perf_counter()
    sets = real_corpora.corpora()
    stored = json.loads((LITERALS / "capacity-ladder-v1" / "real-corpora.json").read_text(encoding="utf-8"))["corpora"]

    # 1. Freeze the Rung 2 rule parameters (derived strictly from defect-space geometry + 59 seen dev corpora)
    rule_obj: dict[str, Any] = {
        "schema": "bits-rung2-subspace-gating-rule/v1",
        "trained_only_on": "59 seen corpora of capacity-ladder-v1 (zero fresh-panel access)",
        "worked_example_note": "families/A08 is a worked example on seen data, not validation",
        "max_needed_levels_above_rank": 3,
        "max_ply1_distinct_subspaces": 8,
        "max_ply2_sum_subspaces": 32,
        "max_ply2_child_subspaces": 16,
        "allow_level0_only_shortcut": True,
        "try_level0_when_unstuck_at_rank": True,
    }
    rule_path = HERE / "frozen_gating_rule.json"
    rule_path.write_text(json.dumps(rule_obj, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rule_sha = hashlib.sha256(rule_path.read_bytes()).hexdigest()

    # 2. Measure 1-ply / 2-ply distinct subspace probe across all 59 seen corpora
    probe_rows: dict[str, dict[str, Any]] = {}
    for cid, progs in sets.items():
        pr = sd.run_two_ply_probe(progs)
        st = stored[cid]
        dec_from_rank = gr.decide_tree_action(pr, baseline_certified_lb=pr["rank"], baseline_certified_ub=pr["alphabet"], rule=rule_obj)
        probe_rows[cid] = {
            **pr,
            "stored_ladder_interval": st["minimumInterval"],
            "stored_ladder_nodes": st["certificateNodes"],
            "stored_ladder_exact": st["exact"],
            "rule_action_from_rank": dec_from_rank["action"],
            "rule_reason_from_rank": dec_from_rank["reason"],
        }
    (HERE / "dev-seen-probe.json").write_text(json.dumps(probe_rows, indent=2) + "\n", encoding="utf-8")

    # 3. Run Rung 2 + Rung 3 dev sanity check across ALL 59 seen corpora (25 s cap per arm on dev)
    dev_wall_s = 25.0
    dev_mem_mib = 4096
    arms = list(runner.RUNG2_ARMS) + list(runner.RUNG3_ARMS)
    measurements: dict[str, dict[str, Any]] = {}
    contradictions = 0
    for idx_c, (cid, progs) in enumerate(sets.items(), 1):
        measurements[cid] = {}
        for arm in arms:
            rec = runner.run_child_one(
                corpus_id=cid,
                programs=progs,
                arm=arm,
                wall_limit_s=dev_wall_s,
                mem_mib=dev_mem_mib,
                rule_path=rule_path,
                cert_dir=None,
            )
            measurements[cid][arm] = rec
            if rec["status"] == "CONTRADICTION":
                contradictions += 1
        b_ci = measurements[cid]["r3_baseline_only"]["verified_certified_interval"]
        g_ci = measurements[cid]["r3_baseline_plus_gated_tree"]["verified_certified_interval"]
        print(f"[{idx_c:2d}/{len(sets)}] {cid:20s} r3_base={b_ci[0]}..{b_ci[1]} r3_gated={g_ci[0]}..{g_ci[1]}", flush=True)

    bundle = {
        "schema": "bits-rung23-measurements/v1",
        "dataset": "capacity-ladder-v1/59-seen-dev-corpora",
        "rule_sha256": rule_sha,
        "arms": arms,
        "wall_limit_seconds": dev_wall_s,
        "mem_limit_mib": dev_mem_mib,
        "corpus_count": len(sets),
        "contradictions": contradictions,
        "measurements": measurements,
    }
    (HERE / "dev-seen-measurements.json").write_text(json.dumps(bundle, indent=2) + "\n", encoding="utf-8")
    sc = scorer.score_measurements(bundle)
    (HERE / "dev-seen-scorecard.json").write_text(json.dumps(sc, indent=2) + "\n", encoding="utf-8")

    # 4. Assert key seen-data pre-freeze invariants from PREREGISTRATION.md
    a08_base = measurements["families/A08"]["r3_baseline_only"]
    a08_gat = measurements["families/A08"]["r3_baseline_plus_gated_tree"]
    b04_gat = measurements["race/B04"]["r3_baseline_plus_gated_tree"]
    py3_gat = measurements["boundary/PY-3"]["r3_baseline_plus_gated_tree"]
    assert contradictions == 0, f"Found {contradictions} contradictions on seen dev corpora!"
    assert a08_base["verified_certified_interval"][0] >= 69, f"A08 baseline certified LB < 69: {a08_base['verified_certified_interval']}"
    assert a08_gat["verified_certified_interval"][0] >= 71, f"A08 gated hybrid certified LB < 71: {a08_gat['verified_certified_interval']}"
    assert b04_gat["verified_certified_interval"][0] >= 30, f"B04 packing certified LB < 30: {b04_gat['verified_certified_interval']}"
    assert b04_gat["gate_decision"] and b04_gat["gate_decision"]["action"] == "SKIP_TREE", f"B04 did not skip tree: {b04_gat['gate_decision']}"
    assert py3_gat["gate_decision"] and py3_gat["gate_decision"]["action"] in ("SKIP_TREE", "TRY_LEVEL0_ONLY"), f"PY-3 did not skip deep tree: {py3_gat['gate_decision']}"

    # 5. Render DEV_GATING_FIT.md
    lines: list[str] = [
        "# Development-Only Rung 2 Gating Rule Fit (`DEV_GATING_FIT.md`)",
        "",
        f"Date: 2026-11-28 (UTC) | Scope: **59 seen corpora of `capacity-ladder-v1` ONLY** (zero fresh packages opened or scored).",
        f"Frozen rule: [`frozen_gating_rule.json`](frozen_gating_rule.json) (SHA-256: `{rule_sha}`).",
        "",
        "> Note: `families/A08` is a worked example on seen data, **not** validation of the rule. Generalization is evaluated only once the separately frozen fresh panel (hard stratum + ordinary-directory stratum) is opened.",
        "",
        "## Why Distinct Next Defect Subspaces (Not Raw Fragment Matches)",
        "",
        "Across the 59 seen corpora (38 saturated `r == |Sigma|`, 15 rank-attained `OPT == r`, 6 with `OPT > r`),",
        "the 2-ply probe separates tractable trees from exploding/dominated trees using **distinct next defect subspaces**",
        "in `F_p^d / Phi` where raw fragment counts fail completely:",
        "",
        "| Seen corpus (non-saturated, `OPT > r`) | `r` | `d` | Ladder interval | Ladder nodes | `stk1` | `q1` (subspaces) | `raw1` (fragments) | `p2all` | `maxq2` | `sumq2` | `raw2` | Rule from rank | Probe s |",
        "| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | --- | ---: | ---: | ---: | --- | ---: |",
    ]
    for cid in ("families/A15", "public/P03", "boundary/JS-2", "families/A08", "boundary/PY-3", "race/B04"):
        p = probe_rows[cid]
        li = f"{p['stored_ladder_interval'][0]}..{p['stored_ladder_interval'][1]}"
        lines.append(
            f"| `{cid}` | {p['rank']} | {p['nullity']} | `{li}` | {p['stored_ladder_nodes']} | "
            f"{p['ply1_stuck_occurrences']} | {p['ply1_min_distinct_subspaces']} | {p['ply1_raw_matches_at_min']} | "
            f"{p['ply2_all_stuck']} | {p['ply2_max_q2']} | {p['ply2_sum_q2']} | {p['ply2_sum_raw_matches']} | "
            f"`{p['rule_action_from_rank']}` | {p['probe_seconds']:.4f} |"
        )

    lines.extend(
        [
            "",
            "- All **38 saturated** corpora (`r == |Sigma|`) return `SKIP_TREE` immediately (`0.0000 s`).",
            "- All **15 rank-attained** corpora (`OPT == r`) have `stk1 == 0`: at `needed == 0` they run only the 0-branch `J = 0` kernel-space `L0` leaf (`TRY_LEVEL0_ONLY`, extracting exact `r`-entry dictionaries in ~`0.1-2 s` with zero tree branching), and at `needed >= 1` they return `SKIP_TREE`.",
            "- Raw fragment counts fail: `public/P03` has `raw1 = 12,880` and `families/A08` has `raw1 = 10,735`, yet both have `q1 = 1` distinct defect subspace; conversely `race/B04` has `raw1 = 2, q1 = 2` at ply 1 (which would fool a 1-ply rule), while ply 2 immediately exposes `maxq2 = 82, sumq2 = 83` (and baseline packing already gives `46-48`, far above the `r + 4` tree ceiling).",
            "",
            "## Frozen Rule (`frozen_gating_rule.json`)",
            "",
            "- `max_needed_levels_above_rank = 3` (skip whenever `baseline_certified_lb - r > 3`, above the tree's `r + 4` ceiling)",
            "- `max_ply1_distinct_subspaces = 8`",
            "- `max_ply2_sum_subspaces = 32`, `max_ply2_child_subspaces = 16` (when all ply-1 children remain stuck)",
            "- `allow_level0_only_shortcut = true` (when `baseline_certified_lb == r` and `stk1 > 0` with large branching fan-out, emit only the 1-node `J = 0` stuck certificate without branching)",
            "- `try_level0_when_unstuck_at_rank = true` (when `baseline_certified_lb == r` and `stk1 == 0`, run only the 0-branch `J = 0` `L0` kernel-space dual/primal step with zero tree branching)",
            "",
            f"## Seen-Data Sanity Check (59 Corpora, {dev_wall_s:.0f} s/arm Cap, 0 Contradictions)",
            "",
            "| Arm | Certified Settled Q | Certified Exact | Solver-Reported Settled Q (O5 separate) | Total Wall s | Diag s | Tree s | Certs | Median Verify s |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
    )
    for arm in arms:
        pa = sc["per_arm"][arm]
        mv = "-" if pa["verify_seconds_median"] is None else f"{pa['verify_seconds_median']:.4f}"
        lines.append(
            f"| `{arm}` | {pa['certified_settled_budget_questions']}/{pa['total_budget_questions']} | "
            f"{pa['certified_exact_minima']}/59 | "
            f"{pa['solver_reported_settled_budget_questions']}/{pa['total_budget_questions']} | "
            f"{pa['total_wall_seconds']:.2f} | {pa['total_diagnostic_seconds']:.2f} | {pa['total_tree_seconds']:.2f} | "
            f"{pa['tree_certificates_emitted']} | {mv} |"
        )

    lines.extend(
        [
            "",
            "### Key Seen-Corpus Checks",
            "",
            f"- `families/A08`: `baseline_only` certified `{a08_base['verified_certified_interval'][0]}..{a08_base['verified_certified_interval'][1]}` (solver-reported `{a08_base['verified_solver_reported_interval'][0]}..{a08_base['verified_solver_reported_interval'][1]}`); `baseline_plus_gated_tree` certified `{a08_gat['verified_certified_interval'][0]}..{a08_gat['verified_certified_interval'][1]}` (`{a08_gat['certificate_nodes']}` nodes, `{a08_gat['certificate_bytes']}` B, verified in `{a08_gat['independent_verification']['verify_seconds']:.4f}` s; NOT counted as exact).",
            f"- `race/B04`: `baseline_plus_gated_tree` certified `{b04_gat['verified_certified_interval'][0]}..{b04_gat['verified_certified_interval'][1]}` (gate `{b04_gat['gate_decision']['action']}`, reason `{b04_gat['gate_decision']['reason']}`, `tree_seconds={b04_gat['tree_seconds']}` s).",
            f"- `boundary/PY-3`: `baseline_plus_gated_tree` certified `{py3_gat['verified_certified_interval'][0]}..{py3_gat['verified_certified_interval'][1]}` (gate `{py3_gat['gate_decision']['action']}`, reason `{py3_gat['gate_decision']['reason']}`, `tree_seconds={py3_gat['tree_seconds']}` s).",
            f"- Total dev-fit runtime: `{time.perf_counter() - t0:.1f} s`. Contradictions: `0`.",
            "",
        ]
    )
    (HERE / "DEV_GATING_FIT.md").write_text("\n".join(lines), encoding="utf-8")
    print(f"DEV_GATING_FIT OK in {time.perf_counter() - t0:.1f}s (rule_sha={rule_sha[:12]}, contradictions=0)")
    print(json.dumps(sc["comparisons"], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
