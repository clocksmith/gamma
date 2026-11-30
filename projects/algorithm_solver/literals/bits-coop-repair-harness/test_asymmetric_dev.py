#!/usr/bin/env python3
"""CPU unit tests for the asymmetric Option B dev family (`asymmetric_context_dev`)
and the reproducible `128/128` fixed baseline on `pipeline_synth_dev`."""
from __future__ import annotations

import random
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from budget_runner import ArmBudget, ArmSpec, evaluate_arm_enforced  # noqa: E402
from channels import CHANNEL_SILENCE_0B, CHANNEL_SYM_4X32_WIRE24B, CHANNEL_SYM_5X16_WIRE24B, CHANNEL_WITNESS_20B_WIRE24B  # noqa: E402
from option_b_asymmetric_baselines import (  # noqa: E402
    AsymmetricSilenceReceiver,
    AsymmetricSilenceSender,
    AsymmetricSlepianWolfPositiveControl,
    FixedPublicDiagFingerprint20bReceiver,
    FixedPublicDiagFingerprint20bSender,
    FixedSingleWitness20bReceiver,
    FixedSingleWitness20bSender,
    FixedWitnessPlusDelta20bReceiver,
    FixedWitnessPlusDelta20bSender,
    fingerprint_public_outputs_20b,
    parse_asymmetric_public_diag_inputs,
    vectorized_fingerprints_for_specs,
)
from option_b_asymmetric_dev import (  # noqa: E402
    ASYMMETRIC_GROUPS,
    FRESH_VERIFIER_INPUTS,
    PUBLIC_DIAGNOSTIC_INPUTS,
    MidCoreSpec,
    assert_asymmetric_visibility,
    build_asymmetric_dev_panel,
    eval_asymmetric_pipeline,
    parse_asymmetric_module,
    prove_asymmetric_12bit_minimum_on_fresh_inputs,
    render_asymmetric_module,
    verify_asymmetric_executable,
)
from pipeline_synth_fixed_128_baseline import run_fixed_128_baseline  # noqa: E402
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    PromptLeakError,
    audit_rendered_prompt_groups,
    render_receiver_pre_message_prompt,
    render_sender_prompt,
    run_stateless_session_canary,
)


class TestAsymmetricOptionBDev(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = build_asymmetric_dev_panel()

    def test_12bit_proof_on_fresh_verifier_inputs(self) -> None:
        proof = prove_asymmetric_12bit_minimum_on_fresh_inputs()
        self.assertEqual(proof["distinct_rendered_b_views"], 1)
        self.assertEqual(proof["exhibited_cases"], 4096)
        self.assertEqual(proof["pairwise_mutually_incompatible_cases"], 4096)
        self.assertEqual(proof["minimum_payload_bits_required"], 12)
        self.assertEqual(proof["public_total_bits"], 37)

    def test_strict_asymmetry_disjoint_verifier_inputs_and_executable_sanity(self) -> None:
        va = audit_rendered_prompt_groups(self.tasks)
        self.assertEqual(va["nominal_groups"], 8)
        self.assertEqual(va["distinct_rendered_pre_message_views"], 8)
        self.assertEqual(va["groups_with_non_identical_rendered_prompts"], [])

        fresh_set = set(FRESH_VERIFIER_INPUTS)
        for t in self.tasks:
            assert_asymmetric_visibility(t)
            # Sender A NEVER sees surrounding code or group-specific fn_name
            sp = render_sender_prompt(t)
            self.assertEqual(t.fn_name, "run_pipeline")
            self.assertNotIn("_pre_transform", sp)
            self.assertNotIn("_post_transform", sp)
            self.assertNotIn("_mid_core", sp)
            # Verifier exercises strictly FRESH inputs absent from A's diagnostic trace
            diag_set = set(t.diagnostic_inputs)
            self.assertTrue(diag_set.isdisjoint(fresh_set))
            self.assertEqual(len(t.test_cases), len(FRESH_VERIFIER_INPUTS))
            # Surrounding module parses roundtrip & buggy fails fresh verifier & ref passes fresh verifier
            bug_mod = render_asymmetric_module(t.surrounding_ctx, t.buggy_mid)
            p_ctx, p_mid = parse_asymmetric_module(bug_mod)
            self.assertEqual(p_mid, t.buggy_mid)
            self.assertEqual((p_ctx.in_scale, p_ctx.in_shift, p_ctx.out_agg, p_ctx.out_scale, p_ctx.out_bias),
                             (t.surrounding_ctx.in_scale, t.surrounding_ctx.in_shift, t.surrounding_ctx.out_agg, t.surrounding_ctx.out_scale, t.surrounding_ctx.out_bias))
            self.assertFalse(verify_asymmetric_executable(t, bug_mod)["passed"], f"buggy passed {t.task_id}")
            self.assertTrue(verify_asymmetric_executable(t, t.reference_source)["passed"], f"ref failed {t.task_id}")

        # Negative leak check: ensure surrounding code leaking into B-free sender triggers PromptLeakError
        bad = self.tasks[0]
        bad_clone = type(bad)(**{**bad.__dict__, "buggy_source": render_asymmetric_module(bad.surrounding_ctx, bad.buggy_mid)})
        with self.assertRaises(PromptLeakError):
            assert_asymmetric_visibility(bad_clone)

    def test_fixed_baselines_vs_5x16_achievability_on_asymmetric_dev(self) -> None:
        # 2 groups (32 tasks) fast check
        sub = self.tasks[:32]
        tools = AllowedTools(allow_candidate_exec=True)
        budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=100, max_total_wire_bits=10_000)

        r_sil = evaluate_arm_enforced(
            sub,
            ArmSpec("sil", CHANNEL_SILENCE_0B, AsymmetricSilenceSender(), AsymmetricSilenceReceiver(), tools, budget),
            verify_fn=verify_asymmetric_executable,
        )
        self.assertEqual(r_sil["primary_trace_disambiguated"]["dev"]["passed"], 0)

        r_wit = evaluate_arm_enforced(
            sub,
            ArmSpec("wit", CHANNEL_WITNESS_20B_WIRE24B, FixedSingleWitness20bSender(), FixedSingleWitness20bReceiver(), tools, budget),
            verify_fn=verify_asymmetric_executable,
        )
        r_del = evaluate_arm_enforced(
            sub,
            ArmSpec("del", CHANNEL_WITNESS_20B_WIRE24B, FixedWitnessPlusDelta20bSender(), FixedWitnessPlusDelta20bReceiver(), tools, budget),
            verify_fn=verify_asymmetric_executable,
        )
        # Fixed baselines solve a non-trivial fraction of 1-site repairs, yet leave substantial headroom on 2-/3-site!
        best_fixed_pass = max(
            r_wit["primary_trace_disambiguated"]["dev"]["passed"],
            r_del["primary_trace_disambiguated"]["dev"]["passed"],
        )
        self.assertGreater(best_fixed_pass, 0)
        self.assertLess(best_fixed_pass, 20)

        # Positive control strictly respecting asymmetric prompt boundary achieves 32/32 in 5x16 AND 4x32!
        sw_tx, sw_rx = AsymmetricSlepianWolfPositiveControl().make_agents(sub)
        for ch in (CHANNEL_SYM_5X16_WIRE24B, CHANNEL_SYM_4X32_WIRE24B):
            r_sw = evaluate_arm_enforced(
                sub,
                ArmSpec(f"sw_{ch.name}", ch, sw_tx, sw_rx, tools, budget, is_positive_control_non_deployable=True),
                verify_fn=verify_asymmetric_executable,
            )
            self.assertEqual(r_sw["primary_trace_disambiguated"]["dev"]["passed"], 32)
            self.assertEqual(r_sw["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 24.0)

    def test_public_diagnostic_inputs_strictly_disjoint_and_parsed(self) -> None:
        fresh_set = frozenset(FRESH_VERIFIER_INPUTS)
        pub_set = frozenset(PUBLIC_DIAGNOSTIC_INPUTS)
        self.assertEqual(len(PUBLIC_DIAGNOSTIC_INPUTS), 12)
        self.assertTrue(pub_set.isdisjoint(fresh_set))
        for t in self.tasks:
            self.assertTrue(pub_set.issubset(set(t.diagnostic_inputs)))
            self.assertTrue(set(t.diagnostic_inputs).isdisjoint(fresh_set))
            rp = render_receiver_pre_message_prompt(t)
            self.assertEqual(parse_asymmetric_public_diag_inputs(rp), PUBLIC_DIAGNOSTIC_INPUTS)

    def test_vectorized_fp20_bit_exact_parity_with_pure_python(self) -> None:
        rng = random.Random(20261129)
        for ctx, _ in ASYMMETRIC_GROUPS:
            mids = [
                MidCoreSpec(
                    rng.randrange(4),
                    rng.randrange(16),
                    rng.randrange(8),
                    rng.randrange(16),
                    rng.randrange(8),
                    rng.randrange(4),
                    rng.randrange(64),
                )
                for _ in range(100)
            ]
            vec_fps = vectorized_fingerprints_for_specs(ctx, mids, PUBLIC_DIAGNOSTIC_INPUTS)
            py_fps = [
                fingerprint_public_outputs_20b(
                    [eval_asymmetric_pipeline(xs, ctx, m) for xs in PUBLIC_DIAGNOSTIC_INPUTS]
                )
                for m in mids
            ]
            self.assertEqual(vec_fps, py_fps)

    def test_fp20_public_diag_comparator_stateless_parity_and_telemetry(self) -> None:
        sub = self.tasks[:16]  # 1 full group: 4x 1-site, 4x 2-site, 8x 3-site
        tools = AllowedTools(allow_candidate_exec=True)
        budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=64, max_total_wire_bits=10_000)

        # Stateless canary passes on BOTH 5x16 primary and 4x32 secondary (Tier 1 & Tier 2)
        for ch in (CHANNEL_SYM_5X16_WIRE24B, CHANNEL_SYM_4X32_WIRE24B):
            canary = run_stateless_session_canary(
                FixedPublicDiagFingerprint20bSender(),
                FixedPublicDiagFingerprint20bReceiver(max_tier=2),
                target_task=self.tasks[4],  # 2-site task exercises Tier 1 + Tier 2
                history_a=[self.tasks[0], self.tasks[1]],
                history_b=[self.tasks[16], self.tasks[17]],
                channel=ch,
                tools=tools,
            )
            self.assertTrue(canary["stateless_canary_passed"])

        # Tool parity gate: allow_candidate_exec=False fails receiver cleanly
        no_exec_tools = AllowedTools(allow_candidate_exec=False)
        tx = FixedPublicDiagFingerprint20bSender()
        rx = FixedPublicDiagFingerprint20bReceiver(max_tier=1)
        pkt = tx.send(render_sender_prompt(sub[0]), CHANNEL_SYM_5X16_WIRE24B, no_exec_tools)
        with self.assertRaises(PermissionError):
            rx.receive(render_receiver_pre_message_prompt(sub[0]), pkt, CHANNEL_SYM_5X16_WIRE24B, no_exec_tools)

        # 5x16 vs 4x32 Tier 1+2 parity + exact search & multi-match collision telemetry
        sink_5x16: list[dict] = []
        r_5x16 = evaluate_arm_enforced(
            sub,
            ArmSpec(
                "fp20_5x16",
                CHANNEL_SYM_5X16_WIRE24B,
                FixedPublicDiagFingerprint20bSender(),
                FixedPublicDiagFingerprint20bReceiver(max_tier=2, telemetry_sink=sink_5x16),
                tools,
                budget,
            ),
            verify_fn=verify_asymmetric_executable,
        )
        sink_4x32: list[dict] = []
        r_4x32 = evaluate_arm_enforced(
            sub,
            ArmSpec(
                "fp20_4x32",
                CHANNEL_SYM_4X32_WIRE24B,
                FixedPublicDiagFingerprint20bSender(),
                FixedPublicDiagFingerprint20bReceiver(max_tier=2, telemetry_sink=sink_4x32),
                tools,
                budget,
            ),
            verify_fn=verify_asymmetric_executable,
        )
        self.assertEqual(
            r_5x16["primary_trace_disambiguated"]["dev"]["passed"],
            r_4x32["primary_trace_disambiguated"]["dev"]["passed"],
        )
        self.assertGreaterEqual(r_5x16["primary_trace_disambiguated"]["dev"]["passed"], 7)
        self.assertLess(r_5x16["primary_trace_disambiguated"]["dev"]["passed"], 14)
        self.assertEqual(r_5x16["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 24.0)
        self.assertEqual(r_4x32["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 24.0)
        self.assertEqual(len(sink_5x16), 16)
        self.assertTrue(any(rec["candidates_searched"] == 1341 for rec in sink_5x16))
        self.assertTrue(any(rec["candidates_searched"] == 342720 for rec in sink_5x16))
        self.assertTrue(any(rec["match_count"] > 1 for rec in sink_5x16))

    def test_retained_pipeline_synth_128_fixed_baseline_reproduces_zero_headroom(self) -> None:
        rec = run_fixed_128_baseline(output_path=None)
        self.assertEqual(rec["primary_trace_disambiguated"]["passed"], 128)
        self.assertEqual(rec["primary_trace_disambiguated"]["total"], 128)
        self.assertEqual(rec["singleton_b_unaided_sanity"]["passed"], 16)
        self.assertEqual(rec["remaining_headroom_over_strongest_fixed_encoder_pp"], 0.0)
        self.assertLess(rec["enforced_budget_accounting"]["total_charged_wall_s"], 15.0)
        self.assertEqual(rec["enforced_budget_accounting"]["late_completion_rejections"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
