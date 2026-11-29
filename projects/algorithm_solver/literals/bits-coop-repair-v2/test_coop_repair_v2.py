#!/usr/bin/env python3
"""CPU verification suite for bits-coop-repair-v2 (zero GPU spend, jupiter unreserved).

Verifies:
  1. Bit-exact wire codecs (0-bit silence, 5x16 vs 4x32 at 20 payload / 24 wire bits, 10b coarse
     record, canonical typed-fact set, 16b extended domain-general fixed record, concise UTF-8).
  2. Strict scorer-only `task_id`/`group_id` isolation (fail-closed rejection of injected leaks).
  3. Byte-for-byte identical pre-message receiver inputs across all 48 balanced 4-way paired groups
     (192 trace_disambiguated tasks) with candidate-order permutation across groups.
  4. Executable uniqueness across all 204 tasks (buggy fails, unique canonical candidate passes)
     and exact chromatic number chi(G_f) == 4.
  5. Exact adversarial receiver-only silence bounds (<= 25.0% across all 4 silence baselines,
     including the exact v1 token-overlap attack and Bayes-optimal pre-message adversary).
  6. Verified non-strawman Claim A headroom on untouched `family_holdout`:
       - silence = 25.0% (24/96)
       - coarse typed_record_10b / typed_fact_set_20b = 50.0% (48/96)
       - extended typed_extended_16b = 62.5% (60/96) -> 37.5 pp headroom
       - 20-bit oracle = 100.0% (96/96), payload-changed matched shuffle = 0.0% (0/192).
  7. Frozen v2 spec locks Claim A, Jupiter unreserved, and Exp 3 reassignment OFF.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import eval_harness_v2 as H2  # noqa: E402
import tasks_v2 as T2  # noqa: E402
import verifier_v2 as V2  # noqa: E402
import wire_codec as W  # noqa: E402


class TestCoopRepairV2(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = T2.build_benchmark_v2()

    def test_wire_codecs_exact_bits_and_padding_guards(self) -> None:
        s = W.encode_silence()
        self.assertEqual((s.payload_bits, s.framing_bits, s.padding_bits, s.total_wire_bits), (0, 0, 0, 0))
        self.assertIsNone(W.decode_silence(s.wire_bytes))

        p16 = W.encode_fixed_symbols([15, 1, 9, 4, 12], arity=16, fixed_length=5)
        p32 = W.encode_fixed_symbols([31, 0, 17, 5], arity=32, fixed_length=4)
        self.assertEqual((p16.payload_bits, p16.framing_bits, p16.padding_bits, p16.total_wire_bits), (20, 0, 4, 24))
        self.assertEqual((p32.payload_bits, p32.framing_bits, p32.padding_bits, p32.total_wire_bits), (20, 0, 4, 24))
        self.assertEqual(W.decode_fixed_symbols(p16.wire_bytes, 16, 5), [15, 1, 9, 4, 12])
        self.assertEqual(W.decode_fixed_symbols(p32.wire_bytes, 32, 4), [31, 0, 17, 5])

        ext = W.encode_extended_typed_record(
            "OVERFLOW_OR_CAP", "ABOVE_CAP", "WRONG_VALUE", "HIGH_EDGE", "CLAMP_OR_CAP", "STRICT_LT"
        )
        self.assertEqual((ext.payload_bits, ext.framing_bits, ext.padding_bits, ext.total_wire_bits), (16, 0, 0, 16))
        self.assertEqual(W.decode_extended_typed_record(ext.wire_bytes)["boundary_mode"], "STRICT_LT")

    def test_scorer_only_task_id_isolation_and_leak_rejection(self) -> None:
        t = self.tasks[0]
        sv = V2.make_sender_view(t)
        rv = V2.make_receiver_view(t, W.encode_silence())
        self.assertNotIn("task_id", sv)
        self.assertNotIn("group_id", sv)
        self.assertNotIn("task_id", rv)
        self.assertNotIn("group_id", rv)
        for c in rv["candidates"]:
            self.assertEqual(set(c.keys()), {"patch_id", "code"})

        with self.assertRaises(AssertionError):
            V2.assert_receiver_isolated(dict(rv, task_id=t.task_id), t)
        with self.assertRaises(AssertionError):
            V2.assert_receiver_isolated(dict(rv, note=f"id={t.task_id}"), t)
        with self.assertRaises(AssertionError):
            V2.assert_sender_isolated(dict(sv, group_id=t.group_id), t)

    def test_paired_receiver_identity_unique_targets_and_chromatic_number(self) -> None:
        self.assertEqual(len(self.tasks), 204)
        paired = V2.verify_paired_receiver_identity(self.tasks)
        self.assertTrue(paired["all_byte_identical_and_balanced"], paired["failures"])
        self.assertEqual(paired["paired_groups_checked"], 48)
        self.assertEqual(paired["trace_disambiguated_tasks"], 192)

        uniq = V2.verify_unique_canonical_targets(self.tasks)
        self.assertTrue(uniq["all_unique_and_valid"], uniq["failures"])

        chi = V2.compute_chromatic_number(self.tasks)
        self.assertEqual(chi["chromatic_number"], 4)
        self.assertEqual(chi["min_fixed_bits_ceil_log2_chi"], 2)

    def test_receiver_only_adversaries_schema_ceilings_and_payload_shuffle(self) -> None:
        ho_ceil = V2.compute_exact_schema_bayes_ceilings(self.tasks, split_filter="family_holdout")
        self.assertEqual(ho_ceil["silence_0b"]["bayes_ceiling"], 0.25)
        self.assertEqual(ho_ceil["typed_record_10b_or_fact_set"]["bayes_ceiling"], 0.5)
        self.assertEqual(ho_ceil["typed_extended_16b"]["bayes_ceiling"], 0.625)
        self.assertEqual(ho_ceil["typed_extended_16b"]["headroom_to_100pct"], 0.375)
        self.assertEqual(ho_ceil["full_trace_20b_oracle"]["bayes_ceiling"], 1.0)

        arms = {a.name: a for a in H2.build_cpu_ceiling_and_adversary_arms(self.tasks)}
        # Run all 4 silence adversaries + strongest typed ceiling + 20b oracle + payload shuffle
        for s_name, expected_rate in (
            ("silence_0b_refuse", 0.0),
            ("silence_0b_always_P0", 0.25),
            ("silence_0b_token_overlap_adv", 0.25),
            ("silence_0b_bayes_optimal_adv", 0.25),
        ):
            r = H2.evaluate_arm(self.tasks, arms[s_name])
            self.assertEqual(r["primary_trace_disambiguated"]["all"]["pass_rate"], expected_rate)
            self.assertEqual(r["primary_trace_disambiguated"]["family_holdout"]["pass_rate"], expected_rate)
            self.assertEqual(r["wire_bits_on_primary"]["mean_total_wire_bits"], 0.0)

        ext_r = H2.evaluate_arm(self.tasks, arms["typed_extended_16b_ceiling"])
        self.assertEqual(ext_r["primary_trace_disambiguated"]["family_holdout"]["pass_rate"], 0.625)

        ora_r = H2.evaluate_arm(self.tasks, arms["fixed_5x16_20b_oracle_ref"])
        self.assertEqual(ora_r["primary_trace_disambiguated"]["family_holdout"]["pass_rate"], 1.0)
        self.assertEqual(ora_r["wire_bits_on_primary"]["mean_total_wire_bits"], 24.0)

        shuf_r = H2.evaluate_arm(self.tasks, arms["fixed_5x16_20b_shuffled_payload"])
        self.assertEqual(shuf_r["primary_trace_disambiguated"]["all"]["passed"], 0)
        self.assertEqual(shuf_r["singleton_b_unaided_sanity"]["all"]["passed"], 12)
        self.assertEqual(shuf_r["shuffle_audit"]["pre_message_mismatches"], 0)
        self.assertEqual(shuf_r["shuffle_audit"]["shape_mismatches"], 0)
        self.assertEqual(shuf_r["shuffle_audit"]["items_payload_changed"], 192)
        self.assertEqual(shuf_r["shuffle_audit"]["items_singleton_unshuffled"], 12)

    def test_v2_frozen_spec_invariants(self) -> None:
        spec = json.loads((HERE / "gpu_run1_v2_spec.json").read_text(encoding="utf-8"))
        manifest = json.loads((HERE / "benchmark_manifest_v2.json").read_text(encoding="utf-8"))
        self.assertEqual(spec["v1_disposition"], "PRESERVED_UNTOUCHED_GPU_CAP_ZERO")
        self.assertFalse(spec["gpu_reserved"])
        self.assertFalse(spec["dynamic_reassignment_enabled"])
        self.assertEqual(spec["predeclared_single_claim"], "CLAIM_A_MORE_VERIFIED_REPAIRS_AT_EQUAL_WIRE_AND_COMPUTE")
        self.assertEqual(spec["benchmark"]["tasks_sha256"], manifest["tasks_sha256"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
