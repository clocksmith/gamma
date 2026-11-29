#!/usr/bin/env python3
"""Run the hardened, budget-enforced cooperative-repair harness on the PUBLIC `v2` CPU regression.

IMPORTANT:
  - Treats `bits-coop-repair-v2` (`b0fc1fc65`) strictly as a PUBLIC CPU isolation regression,
    NOT a sealed holdout.
  - Does NOT generate any fresh sealed families (protocol & scientific claim must be chosen first).
  - Keeps Jupiter parked ($0 GPU spend, zero weight downloads).
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
V2_DIR = HERE.parent / "bits-coop-repair-v2"
for p in (str(HERE), str(V2_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import tasks_v2 as T2  # noqa: E402
import verifier_v2 as V2  # noqa: E402
from baselines import (  # noqa: E402
    CompactTypedWitnessASTReceiver,
    CompactTypedWitnessExecReceiver,
    CompactTypedWitnessSender,
    DevPredicateReceiver,
    DevPredicateSender,
    FrozenPretrainedSymbolReceiver,
    FrozenPretrainedSymbolSender,
    LocalCPUFixedSymbolReferenceBackend,
    OraclePositiveControlPair,
    SilenceReceiver,
    SilenceSender,
)
from budget_runner import (  # noqa: E402
    ArmBudget,
    ArmSpec,
    compare_arms_with_multiplicity_control,
    evaluate_arm_enforced,
    evaluate_rung2_channel_gate_utility,
)
from channels import (  # noqa: E402
    CHANNEL_PREDICATE_12B_WIRE16B,
    CHANNEL_SILENCE_0B,
    CHANNEL_SYM_1X4_8B,
    CHANNEL_SYM_4X32_WIRE24B,
    CHANNEL_SYM_5X16_WIRE24B,
    CHANNEL_WITNESS_20B_WIRE24B,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    audit_rendered_prompt_groups,
    run_stateless_session_canary,
)


def run_public_v2_hardened_audit(output_path: Path | None = None) -> dict[str, Any]:
    tasks = T2.build_benchmark_v2()
    dev_trace = [t for t in tasks if t.split == "dev" and t.mode == "trace_disambiguated"]
    holdout_tasks = [t for t in tasks if t.split == "family_holdout"]

    # 1. Surface exact rendered-prompt view distinctness vs nominal group counts
    view_audit_all = audit_rendered_prompt_groups(tasks)
    view_audit_holdout = audit_rendered_prompt_groups(holdout_tasks)

    # 2. Fit dev-only baselines strictly on `dev` (charging fit setup time to their budget!)
    t_fit0 = time.perf_counter()
    dev_pred_rx = DevPredicateReceiver.fit_on_dev(dev_trace)
    dev_pred_fit_s = time.perf_counter() - t_fit0

    t_fit1 = time.perf_counter()
    witness_ast_rx = CompactTypedWitnessASTReceiver.fit_on_dev(dev_trace)
    witness_ast_fit_s = time.perf_counter() - t_fit1

    # Shared matched arm budget horizon
    base_budget_text = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=500, max_total_wire_bits=100_000)
    tools_text = AllowedTools(allow_candidate_exec=False)
    tools_exec = AllowedTools(allow_candidate_exec=True)

    # Positive control ONLY (non-deployable; 2 payload bits / 8 serialized wire bits)
    oracle_tx, oracle_rx = OraclePositiveControlPair().make_agents(tasks)

    # Frozen pretrained-pair interface exercised via local deterministic CPU stub (zero weights)
    stub_5x16_tx = FrozenPretrainedSymbolSender(LocalCPUFixedSymbolReferenceBackend("sender", CHANNEL_SYM_5X16_WIRE24B))
    stub_5x16_rx = FrozenPretrainedSymbolReceiver(LocalCPUFixedSymbolReferenceBackend("receiver", CHANNEL_SYM_5X16_WIRE24B))
    stub_4x32_tx = FrozenPretrainedSymbolSender(LocalCPUFixedSymbolReferenceBackend("sender", CHANNEL_SYM_4X32_WIRE24B))
    stub_4x32_rx = FrozenPretrainedSymbolReceiver(LocalCPUFixedSymbolReferenceBackend("receiver", CHANNEL_SYM_4X32_WIRE24B))

    arms: list[ArmSpec] = [
        ArmSpec(
            name="silence_0b",
            channel=CHANNEL_SILENCE_0B,
            sender=SilenceSender(),
            receiver=SilenceReceiver(),
            tools=tools_text,
            budget=base_budget_text,
            arity_label="silence",
            notes="Zero-byte receiver-only floor (25% mathematical ceiling on balanced 4-way strata).",
        ),
        ArmSpec(
            name="dev_predicate_codec_16b_text",
            channel=CHANNEL_PREDICATE_12B_WIRE16B,
            sender=DevPredicateSender(),
            receiver=dev_pred_rx,
            tools=tools_text,
            budget=ArmBudget(
                max_total_wall_s=60.0,
                max_verifier_calls=500,
                max_total_wire_bits=100_000,
                setup_seconds_charged=dev_pred_fit_s,
            ),
            arity_label="fixed_predicate_12b",
            notes="Dev-fitted fixed 12-bit diagnostic predicate codec (16 measured wire bits, text/AST only).",
        ),
        ArmSpec(
            name="compact_typed_witness_24b_text",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=CompactTypedWitnessSender(),
            receiver=witness_ast_rx,
            tools=tools_text,
            budget=ArmBudget(
                max_total_wall_s=60.0,
                max_verifier_calls=500,
                max_total_wire_bits=100_000,
                setup_seconds_charged=witness_ast_fit_s,
            ),
            arity_label="typed_witness_20b_text",
            notes="20-bit compact typed witness (24 measured wire bits, dev-fitted AST receiver, exec=False).",
        ),
        ArmSpec(
            name="compact_typed_witness_24b_exec",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=CompactTypedWitnessSender(),
            receiver=CompactTypedWitnessExecReceiver(),
            tools=tools_exec,
            budget=base_budget_text,
            arity_label="typed_witness_20b_exec",
            notes="20-bit compact typed witness (24 measured wire bits, blind AST-probe sandbox receiver, exec=True).",
        ),
        ArmSpec(
            name="pretrained_interface_cpu_stub_5x16",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=stub_5x16_tx,
            receiver=stub_5x16_rx,
            tools=tools_text,
            budget=base_budget_text,
            arity_label="5x16",
            notes="Frozen pretrained-pair symbol-ID interface exercised via CPU reference stub (NOT a neural LLM).",
        ),
        ArmSpec(
            name="pretrained_interface_cpu_stub_4x32",
            channel=CHANNEL_SYM_4X32_WIRE24B,
            sender=stub_4x32_tx,
            receiver=stub_4x32_rx,
            tools=tools_text,
            budget=base_budget_text,
            arity_label="4x32",
            notes="Frozen pretrained-pair symbol-ID interface exercised via CPU reference stub (NOT a neural LLM).",
        ),
        ArmSpec(
            name="oracle_1x4_wire8b_positive_control",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=tools_text,
            budget=base_budget_text,
            is_positive_control_non_deployable=True,
            arity_label="oracle_1x4",
            notes="POSITIVE CONTROL ONLY (NON-DEPLOYABLE): 2 payload bits / 8 measured wire bits = 96/96 holdout.",
        ),
    ]

    # 3. Verify stateless-session canary on every arm before full evaluation
    canary_results: dict[str, Any] = {}
    target_t = holdout_tasks[0]
    hist_a = [dev_trace[0], dev_trace[1]]
    hist_b = [dev_trace[2], dev_trace[3]]
    for arm in arms:
        canary_results[arm.name] = run_stateless_session_canary(
            arm.sender,
            arm.receiver,
            target_task=target_t,
            history_a=hist_a,
            history_b=hist_b,
            channel=arm.channel,
            tools=arm.tools,
        )

    # 4. Evaluate all arms under matched hard budgets and label-independent dispatch
    arm_runs: dict[str, dict[str, Any]] = {}
    for arm in arms:
        res = evaluate_arm_enforced(
            tasks,
            arm,
            verify_fn=V2.verify_patch_executable,
            dispatch_seed=20261129,
            shuffle_mode="none",
        )
        arm_runs[arm.name] = res

    # 5. Per-seed dispatch invariance check on strongest deployable baseline (`compact_typed_witness_24b_exec`)
    exec_arm = next(a for a in arms if a.name == "compact_typed_witness_24b_exec")
    per_seed_exec: dict[str, Any] = {}
    for seed in (101, 202, 303):
        r_s = evaluate_arm_enforced(
            tasks,
            exec_arm,
            verify_fn=V2.verify_patch_executable,
            dispatch_seed=seed,
            shuffle_mode="none",
        )
        per_seed_exec[f"seed_{seed}"] = {
            "dispatch_order_prefix": r_s["dispatch_order_prefix"],
            "holdout": r_s["primary_trace_disambiguated"]["family_holdout"],
        }

    # 6. Dual shuffle controls on BOTH `compact_typed_witness_24b_exec` AND `oracle_1x4_wire8b_positive_control`
    oracle_arm = next(a for a in arms if a.name == "oracle_1x4_wire8b_positive_control")
    dual_shuffle_controls: dict[str, Any] = {}
    for target_arm in (exec_arm, oracle_arm):
        uncond = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=V2.verify_patch_executable,
            dispatch_seed=20261129,
            shuffle_mode="unconditional",
            shuffle_seed=20261129,
        )
        stress = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=V2.verify_patch_executable,
            dispatch_seed=20261129,
            shuffle_mode="changed_payload_stress",
            shuffle_seed=20261129,
        )
        dual_shuffle_controls[target_arm.name] = {
            "unconditional_within_context_permutation": uncond["shuffle_summary"],
            "changed_payload_stress_test": stress["shuffle_summary"],
        }

    # 7. Accuracy vs measured wire bits & multiplicity-controlled comparison against the strongest
    #    deployable text-only baseline (`dev_predicate_codec_16b_text`, 16 wire bits vs 24 wire bits ->
    #    explicitly triggers "same 24-bit cap" wording + refuses decisive CI on 6 clusters)
    comparison_text_only = compare_arms_with_multiplicity_control(
        [arm_runs["pretrained_interface_cpu_stub_5x16"], arm_runs["pretrained_interface_cpu_stub_4x32"]],
        arm_runs["dev_predicate_codec_16b_text"],
        primary_arity=None,  # Triggers Holm-Bonferroni correction across 2 arities
    )

    # 8. Rung 2 utility gating illustration on holdout mixed stream (sanity vs trace_disambiguated)
    sil_holdout_rows = [r for r in arm_runs["silence_0b"]["rows"] if r["split"] == "family_holdout"]
    wit_holdout_rows = [r for r in arm_runs["compact_typed_witness_24b_exec"]["rows"] if r["split"] == "family_holdout"]
    # Oracle-mode gate (invokes channel ONLY on trace_disambiguated, never on b_unaided_sanity)
    gate_decisions = [r["mode"] == "trace_disambiguated" for r in sil_holdout_rows]
    rung2_utility = evaluate_rung2_channel_gate_utility(
        sil_holdout_rows,
        wit_holdout_rows,
        gate_decisions,
        solve_reward=1.0,
        cost_per_wire_bit=0.015,
        gate_overhead_per_item=0.005,
    )

    # Compact summary table (strip per-row lists from top-level receipt so receipt stays crisp)
    compact_arms = {
        name: {k: v for k, v in rec.items() if k != "rows"}
        for name, rec in arm_runs.items()
    }
    receipt = {
        "schema": "bits-coop-repair-hardened-regression/v1",
        "fixture_status": "PUBLIC_CPU_REGRESSION_ONLY_NOT_SEALED",
        "v2_reference_commit": "b0fc1fc65",
        "gpu_spend_usd": 0.0,
        "jupiter_reserved": False,
        "rendered_prompt_view_audit": {
            "all_splits": view_audit_all,
            "family_holdout": view_audit_holdout,
        },
        "stateless_session_canaries": canary_results,
        "arms": compact_arms,
        "per_seed_dispatch_invariance_witness_exec": per_seed_exec,
        "dual_shuffle_controls": dual_shuffle_controls,
        "multiplicity_and_cluster_comparison_example": comparison_text_only,
        "rung2_utility_gate_check": rung2_utility,
    }
    if output_path is not None:
        output_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    out_path = HERE / "public_v2_hardened_audit_receipt.json"
    rec = run_public_v2_hardened_audit(out_path)
    print("=== RENDERED PROMPT VIEW AUDIT (PUBLIC V2 REGRESSION) ===")
    va = rec["rendered_prompt_view_audit"]
    print(
        f"  all: {va['all_splits']['distinct_rendered_pre_message_views']}/"
        f"{va['all_splits']['nominal_groups']} distinct views; "
        f"holdout: {va['family_holdout']['distinct_rendered_pre_message_views']}/"
        f"{va['family_holdout']['nominal_groups']} distinct views"
    )
    print("\n=== ACCURACY VS MEASURED SERIALIZED WIRE BITS (PUBLIC V2 HOLDOUT) ===")
    for name, arm in rec["arms"].items():
        h = arm["primary_trace_disambiguated"]["family_holdout"]
        d = arm["primary_trace_disambiguated"]["dev"]
        wb = arm["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"]
        tag = " [POSITIVE_CONTROL_NON_DEPLOYABLE]" if arm["is_positive_control_non_deployable"] else ""
        exec_flag = "exec=Y" if arm["allowed_tools"]["allow_candidate_exec"] else "exec=N"
        print(
            f"  {name:38s} wire={wb:4.1f}b ({exec_flag}) "
            f"dev={d['passed']:2d}/{d['total']:2d} ({d['pass_rate']*100:5.1f}%) "
            f"holdout={h['passed']:2d}/{h['total']:2d} ({h['pass_rate']*100:5.1f}%){tag}"
        )
    print("\n=== DUAL SHUFFLE CONTROLS ===")
    for name, sc in rec["dual_shuffle_controls"].items():
        u = sc["unconditional_within_context_permutation"]
        s = sc["changed_payload_stress_test"]
        print(
            f"  {name}: unconditional whole={u['whole_panel']['pass_rate']*100:5.1f}% "
            f"(cov={u['payload_change_coverage']*100:5.1f}%, drops={u['dropped_items']}) | "
            f"stress whole={s['whole_panel']['pass_rate']*100:5.1f}% "
            f"changed={s['changed_payload_subset']['pass_rate']*100:5.1f}% "
            f"(cov={s['coverage_changed_over_non_singleton']*100:5.1f}%, "
            f"unav={s['unavoidable_same_payload_items']}, drops={s['dropped_items']})"
        )
    print(f"\nWrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
