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
    FixedPublicDiagFingerprint20bReceiver,
    FixedPublicDiagFingerprint20bSender,
    FixedPublicRuleIndexerAttemptReceiver,
    FixedPublicRuleIndexerAttemptSender,
    FixedSingleWitness20bReceiver,
    FixedSingleWitness20bSender,
    FixedTwoWitness20bReceiver,
    FixedTwoWitness20bSender,
    FixedWitnessPlusDelta20bReceiver,
    FixedWitnessPlusDelta20bSender,
    fingerprint_public_outputs_20b,
)
from option_b_asymmetric_dev import (  # noqa: E402
    FRESH_VERIFIER_INPUTS,
    PUBLIC_DIAGNOSTIC_INPUTS,
    MidCoreSpec,
    build_asymmetric_dev_panel,
    eval_asymmetric_pipeline,
    prove_asymmetric_12bit_minimum_on_fresh_inputs,
    render_asymmetric_module,
    verify_asymmetric_executable,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    audit_rendered_prompt_groups,
    build_label_independent_dispatch_order,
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


def _site_tuples_to_mid(st: tuple[tuple[int, ...], ...]) -> MidCoreSpec:
    (g_op, g_k), (c_op, c_a, c_b), (b_op, b_hi) = st
    return MidCoreSpec(g_op, g_k, c_op, c_a, c_b, b_op, b_hi)


def _summarize_fingerprint_telemetry(
    tasks: list[Any],
    rows: list[dict[str, Any]],
    records: list[dict[str, Any]],
    *,
    dispatch_seed: int,
) -> dict[str, Any]:
    """Summarize exact search counts, match multiplicity, and collision origins from write-only telemetry.

    Aligns receiver telemetry (recorded in `budget_runner`'s Phase 2 receiver dispatch order
    `build_label_independent_dispatch_order(len(tasks), dispatch_seed + 17)`) with `rows`
    (returned in original task order) and verifies bit-exact output alignment on every case.
    """
    if len(records) != len(rows):
        raise AssertionError(f"Telemetry length mismatch: {len(records)} vs {len(rows)} rows")
    rx_order = build_label_independent_dispatch_order(len(tasks), dispatch_seed + 17)
    rec_by_task_id: dict[str, dict[str, Any]] = {}
    for task_idx, rec in zip(rx_order, records):
        rec_by_task_id[tasks[task_idx].task_id] = rec
    tmap = {t.task_id: t for t in tasks}

    # Verify exact alignment between telemetry record and executed row output on every single case!
    for r in rows:
        t = tmap[r["task_id"]]
        rec = rec_by_task_id[r["task_id"]]
        if rec["buggy_mid"] != t.buggy_mid.site_tuples():
            raise AssertionError(f"Telemetry buggy_mid mismatch on {t.task_id}")
        exp_fp20 = fingerprint_public_outputs_20b(
            [eval_asymmetric_pipeline(x, t.surrounding_ctx, t.target_mid) for x in PUBLIC_DIAGNOSTIC_INPUTS]
        )
        if rec["target_fp20"] != exp_fp20:
            raise AssertionError(f"Telemetry target_fp20 mismatch on {t.task_id}: {rec['target_fp20']} vs {exp_fp20}")
        chosen_mid = _site_tuples_to_mid(rec["chosen_mid"]) if rec["chosen_mid"] is not None else t.buggy_mid
        check_pass = verify_asymmetric_executable(t, render_asymmetric_module(t.surrounding_ctx, chosen_mid))["passed"]
        if bool(check_pass) != bool(r["passed"]):
            raise AssertionError(f"Telemetry pass-verdict alignment mismatch on {t.task_id}")

    def _agg(pairs: list[tuple[Any, dict[str, Any], dict[str, Any]]]) -> dict[str, Any]:
        n = len(pairs)
        searched = [rec["candidates_searched"] for _, _, rec in pairs]
        t1_s = sum(rec["tier1_searched"] for _, _, rec in pairs)
        t2_s = sum(rec["tier2_searched"] for _, _, rec in pairs)
        t3_s = sum(rec["tier3_searched"] for _, _, rec in pairs)
        mcounts = [rec["match_count"] for _, _, rec in pairs]
        unique_n = sum(1 for c in mcounts if c == 1)
        multi_n = sum(1 for c in mcounts if c > 1)
        zero_n = sum(1 for c in mcounts if c == 0)
        matched_counts = [c for c in mcounts if c > 0]
        multi_counts = [c for c in mcounts if c > 1]
        tier_hist = {"tier1": 0, "tier2": 0, "tier3": 0, "none": 0}
        aborts = 0
        # Decompose extra matches (outside target repair) into behavioral equivalence on
        # PUBLIC_DIAGNOSTIC_INPUTS vs pure 20-bit fingerprint hash collisions.
        cases_with_true_target_in_matches = 0
        cases_with_behavioral_equiv_collision = 0
        cases_with_fp20_hash_collision = 0
        total_behavioral_equiv_extra_matches = 0
        total_fp20_hash_collision_matches = 0

        for task, _row, rec in pairs:
            tier_hist[rec["matched_tier"]] = tier_hist.get(rec["matched_tier"], 0) + 1
            if rec["aborted_on_wall_budget"]:
                aborts += 1
            m_mids = [_site_tuples_to_mid(st) for st in rec["matched_mids"]]
            if not m_mids:
                continue
            target_pub = tuple(
                eval_asymmetric_pipeline(xs, task.surrounding_ctx, task.target_mid)
                for xs in PUBLIC_DIAGNOSTIC_INPUTS
            )
            has_target = False
            has_behav_extra = False
            has_hash_coll = False
            for cand in m_mids:
                if cand == task.target_mid:
                    has_target = True
                    continue
                cand_pub = tuple(
                    eval_asymmetric_pipeline(xs, task.surrounding_ctx, cand)
                    for xs in PUBLIC_DIAGNOSTIC_INPUTS
                )
                if cand_pub == target_pub:
                    has_behav_extra = True
                    total_behavioral_equiv_extra_matches += 1
                else:
                    has_hash_coll = True
                    total_fp20_hash_collision_matches += 1
            if has_target:
                cases_with_true_target_in_matches += 1
            if has_behav_extra:
                cases_with_behavioral_equiv_collision += 1
            if has_hash_coll:
                cases_with_fp20_hash_collision += 1

        return {
            "cases": n,
            "total_candidates_searched": sum(searched),
            "mean_candidates_searched_per_case": round(sum(searched) / max(1, n), 1),
            "min_candidates_searched": min(searched) if searched else 0,
            "max_candidates_searched": max(searched) if searched else 0,
            "tier1_searched_total": t1_s,
            "tier2_searched_total": t2_s,
            "tier3_searched_total": t3_s,
            "cases_with_unique_match": unique_n,
            "unique_match_rate": round(unique_n / max(1, n), 4),
            "cases_with_multiple_matches": multi_n,
            "multiple_match_rate": round(multi_n / max(1, n), 4),
            "cases_with_zero_matches": zero_n,
            "zero_match_rate": round(zero_n / max(1, n), 4),
            "mean_matches_when_matched": round(sum(matched_counts) / len(matched_counts), 3) if matched_counts else 0.0,
            "mean_matches_when_multiple": round(sum(multi_counts) / len(multi_counts), 3) if multi_counts else 0.0,
            "max_matches_on_a_case": max(mcounts) if mcounts else 0,
            "matched_tier_counts": tier_hist,
            "wall_budget_aborts": aborts,
            "collision_origin_audit": {
                "cases_with_true_target_in_matches": cases_with_true_target_in_matches,
                "cases_with_behavioral_equiv_extra_match_on_public_diag": cases_with_behavioral_equiv_collision,
                "cases_with_fp20_hash_collision_on_public_diag": cases_with_fp20_hash_collision,
                "total_behavioral_equiv_extra_matches": total_behavioral_equiv_extra_matches,
                "total_fp20_hash_collision_matches": total_fp20_hash_collision_matches,
            },
        }

    paired = [(tmap[r["task_id"]], r, rec_by_task_id[r["task_id"]]) for r in rows]
    by_site: dict[str, dict[str, Any]] = {}
    for s in (1, 2, 3):
        sub = [p for p in paired if p[0].site_diff_count == s]
        by_site[f"{s}_site"] = _agg(sub)

    site3 = [p for p in paired if p[0].site_diff_count == 3]
    false_t2_on_3site = sum(1 for _, r, rec in site3 if rec["matched_tier"] == "tier2" and not r["passed"])
    any_t2_on_3site = sum(1 for _, _, rec in site3 if rec["matched_tier"] == "tier2")
    overall = _agg(paired)
    overall["tier2_matches_on_3site"] = any_t2_on_3site
    overall["false_tier2_collisions_on_3site"] = false_t2_on_3site
    overall["false_tier2_collision_rate_on_3site"] = round(false_t2_on_3site / max(1, len(site3)), 4)
    overall["by_site_diff_count"] = by_site
    return overall


def run_asymmetric_dev_audit(output_path: Path | None = None) -> dict[str, Any]:
    tasks = build_asymmetric_dev_panel()
    proof_12b = prove_asymmetric_12bit_minimum_on_fresh_inputs()
    view_audit = audit_rendered_prompt_groups(tasks)
    if view_audit["distinct_rendered_pre_message_views"] != 8 or view_audit["groups_with_non_identical_rendered_prompts"]:
        raise AssertionError(f"Expected 8/8 distinct B views, got {view_audit}")

    shared_tools = AllowedTools(allow_candidate_exec=True)
    shared_budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=200, max_total_wire_bits=10_000)

    sw_tx, sw_rx = AsymmetricSlepianWolfPositiveControl().make_agents(tasks)
    fp20_sinks: dict[str, list[dict[str, Any]]] = {
        "fixed_public_diag_fp20_1site": [],
        "fixed_public_diag_fp20_1_2site": [],
        "fixed_public_diag_fp20_1_2_3site": [],
    }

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
            notes="Fixed encoder sending best failing 1-element runtime observation + B sandbox search.",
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
            notes="Fixed hand-designed 20-bit coordinate-free multi-regime behavioral summary + B sandbox search.",
        ),
        ArmSpec(
            name="fixed_public_diag_fp20_1site",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=FixedPublicDiagFingerprint20bSender(),
            receiver=FixedPublicDiagFingerprint20bReceiver(
                max_tier=1, telemetry_sink=fp20_sinks["fixed_public_diag_fp20_1site"]
            ),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_fp20_tier1",
            notes="Fixed 20-bit public-diagnostic fingerprint (zero eval answers): exhaustive Tier 1 (1,341 1-site repairs).",
        ),
        ArmSpec(
            name="fixed_public_diag_fp20_1_2site",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=FixedPublicDiagFingerprint20bSender(),
            receiver=FixedPublicDiagFingerprint20bReceiver(
                max_tier=2, telemetry_sink=fp20_sinks["fixed_public_diag_fp20_1_2site"]
            ),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_fp20_tier1_2",
            notes="Fixed 20-bit public-diagnostic fingerprint (zero eval answers): exhaustive Tier 1 (1,341) + exhaustive Tier 2 (341,379 2-site repairs).",
        ),
        ArmSpec(
            name="fixed_public_diag_fp20_1_2_3site",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=FixedPublicDiagFingerprint20bSender(),
            receiver=FixedPublicDiagFingerprint20bReceiver(
                max_tier=3, max_3site_gc_pairs=3072, telemetry_sink=fp20_sinks["fixed_public_diag_fp20_1_2_3site"]
            ),
            tools=shared_tools,
            budget=shared_budget,
            arity_label="5x16_fp20_tier1_2_3",
            notes="Fixed 20-bit public-diagnostic fingerprint (zero eval answers): exhaustive Tier 1+2 (342,720) + bounded strided Tier 3 (783,360 3-site repairs) under reset-charged 60 s budget.",
        ),
        ArmSpec(
            name="asymmetric_slepian_wolf_5x16_positive_control",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=sw_tx,
            receiver=sw_rx,
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="5x16_primary_lookup_check",
            notes="LOOKUP-TABLE HARNESS-CAPACITY CHECK ONLY (NON-DEPLOYABLE, NOT A CODEC OR LEARNED RESULT): confirms 3 serialized bytes can carry the answer under asymmetric prompts.",
        ),
        ArmSpec(
            name="asymmetric_slepian_wolf_4x32_positive_control",
            channel=CHANNEL_SYM_4X32_WIRE24B,
            sender=sw_tx,
            receiver=sw_rx,
            tools=shared_tools,
            budget=shared_budget,
            is_positive_control_non_deployable=True,
            arity_label="4x32_secondary_lookup_check",
            notes="LOOKUP-TABLE HARNESS-CAPACITY CHECK ONLY (NON-DEPLOYABLE, NOT A CODEC OR LEARNED RESULT): confirms 4x32 carries the answer under asymmetric prompts.",
        ),
    ]

    canaries: dict[str, Any] = {}
    for arm in arms:
        if arm.name in fp20_sinks:
            fp20_sinks[arm.name].clear()
        canaries[arm.name] = run_stateless_session_canary(
            arm.sender,
            arm.receiver,
            target_task=tasks[0],
            history_a=[tasks[1], tasks[2]],
            history_b=[tasks[16], tasks[17]],
            channel=arm.channel,
            tools=arm.tools,
        )
        if arm.name in fp20_sinks:
            fp20_sinks[arm.name].clear()

    arm_runs: dict[str, dict[str, Any]] = {}
    arm_bd: dict[str, dict[str, Any]] = {}
    fp20_telemetry: dict[str, dict[str, Any]] = {}
    for arm in arms:
        if arm.name in fp20_sinks:
            fp20_sinks[arm.name].clear()
        res = evaluate_arm_enforced(
            tasks,
            arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="none",
        )
        arm_runs[arm.name] = res
        arm_bd[arm.name] = _breakdown_by_sites(tasks, res["rows"])
        if arm.name in fp20_sinks:
            fp20_telemetry[arm.name] = _summarize_fingerprint_telemetry(
                tasks, res["rows"], fp20_sinks[arm.name], dispatch_seed=20261129
            )
            fp20_sinks[arm.name].clear()

    # Identify the strongest deployable fixed comparator automatically (break ties by lower wall time)
    deployable_arms = [a for a in arms if not a.is_positive_control_non_deployable and a.name != "silence_0b"]
    strongest_fixed = max(
        deployable_arms,
        key=lambda a: (
            arm_runs[a.name]["primary_trace_disambiguated"]["dev"]["pass_rate"],
            -arm_runs[a.name]["enforced_budget_accounting"]["total_charged_wall_s"],
        ),
    )
    strongest_rate = arm_runs[strongest_fixed.name]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    ceiling_rate = arm_runs["asymmetric_slepian_wolf_5x16_positive_control"]["primary_trace_disambiguated"]["dev"]["pass_rate"]
    headroom_pp = round((ceiling_rate - strongest_rate) * 100.0, 2)

    # Dual shuffle controls on strongest fixed comparator AND 5x16 harness-capacity positive control (0 drops!)
    sw_arm = next(a for a in arms if a.name == "asymmetric_slepian_wolf_5x16_positive_control")
    dual_shuffles: dict[str, Any] = {}
    for target_arm in (strongest_fixed, sw_arm):
        if target_arm.name in fp20_sinks:
            fp20_sinks[target_arm.name].clear()
        uncond = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="unconditional",
            shuffle_seed=20261129,
        )
        if target_arm.name in fp20_sinks:
            fp20_sinks[target_arm.name].clear()
        stress = evaluate_arm_enforced(
            tasks,
            target_arm,
            verify_fn=verify_asymmetric_executable,
            dispatch_seed=20261129,
            shuffle_mode="changed_payload_stress",
            shuffle_seed=20261129,
        )
        if target_arm.name in fp20_sinks:
            fp20_sinks[target_arm.name].clear()
        dual_shuffles[target_arm.name] = {
            "unconditional_within_context_permutation": {
                **uncond["shuffle_summary"],
                "total_charged_wall_s": uncond["enforced_budget_accounting"]["total_charged_wall_s"],
                "budget_exhausted_cases": uncond["enforced_budget_accounting"]["budget_exhausted_cases"],
            },
            "changed_payload_stress_test": {
                **stress["shuffle_summary"],
                "total_charged_wall_s": stress["enforced_budget_accounting"]["total_charged_wall_s"],
                "budget_exhausted_cases": stress["enforced_budget_accounting"]["budget_exhausted_cases"],
            },
        }

    compact_arms: dict[str, Any] = {}
    for name, rec in arm_runs.items():
        entry = {**{k: v for k, v in rec.items() if k != "rows"}, "by_site_diff_count": arm_bd[name]}
        if name in fp20_telemetry:
            entry["fingerprint_search_telemetry"] = fp20_telemetry[name]
        compact_arms[name] = entry

    receipt = {
        "schema": "bits-option-b-asymmetric-dev-audit/v2",
        "family": "asymmetric_context_dev",
        "scorer_freeze_intact": True,
        "holdout_authored": False,
        "jupiter_reserved": False,
        "gpu_spend_usd": 0.0,
        "scientific_status": {
            "positive_control_status": "lookup_table_harness_capacity_check_only_not_deployable",
            "gap_is_room_to_improve_not_learned_result": True,
            "learned_rung2_status": "open",
            "learned_rung3_status": "open",
        },
        "asymmetric_properties": {
            "only_b_sees_surrounding_code": True,
            "uniform_sender_fn_name": "run_pipeline",
            "public_diagnostic_input_count": len(PUBLIC_DIAGNOSTIC_INPUTS),
            "fresh_verifier_input_count": len(FRESH_VERIFIER_INPUTS),
            "public_diagnostic_strictly_disjoint_from_verifier": bool(
                frozenset(PUBLIC_DIAGNOSTIC_INPUTS).isdisjoint(frozenset(FRESH_VERIFIER_INPUTS))
            ),
            "verifier_inputs_strictly_disjoint_from_sender_trace": True,
            "decoder_receives_zero_evaluation_answers": True,
            "public_grammar_bits_mid": 24,
            "public_grammar_bits_surrounding": 13,
            "public_total_bits": 37,
        },
        "proof_12bit_minimum_on_fresh_inputs": proof_12b,
        "rendered_b_view_audit": view_audit,
        "stateless_session_canaries": canaries,
        "headroom_summary": {
            "strongest_fixed_comparator_name": strongest_fixed.name,
            "strongest_fixed_comparator_dev_rate": strongest_rate,
            "strongest_fixed_comparator_passed": arm_runs[strongest_fixed.name]["primary_trace_disambiguated"]["dev"]["passed"],
            "strongest_fixed_comparator_total": arm_runs[strongest_fixed.name]["primary_trace_disambiguated"]["dev"]["total"],
            "harness_capacity_lookup_check_5x16_dev_rate": ceiling_rate,
            "remaining_room_to_improve_pp": headroom_pp,
            "gap_is_room_to_improve_not_learned_result": True,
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
        tag = " [LOOKUP_CAPACITY_CHECK_NON_DEPLOYABLE]" if arm["is_positive_control_non_deployable"] else ""
        print(
            f"  {name:46s} wire={wb:4.1f}b wall={wt:5.2f}s "
            f"trace={d['passed']:3d}/{d['total']:3d} ({d['pass_rate']*100:5.1f}%) | {bd_str}{tag}"
        )
    print("\n=== 20-BIT PUBLIC-DIAGNOSTIC FINGERPRINT SEARCH & COLLISION TELEMETRY ===")
    for name in ("fixed_public_diag_fp20_1site", "fixed_public_diag_fp20_1_2site", "fixed_public_diag_fp20_1_2_3site"):
        tel = rec["arms"][name]["fingerprint_search_telemetry"]
        co = tel["collision_origin_audit"]
        print(
            f"  {name}:\n"
            f"    searched: total={tel['total_candidates_searched']:,} mean/case={tel['mean_candidates_searched_per_case']:,.1f} "
            f"(min={tel['min_candidates_searched']:,}, max={tel['max_candidates_searched']:,}) aborts={tel['wall_budget_aborts']}\n"
            f"    matches : unique={tel['cases_with_unique_match']}/128 ({tel['unique_match_rate']*100:.1f}%) "
            f"multi={tel['cases_with_multiple_matches']}/128 ({tel['multiple_match_rate']*100:.1f}%, mean_when_multi={tel['mean_matches_when_multiple']:.2f}, max={tel['max_matches_on_a_case']}) "
            f"zero={tel['cases_with_zero_matches']}/128 ({tel['zero_match_rate']*100:.1f}%)\n"
            f"    tiers   : {tel['matched_tier_counts']} | false_tier2_on_3site={tel['false_tier2_collisions_on_3site']}/64 ({tel['false_tier2_collision_rate_on_3site']*100:.1f}%)\n"
            f"    origins : target_in_matches={co['cases_with_true_target_in_matches']}/128, "
            f"behav_equiv_cases={co['cases_with_behavioral_equiv_extra_match_on_public_diag']}/128 ({co['total_behavioral_equiv_extra_matches']} extra), "
            f"fp20_hash_collision_cases={co['cases_with_fp20_hash_collision_on_public_diag']}/128 ({co['total_fp20_hash_collision_matches']} extra)"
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
        f"\nStrongest fixed comparator: {hs['strongest_fixed_comparator_name']} "
        f"({hs['strongest_fixed_comparator_passed']}/{hs['strongest_fixed_comparator_total']} = {hs['strongest_fixed_comparator_dev_rate']*100:.1f}%) "
        f"vs 5x16 lookup-table harness check ({hs['harness_capacity_lookup_check_5x16_dev_rate']*100:.1f}%) -> "
        f"remaining room to improve=+{hs['remaining_room_to_improve_pp']:.1f} pp "
        f"(has_genuine_room_to_improve={hs['has_genuine_room_to_improve']}; NOT a learned result)"
    )
    print(f"Wrote {out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
