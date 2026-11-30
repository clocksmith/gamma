#!/usr/bin/env python3
"""Comprehensive CPU unit-test suite for the hardened cooperative-repair harness."""
from __future__ import annotations

import sys
import time
import unittest
from unittest.mock import patch
from dataclasses import dataclass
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
    CHANNEL_TEXT_24B,
    CHANNEL_WITNESS_20B_WIRE24B,
    ChannelSpec,
    NonCanonicalPacketError,
    decode_symbols,
    encode_symbols,
    encode_text_cap24b,
    format_wire_cap_label,
    validate_wire_packet,
)
from prompt_isolation import (  # noqa: E402
    AllowedTools,
    PromptLeakError,
    ReceiverAgent,
    SenderAgent,
    StatefulSessionLeakError,
    assert_rendered_receiver_prompt_isolated,
    assert_rendered_sender_prompt_isolated,
    audit_rendered_prompt_groups,
    build_label_independent_dispatch_order,
    render_receiver_prompt,
    render_sender_prompt,
    run_stateless_session_canary,
)
from rung4_locked_harness import (  # noqa: E402
    Rung3GateReceipt,
    Rung4Budget,
    Rung4LockedError,
    Rung4TaskItem,
    evaluate_rung4_three_branches,
)
from shuffle_controls import (  # noqa: E402
    changed_payload_stress_test,
    summarize_shuffle_outcomes,
    unconditional_within_context_permutation,
)


class _DummyPatch:
    def __init__(self, pid: str, code: str) -> None:
        self.patch_id = pid
        self.code = code


@dataclass
class _SyntheticTask:
    task_id: str
    group_id: str
    family: str
    split: str
    mode: str
    failing_trace: str
    buggy_source: str
    fn_name: str
    prerequisites: tuple[str, ...]
    candidates: tuple[Any, ...]
    canonical_patch_id: str


class TestHardenedCoopRepairHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.v2_tasks = T2.build_benchmark_v2()
        cls.v2_dev = [t for t in cls.v2_tasks if t.split == "dev" and t.mode == "trace_disambiguated"]
        cls.v2_holdout = [t for t in cls.v2_tasks if t.split == "family_holdout" and t.mode == "trace_disambiguated"]

    def test_wire_cost_derived_from_serialized_bytes_and_noncanonical_rejection(self) -> None:
        # 1. Exact roundtrip & byte-derived wire accounting
        pkt_1x4 = encode_symbols(CHANNEL_SYM_1X4_8B, (3,))
        acct = validate_wire_packet(CHANNEL_SYM_1X4_8B, pkt_1x4)
        self.assertEqual(acct["measured_wire_bytes"], 1)
        self.assertEqual(acct["measured_wire_bits"], 8)
        self.assertEqual(decode_symbols(CHANNEL_SYM_1X4_8B, pkt_1x4), (3,))

        pkt_5x16 = encode_symbols(CHANNEL_SYM_5X16_WIRE24B, (15, 0, 7, 12, 3))
        self.assertEqual(validate_wire_packet(CHANNEL_SYM_5X16_WIRE24B, pkt_5x16)["measured_wire_bits"], 24)
        self.assertEqual(decode_symbols(CHANNEL_SYM_5X16_WIRE24B, pkt_5x16), (15, 0, 7, 12, 3))

        pkt_4x32 = encode_symbols(CHANNEL_SYM_4X32_WIRE24B, (31, 0, 17, 9))
        self.assertEqual(validate_wire_packet(CHANNEL_SYM_4X32_WIRE24B, pkt_4x32)["measured_wire_bits"], 24)
        self.assertEqual(decode_symbols(CHANNEL_SYM_4X32_WIRE24B, pkt_4x32), (31, 0, 17, 9))

        # 2. Reject non-zero trailing padding bits on 1x4 (2 trailing padding bits!)
        bad_pad = bytes([pkt_1x4[0] | 0x01])
        with self.assertRaises(NonCanonicalPacketError):
            validate_wire_packet(CHANNEL_SYM_1X4_8B, bad_pad)

        # 3. Reject wrong pinned channel tag (feeding 5x16 packet into 4x32 pinned arm!)
        with self.assertRaises(NonCanonicalPacketError):
            validate_wire_packet(CHANNEL_SYM_4X32_WIRE24B, pkt_5x16)

        # 4. Reject wrong byte length and non-zero text padding
        with self.assertRaises(NonCanonicalPacketError):
            validate_wire_packet(CHANNEL_SYM_5X16_WIRE24B, b"\x50\x00")
        good_txt = encode_text_cap24b("a")
        bad_txt_pad = bytes([good_txt[0], good_txt[1], 0x41])
        with self.assertRaises(NonCanonicalPacketError):
            validate_wire_packet(CHANNEL_TEXT_24B, bad_txt_pad)

        # 5. Noncanonical packets in an arm MUST be rejected & counted as FAIL in full denominator
        class _BadPacketSender(SenderAgent):
            def reset_session(self) -> None:
                return None

            def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
                return bytes([pkt_1x4[0] | 0x03])  # corrupted padding bits

        sample = self.v2_holdout[:8]
        arm = ArmSpec(
            name="bad_sender",
            channel=CHANNEL_SYM_1X4_8B,
            sender=_BadPacketSender(),
            receiver=SilenceReceiver(),
            tools=AllowedTools(),
            budget=ArmBudget(),
        )
        res = evaluate_arm_enforced(sample, arm, verify_fn=V2.verify_patch_executable)
        self.assertEqual(res["enforced_budget_accounting"]["noncanonical_rejections"], 8)
        self.assertEqual(res["primary_trace_disambiguated"]["family_holdout"]["passed"], 0)
        self.assertEqual(res["primary_trace_disambiguated"]["family_holdout"]["total"], 8)

        # 6. Accurate wire-cap wording rule
        self.assertIn("same 24-bit cap", format_wire_cap_label({"a": 16.0, "b": 24.0}, cap_bits=24))
        self.assertIn("equal measured transmitted cost", format_wire_cap_label({"a": 24.0, "b": 24.0}, cap_bits=24))

    def test_hard_matched_arm_budget_enforcement(self) -> None:
        sample = self.v2_holdout[:8]
        oracle_tx, oracle_rx = OraclePositiveControlPair().make_agents(sample)

        # 1. Hard wire-bit budget cutoff: 24 wire bits allows ONLY 3 of 8 1-byte packets
        arm_wire = ArmSpec(
            name="wire_capped",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(max_total_wire_bits=24),
        )
        res_w = evaluate_arm_enforced(sample, arm_wire, verify_fn=V2.verify_patch_executable)
        self.assertEqual(res_w["enforced_budget_accounting"]["budget_exhausted_cases"], 5)
        self.assertEqual(res_w["primary_trace_disambiguated"]["family_holdout"]["passed"], 3)
        self.assertEqual(res_w["primary_trace_disambiguated"]["family_holdout"]["total"], 8)

        # 2. Hard verifier-call cutoff: max_verifier_calls=4 allows at most 4 verified passes out of 8
        arm_ver = ArmSpec(
            name="verifier_capped",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(max_verifier_calls=4),
        )
        res_v = evaluate_arm_enforced(sample, arm_ver, verify_fn=V2.verify_patch_executable)
        self.assertEqual(res_v["enforced_budget_accounting"]["verifier_calls_used"], 4)
        self.assertEqual(res_v["enforced_budget_accounting"]["budget_exhausted_cases"], 4)
        self.assertEqual(res_v["primary_trace_disambiguated"]["family_holdout"]["passed"], 4)

        # 3. Hard wall-time horizon charging setup + slow sender inference
        class _SlowSender(SenderAgent):
            def reset_session(self) -> None:
                return None

            def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
                time.sleep(0.015)
                return oracle_tx.send(rendered_prompt, channel, tools)

        arm_wall = ArmSpec(
            name="wall_capped",
            channel=CHANNEL_SYM_1X4_8B,
            sender=_SlowSender(),
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(max_total_wall_s=0.05, setup_seconds_charged=0.02),
        )
        res_t = evaluate_arm_enforced(sample, arm_wall, verify_fn=V2.verify_patch_executable)
        self.assertGreater(res_t["enforced_budget_accounting"]["budget_exhausted_cases"], 0)
        self.assertLess(res_t["primary_trace_disambiguated"]["family_holdout"]["passed"], 8)

    def test_late_completion_deadline_rejection_regression(self) -> None:
        """Regression test for the 701aee223 late-pass bug:
        1.0 s budget + verifier advancing a controlled clock by 1.25 s MUST score 0/1,
        pass remaining deadline_s into the verifier, and reject late sender/receiver/verifier passes.
        """
        single = [self.v2_holdout[0]]
        oracle_tx, oracle_rx = OraclePositiveControlPair().make_agents(single)
        arm = ArmSpec(
            name="late_verifier_arm",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(max_total_wall_s=1.0),
        )

        # Controlled monotonic clock: verifier advances clock by 1.25 s (> 1.0 s horizon)
        clock = [0.0]
        seen_deadlines: list[float] = []

        def fake_clock() -> float:
            return clock[0]

        def late_passing_verifier(task: Any, code: str | None, *, deadline_s: float = 0.0) -> dict[str, Any]:
            seen_deadlines.append(deadline_s)
            clock[0] += 1.25
            return {"passed": True, "reason": "ok", "verify_ms": 1250.0}

        res = evaluate_arm_enforced(
            single,
            arm,
            verify_fn=late_passing_verifier,
            clock_fn=fake_clock,
        )
        self.assertEqual(len(seen_deadlines), 1)
        self.assertAlmostEqual(seen_deadlines[0], 1.0, places=6)
        self.assertEqual(res["primary_trace_disambiguated"]["family_holdout"]["passed"], 0)
        self.assertEqual(res["primary_trace_disambiguated"]["family_holdout"]["total"], 1)
        self.assertEqual(res["rows"][0]["reason"], "BUDGET_EXHAUSTED_WALL_LATE_VERIFIER")
        self.assertEqual(res["enforced_budget_accounting"]["late_completion_rejections"], 1)
        self.assertEqual(res["enforced_budget_accounting"]["budget_exhausted_cases"], 1)

        # Also verify an on-time completion (0.75 s <= 1.0 s) still passes cleanly!
        clock[0] = 0.0
        seen_deadlines.clear()

        def ontime_passing_verifier(task: Any, code: str | None, *, deadline_s: float = 0.0) -> dict[str, Any]:
            seen_deadlines.append(deadline_s)
            clock[0] += 0.75
            return {"passed": True, "reason": "ok", "verify_ms": 750.0}

        res_ok = evaluate_arm_enforced(single, arm, verify_fn=ontime_passing_verifier, clock_fn=fake_clock)
        self.assertEqual(res_ok["primary_trace_disambiguated"]["family_holdout"]["passed"], 1)
        self.assertEqual(res_ok["enforced_budget_accounting"]["late_completion_rejections"], 0)

        # Also verify late receiver completion (> 1.0 s) is rejected BEFORE verifier even runs!
        clock[0] = 0.0
        ver_called = [0]

        class _LateReceiver(ReceiverAgent):
            def reset_session(self) -> None:
                return None

            def receive(self, rendered_prompt: str, wire_bytes: bytes, channel: ChannelSpec, tools: AllowedTools) -> str | None:
                clock[0] += 1.10
                return oracle_rx.receive(rendered_prompt, wire_bytes, channel, tools)

        def should_not_run(task: Any, code: str | None, *, deadline_s: float = 0.0) -> dict[str, Any]:
            ver_called[0] += 1
            return {"passed": True, "reason": "ok", "verify_ms": 0.0}

        arm_late_rx = ArmSpec(
            name="late_rx_arm",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=_LateReceiver(),
            tools=AllowedTools(),
            budget=ArmBudget(max_total_wall_s=1.0),
        )
        res_rx = evaluate_arm_enforced(single, arm_late_rx, verify_fn=should_not_run, clock_fn=fake_clock)
        self.assertEqual(ver_called[0], 0)
        self.assertEqual(res_rx["primary_trace_disambiguated"]["family_holdout"]["passed"], 0)
        self.assertEqual(res_rx["rows"][0]["reason"], "BUDGET_EXHAUSTED_WALL_LATE_RECEIVER")
        self.assertEqual(res_rx["enforced_budget_accounting"]["late_completion_rejections"], 1)

        # Also verify late sender completion (> 1.0 s) is rejected and never forwarded!
        clock[0] = 0.0

        class _LateSender(SenderAgent):
            def reset_session(self) -> None:
                return None

            def send(self, rendered_prompt: str, channel: ChannelSpec, tools: AllowedTools) -> bytes:
                clock[0] += 1.15
                return oracle_tx.send(rendered_prompt, channel, tools)

        arm_late_tx = ArmSpec(
            name="late_tx_arm",
            channel=CHANNEL_SYM_1X4_8B,
            sender=_LateSender(),
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(max_total_wall_s=1.0),
        )
        res_tx = evaluate_arm_enforced(single, arm_late_tx, verify_fn=should_not_run, clock_fn=fake_clock)
        self.assertEqual(ver_called[0], 0)
        self.assertEqual(res_tx["primary_trace_disambiguated"]["family_holdout"]["passed"], 0)
        self.assertEqual(res_tx["rows"][0]["reason"], "BUDGET_EXHAUSTED_WALL_LATE_SENDER")
        self.assertEqual(res_tx["enforced_budget_accounting"]["late_completion_rejections"], 1)

        # Also verify live `tools.remaining_wall_s()` propagates into intermediate Receiver B tool loops
        # so an intermediate candidate-testing loop stops at remaining <= 0 and verifier is not spawned!
        clock[0] = 0.0
        probes_executed = [0]

        class _BudgetAwareIntermediateExecReceiver(ReceiverAgent):
            def reset_session(self) -> None:
                return None

            def receive(self, rendered_prompt: str, wire_bytes: bytes, channel: ChannelSpec, tools: AllowedTools) -> str | None:
                for _ in range(10):
                    if tools.remaining_wall_s() <= 0.0:
                        break
                    probes_executed[0] += 1
                    clock[0] += 0.35  # 3 probes -> 1.05 s > 1.0 s -> 4th probe refused!
                return oracle_rx.receive(rendered_prompt, wire_bytes, channel, tools)

        arm_inter = ArmSpec(
            name="intermediate_tool_budget_arm",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=_BudgetAwareIntermediateExecReceiver(),
            tools=AllowedTools(allow_candidate_exec=True),
            budget=ArmBudget(max_total_wall_s=1.0),
        )
        res_inter = evaluate_arm_enforced(single, arm_inter, verify_fn=should_not_run, clock_fn=fake_clock)
        self.assertEqual(probes_executed[0], 3)
        self.assertEqual(ver_called[0], 0)
        self.assertEqual(res_inter["primary_trace_disambiguated"]["family_holdout"]["passed"], 0)
        self.assertEqual(res_inter["rows"][0]["reason"], "BUDGET_EXHAUSTED_WALL_LATE_RECEIVER")

    def test_session_resets_share_the_wall_deadline(self) -> None:
        tasks = self.v2_holdout[:1]
        for tx_cost, rx_cost in ((1.25, 0), (1, 0), (0, 1.25), (0, 1), (0.25, 0.5)):
            with self.subTest(sender=tx_cost, receiver=rx_cost):
                clock = [0.0]
                def advance(seconds):
                    clock[0] += seconds

                sender, receiver = OraclePositiveControlPair().make_agents(tasks)
                arm = ArmSpec("reset", CHANNEL_SYM_1X4_8B, sender, receiver, AllowedTools(), ArmBudget(max_total_wall_s=1.0))
                remaining = []
                def verify(task, code, *, deadline_s):
                    remaining.append(deadline_s)
                    return {"passed": True, "reason": "ok"}

                with (
                    patch.object(sender, "reset_session", side_effect=lambda: advance(tx_cost)),
                    patch.object(receiver, "reset_session", side_effect=lambda: advance(rx_cost)),
                    patch.object(sender, "send", wraps=sender.send) as send,
                    patch.object(receiver, "receive", wraps=receiver.receive) as receive,
                ):
                    result = evaluate_arm_enforced(tasks, arm, verify_fn=verify, clock_fn=lambda: clock[0])

                elapsed = tx_cost + rx_cost
                self.assertEqual(send.call_count, int(tx_cost < 1))
                self.assertEqual(receive.call_count, int(elapsed < 1))
                self.assertEqual(remaining, [1 - elapsed] if elapsed < 1 else [])
                self.assertEqual(result["rows"][0]["passed"], elapsed < 1)
                self.assertEqual(result["rows"][0]["sender_s"], tx_cost)
                self.assertEqual(result["rows"][0]["receiver_s"], rx_cost)
                self.assertEqual(result["enforced_budget_accounting"]["total_charged_wall_s"], elapsed)

    def test_retry_reset_is_charged_even_when_no_retry_can_start(self) -> None:
        tasks = self.v2_holdout[:1]
        clock = [0.0]
        sender, receiver = OraclePositiveControlPair().make_agents(tasks)
        def reset():
            clock[0] += 0.5
        arm = ArmSpec("retry", CHANNEL_SYM_1X4_8B, sender, receiver, AllowedTools(),
                      ArmBudget(max_total_wall_s=1.0, max_retries_per_case=1))
        with patch.object(sender, "reset_session", side_effect=reset), patch.object(sender, "send", return_value=b"") as send:
            result = evaluate_arm_enforced(tasks, arm, verify_fn=self.fail, clock_fn=lambda: clock[0])
        send.assert_called_once()
        self.assertFalse(result["rows"][0]["passed"])
        self.assertEqual(result["rows"][0]["retry_s"], 0.5)
        self.assertEqual(result["enforced_budget_accounting"]["total_charged_wall_s"], 1.0)

    def test_rendered_prompt_isolation_view_audit_and_leak_rejection(self) -> None:
        # All 204 v2 tasks render clean prompts
        for t in self.v2_tasks:
            sp = render_sender_prompt(t)
            assert_rendered_sender_prompt_isolated(t, sp)
            rp = render_receiver_prompt(t, b"", CHANNEL_SILENCE_0B)
            assert_rendered_receiver_prompt_isolated(t, rp)

        # Explicitly surfaces 47/48 distinct views overall and 23/24 on holdout (matching reviewer audit!)
        va_all = audit_rendered_prompt_groups(self.v2_tasks)
        va_hold = audit_rendered_prompt_groups([t for t in self.v2_tasks if t.split == "family_holdout"])
        self.assertEqual(va_all["nominal_groups"], 48)
        self.assertEqual(va_all["distinct_rendered_pre_message_views"], 47)
        self.assertEqual(va_all["groups_with_non_identical_rendered_prompts"], [])
        self.assertEqual(va_hold["nominal_groups"], 24)
        self.assertEqual(va_hold["distinct_rendered_pre_message_views"], 23)

        # Inject leaks into rendered prompt strings and prove guards trip
        sample = self.v2_holdout[0]
        sp = render_sender_prompt(sample)
        with self.assertRaises(PromptLeakError):
            assert_rendered_sender_prompt_isolated(sample, sp + f"\n{sample.task_id}")
        with self.assertRaises(PromptLeakError):
            assert_rendered_sender_prompt_isolated(sample, sp + "\n--- CANDIDATE P0 ---\n")

        rp = render_receiver_prompt(sample, b"", CHANNEL_SILENCE_0B)
        with self.assertRaises(PromptLeakError):
            assert_rendered_receiver_prompt_isolated(sample, rp + f"\n{sample.group_id}")
        with self.assertRaises(PromptLeakError):
            assert_rendered_receiver_prompt_isolated(sample, rp + f"\n{sample.failing_trace}")

    def test_stateless_session_canary_and_label_independent_dispatch(self) -> None:
        # 1. Clean stateless backend resets once per case and passes canary
        tx_b = LocalCPUFixedSymbolReferenceBackend("sender", CHANNEL_SYM_5X16_WIRE24B)
        rx_b = LocalCPUFixedSymbolReferenceBackend("receiver", CHANNEL_SYM_5X16_WIRE24B)
        tx = FrozenPretrainedSymbolSender(tx_b)
        rx = FrozenPretrainedSymbolReceiver(rx_b)
        canary = run_stateless_session_canary(
            tx,
            rx,
            target_task=self.v2_holdout[0],
            history_a=self.v2_dev[:2],
            history_b=self.v2_dev[2:4],
            channel=CHANNEL_SYM_5X16_WIRE24B,
            tools=AllowedTools(),
        )
        self.assertTrue(canary["stateless_canary_passed"])
        self.assertEqual(tx_b.reset_count, 6)
        self.assertEqual(rx_b.reset_count, 6)

        # 2. Adversarial stateful receiver that ignores reset_session() gets CAUGHT!
        class _StatefulLeakyReceiver(ReceiverAgent):
            def __init__(self) -> None:
                self._calls_seen = 0

            def reset_session(self) -> None:
                pass  # Deliberate violation: refuses to clear hidden state!

            def receive(
                self,
                rendered_prompt: str,
                wire_bytes: bytes,
                channel: ChannelSpec,
                tools: AllowedTools,
            ) -> str | None:
                self._calls_seen += 1
                return f"P{self._calls_seen % 4}"

        with self.assertRaises(StatefulSessionLeakError):
            run_stateless_session_canary(
                SilenceSender(),
                _StatefulLeakyReceiver(),
                target_task=self.v2_holdout[0],
                history_a=[self.v2_dev[0]],
                history_b=[self.v2_dev[4], self.v2_dev[8]],
                channel=CHANNEL_SILENCE_0B,
                tools=AllowedTools(),
            )

        # 3. Label-independent dispatch order depends ONLY on dispatch_seed
        o1 = build_label_independent_dispatch_order(20, 101)
        o2 = build_label_independent_dispatch_order(20, 202)
        self.assertEqual(sorted(o1), list(range(20)))
        self.assertNotEqual(o1, o2)
        self.assertEqual(o1, build_label_independent_dispatch_order(20, 101))

    def test_shuffle_3_to_1_collision_and_dual_controls(self) -> None:
        # Reproduce the reviewer's exact 3:1 collision `[A, A, A, B]` on a 4-way identical-view stratum!
        cands = tuple(_DummyPatch(f"P{i}", f"def f(x): return {i}") for i in range(4))
        tasks4 = [
            _SyntheticTask(
                task_id=f"syn_g0_c{i}",
                group_id="syn_g0",
                family="syn",
                split="family_holdout",
                mode="trace_disambiguated",
                failing_trace=f"FAIL f({i}): expected {i}, got -1",
                buggy_source="def f(x): return -1",
                fn_name="f",
                prerequisites=("pure",),
                candidates=cands,
                canonical_patch_id=f"P{i}",
            )
            for i in range(4)
        ]
        pkt_a = encode_symbols(CHANNEL_SYM_1X4_8B, (0,))
        pkt_b = encode_symbols(CHANNEL_SYM_1X4_8B, (1,))
        packets_3_to_1 = [pkt_a, pkt_a, pkt_a, pkt_b]

        # Changed-payload stress test MUST achieve exact 2/4 changed, 2/4 unavoidable, 0 drops!
        shuf_pkts, src_map, audit = changed_payload_stress_test(tasks4, packets_3_to_1, shuffle_seed=42)
        self.assertEqual(audit["dropped_items"], 0)
        self.assertEqual(audit["non_singleton_items"], 4)
        self.assertEqual(audit["payload_changed_items"], 2)
        self.assertEqual(audit["unavoidable_same_payload_items"], 2)
        self.assertEqual(audit["coverage_changed_over_non_singleton"], 0.5)
        self.assertEqual(sorted(src_map), [0, 1, 2, 3])
        self.assertEqual(sum(1 for a, b in zip(packets_3_to_1, shuf_pkts) if a != b), 2)

        # Summarize outcomes without dropping collisions
        fake_rows = [{"passed": (shuf_pkts[i] == packets_3_to_1[i])} for i in range(4)]
        summary = summarize_shuffle_outcomes(fake_rows, audit)
        self.assertEqual(summary["whole_panel"]["total"], 4)
        self.assertEqual(summary["whole_panel"]["passed"], 2)
        self.assertEqual(summary["changed_payload_subset"]["total"], 2)
        self.assertEqual(summary["changed_payload_subset"]["passed"], 0)
        self.assertEqual(summary["same_payload_subset"]["total"], 2)
        self.assertEqual(summary["same_payload_subset"]["passed"], 2)

        # Unconditional permutation on 4-way oracle gives ~25% average across seeds with 0 drops
        oracle_tx, oracle_rx = OraclePositiveControlPair().make_agents(self.v2_holdout)
        oracle_arm = ArmSpec(
            name="oracle_uncond",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(),
            is_positive_control_non_deployable=True,
        )
        rates = []
        for s in range(5):
            r = evaluate_arm_enforced(
                self.v2_holdout,
                oracle_arm,
                verify_fn=V2.verify_patch_executable,
                shuffle_mode="unconditional",
                shuffle_seed=1000 + s,
            )
            self.assertEqual(r["shuffle_summary"]["dropped_items"], 0)
            rates.append(r["shuffle_summary"]["whole_panel"]["pass_rate"])
        mean_rate = sum(rates) / len(rates)
        self.assertGreaterEqual(mean_rate, 0.15)
        self.assertLessEqual(mean_rate, 0.35)

        # Changed-payload stress test on 4-way distinct oracle achieves 100% coverage & 0% pass!
        r_stress = evaluate_arm_enforced(
            self.v2_holdout,
            oracle_arm,
            verify_fn=V2.verify_patch_executable,
            shuffle_mode="changed_payload_stress",
            shuffle_seed=42,
        )
        self.assertEqual(r_stress["shuffle_summary"]["dropped_items"], 0)
        self.assertEqual(r_stress["shuffle_summary"]["coverage_changed_over_non_singleton"], 1.0)
        self.assertEqual(r_stress["shuffle_summary"]["whole_panel"]["pass_rate"], 0.0)

    def test_honest_baselines_and_oracle_1x4_positive_control_on_public_v2(self) -> None:
        # 1. Dev-fitted baseline refuses holdout leakage in fit_on_dev
        with self.assertRaises(ValueError):
            DevPredicateReceiver.fit_on_dev(self.v2_holdout)

        # 2. Exec witness baseline enforces AllowedTools(allow_candidate_exec=True)
        arm_no_exec = ArmSpec(
            name="witness_exec_denied",
            channel=CHANNEL_WITNESS_20B_WIRE24B,
            sender=CompactTypedWitnessSender(),
            receiver=CompactTypedWitnessExecReceiver(),
            tools=AllowedTools(allow_candidate_exec=False),
            budget=ArmBudget(),
        )
        r_denied = evaluate_arm_enforced(self.v2_holdout[:4], arm_no_exec, verify_fn=V2.verify_patch_executable)
        self.assertTrue(all("PermissionError" in row["reason"] for row in r_denied["rows"]))

        # 3. Oracle 1x4 positive control hits 96/96 holdout in 2 payload bits / 8 serialized wire bits!
        oracle_tx, oracle_rx = OraclePositiveControlPair().make_agents(self.v2_holdout)
        oracle_arm = ArmSpec(
            name="oracle_1x4",
            channel=CHANNEL_SYM_1X4_8B,
            sender=oracle_tx,
            receiver=oracle_rx,
            tools=AllowedTools(),
            budget=ArmBudget(),
            is_positive_control_non_deployable=True,
        )
        r_orc = evaluate_arm_enforced(self.v2_holdout, oracle_arm, verify_fn=V2.verify_patch_executable)
        self.assertEqual(r_orc["primary_trace_disambiguated"]["family_holdout"]["passed"], 96)
        self.assertEqual(r_orc["primary_trace_disambiguated"]["family_holdout"]["total"], 96)
        self.assertEqual(r_orc["wire_accounting_from_serialized_bytes"]["mean_measured_wire_bits"], 8.0)
        self.assertEqual(r_orc["wire_accounting_from_serialized_bytes"]["channel_payload_bits"], 2)

        # 4. Silence baseline bounded at <= 25% on balanced holdout
        sil_arm = ArmSpec(
            name="silence",
            channel=CHANNEL_SILENCE_0B,
            sender=SilenceSender(),
            receiver=SilenceReceiver(),
            tools=AllowedTools(),
            budget=ArmBudget(),
        )
        r_sil = evaluate_arm_enforced(self.v2_holdout, sil_arm, verify_fn=V2.verify_patch_executable)
        self.assertLessEqual(r_sil["primary_trace_disambiguated"]["family_holdout"]["pass_rate"], 0.25)

    def test_multiplicity_control_cluster_sufficiency_and_rung2_utility(self) -> None:
        # Build synthetic 6-cluster runs vs 12-cluster runs
        def _fake_run(name: str, arity: str, fam_rates: dict[str, float], wire: float, pos_ctrl: bool = False) -> dict[str, Any]:
            tot = len(fam_rates) * 16
            pas = int(round(sum(v * 16 for v in fam_rates.values())))
            return {
                "arm": name,
                "arity_label": arity,
                "is_positive_control_non_deployable": pos_ctrl,
                "primary_trace_disambiguated": {
                    "family_holdout": {"passed": pas, "total": tot, "pass_rate": round(pas / tot, 4)}
                },
                "per_family_holdout": {f: {"passed": int(round(v * 16)), "total": 16, "pass_rate": v} for f, v in fam_rates.items()},
                "wire_accounting_from_serialized_bytes": {"mean_measured_wire_bits": wire},
            }

        ref6 = _fake_run("ref", "fixed", {f"f{i}": 0.625 for i in range(6)}, 16.0)
        c1_6 = _fake_run("c_5x16", "5x16", {f"f{i}": 0.875 for i in range(6)}, 24.0)
        c2_6 = _fake_run("c_4x32", "4x32", {f"f{i}": 0.750 for i in range(6)}, 24.0)

        # Refuses non-deployable positive control as reference
        with self.assertRaises(ValueError):
            compare_arms_with_multiplicity_control([c1_6], _fake_run("orc", "1x4", {f"f{i}": 1.0 for i in range(6)}, 8.0, pos_ctrl=True))

        # 6 clusters -> explicitly refuses decisive CI and applies Holm-Bonferroni across 2 arities
        cmp6 = compare_arms_with_multiplicity_control([c1_6, c2_6], ref6)
        self.assertIn("INSUFFICIENT_CLUSTERS_FOR_DECISIVE_CI", cmp6["cluster_sufficiency"])
        self.assertEqual(cmp6["multiplicity_control"], "holm_bonferroni")
        self.assertIn("same 24-bit cap", cmp6["wire_cost_wording"])
        self.assertTrue(all(c["statistical_verdict"] == "DESCRIPTIVE_ONLY_INSUFFICIENT_CLUSTERS" for c in cmp6["comparisons"]))

        # 12 clusters with single primary_arity locked
        ref12 = _fake_run("ref", "fixed", {f"f{i}": 0.50 for i in range(12)}, 24.0)
        c1_12 = _fake_run("c_5x16", "5x16", {f"f{i}": 0.90 for i in range(12)}, 24.0)
        cmp12 = compare_arms_with_multiplicity_control([c1_12], ref12, primary_arity="5x16")
        self.assertEqual(cmp12["cluster_sufficiency"], "SUFFICIENT_CLUSTERS")
        self.assertIn("equal measured transmitted cost", cmp12["wire_cost_wording"])
        self.assertEqual(cmp12["comparisons"][0]["statistical_verdict"], "SIGNIFICANT_WIN_AFTER_CORRECTION")

        # Rung 2 utility: gate must beat BOTH always_channel and never_channel
        sil_rows = [{"passed": True}] * 4 + [{"passed": False}] * 4
        ch_rows = [{"passed": True, "measured_wire_bits": 24}] * 8
        good_gate = [False] * 4 + [True] * 4
        u_good = evaluate_rung2_channel_gate_utility(sil_rows, ch_rows, good_gate, solve_reward=1.0, cost_per_wire_bit=0.02, gate_overhead_per_item=0.01)
        self.assertTrue(u_good["rung2_utility_pass"])
        self.assertTrue(u_good["beats_always_channel"])
        self.assertTrue(u_good["beats_never_channel"])

        bad_gate = [True] * 8  # identical to always_channel minus overhead -> MUST FAIL!
        u_bad = evaluate_rung2_channel_gate_utility(sil_rows, ch_rows, bad_gate, solve_reward=1.0, cost_per_wire_bit=0.02, gate_overhead_per_item=0.01)
        self.assertFalse(u_bad["rung2_utility_pass"])

    def test_rung4_three_branch_locked_and_all_regimes(self) -> None:
        stream = [
            Rung4TaskItem(
                task_id=f"t{i}",
                op_family="op_A",
                base_wire_bits=40,
                public_shorthand_def_bits=48,
                public_shorthand_use_bits=16,
                direct_proposal_bits=40,
                direct_ack_bits=16,
                direct_use_bits=8,
            )
            for i in range(12)
        ]
        # 1. Locked OFF by default and without verified Rung 3 win receipt
        with self.assertRaises(Rung4LockedError):
            evaluate_rung4_three_branches(stream, Rung4Budget(400, 20), rung3_receipt=None, allow_reassignment=False)
        with self.assertRaises(Rung4LockedError):
            evaluate_rung4_three_branches(
                stream,
                Rung4Budget(400, 20),
                rung3_receipt=Rung3GateReceipt(False, "a", "b", 0.0),
                allow_reassignment=True,
            )

        receipt = Rung3GateReceipt(True, "learned_5x16", "strongest_fixed", 0.12)

        # 2. Sub-breakeven budget (80 wire bits -> Branch 1 solves 2; Branch 3 pays 40, then 40+64=104>80 -> solves 1!)
        r_short = evaluate_rung4_three_branches(stream, Rung4Budget(80, 20), rung3_receipt=receipt, allow_reassignment=True)
        self.assertEqual(r_short["branches"]["fixed_vocab"]["tasks_solved"], 2)
        self.assertEqual(r_short["branches"]["direct_token_meaning_revision"]["tasks_solved"], 1)
        self.assertFalse(r_short["beats_fixed_vocab"])
        self.assertFalse(r_short["rung4_claim_earned"])

        # 3. High-dud regime (dud definitions eat budget & verifier calls -> Branch 3 loses -> FAIL!)
        dud_stream = [
            Rung4TaskItem(
                task_id=f"d{i}",
                op_family=f"op_{i // 3}",
                base_wire_bits=40,
                public_shorthand_def_bits=48,
                public_shorthand_use_bits=16,
                direct_proposal_bits=40,
                direct_ack_bits=16,
                direct_use_bits=8,
                dud_proposal_before_sync=True,
            )
            for i in range(12)
        ]
        r_dud = evaluate_rung4_three_branches(dud_stream, Rung4Budget(260, 12), rung3_receipt=receipt, allow_reassignment=True)
        self.assertFalse(r_dud["rung4_claim_earned"])
        self.assertGreater(r_dud["branches"]["direct_token_meaning_revision"]["dud_definitions_paid"], 0)

        # 4. Cheap public-shorthand regime (Branch 2 beats Branch 3 -> FAIL!)
        cheap_pub_stream = [
            Rung4TaskItem(
                task_id=f"p{i}",
                op_family="op_A",
                base_wire_bits=40,
                public_shorthand_def_bits=8,
                public_shorthand_use_bits=8,
                direct_proposal_bits=40,
                direct_ack_bits=16,
                direct_use_bits=8,
            )
            for i in range(12)
        ]
        r_pub = evaluate_rung4_three_branches(cheap_pub_stream, Rung4Budget(160, 20), rung3_receipt=receipt, allow_reassignment=True)
        self.assertTrue(r_pub["beats_fixed_vocab"])
        self.assertFalse(r_pub["beats_public_shorthand"])
        self.assertFalse(r_pub["rung4_claim_earned"])

        # 5. Sustained-recurrence regime (Branch 3 beats BOTH Branch 1 AND Branch 2 -> EARNED!)
        r_win = evaluate_rung4_three_branches(stream, Rung4Budget(200, 20), rung3_receipt=receipt, allow_reassignment=True)
        self.assertTrue(r_win["beats_fixed_vocab"])
        self.assertTrue(r_win["beats_public_shorthand"])
        self.assertTrue(r_win["rung4_claim_earned"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
