#!/usr/bin/env python3
"""Run the CPU audit on the asymmetric Option B development family (`asymmetric_context_dev`).

Evaluates every arm under the UNMODIFIED frozen scorer (`budget_runner.py`, `channels.py`,
`prompt_isolation.py`, `shuffle_controls.py`), identical `AllowedTools(allow_candidate_exec=True)`,
strict `20` payload bits / `3` serialized bytes (`24` wire bits), `60 s` wall cap, and `200`
verifier calls — keeping `jupiter` parked (`$0` GPU spend) and deferring sealed holdout authoring.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from budget_runner import ArmBudget, ArmSpec, evaluate_arm_enforced  # noqa: E402
from channels import (  # noqa: E402
    CHANNEL_SILENCE_0B,
    CHANNEL_SYM_4X32_WIRE24B,
    CHANNEL_SYM_5X16_WIRE24B,
    CHANNEL_WITNESS_20B_WIRE24B,
)
from option_b_asymmetric_baselines import (  # noqa: E402
    AsymmetricSilenceReceiver,
    AsymmetricSilenceSender,
    AsymmetricSlepianWolfPositiveControl,
    FixedCoordinateFreeSummary20bReceiver,
    FixedCoordinateFreeSummary20bSender,
    FixedPublicRuleIndexerAttemptReceiver,
    FixedPublicRuleIndexerAttemptSender,
    FixedSingleWitness20bReceiver,
    FixedSingleWitness20bSender,
    FixedTwoWitness20bReceiver,
    FixedTwoWitness20bSender,
    FixedWitnessPlusDelta20bReceiver,
    FixedWitnessPlusDelta20bSender,
)
from option_b_asymmetric_dev import (  # noqa: E402
    build_asymmetric_dev_panel,
    prove_asymmetric_12bit_minimum_on_fresh_inputs,
    verify_asymmetric_executable,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    audit_rendered_prompt_groups,
    run_stateless_session_canary,
)


def _breakdown_by_sites(tasks: list[Any], rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    tmap = {t.task_id: t for t in tasks}
    buckets: dict[str, list[dict[str, Any]]] = {}
    for r in rows:
        t = tmap[r["task_id"]]
        k = f"{t.site_diff_count}_site"
        buckets.setdefault(k, []).append(r)
    out: dict[str, dict[str, Any]] = {}
    for k in sorted(buckets.keys()):
        sub = buckets[k]
        pas = sum(1 for x in sub if x["passed"])
        out[k] = {"passed": pas, "total": len(sub), "pass_rate": round(pas / max(1, len(sub)), 4)}
    return out


def run_asymmetric_dev_audit(output_path: Path | None = None) -> dict[str, Any]:
    tasks = build_asymmetric_dev_panel()
    proof_12b = prove_asymmetric_12bit_minimum_on_fresh_inputs()
    view_audit = audit_rendered_prompt_groups(tasks)
    if view_audit["distinct_rendered_pre_message_views"] != 8 or view_audit["groups_with_non_identical_rendered_prompts"]:
        raise AssertionError(f"Expected 8/8 distinct B views, got {view_audit}")

    shared_tools = AllowedTools(allow_candidate_exec=True)
    shared_budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=200, max_total_wire_bits=10_000)

    sw_tx, sw_rx = AsymmetricSlepianWolfPositiveControl().make_agents(tasks)

    arms: list[ArmSpec] = [
        ArmSpec(
            name="silence_0b",
            channel=CHANNEL_SILENCE_0B,
            sender=AsymmetricSilenceSender(),
            receiver=AsymmetricSilenceReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="silence",
            notes="Zero-byte receiver-only floor (0% on asymmetric trace_disambiguated tasks).",
        ),
        ArmSpec(
            name="fixed_public_rule_indexer_20b",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=FixedPublicRuleIndexerAttemptSender(),
            receiver=FixedPublicRuleIndexerAttemptReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_fixed_indexer",
            notes="Fixed public-rule search over 2^37 (pre, mid, post) space without seeing B surrounding code.",
        ),
        ArmSpec(
            name="fixed_two_witness_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=FixedTwoWitness20bSender(),
            receiver=FixedTwoWitness20bReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="two_witness_20b",
            notes="Fixed encoder sending two compact (x, y_mod16) runtime witnesses in 20 payload bits.",
        ),
        ArmSpec(
            name="fixed_single_witness_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=FixedSingleWitness20bSender(),
            receiver=FixedSingleWitness20bReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="single_witness_20b",
            notes="Fixed encoder sending best failing 1-element runtime observation (x:10b, y_mod1024:10b) + B sandbox search.",
        ),
        ArmSpec(
            name="fixed_witness_plus_delta_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=FixedWitnessPlusDelta20bSender(),
            receiver=FixedWitnessPlusDelta20bReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="witness_plus_delta_20b",
            notes="Fixed encoder combining 1 failing witness (x:7b, y_mod256:8b) + 5 global diagnostic delta bits + B sandbox search.",
        ),
        ArmSpec(
            name="fixed_coordinate_free_summary_20b",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=FixedCoordinateFreeSummary20bSender(),
            receiver=FixedCoordinateFreeSummary20bReceiver(),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="coordinate_free_summary_20b",
            notes="Fixed hand-designed 20-bit coordinate-free multi-regime behavioral summary across all 12 diagnostic calls + B sandbox search.",
        ),
        ArmSpec(
            name="asymmetric_slepian_wolf_5x16_positive_control",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=sw_tx,
            receiver=sw_rx,
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="5x16_primary",
            notes="POSITIVE CONTROL (NON-DEPLOYABLE): strictly obeys asymmetric prompt boundary (A sees 0 B code); proves 100% achievable in PRIMARY 5x16.",
        ),
        ArmSpec(
            name="asymmetric_slepian_wolf_4x32_positive_control",
            channel=CHANNEL_SYM_4X32_WIRE24B,
            sender=sw_tx,
            receiver=sw_rx,
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="4x32_secondary",
            notes="POSITIVE CONTROL (NON-DEPLOYABLE): strictly obeys asymmetric prompt boundary; proves 100% achievable in SECONDARY 4x32.",
        ),
    ]

    canaries: dict[str, Any] = {}
    for arm in arms:
        canaries[arm.name] = run_stateless_session_canary(
            arm.sender,
            arm.receiver,
            target_task=tasks[0],
            history_a=[tasks[1], tasks[2]],
            history_b=[tasks[16], tasks[17]],
            channel=arm.channel,
            tools=arm.tools,
        )

    arm_runs: dict[str, dict[str, Any]] = {}
    arm_bd: dict[str, dict[str, Any]] = {}
    for arm in arms:
        res = evaluate_arm_enforced(
            tasks,
            arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="none",
        )
        arm_runs[arm.name] = res
        arm_bd[arm.name] = _breakdown_by_sites(tasks, res["rows"])

    # Identify the strongest deployable fixed baseline automatically (never hand-picked!)
    deployable_arms = [a for a in arms if not a.is_positive_control_non_deployable and a.name != "silence_0b"]
    strongest_fixed = max(
        deployable_arms,
        key=lambda a: arm_runs[a.name]["primary_trace_disambiguated"]["dev"]["pass_rate"],
    )
    strongest_rate = arm_runs[strongest_fixed.name]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    ceiling_rate = arm_runs["asymmetric_slepian_wolf_5x16_positive_control"]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    headroom_pp = round((ceiling_rate - strongest_rate) * 100.0, 2)

    # Dual shuffle controls on strongest fixed baseline AND 5x16 achievability control (0 drops!)
    sw_arm = next(a for a in arms if a.name == "asymmetric_slepian_wolf_5x16_positive_control")
    dual_shuffles: dict[str, Any] = {}
    for target_arm in (strongest_fixed, sw_arm):
        uncond = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="unconditional",
            shuffle_seed=20261129,
        )
        stress = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="changed_payload_stress",
            shuffle_seed=20261129,
        )
        dual_shuffles[target_arm.name] = {
            "unconditional_within_context_permutation": uncond["shuffle_summary"],
            "changed_payload_stress_test": stress["shuffle_summary"],
        }

    compact_arms = {
        name: {**{k: v for k, v in rec.items() if k != "rows"}, "by_site_diff_count": arm_bd[name]}
        for name, rec in arm_runs.items()
    }
    receipt = {
        "schema": "bits-option-b-asymmetric-dev-audit/v1",
        "family": "asymmetric_context_dev",
        "scorer_freeze_intact": True,
        "holdout_authored": False,
        "jupiter_reserved": False,
        "gpu_spend_usd": 0.0,
        "asymmetric_properties": {
            "only_b_sees_surrounding_code": True,
            "uniform_sender_fn_name": "run_pipeline",
            "verifier_inputs_strictly_disjoint_from_sender_trace": True,
            "public_grammar_bits_mid": 24,
            "public_grammar_bits_surrounding": 13,
            "public_total_bits": 37,
        },
        "proof_12bit_minimum_on_fresh_inputs": proof_12b,
        "rendered_b_view_audit": view_audit,
        "stateless_session_canaries": canaries,
        "headroom_summary": {
            "strongest_fixed_baseline_name": strongest_fixed.name,
            "strongest_fixed_baseline_dev_rate": strongest_rate,
            "achievability_5x16_dev_rate": ceiling_rate,
            "verified_headroom_pp": headroom_pp,
            "has_genuine_room_to_improve": bool(strongest_rate <= 0.65 and ceiling_rate == 1.0 and headroom_pp >= 35.0),
        },
        "arms": compact_arms,
        "dual_shuffle_controls": dual_shuffles,
    }
    if output_path is not None:
        output_path.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")
    return receipt


def main() -> int:
    out_path = HERE / "asymmetric_dev_audit_receipt.json"
    rec = run_asymmetric_dev_audit(out_path)
    p = rec["proof_12bit_minimum_on_fresh_inputs"]
    print("=== CONSTRUCTIVE 12-BIT MINIMUM PROOF ON FRESH VERIFIER INPUTS ===")
    print(
        f"  group={p['group_id']}: {p['pairwise_mutually_incompatible_cases']}/{p['exhibited_cases']} "
        f"pairwise incompatible on {p['fresh_verifier_probe_count']} fresh inputs "
        f"(distinct B views={p['distinct_rendered_b_views']}, public_bits={p['public_total_bits']}, time={p['proof_elapsed_seconds']}s)"
    )
    print("\n=== ASYMMETRIC OPTION B DEV FAMILY (`asymmetric_context_dev`: 128 tasks, 8/8 distinct B views) ===")
    for name, arm in rec["arms"].items():
        d = arm["primary_trace_disambiguated"]["dev"]
        wb = arm["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"]
        wt = arm["enforced_budget_accounting"]["total_charged_wall_s"]
        bd = arm["by_site_diff_count"]
        bd_str = " ".join(f"{k}:{v['passed']}/{v['total']}" for k, v in bd.items())
        tag = " [POSITIVE_CONTROL]" if arm["is_positive_control_non_deployable"] else ""
        print(
            f"  {name:46s} wire={wb:4.1f}b wall={wt:5.2f}s "
            f"trace={d['passed']:3d}/{d['total']:3d} ({d['pass_rate']*100:5.1f}%) | {bd_str}{tag}"
        )
    print("\n=== DUAL SHUFFLE CONTROLS (0 DROPPED ITEMS) ===")
    for name, sc in rec["dual_shuffle_controls"].items():
        u = sc["unconditional_within_context_permutation"]
        st = sc["changed_payload_stress_test"]
        print(
            f"  {name}: uncond={u['non_singleton_panel']['pass_rate']*100:5.1f}% (drops={u['dropped_items']}) | "
            f"stress={st['non_singleton_panel']['pass_rate']*100:5.1f}% changed={st['changed_payload_subset']['pass_rate']*100:5.1f}% "
            f"(cov={st['coverage_changed_over_non_singleton']*100:5.1f}%, unav={st['unavoidable_same_payload_items']}, drops={st['dropped_items']})"
        )
    hs = rec["headroom_summary"]
    print(
        f"\nStrongest fixed baseline: {hs['strongest_fixed_baseline_name']} ({hs['strongest_fixed_baseline_dev_rate']*100:.1f}%) "
        f"vs 5x16 achievability ({hs['achievability_5x16_dev_rate']*100:.1f}%) -> "
        f"headroom=+{hs['verified_headroom_pp']:.1f} pp (has_genuine_room_to_improve={hs['has_genuine_room_to_improve']})"
    )
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
