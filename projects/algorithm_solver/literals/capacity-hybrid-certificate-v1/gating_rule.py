#!/usr/bin/env python3
"""Rung 2 two-ply distinct-next-defect-subspace gating rule (separate from O5).

Decides, from cheap structural features measured ONLY at the hardest uncovered free
occurrences (distinct next defect subspaces in F_p^d / Phi, NOT raw fragment counts),
whether spending solver wall-clock budget on a defect/hybrid tree is warranted:

  - `SKIP_TREE`:        do not run tree search (give remaining wall time to baseline/IP)
  - `TRY_LEVEL0_ONLY`:  emit only the 1-node J=0 stuck certificate (proving OPT >= r + 1)
                        without paying for branching when ply-1/ply-2 fan-out is large
  - `TRY_DEEP_TREE`:    run the budgeted hybrid defect tree (up to J <= max_level, depth <= 2)

Parameters are frozen in `frozen_gating_rule.json` strictly from the 59 seen development
corpora of `capacity-ladder-v1` prior to opening any fresh panel.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
FROZEN_RULE_PATH = HERE / "frozen_gating_rule.json"

DEFAULT_RULE_PARAMS: dict[str, Any] = {
    "schema": "bits-rung2-subspace-gating-rule/v1",
    "max_needed_levels_above_rank": 3,
    "max_ply1_distinct_subspaces": 8,
    "max_ply2_sum_subspaces": 32,
    "max_ply2_child_subspaces": 16,
    "allow_level0_only_shortcut": True,
    "try_level0_when_unstuck_at_rank": True,
}


def load_frozen_rule(path: Path = FROZEN_RULE_PATH) -> dict[str, Any]:
    if path.is_file():
        return json.loads(path.read_text(encoding="utf-8"))
    return dict(DEFAULT_RULE_PARAMS)


def decide_tree_action(
    probe: dict[str, Any],
    *,
    baseline_certified_lb: int | None = None,
    baseline_certified_ub: int | None = None,
    rule: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Apply the frozen Rung 2 two-ply distinct-next-defect-subspace gating rule."""
    cfg = DEFAULT_RULE_PARAMS if rule is None else rule
    r = int(probe["rank"])
    alpha = int(probe["alphabet"])
    lb = r if baseline_certified_lb is None else max(r, int(baseline_certified_lb))
    ub = alpha if baseline_certified_ub is None else int(baseline_certified_ub)
    needed = max(0, lb - r)

    if probe.get("saturated"):
        return {"action": "SKIP_TREE", "reason": "saturated_r_equals_alphabet", "needed_levels": needed}
    if lb >= ub:
        return {"action": "SKIP_TREE", "reason": "already_certified_exact_by_baseline", "needed_levels": needed}
    if probe.get("fragment_limit_hit"):
        return {"action": "SKIP_TREE", "reason": "fragment_limit_hit", "needed_levels": needed}
    if needed > int(cfg["max_needed_levels_above_rank"]):
        return {
            "action": "SKIP_TREE",
            "reason": f"baseline_lb_minus_rank_{needed}_exceeds_tree_ceiling_{cfg['max_needed_levels_above_rank']}",
            "needed_levels": needed,
        }

    stk1 = int(probe.get("ply1_stuck_occurrences") or 0)
    if stk1 <= 0:
        if needed == 0 and bool(cfg.get("try_level0_when_unstuck_at_rank", True)):
            return {
                "action": "TRY_LEVEL0_ONLY",
                "reason": "no_ply1_stuck_at_rank_run_0branch_L0_kernel_space",
                "needed_levels": needed,
            }
        return {"action": "SKIP_TREE", "reason": "no_ply1_stuck_occurrences", "needed_levels": needed}

    q1 = probe.get("ply1_min_distinct_subspaces")
    if q1 is None:
        return {"action": "SKIP_TREE", "reason": "missing_q1", "needed_levels": needed}

    q1_ok = int(q1) <= int(cfg["max_ply1_distinct_subspaces"])
    p2_all_stuck = bool(probe.get("ply2_all_stuck"))
    sum_q2 = probe.get("ply2_sum_q2")
    max_q2 = probe.get("ply2_max_q2")

    if not q1_ok:
        if needed == 0 and bool(cfg.get("allow_level0_only_shortcut", True)):
            return {
                "action": "TRY_LEVEL0_ONLY",
                "reason": f"ply1_subspaces_{q1}_exceeds_{cfg['max_ply1_distinct_subspaces']}_use_1node_level0_only",
                "needed_levels": needed,
            }
        return {
            "action": "SKIP_TREE",
            "reason": f"ply1_subspaces_{q1}_exceeds_{cfg['max_ply1_distinct_subspaces']}",
            "needed_levels": needed,
        }

    if p2_all_stuck:
        if sum_q2 is not None and int(sum_q2) > int(cfg["max_ply2_sum_subspaces"]):
            if needed == 0 and bool(cfg.get("allow_level0_only_shortcut", True)):
                return {
                    "action": "TRY_LEVEL0_ONLY",
                    "reason": f"ply2_sum_{sum_q2}_exceeds_{cfg['max_ply2_sum_subspaces']}_use_1node_level0_only",
                    "needed_levels": needed,
                }
            return {
                "action": "SKIP_TREE",
                "reason": f"ply2_sum_{sum_q2}_exceeds_{cfg['max_ply2_sum_subspaces']}",
                "needed_levels": needed,
            }
        if max_q2 is not None and int(max_q2) > int(cfg["max_ply2_child_subspaces"]):
            if needed == 0 and bool(cfg.get("allow_level0_only_shortcut", True)):
                return {
                    "action": "TRY_LEVEL0_ONLY",
                    "reason": f"ply2_max_child_{max_q2}_exceeds_{cfg['max_ply2_child_subspaces']}_use_1node_level0_only",
                    "needed_levels": needed,
                }
            return {
                "action": "SKIP_TREE",
                "reason": f"ply2_max_child_{max_q2}_exceeds_{cfg['max_ply2_child_subspaces']}",
                "needed_levels": needed,
            }

    return {
        "action": "TRY_DEEP_TREE",
        "reason": f"low_subspace_fanout_q1={q1}_p2all={p2_all_stuck}_sumq2={sum_q2}_maxq2={max_q2}",
        "needed_levels": needed,
    }
