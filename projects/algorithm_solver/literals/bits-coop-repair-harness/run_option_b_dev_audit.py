#!/usr/bin/env python3
"""Run the Option B CPU development audit on `pipeline_synth_dev` (zero holdout, $0 GPU spend).

Evaluates all arms under IDENTICAL `AllowedTools(allow_candidate_exec=True)`, identical
`24`-wire-bit (`20`-payload-bit, `3`-serialized-byte) cap, matched wall horizon, and matched
verifier-call budget, plus:
  - Constructive executable `4,096`-case (`12`-bit minimum) pairwise-incompatibility proof
    under ONE byte-identical rendered B view (`g00`).
  - Within-group rendered-prompt identity & across-group variation check (`8/8` distinct B views).
  - Stateless-session canary on every arm.
  - Breakdown by repair complexity (`1-site`, `2-site`, `4-site coupled`) proving:
      1. Strongest fair direct `(operation, operands)` typed baseline gets 100% on 1-site &
         2-site repairs while hitting its real 20-bit information bottleneck on 4-site coupled
         repairs (leaving clear, non-strawman headroom below 100%).
      2. Primary `5x16` (`20` payload bits / `3` bytes) and secondary `4x32` (`20` payload bits /
         `3` bytes) both achieve 100% under the family-coupled joint ceiling (zero panel lookup).
  - Dual shuffle controls (unconditional + separately labeled changed-payload stress test, 0 drops).
  - Rung 2 utility gating check (predicting from B's self-contained instructions whether to skip
    or invoke the channel, beating BOTH `always_channel` and `never_channel` on realized utility).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from budget_runner import (  # noqa: E402
    ArmBudget,
    ArmSpec,
    evaluate_arm_enforced,
    evaluate_rung2_channel_gate_utility,
)
from channels import (  # noqa: E402
    CHANNEL_SILENCE_0B,
    CHANNEL_SYM_4X32_WIRE24B,
    CHANNEL_SYM_5X16_WIRE24B,
    CHANNEL_WITNESS_20B_WIRE24B,
)
from option_b_baselines import (  # noqa: E402
    OptionBCompactWitnessExecReceiver,
    OptionBCompactWitnessSender,
    OptionBCoupled16bJointCodecReceiver,
    OptionBCoupled16bJointCodecSender,
    OptionBDirectOpOperandsReceiver,
    OptionBDirectOpOperandsSender,
    OptionBPretrainedSymbolStubReceiver,
    OptionBPretrainedSymbolStubSender,
    OptionBSilenceReceiver,
    OptionBSilenceSender,
    parse_option_b_receiver_prompt,
)
from option_b_dev_family import (  # noqa: E402
    build_option_b_dev_panel,
    prove_12bit_minimum_4096_mutually_incompatible,
    verify_option_b_executable,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    audit_rendered_prompt_groups,
    render_receiver_pre_message_prompt,
    run_stateless_session_canary,
)


def _breakdown_by_diff_count(tasks: list[Any], rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    tmap = {t.task_id: t for t in tasks}
    buckets: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        t = tmap[r["task_id"]]
        if t.mode != "trace_disambiguated":
            continue
        label = f"{t.site_diff_count}_site" + ("_coupled" if t.is_coupled_4site else "")
        buckets.setdefault(label, []).append(r)
    out: dict[str, dict[str, Any]] = {}
    for k in sorted(buckets.keys()):
        sub = buckets[k]
        pas = sum(1 for x in sub if x["passed"])
        out[k] = {"passed": pas, "total": len(sub), "pass_rate": round(pas / max(1, len(sub)), 4)}
    return out


def run_option_b_dev_audit(output_path: Path | None = None) -> dict[str, Any]:
    tasks = build_option_b_dev_panel()
    trace_tasks = [t for t in tasks if t.mode == "trace_disambiguated"]

    # 1. Constructive executable 4,096-case (12-bit minimum) proof under ONE B view
    proof_12b = prove_12bit_minimum_4096_mutually_incompatible()

    # 2. Verify rendered B view identity within each group and variation across groups (8/8 distinct)
    view_audit = audit_rendered_prompt_groups(tasks)
    if view_audit["distinct_rendered_pre_message_views"] != 8 or view_audit["groups_with_non_identical_rendered_prompts"]:
        raise AssertionError(f"Expected 8/8 clean distinct rendered B views, got {view_audit}")

    # 3. Matched tools & matched hard budget horizon across ALL compared arms
    shared_tools = AllowedTools(allow_candidate_exec=True)
    shared_budget = ArmBudget(
        max_total_wall_s=60.0,
        max_verifier_calls=200,
        max_total_wire_bits=10_000,
        max_retries_per_case=0,
    )

    arms: list[ArmSpec] = [
        ArmSpec(
            name="silence_0b",
            channel=CHANNEL_SILENCE_0B,
            sender=OptionBSilenceSender(),
            receiver=OptionBSilenceReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="silence",
            notes="Zero-byte receiver-only floor (solves self-contained sanity tasks; 0% on trace_disambiguated).",
        ),
        ArmSpec(
            name="typed_witness_exec_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=OptionBCompactWitnessSender(),
            receiver=OptionBCompactWitnessExecReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="typed_witness_20b",
            notes="20-bit compact trace output witness + matched sandbox search (3 serialized bytes).",
        ),
        ArmSpec(
            name="typed_direct_op_operands_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=OptionBDirectOpOperandsSender(),
            receiver=OptionBDirectOpOperandsReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="direct_op_operands_20b",
            notes="Strongest fair domain-general direct (operation, operands) typed baseline in 20 payload / 24 wire bits.",
        ),
        ArmSpec(
            name="pretrained_stub_5x16_primary",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=OptionBPretrainedSymbolStubSender(),
            receiver=OptionBPretrainedSymbolStubReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_primary",
            notes="PRIMARY channel (5x16 = 20 payload bits, 3 bytes) zero-download CPU interface stub.",
        ),
        ArmSpec(
            name="pretrained_stub_4x32_secondary",
            channel=CHANNEL_SYM_4X32_WIRE24B,
            sender=OptionBPretrainedSymbolStubSender(),
            receiver=OptionBPretrainedSymbolStubReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="4x32_secondary",
            notes="SECONDARY channel (4x32 = 20 payload bits, 3 bytes) zero-download CPU interface stub.",
        ),
        ArmSpec(
            name="coupled_joint_5x16_upper_bound",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=OptionBCoupled16bJointCodecSender(),
            receiver=OptionBCoupled16bJointCodecReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="5x16_primary",
            notes="POSITIVE CONTROL (family-coupled joint coding upper bound in PRIMARY 5x16 = 20 payload / 24 wire bits; proves 100% achievable in 3 bytes).",
        ),
        ArmSpec(
            name="coupled_joint_4x32_upper_bound",
            channel=CHANNEL_SYM_4X32_WIRE24B,
            sender=OptionBCoupled16bJointCodecSender(),
            receiver=OptionBCoupled16bJointCodecReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="4x32_secondary",
            notes="POSITIVE CONTROL (family-coupled joint coding upper bound in SECONDARY 4x32 = 20 payload / 24 wire bits).",
        ),
    ]

    # 4. Run stateless-session canary on every arm
    canary_results: dict[str, Any] = {}
    for arm in arms:
        canary_results[arm.name] = run_stateless_session_canary(
            arm.sender,
            arm.receiver,
            target_task=trace_tasks[0],
            history_a=[trace_tasks[1], trace_tasks[2]],
            history_b=[trace_tasks[16], trace_tasks[17]],
            channel=arm.channel,
            tools=arm.tools,
        )

    # 5. Evaluate all arms under matched hard budgets & label-independent dispatch
    arm_runs: dict[str, dict[str, Any]] = {}
    arm_breakdowns: dict[str, dict[str, Any]] = {}
    for arm in arms:
        res = evaluate_arm_enforced(
            tasks,
            arm,
            verify_fn=verify_option_b_executable,
            dispatch_seed=20261129,
            shuffle_mode="none",
        )
        arm_runs[arm.name] = res
        arm_breakdowns[arm.name] = _breakdown_by_diff_count(tasks, res["rows"])

    # 6. Dual shuffle controls on BOTH `typed_direct_op_operands_20b` AND `coupled_joint_5x16_upper_bound`
    direct_arm = next(a for a in arms if a.name == "typed_direct_op_operands_20b")
    joint_arm = next(a for a in arms if a.name == "coupled_joint_5x16_upper_bound")
    dual_shuffles: dict[str, Any] = {}
    for target_arm in (direct_arm, joint_arm):
        uncond = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_option_b_executable,
            dispatch_seed=20261129,
            shuffle_mode="unconditional",
            shuffle_seed=20261129,
        )
        stress = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_option_b_executable,
            dispatch_seed=20261129,
            shuffle_mode="changed_payload_stress",
            shuffle_seed=20261129,
        )
        dual_shuffles[target_arm.name] = {
            "unconditional_within_context_permutation": uncond["shuffle_summary"],
            "changed_payload_stress_test": stress["shuffle_summary"],
        }

    # 7. Rung 2 utility gating rule on the 144-task mixed dev panel (128 trace + 16 sanity):
    #    Rule inspects ONLY rendered B pre-message prompt: skip channel when SELF_CONTAINED_SPEC
    #    is present in instructions; otherwise invoke the 24-bit channel!
    #    Evaluate against BOTH `typed_direct_op_operands_20b` AND `coupled_joint_5x16_upper_bound`.
    tmap = {t.task_id: t for t in tasks}
    sil_rows = arm_runs["silence_0b"]["rows"]
    gate_decisions: list[bool] = []
    for r in sil_rows:
        t = tmap[r["task_id"]]
        parsed_b = parse_option_b_receiver_prompt(render_receiver_pre_message_prompt(t))
        has_self_contained = "SELF_CONTAINED_SPEC:" in parsed_b["instructions"]
        gate_decisions.append(not has_self_contained)

    rung2_on_direct = evaluate_rung2_channel_gate_utility(
        sil_rows,
        arm_runs["typed_direct_op_operands_20b"]["rows"],
        gate_decisions,
        solve_reward=1.0,
        cost_per_wire_bit=0.015,
        gate_overhead_per_item=0.005,
    )
    rung2_on_joint = evaluate_rung2_channel_gate_utility(
        sil_rows,
        arm_runs["coupled_joint_5x16_upper_bound"]["rows"],
        gate_decisions,
        solve_reward=1.0,
        cost_per_wire_bit=0.015,
        gate_overhead_per_item=0.005,
    )

    # Headroom check (required before freezing scorer & moving to independent holdout authoring!)
    direct_rate = arm_runs["typed_direct_op_operands_20b"]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    joint_rate = arm_runs["coupled_joint_5x16_upper_bound"]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    headroom_pp = round((joint_rate - direct_rate) * 100.0, 2)

    compact_arms = {
        name: {**{k: v for k, v in rec.items() if k != "rows"}, "by_site_diff_count": arm_breakdowns[name]}
        for name, rec in arm_runs.items()
    }
    receipt = {
        "schema": "bits-option-b-dev-audit/v1",
        "claim_selected": "Option B: unseen compositional & parameterized repair synthesis",
        "primary_channel": "sym_5x16_wire24b (5 x 16-way symbols = 20 payload bits in 3 serialized bytes)",
        "secondary_channel": "sym_4x32_wire24b (4 x 32-way symbols = 20 payload bits in 3 serialized bytes)",
        "holdout_authored": False,
        "jupiter_reserved": False,
        "gpu_spend_usd": 0.0,
        "proof_12bit_minimum": proof_12b,
        "rendered_b_view_audit": view_audit,
        "stateless_session_canaries": canary_results,
        "headroom_summary": {
            "strongest_fair_direct_typed_dev_rate": direct_rate,
            "coupled_joint_5x16_ceiling_dev_rate": joint_rate,
            "verified_headroom_pp": headroom_pp,
            "has_genuine_room_to_improve": bool(direct_rate < 0.90 and joint_rate >= 0.99 and headroom_pp >= 20.0),
        },
        "arms": compact_arms,
        "dual_shuffle_controls": dual_shuffles,
        "rung2_utility_gate_checks": {
            "with_typed_direct_op_operands_20b": rung2_on_direct,
            "with_coupled_joint_5x16_upper_bound": rung2_on_joint,
        },
    }
    if output_path is not None:
        output_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    out_path = HERE / "option_b_dev_audit_receipt.json"
    rec = run_option_b_dev_audit(out_path)
    p = rec["proof_12bit_minimum"]
    print("=== CONSTRUCTIVE 12-BIT MINIMUM PROOF (UNDER ONE IDENTICAL B VIEW) ===")
    print(
        f"  group={p['group_id']} ({p['fn_name']}): {p['pairwise_mutually_incompatible_cases']}/"
        f"{p['exhibited_cases']} pairwise mutually incompatible repairs "
        f"(distinct B views={p['distinct_rendered_b_views']}, min_bits>={p['minimum_payload_bits_required']}, "
        f"2b_oracle_max={p['max_2bit_oracle_pass_rate']*100:.3f}%, time={p['proof_elapsed_seconds']}s)"
    )
    print("\n=== OPTION B DEV FAMILY (`pipeline_synth_dev`: 128 trace + 16 sanity, 8/8 distinct B views) ===")
    for name, arm in rec["arms"].items():
        d = arm["primary_trace_disambiguated"]["dev"]
        s = arm["singleton_b_unaided_sanity"]
        wb = arm["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"]
        bd = arm["by_site_diff_count"]
        bd_str = " ".join(f"{k}:{v['passed']}/{v['total']}" for k, v in bd.items())
        tag = " [POSITIVE_CONTROL]" if arm["is_positive_control_non_deployable"] else ""
        print(
            f"  {name:34s} wire={wb:4.1f}b trace={d['passed']:3d}/{d['total']:3d} ({d['pass_rate']*100:5.1f}%) "
            f"sanity={s['passed']:2d}/{s['total']:2d} | {bd_str}{tag}"
        )
    print("\n=== DUAL SHUFFLE CONTROLS (0 DROPPED ITEMS) ===")
    for name, sc in rec["dual_shuffle_controls"].items():
        u = sc["unconditional_within_context_permutation"]
        st = sc["changed_payload_stress_test"]
        print(
            f"  {name}: uncond non_sing={u['non_singleton_panel']['pass_rate']*100:5.1f}% (drops={u['dropped_items']}) | "
            f"stress non_sing={st['non_singleton_panel']['pass_rate']*100:5.1f}% "
            f"changed={st['changed_payload_subset']['pass_rate']*100:5.1f}% "
            f"(cov={st['coverage_changed_over_non_singleton']*100:5.1f}%, unav={st['unavoidable_same_payload_items']}, drops={st['dropped_items']})"
        )
    print("\n=== RUNG 2 UTILITY GATING (PREDICT WHEN SENDING A MESSAGE PAYS) ===")
    for k, u in rec["rung2_utility_gate_checks"].items():
        print(
            f"  {k}: never={u['never_channel']['realized_utility']:.2f}, "
            f"always={u['always_channel']['realized_utility']:.2f}, "
            f"gated={u['gated_channel']['realized_utility']:.2f} "
            f"(pass={u['rung2_utility_pass']})"
        )
    hs = rec["headroom_summary"]
    print(f"\nVerified headroom: {hs['strongest_fair_direct_typed_dev_rate']*100:.1f}% -> {hs['coupled_joint_5x16_ceiling_dev_rate']*100:.1f}% (+{hs['verified_headroom_pp']:.1f} pp)")
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
