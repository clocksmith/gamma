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

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import audit_shuffle as AS  # noqa: E402
import dynamic_episode as DE  # noqa: E402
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

    def test_silence_and_dynamic_def_ack_codecs(self) -> None:
        sil = W.encode_silence()
        self.assertEqual((sil.payload_bits, sil.framing_bits, sil.padding_bits, sil.total_wire_bits), (0, 0, 0, 0))
        self.assertEqual(sil.wire_bytes, b"")
        self.assertIsNone(W.decode_silence(sil.wire_bytes))
        with self.assertRaises(ValueError):
            W.decode_silence(b"\x00")

        dp = W.encode_slot_def(epoch=19, slot_id=7, target_code_10b=613, def_payload_bits=42)
        self.assertEqual(dp.payload_bits + dp.framing_bits, 42)
        self.assertEqual(dp.total_wire_bits, 48)
        self.assertEqual(W.decode_slot_def(dp.wire_bytes), {"epoch_mod_16": 3, "slot_id": 7, "target_code_10b": 613})
        bad_dp = bytearray(dp.wire_bytes)
        bad_dp[-1] ^= 0x01
        with self.assertRaises(ValueError):
            W.decode_slot_def(bytes(bad_dp))

        ap = W.encode_slot_ack(19)
        self.assertEqual(ap.payload_bits + ap.framing_bits, 6)
        self.assertEqual(ap.total_wire_bits, 8)
        self.assertEqual(W.decode_slot_ack(ap.wire_bytes), {"epoch_mod_16": 3})
        with self.assertRaises(ValueError):
            W.decode_slot_ack(bytes([ap.wire_bytes[0] | 0x01]))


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

        # 1. Silence / B-unaided solves b_unaided_solvable ONLY (12/12), fails 100% of trace_disambiguated (0/168),
        #    and transmits TRUE 0.0 payload / 0.0 wire bits!
        self.assertEqual(report["arms"]["b_unaided_silence"]["by_mode"]["b_unaided_solvable"], {"passed": 12, "total": 12, "pass_rate": 1.0})
        self.assertEqual(report["arms"]["b_unaided_silence"]["by_mode"]["trace_disambiguated"], {"passed": 0, "total": 168, "pass_rate": 0.0})
        self.assertEqual(by_name["b_unaided_silence"]["mean_payload_bits"], 0.0)
        self.assertEqual(by_name["b_unaided_silence"]["mean_total_wire_bits"], 0.0)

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

        # 5. Matched context-and-shape shuffle controls:
        #    (a) index derangement collapses causally while reporting same-payload collisions;
        #    (b) payload-changed shuffle enforces src_wire_bytes != dst_wire_bytes on all 168 non-singletons!
        self.assertLess(by_name["typed_record_10b_shuffled_index"]["trace_disambig_pass_rate"], 0.50)
        shuf_idx_audit = report["arms"]["typed_record_10b_shuffled_index"]["shuffle_audit"]
        self.assertEqual(shuf_idx_audit["context_mismatches"], 0)
        self.assertEqual(shuf_idx_audit["shape_mismatches"], 0)
        self.assertEqual(shuf_idx_audit["items_shuffled"], 168)
        self.assertEqual(shuf_idx_audit["items_singleton_unshuffled"], 12)

        self.assertLess(by_name["typed_record_10b_shuffled_payload"]["trace_disambig_pass_rate"], 0.05)
        shuf_pay_audit = report["arms"]["typed_record_10b_shuffled_payload"]["shuffle_audit"]
        self.assertEqual(shuf_pay_audit["context_mismatches"], 0)
        self.assertEqual(shuf_pay_audit["shape_mismatches"], 0)
        self.assertEqual(shuf_pay_audit["items_payload_changed"], 168)
        self.assertEqual(shuf_pay_audit["items_payload_unchanged_in_shuffled"], 0)
        self.assertEqual(shuf_pay_audit["items_singleton_unshuffled"], 12)

        # 6. Error / refusal handling stays inside the denominator
        def broken_sender(_sv: dict) -> W.WirePacket:
            raise RuntimeError("simulated model timeout")

        bad_arm = H.ProtocolArm("broken_sender_arm", broken_sender, lambda _rv: "P0")
        bad_rep = H.run_benchmark_evaluation(self.scaled_tasks[:10], [bad_arm])
        self.assertEqual(bad_rep["arms"]["broken_sender_arm"]["overall"], {"passed": 0, "total": 10, "pass_rate": 0.0})
        self.assertEqual(bad_rep["arms"]["broken_sender_arm"]["failures_by_reason"]["sender_error"], 10)

    def test_matched_shuffle_preserves_variable_message_shapes_and_contexts(self) -> None:
        # Mix variable-length concise text packets across the same family to prove shuffle never mixes lengths!
        fam_tasks = [t for t in self.scaled_tasks if t.family == "retry_backoff"]
        pkts = [
            W.encode_concise_text("ab" if i % 2 == 0 else "abcde")
            for i in range(len(fam_tasks))
        ]
        shuf, src_idxs, stats = V.shuffle_packets_matched_context_shape(fam_tasks, pkts, seed=123)
        self.assertEqual(stats["context_mismatches"], 0)
        self.assertEqual(stats["shape_mismatches"], 0)
        for dst, src in enumerate(src_idxs):
            self.assertEqual(len(shuf[dst].wire_bytes), len(pkts[dst].wire_bytes))
            self.assertEqual(V.receiver_context_key(fam_tasks[dst]), V.receiver_context_key(fam_tasks[src]))
        # Every non-singleton stratum MUST be strictly deranged
        self.assertGreaterEqual(stats["items_shuffled"], 12)

    def test_exp3_forked_dynamic_reassignment_breakeven_and_activation_boundary(self) -> None:
        # Use strictly held-out family tasks (`retry_backoff` bug 0 has 5 unseen tasks sharing one fault code)
        holdout_stream = [t for t in self.scaled_tasks if t.task_id.startswith("holdout_retry_cap_")]
        self.assertEqual(len(holdout_stream), 5)
        ckpt = DE.make_blind_cpu_base_checkpoint(initial_slot_table={})

        # 1. Activation boundary violation MUST fail closed
        viol = DE.run_forked_dynamic_experiment(holdout_stream[:2], ckpt, simulate_unacked_violation_at=1)
        self.assertEqual(viol["dynamic_reassignment"]["activation_violations"], 1)
        self.assertLess(viol["dynamic_reassignment"]["pass_rate"], viol["fixed_meanings"]["pass_rate"])

        # 2. Below break-even (3 tasks -> 1 full + 1 DEF/ACK (56 wire bits) + 2 slot refs saving 32 wire bits -> net -24!)
        short_res = DE.run_forked_dynamic_experiment(holdout_stream[:3], ckpt, reassign_after_seen_count=1)
        self.assertEqual(short_res["fixed_meanings"]["pass_rate"], 1.0)
        self.assertEqual(short_res["dynamic_reassignment"]["pass_rate"], 1.0)
        self.assertEqual(short_res["dynamic_reassignment"]["bits"]["total_teaching_wire_bits"], 56)
        self.assertLess(short_res["comparison"]["net_wire_bits_saved_by_dynamic"], 0)
        self.assertFalse(short_res["comparison"]["evolving_language_paid_off_wire"])

        # 3. Above break-even (5 tasks -> 4 active reuses saving 4*16=64 wire bits > 56 teaching wire bits -> net +8!)
        win_res = DE.run_forked_dynamic_experiment(holdout_stream, ckpt, reassign_after_seen_count=1)
        self.assertEqual(win_res["dynamic_reassignment"]["pass_rate"], 1.0)
        self.assertEqual(win_res["dynamic_reassignment"]["dud_definitions"], 0)
        self.assertEqual(win_res["comparison"]["net_wire_bits_saved_by_dynamic"], 8)
        self.assertTrue(win_res["comparison"]["evolving_language_paid_off_wire"])

        # 4. Same 5-task stream with 1 injected dud definition (50% duds) turns the win into a net loss!
        dud_res = DE.run_forked_dynamic_experiment(holdout_stream, ckpt, reassign_after_seen_count=1, dud_schedule_indices={0})
        self.assertEqual(dud_res["dynamic_reassignment"]["dud_definitions"], 1)
        self.assertEqual(dud_res["dynamic_reassignment"]["dud_fraction"], 0.5)
        self.assertLess(dud_res["comparison"]["net_wire_bits_saved_by_dynamic"], 0)
        self.assertFalse(dud_res["comparison"]["evolving_language_paid_off_wire"])

    def test_shuffle_forensic_audit_and_frozen_gpu_run1_spec(self) -> None:
        arms_by_name = {a.name: a for a in H.build_cpu_reference_arms(self.scaled_tasks)}
        raw_audit = AS.audit_arm_shuffle(self.scaled_tasks, arms_by_name["typed_record_10b"], seed=42, require_payload_change=False)
        self.assertEqual(raw_audit["total_passed"], 67)
        self.assertEqual(raw_audit["singleton_strata_summary"], {"total": 12, "passed": 12, "failed": 0})
        ns = raw_audit["non_singleton_shuffled_summary"]
        self.assertEqual(ns["total"], 168)
        self.assertEqual(ns["decoded_facts_unchanged"], 57)
        self.assertEqual(ns["unchanged_facts_passed"], 54)
        self.assertEqual(ns["decoded_facts_changed"], 111)
        self.assertEqual(ns["changed_facts_still_fit_receiving_true_facts"], 0)
        self.assertEqual(ns["changed_facts_receiver_picked_different_patch_passed"], 0)
        self.assertEqual(ns["changed_facts_receiver_picked_canonical_passed"], 1)

        # Verify frozen GPU Run 1 spec locks exact wire budgets, untouched holdout, and Exp 3 OFF
        spec = json.loads((HERE / "gpu_run1_spec.json").read_text(encoding="utf-8"))
        manifest = json.loads((HERE / "benchmark_manifest.json").read_text(encoding="utf-8"))
        self.assertFalse(spec["gpu_reserved"])
        self.assertFalse(spec["dynamic_reassignment_enabled"])
        self.assertEqual(spec["benchmark"]["tasks_sha256"], manifest["tasks_sha256"])
        spec_arms = {a["arm_id"]: a for a in spec["arms"]}
        self.assertEqual(spec_arms["silence_0b"]["total_wire_bits"], 0)
        self.assertEqual((spec_arms["learned_5x16_20b"]["payload_bits"], spec_arms["learned_5x16_20b"]["total_wire_bits"]), (20, 24))
        self.assertEqual((spec_arms["learned_4x32_20b"]["payload_bits"], spec_arms["learned_4x32_20b"]["total_wire_bits"]), (20, 24))
        self.assertEqual(spec_arms["typed_record_10b"]["total_wire_bits"], 16)
        self.assertEqual(spec_arms["typed_fact_set_20b"]["max_total_wire_bits"], 24)
        self.assertTrue(spec["mandatory_controls"]["matched_context_shape_payload_changed_shuffle"])
        self.assertTrue(spec["mandatory_controls"]["report_singleton_strata_separately"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
