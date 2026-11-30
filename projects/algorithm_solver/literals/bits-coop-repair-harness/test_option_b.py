#!/usr/bin/env python3
"""CPU unit tests for the Option B compositional/parameterized repair synthesis dev family."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from budget_runner import ArmBudget, ArmSpec, evaluate_arm_enforced, evaluate_rung2_channel_gate_utility  # noqa: E402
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
    OptionBSilenceReceiver,
    OptionBSilenceSender,
    parse_option_b_receiver_prompt,
    parse_option_b_trace_pairs,
    recover_exact_spec_from_sender_trace,
)
from option_b_dev_family import (  # noqa: E402
    build_option_b_dev_panel,
    expand_coupled_16b,
    invert_coupled_16b,
    parse_pipeline_spec_from_source,
    prove_12bit_minimum_4096_mutually_incompatible,
    render_pipeline_source,
    verify_option_b_executable,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    PromptLeakError,
    assert_rendered_receiver_prompt_isolated,
    assert_rendered_sender_prompt_isolated,
    audit_rendered_prompt_groups,
    render_receiver_pre_message_prompt,
    render_receiver_prompt,
    render_sender_prompt,
    run_stateless_session_canary,
)


class TestOptionBDevFamily(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = build_option_b_dev_panel()
        cls.trace_tasks = [t for t in cls.tasks if t.mode == "trace_disambiguated"]
        cls.sanity_tasks = [t for t in cls.tasks if t.mode == "b_unaided_sanity"]

    def test_freeze_includes_both_deployable_fixed_codecs(self) -> None:
        config = json.loads((HERE / "option_b_freeze_config.json").read_text())
        receipt = json.loads((HERE / "option_b_dev_audit_receipt.json").read_text())
        for name in ("fixed_coupled_5x16", "fixed_indexed_coupled_5x16"):
            self.assertIn(name, config["required_baselines_same_tools_and_budget"])
            arm = receipt["arms"][name]
            self.assertFalse(arm["is_positive_control_non_deployable"])
            self.assertEqual(arm["pinned_channel"], config["primary_channel"]["name"])
            self.assertEqual(arm["primary_trace_disambiguated"]["dev"]["total"], 128)
        indexed = receipt["arms"]["fixed_indexed_coupled_5x16"]
        self.assertGreater(indexed["enforced_budget_accounting"]["setup_s"], 0)
        self.assertEqual(indexed["primary_trace_disambiguated"]["dev"]["passed"], 128)

    def test_12bit_minimum_4096_mutually_incompatible_constructive_proof(self) -> None:
        proof = prove_12bit_minimum_4096_mutually_incompatible()
        self.assertEqual(proof["distinct_rendered_b_views"], 1)
        self.assertEqual(proof["exhibited_cases"], 4096)
        self.assertEqual(proof["pairwise_mutually_incompatible_cases"], 4096)
        self.assertEqual(proof["chromatic_number_lower_bound"], 4096)
        self.assertEqual(proof["minimum_payload_bits_required"], 12)
        self.assertLess(proof["max_2bit_oracle_pass_rate"], 0.001)

    def test_coupled_16b_bijection_and_source_roundtrip(self) -> None:
        for latent in (0, 1, 42, 4095, 32768, 65535):
            spec = expand_coupled_16b(latent)
            self.assertEqual(invert_coupled_16b(spec), latent)
            src = render_pipeline_source("test_fn", "xs", spec)
            self.assertEqual(parse_pipeline_spec_from_source(src), spec)

    def test_within_group_identity_across_group_variation_and_executable_sanity(self) -> None:
        # 8 distinct rendered B views across 8 groups, 1 byte-identical view inside each group
        va = audit_rendered_prompt_groups(self.tasks)
        self.assertEqual(va["nominal_groups"], 8)
        self.assertEqual(va["distinct_rendered_pre_message_views"], 8)
        self.assertEqual(va["groups_with_non_identical_rendered_prompts"], [])
        self.assertEqual(len(self.trace_tasks), 128)
        self.assertEqual(len(self.sanity_tasks), 16)

        # Every single task: buggy_source MUST fail, reference_source MUST pass, zero leaks!
        for t in self.tasks:
            self.assertEqual(t.candidates, ())
            sp = render_sender_prompt(t)
            assert_rendered_sender_prompt_isolated(t, sp)
            rp = render_receiver_prompt(t, b"", CHANNEL_SILENCE_0B)
            assert_rendered_receiver_prompt_isolated(t, rp)
            self.assertFalse(verify_option_b_executable(t, t.buggy_source)["passed"], f"buggy passed on {t.task_id}")
            self.assertTrue(verify_option_b_executable(t, t.reference_source)["passed"], f"ref failed on {t.task_id}")

        # Leak guard catches reference_source leaked into B prompt
        sample = self.trace_tasks[0]
        rp = render_receiver_prompt(sample, b"", CHANNEL_SILENCE_0B)
        with self.assertRaises(PromptLeakError):
            assert_rendered_receiver_prompt_isolated(sample, rp + "\n" + sample.reference_source)

    def test_option_b_verifier_enforces_deadline_and_late_completion_rejected(self) -> None:
        sample = [self.trace_tasks[0]]
        # Direct verifier rejects non-positive deadline immediately
        self.assertFalse(verify_option_b_executable(sample[0], sample[0].reference_source, deadline_s=0.0)["passed"])
        self.assertEqual(
            verify_option_b_executable(sample[0], sample[0].reference_source, deadline_s=0.0)["reason"],
            "VERIFIER_DEADLINE_EXCEEDED",
        )

        # Controlled-clock late completion (1.0 s budget, verifier advances clock by 1.25 s) -> 0/1!
        clock = [0.0]

        def fake_clock() -> float:
            return clock[0]

        def late_ver(task: Any, code: str | None, *, deadline_s: float = 0.0) -> dict[str, Any]:
            res = verify_option_b_executable(task, code, deadline_s=deadline_s)
            clock[0] += 1.25
            return res

        arm = ArmSpec(
            name="optb_late_test",
            channel=CHANNEL_SYM_5X16_WIRE24B,
            sender=OptionBCoupled16bJointCodecSender(),
            receiver=OptionBCoupled16bJointCodecReceiver(),
            tools=AllowedTools(allow_candidate_exec=True),
            budget=ArmBudget(max_total_wall_s=1.0),
        )
        res = evaluate_arm_enforced(sample, arm, verify_fn=late_ver, clock_fn=fake_clock)
        self.assertEqual(res["primary_trace_disambiguated"]["dev"]["passed"], 0)
        self.assertEqual(res["rows"][0]["reason"], "BUDGET_EXHAUSTED_WALL_LATE_VERIFIER")
        self.assertEqual(res["enforced_budget_accounting"]["late_completion_rejections"], 1)

    def test_fair_direct_baseline_vs_5x16_primary_and_4x32_secondary_headroom(self) -> None:
        # Take 2 groups (32 trace tasks + 4 sanity tasks) for fast unit test verification
        sub = [t for t in self.tasks if t.group_id.startswith("pipeline_synth_dev_g00") or t.group_id.startswith("pipeline_synth_dev_g01")]
        tools = AllowedTools(allow_candidate_exec=True)
        budget = ArmBudget(max_total_wall_s=60.0, max_verifier_calls=100, max_total_wire_bits=10_000)

        # Verify sender recovery produces an executable passing repair on 100% of tasks (zero sender handicap!)
        for t in sub:
            if t.mode == "trace_disambiguated":
                rec = recover_exact_spec_from_sender_trace(t.buggy_spec, parse_option_b_trace_pairs(t.failing_trace))
                rec_src = render_pipeline_source(t.fn_name, t.param_name, rec)
                self.assertTrue(verify_option_b_executable(t, rec_src)["passed"], f"sender solver failed {t.task_id}")

        # 1. Silence: 0% on trace_disambiguated, 100% on self-contained sanity
        r_sil = evaluate_arm_enforced(
            sub,
            ArmSpec("sil", CHANNEL_SILENCE_0B, OptionBSilenceSender(), OptionBSilenceReceiver(), tools, budget),
            verify_fn=verify_option_b_executable,
        )
        self.assertEqual(r_sil["primary_trace_disambiguated"]["dev"]["passed"], 0)
        self.assertEqual(r_sil["singleton_b_unaided_sanity"]["passed"], 4)

        # 2. Direct (operation, operands) typed baseline: 100% on 1-site & 2-site, real headroom on 4-site coupled!
        r_dir = evaluate_arm_enforced(
            sub,
            ArmSpec("dir", CHANNEL_WITNESS_20B_WIRE24B, OptionBDirectOpOperandsSender(), OptionBDirectOpOperandsReceiver(), tools, budget),
            verify_fn=verify_option_b_executable,
        )
        tmap = {t.task_id: t for t in sub}
        one_two = [row for row in r_dir["rows"] if tmap[row["task_id"]].mode == "trace_disambiguated" and tmap[row["task_id"]].site_diff_count <= 2]
        four_site = [row for row in r_dir["rows"] if tmap[row["task_id"]].is_coupled_4site]
        self.assertEqual(sum(1 for row in one_two if row["passed"]), len(one_two))
        self.assertLess(sum(1 for row in four_site if row["passed"]), len(four_site))
        self.assertEqual(r_dir["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 24.0)

        # Check the fixed coupled codec on both symbol formats.
        for ch in (CHANNEL_SYM_5X16_WIRE24B, CHANNEL_SYM_4X32_WIRE24B):
            arm_j = ArmSpec(
                f"joint_{ch.name}",
                ch,
                OptionBCoupled16bJointCodecSender(),
                OptionBCoupled16bJointCodecReceiver(),
                tools,
                budget,
            )
            run_stateless_session_canary(
                arm_j.sender,
                arm_j.receiver,
                target_task=sub[0],
                history_a=[sub[1]],
                history_b=[sub[2], sub[3]],
                channel=ch,
                tools=tools,
            )
            r_j = evaluate_arm_enforced(sub, arm_j, verify_fn=verify_option_b_executable)
            self.assertEqual(r_j["primary_trace_disambiguated"]["dev"]["passed"], 32)
            self.assertEqual(r_j["primary_trace_disambiguated"]["dev"]["total"], 32)
            self.assertEqual(r_j["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 24.0)

        # 4. Rung 2 utility gate beats BOTH always_channel and never_channel!
        gate_decisions = [
            "SELF_CONTAINED_SPEC:" not in parse_option_b_receiver_prompt(render_receiver_pre_message_prompt(tmap[r["task_id"]]))["instructions"]
            for r in r_sil["rows"]
        ]
        u = evaluate_rung2_channel_gate_utility(
            r_sil["rows"],
            r_dir["rows"],
            gate_decisions,
            solve_reward=1.0,
            cost_per_wire_bit=0.015,
            gate_overhead_per_item=0.005,
        )
        self.assertTrue(u["rung2_utility_pass"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
