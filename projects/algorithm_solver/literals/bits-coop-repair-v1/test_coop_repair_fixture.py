#!/usr/bin/env python3
"""CPU verification suite for bits-coop-repair-v1 (zero GPU, zero model training).

Validates every pre-training requirement:
  1. Whole-symbol channel arithmetic (3x16=4096 vs 2x32=1024 w/ 2 unused bits; 5x16==4x32==1,048,576
     in 20 payload bits), exact framing & padding, round-trip, and corruption rejection.
  2. Typed fact schema deduplication, canonical sorting, deterministic 10-bit zero-omission record,
     and concise UTF-8 text framing.
  3. Strict participant isolation (Model A cannot see patches/prerequisites/tests; Model B cannot
     see failing trace/true_facts/tests; injected leaks MUST raise AssertionError).
  4. Executable independent verifier catches EVERY wrong repair, syntax error, exception, input
     mutation, timeout, and refusal; confirms 100% of benchmark items have a failing buggy_source
     and a UNIQUE canonical passing candidate patch across all 6 families + compositional holdout.
  5. Exact chromatic-number bound M_min = chi(G_f) on single-valued tasks AND explicit verification
     of the 3-state Helly-failure counterexample (chi(G) = 1 < true min = 2 when multiple actions pass).
  6. Exp 3 dynamic reassignment break-even arithmetic (p_dud = 0%, 25%, 50% with 42+6=48 setup bits).
  7. End-to-end CPU harness smoke run comparing:
       - B-unaided baseline (solves b_unaided_solvable only, fails trace_disambiguated),
       - deterministic typed-record protocol (10 payload bits -> 100% verified),
       - fixed-length 20-bit integer-symbol protocol (`5x16` & `4x32` -> 100% verified),
       - within-family message-shuffle negative control (collapses on trace_disambiguated!).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import eval_harness as H  # noqa: E402
import generate_benchmark as GB  # noqa: E402
import tasks as T  # noqa: E402
import verifier as V  # noqa: E402
import wire_codec as W  # noqa: E402


class TestWireSerializationAndArithmetic(unittest.TestCase):
    def test_whole_symbol_budgets_no_fractional_steps(self) -> None:
        c16_12 = W.whole_symbol_capacity(12, 16)
        c32_12 = W.whole_symbol_capacity(12, 32)
        self.assertEqual(c16_12["whole_symbols"], 3)
        self.assertEqual(c16_12["distinct_messages"], 4096)
        self.assertEqual(c16_12["unused_payload_bits"], 0)
        self.assertEqual(c32_12["whole_symbols"], 2)
        self.assertEqual(c32_12["distinct_messages"], 1024)
        self.assertEqual(c32_12["unused_payload_bits"], 2)

        # Matched 20 payload bits: 5 x 16-way == 4 x 32-way == 1,048,576 messages
        c16_20 = W.whole_symbol_capacity(20, 16)
        c32_20 = W.whole_symbol_capacity(20, 32)
        self.assertEqual(c16_20["whole_symbols"], 5)
        self.assertEqual(c32_20["whole_symbols"], 4)
        self.assertEqual(c16_20["distinct_messages"], 1_048_576)
        self.assertEqual(c32_20["distinct_messages"], 1_048_576)

    def test_fixed_symbol_pack_unpack_and_padding_guards(self) -> None:
        p16 = W.encode_fixed_symbols([15, 0, 9, 4, 12], arity=16, fixed_length=5)
        self.assertEqual(p16.payload_bits, 20)
        self.assertEqual(p16.framing_bits, 0)
        self.assertEqual(p16.padding_bits, 4)
        self.assertEqual(p16.total_wire_bits, 24)
        self.assertEqual(W.decode_fixed_symbols(p16.wire_bytes, arity=16, fixed_length=5), [15, 0, 9, 4, 12])

        p32 = W.encode_fixed_symbols([31, 0, 17, 5], arity=32, fixed_length=4)
        self.assertEqual(p32.payload_bits, 20)
        self.assertEqual(p32.padding_bits, 4)
        self.assertEqual(p32.total_wire_bits, 24)
        self.assertEqual(W.decode_fixed_symbols(p32.wire_bytes, arity=32, fixed_length=4), [31, 0, 17, 5])

        # Non-zero padding bits MUST be rejected
        corrupted = bytearray(p16.wire_bytes)
        corrupted[-1] |= 0x01
        with self.assertRaises(ValueError):
            W.decode_fixed_symbols(bytes(corrupted), arity=16, fixed_length=5)

        # Out-of-range symbol or wrong length MUST be rejected (prevents variable-length EOS smuggling)
        with self.assertRaises(ValueError):
            W.encode_fixed_symbols([16, 0, 0, 0, 0], arity=16, fixed_length=5)
        with self.assertRaises(ValueError):
            W.encode_fixed_symbols([1, 2, 3], arity=16, fixed_length=5)

    def test_typed_fact_dedup_sort_and_deterministic_record(self) -> None:
        # Different input order + duplicates MUST produce byte-identical wire packets!
        f1 = [
            ("witness_bucket", "HIGH_EDGE"),
            ("fault_class", "OVERFLOW_OR_CAP"),
            ("fault_class", "OVERFLOW_OR_CAP"),
            ("arg_domain", "ABOVE_CAP"),
        ]
        f2 = [
            ("arg_domain", "ABOVE_CAP"),
            ("fault_class", "OVERFLOW_OR_CAP"),
            ("witness_bucket", "HIGH_EDGE"),
        ]
        pkt1 = W.encode_typed_facts(f1, max_payload_bits=20)
        pkt2 = W.encode_typed_facts(f2, max_payload_bits=20)
        self.assertEqual(pkt1.wire_bytes, pkt2.wire_bytes)
        self.assertEqual(pkt1.framing_bits, 3)
        self.assertEqual(pkt1.payload_bits, 15)
        self.assertEqual(pkt1.total_wire_bits, 24)
        self.assertEqual(
            W.decode_typed_facts(pkt1.wire_bytes),
            [
                ("fault_class", "OVERFLOW_OR_CAP"),
                ("arg_domain", "ABOVE_CAP"),
                ("witness_bucket", "HIGH_EDGE"),
            ],
        )

        # Deterministic 10-bit complete record (zero omission channel)
        rec = W.encode_fixed_typed_record("OVERFLOW_OR_CAP", "ABOVE_CAP", "INVARIANT_BROKEN", "HIGH_EDGE")
        self.assertEqual(rec.payload_bits, 10)
        self.assertEqual(rec.total_wire_bits, 16)
        self.assertEqual(
            W.decode_fixed_typed_record(rec.wire_bytes),
            {
                "fault_class": "OVERFLOW_OR_CAP",
                "arg_domain": "ABOVE_CAP",
                "error_kind": "INVARIANT_BROKEN",
                "witness_bucket": "HIGH_EDGE",
            },
        )

    def test_dynamic_reassignment_breakeven_math(self) -> None:
        b0 = W.dynamic_reassignment_breakeven(def_payload_bits=42, ack_bits=6, gross_save_per_use_bits=18, dud_fraction=0.0)
        b25 = W.dynamic_reassignment_breakeven(def_payload_bits=42, ack_bits=6, gross_save_per_use_bits=18, dud_fraction=0.25)
        b50 = W.dynamic_reassignment_breakeven(def_payload_bits=42, ack_bits=6, gross_save_per_use_bits=18, dud_fraction=0.50)
        self.assertEqual(b0["min_integer_active_uses_for_net_win"], 3)
        self.assertEqual(b25["min_integer_active_uses_for_net_win"], 4)
        self.assertEqual(b50["min_integer_active_uses_for_net_win"], 6)


class TestIsolationExecutableVerifierAndChromaticBounds(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tasks = T.build_benchmark_tasks()

    def test_all_benchmark_tasks_executable_and_unique_canonical_patch(self) -> None:
        self.assertEqual(len(self.tasks), 18)
        families = {t.family for t in self.tasks}
        self.assertEqual(len(families), 6)
        splits = {t.split for t in self.tasks}
        self.assertEqual(splits, {"dev", "compositional_holdout", "family_holdout"})
        audit = V.verify_unique_canonical_targets(self.tasks)
        self.assertTrue(audit["all_unique_and_valid"], audit["failures"])

    def test_verifier_catches_wrong_syntax_timeout_mutation_and_refusal(self) -> None:
        t_merge = next(t for t in self.tasks if t.task_id == "dev_merge_01")
        # Wrong candidate patch rejected
        wrong_cand = next(c for c in t_merge.candidates if c.patch_id != t_merge.canonical_patch_id)
        self.assertFalse(V.verify_patch_executable(t_merge, wrong_cand.code)["passed"])
        # Mutating candidate patch caught even if return value were right
        mut_code = (
            "def merge_spans(spans):\n"
            "    spans.append((99, 99))\n"
            "    return [(1, 5)]\n"
        )
        self.assertFalse(V.verify_patch_executable(t_merge, mut_code)["passed"])
        # Syntax error caught
        self.assertFalse(V.verify_patch_executable(t_merge, "def merge_spans(:\n") ["passed"])
        # Infinite loop timeout caught
        inf_code = "def merge_spans(spans):\n    while True:\n        pass\n"
        res_to = V.verify_patch_executable(t_merge, inf_code, timeout_s=0.3)
        self.assertFalse(res_to["passed"])
        self.assertEqual(res_to["reason"], "verification_timeout")
        # Refusal / None caught
        self.assertFalse(V.verify_patch_executable(t_merge, None)["passed"])

    def test_participant_isolation_guards_catch_injected_leaks(self) -> None:
        t = self.tasks[0]
        pkt = W.encode_fixed_symbols([0, 0, 0, 0, 0], arity=16, fixed_length=5)
        sview = V.make_sender_view(t)
        rview = V.make_receiver_view(t, pkt)
        V.assert_sender_isolated(sview, t)
        V.assert_receiver_isolated(rview, t)

        # Injecting candidate code or prerequisites into A's view MUST fail closed
        leaked_a = dict(sview, prerequisites=list(t.prerequisites))
        with self.assertRaises(AssertionError):
            V.assert_sender_isolated(leaked_a, t)
        leaked_a2 = dict(sview, hint=t.candidates[0].code)
        with self.assertRaises(AssertionError):
            V.assert_sender_isolated(leaked_a2, t)

        # Injecting failing_trace into B's view MUST fail closed
        leaked_b = dict(rview, failing_trace=t.failing_trace)
        with self.assertRaises(AssertionError):
            V.assert_receiver_isolated(leaked_b, t)
        leaked_b2 = dict(rview, note=f"trace was: {t.failing_trace}")
        with self.assertRaises(AssertionError):
            V.assert_receiver_isolated(leaked_b2, t)

    def test_chromatic_number_exact_and_helly_counterexample(self) -> None:
        chi_info = V.compute_chromatic_number(self.tasks)
        # In our benchmark, each family has at most 3 trace-disambiguated patches sharing the same
        # B context -> chromatic number chi(G_f) == 3 -> ceil(log2 3) = 2 bits theoretical floor!
        self.assertEqual(chi_info["chromatic_number"], 3)
        self.assertEqual(chi_info["min_fixed_bits_ceil_log2_chi"], 2)

        # Explicit Helly-failure counterexample when MULTIPLE actions pass the verifier:
        valid_sets = {"x1": {"a12", "a13"}, "x2": {"a12", "a23"}, "x3": {"a13", "a23"}}
        pairwise_edges = [
            (u, v) for u in valid_sets for v in valid_sets if u < v and not (valid_sets[u] & valid_sets[v])
        ]
        self.assertEqual(pairwise_edges, [])  # chi(G) = 1 (no pairwise conflict)
        self.assertEqual(valid_sets["x1"] & valid_sets["x2"] & valid_sets["x3"], set())  # true min = 2 > chi(G)!

    def test_end_to_end_cpu_protocols_unaided_vs_typed_vs_symbols_vs_shuffle(self) -> None:
        # Build lookup maps from task facts (simulating deterministic extractor & oracle encoders)
        facts_by_trace = {t.failing_trace: t.true_facts for t in self.tasks}
        # Map canonical facts -> patch prereq tag behavior (semantic receiver using ONLY B's view + decoded facts)
        fact_to_patch_by_family = {
            (t.family, t.true_facts["fault_class"], t.true_facts["arg_domain"], t.true_facts["error_kind"], t.true_facts["witness_bucket"]): t.canonical_patch_id
            for t in self.tasks
        }
        # Map trace -> exact graph color in {0, 1, 2} for 20-bit fixed-symbol oracle
        color_by_trace = {t.failing_trace: int(t.canonical_patch_id[1:]) for t in self.tasks}

        # 1. B-unaided baseline (ignores message, picks unique prereq-matching patch or first legal patch)
        def sender_zero(_sv: dict) -> W.WirePacket:
            return W.encode_fixed_symbols([0, 0, 0, 0, 0], arity=16, fixed_length=5)

        def receiver_unaided(rv: dict) -> str | None:
            reqs = set(rv["prerequisites"])
            legal = [c["patch_id"] for c in rv["candidates"] if reqs.issubset(set(c["prereq_tags"]))]
            return legal[0] if len(legal) == 1 else None  # refuses when ambiguous!

        res_unaided = V.evaluate_protocol(self.tasks, sender_zero, receiver_unaided)
        self.assertEqual(res_unaided["by_mode"]["b_unaided_solvable"], {"passed": 2, "total": 2})
        self.assertEqual(res_unaided["by_mode"]["trace_disambiguated"], {"passed": 0, "total": 16})

        # 2. Deterministic typed-record baseline (10 payload bits -> 16 wire bits, zero omission channel)
        def sender_typed(sv: dict) -> W.WirePacket:
            f = facts_by_trace[sv["failing_trace"]]
            return W.encode_fixed_typed_record(f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"])

        def receiver_typed(rv: dict) -> str | None:
            reqs = set(rv["prerequisites"])
            legal = [c["patch_id"] for c in rv["candidates"] if reqs.issubset(set(c["prereq_tags"]))]
            if len(legal) == 1:
                return legal[0]
            rec = W.decode_fixed_typed_record(rv["wire_bytes"])
            return fact_to_patch_by_family.get(
                (rv["family"], rec["fault_class"], rec["arg_domain"], rec["error_kind"], rec["witness_bucket"])
            )

        res_typed = V.evaluate_protocol(self.tasks, sender_typed, receiver_typed)
        self.assertEqual(res_typed["passed"], 18)
        self.assertEqual(res_typed["mean_payload_bits"], 10.0)
        self.assertEqual(res_typed["mean_total_wire_bits"], 16.0)

        # 3. Fixed 20-bit hard-integer symbol channel (5x16 & 4x32 -> 24 wire bits)
        def sender_5x16(sv: dict) -> W.WirePacket:
            c = color_by_trace[sv["failing_trace"]]
            return W.encode_fixed_symbols([c, 0, 0, 0, 0], arity=16, fixed_length=5)

        def receiver_5x16(rv: dict) -> str | None:
            syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=16, fixed_length=5)
            return f"P{syms[0]}"

        res_sym = V.evaluate_protocol(self.tasks, sender_5x16, receiver_5x16)
        self.assertEqual(res_sym["passed"], 18)
        self.assertEqual(res_sym["mean_payload_bits"], 20.0)

        # 4. Within-family message-shuffle negative control MUST collapse on trace-disambiguated items!
        res_shuf = V.evaluate_protocol(self.tasks, sender_5x16, receiver_5x16, shuffle_within_family_seed=42)
        self.assertLess(res_shuf["by_mode"]["trace_disambiguated"]["passed"], 16)


class TestScaledBenchmarkAndEvalHarness(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.scaled_tasks = GB.build_scaled_benchmark()

    def test_scaled_benchmark_180_tasks_12_families_permuted_and_unique(self) -> None:
        self.assertEqual(len(self.scaled_tasks), 180)
        fams = {t.family for t in self.scaled_tasks}
        self.assertEqual(len(fams), 12)
        dev_fams = {t.family for t in self.scaled_tasks if t.split == "dev"}
        ho_fams = {t.family for t in self.scaled_tasks if t.split == "family_holdout"}
        self.assertEqual(len(dev_fams), 6)
        self.assertEqual(len(ho_fams), 6)
        self.assertEqual(dev_fams & ho_fams, set())
        # Verify per-instance candidate permutation actually varies canonical_patch_id across P0..P3
        canon_ids = {t.canonical_patch_id for t in self.scaled_tasks}
        self.assertEqual(canon_ids, {"P0", "P1", "P2", "P3"})
        # Verify distinct failing traces per instance
        self.assertEqual(len({t.failing_trace for t in self.scaled_tasks}), 180)
        # Verify every single task has a failing buggy_source and UNIQUE canonical passing patch
        audit = V.verify_unique_canonical_targets(self.scaled_tasks)
        self.assertTrue(audit["all_unique_and_valid"], audit["failures"])
        # Verify exact chromatic number chi(G_f) == 3 across all 12 families
        chi = V.compute_chromatic_number(self.scaled_tasks)
        self.assertEqual(chi["chromatic_number"], 3)
        self.assertEqual(chi["min_fixed_bits_ceil_log2_chi"], 2)

    def test_full_harness_blind_cpu_reference_and_paired_bootstrap(self) -> None:
        arms = H.build_cpu_reference_arms(self.scaled_tasks)
        report = H.run_benchmark_evaluation(self.scaled_tasks, arms, n_boot=400)
        by_name = {row["arm"]: row for row in report["summary_table"]}

        # 1. B-unaided solves b_unaided_solvable ONLY (12/12) and fails 100% of trace_disambiguated (0/168)
        self.assertEqual(report["arms"]["b_unaided"]["by_mode"]["b_unaided_solvable"], {"passed": 12, "total": 12, "pass_rate": 1.0})
        self.assertEqual(report["arms"]["b_unaided"]["by_mode"]["trace_disambiguated"], {"passed": 0, "total": 168, "pass_rate": 0.0})

        # 2. Blind deterministic 10-bit typed record (16 wire bits) generalizes across ALL 12 families!
        self.assertGreaterEqual(by_name["typed_record_10b"]["overall_pass_rate"], 0.95)
        self.assertGreaterEqual(by_name["typed_record_10b"]["family_holdout_pass_rate"], 0.95)
        self.assertEqual(by_name["typed_record_10b"]["mean_payload_bits"], 10.0)
        self.assertEqual(by_name["typed_record_10b"]["mean_total_wire_bits"], 16.0)

        # 3. Matched 20-payload / 24-wire-bit channels: 5x16 and 4x32 match identically!
        self.assertEqual(by_name["fixed_5x16_20b"]["mean_payload_bits"], 20.0)
        self.assertEqual(by_name["fixed_4x32_20b"]["mean_payload_bits"], 20.0)
        self.assertEqual(by_name["fixed_5x16_20b"]["mean_total_wire_bits"], 24.0)
        self.assertEqual(by_name["fixed_4x32_20b"]["mean_total_wire_bits"], 24.0)
        self.assertEqual(by_name["fixed_5x16_20b"]["overall_pass_rate"], by_name["fixed_4x32_20b"]["overall_pass_rate"])

        # 4. Dev-only memorizer collapses on unseen family_holdout while succeeding on dev!
        self.assertGreaterEqual(by_name["dev_memorizer_5x16_control"]["dev_pass_rate"], 0.95)
        self.assertLess(by_name["dev_memorizer_5x16_control"]["family_holdout_pass_rate"], 0.15)
        mem_ho = report["paired_bootstrap_vs_reference"]["dev_memorizer_5x16_control"]["family_holdout"]
        self.assertEqual(mem_ho["verdict"], "CANDIDATE_WORSE_THAN_REFERENCE")

        # 5. Within-family shuffle control collapses causally on trace_disambiguated items!
        self.assertLess(by_name["typed_record_10b_shuffled"]["trace_disambig_pass_rate"], 0.50)

        # 6. Error / refusal handling stays inside the denominator
        def broken_sender(_sv: dict) -> W.WirePacket:
            raise RuntimeError("simulated model timeout")

        bad_arm = H.ProtocolArm("broken_sender_arm", broken_sender, lambda _rv: "P0")
        bad_rep = H.run_benchmark_evaluation(self.scaled_tasks[:10], [bad_arm])
        self.assertEqual(bad_rep["arms"]["broken_sender_arm"]["overall"], {"passed": 0, "total": 10, "pass_rate": 0.0})
        self.assertEqual(bad_rep["arms"]["broken_sender_arm"]["failures_by_reason"]["sender_error"], 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
