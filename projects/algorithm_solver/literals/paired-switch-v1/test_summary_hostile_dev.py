"""CPU verification suite for BITS summary-hostile Step 1a/1b, norm cap, live summary, and Rung 2 updates."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

import torch

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from context_scarce import (
    evaluate_forced_first_call_cell,
    evaluate_step1_summary_hostile,
    render_helper_exposure,
    run_budgeted_forced_call_arm_for_family,
)
from dev_families import ALL_DEV_PROBLEMS, DEV_PROBLEMS, DEV_VAL_PROBLEMS, get_dev_split
from helpers import HELPER_SPECS
from predictor import (
    evaluate_rung2_vs_alternatives,
    extract_summary_hostility_features,
    predict_installation_vs_alternatives,
)
from summary_hostile_families import (
    SUMMARY_HOSTILE_DEV_PROBLEMS,
    SUMMARY_HOSTILE_HELPER_SPECS,
    verify_summary_hostile_suite,
)
# Restore global HELPER_SPECS after module import so co-discovered test suites
# (e.g., test_paired_switch.py) observe the untouched 6-helper base registry.
for _sh_name in SUMMARY_HOSTILE_HELPER_SPECS:
    HELPER_SPECS.pop(_sh_name, None)
from switch_engine import (
    ByteLevelTestTokenizer,
    PairedSwitchAdapter,
    adapt_arm_context_distill,
    adapt_arm_equal_budget,
    build_context_distillation_corpus,
    build_switch_adaptation_sequences,
    build_synthetic_transformer,
    generate_live_helper_summary,
)
from switch_point import build_switch_point
from verifier import HELPER_TOKEN_SYMBOL
from work_budget import ArmBudget, OutOfBudget


class SummaryHostileDevTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        HELPER_SPECS.update(SUMMARY_HOSTILE_HELPER_SPECS)

    @classmethod
    def tearDownClass(cls) -> None:
        for name in SUMMARY_HOSTILE_HELPER_SPECS:
            HELPER_SPECS.pop(name, None)

    def test_fresh_families_disjoint_and_verified_offline(self):
        spent_families = {p["family"] for p in ALL_DEV_PROBLEMS}
        spent_helpers = {p["helper_name"] for p in ALL_DEV_PROBLEMS}
        peer_families = {"seat_apportionment", "musical_triad_inversions", "square_tile_symmetries"}
        fresh_families = {p["family"] for p in SUMMARY_HOSTILE_DEV_PROBLEMS}
        fresh_helpers = {p["helper_name"] for p in SUMMARY_HOSTILE_DEV_PROBLEMS}

        self.assertEqual(fresh_families, {"ledger_settlement", "packet_router_acl", "grid_drone_dispatch"})
        self.assertFalse(fresh_families & spent_families)
        self.assertFalse(fresh_families & peer_families)
        self.assertFalse(fresh_helpers & spent_helpers)
        self.assertEqual(len(get_dev_split("summary_hostile_dev")), 12)
        self.assertEqual(len(get_dev_split("summary_hostile_dev_useful")), 9)

        receipt = verify_summary_hostile_suite(helper_token_id=259)
        self.assertTrue(receipt["all_verified"])
        self.assertEqual(receipt["helpers_verified"], 3)
        self.assertEqual(receipt["problems_verified"], 12)

    def test_summary_hostility_features_separate_rich_vs_compact_contracts(self):
        tok = ByteLevelTestTokenizer(helper_symbol=HELPER_TOKEN_SYMBOL, helper_token_id=259)
        encode = tok.encode

        for prob in SUMMARY_HOSTILE_DEV_PROBLEMS:
            if prob["utility_regime"] == "irrelevant_decoy":
                continue
            snap = build_switch_point(
                problem=prob, tokenizer_encode=encode, helper_token_id=259,
                remaining_attempt_cap=4, remaining_token_budget=1024, setup_budget_steps=16,
            )
            feats = extract_summary_hostility_features(snap, summary_token_budget=60)
            self.assertTrue(
                feats["is_summary_hostile_estimate"],
                f"Expected {prob['helper_name']} to be classified summary-hostile: {feats}",
            )
            self.assertGreaterEqual(feats["return_tuple_arity"], 5)
            self.assertGreaterEqual(feats["status_code_clauses"], 5)
            self.assertGreaterEqual(feats["bitmask_flag_clauses"], 4)

        # Spent short-return helpers should NOT be flagged summary-hostile.
        for prob in DEV_PROBLEMS[:6]:
            if prob["helper_name"] in ("apply_weighted_span", "advance_rle_block"):
                snap = build_switch_point(
                    problem=prob, tokenizer_encode=encode, helper_token_id=259,
                    remaining_attempt_cap=4, remaining_token_budget=1024, setup_budget_steps=16,
                )
                feats = extract_summary_hostility_features(snap, summary_token_budget=60)
                self.assertFalse(
                    feats["is_summary_hostile_estimate"],
                    f"Did not expect {prob['helper_name']} to be summary-hostile: {feats}",
                )

    def test_live_summary_and_hard_norm_cap_projection_tied_and_untied(self):
        tok = ByteLevelTestTokenizer(helper_symbol=HELPER_TOKEN_SYMBOL, helper_token_id=259)
        encode = tok.encode
        decode = tok.decode

        for tied in (True, False):
            with self.subTest(tie_word_embeddings=tied):
                model = build_synthetic_transformer(
                    vocab_size=tok.vocab_size,
                    hidden_size=32,
                    num_hidden_layers=2,
                    num_attention_heads=4,
                    tie_word_embeddings=tied,
                    seed=17,
                    device="cpu",
                )
                adapter = PairedSwitchAdapter(model, helper_token_id=259)
                try:
                    sum_rep = generate_live_helper_summary(
                        adapter, encode, decode, "reconcile_wire_entry", max_summary_tokens=20
                    )
                    self.assertTrue(sum_rep["summary_text"])
                    self.assertLessEqual(sum_rep["generated_tokens"], 20)
                    self.assertNotIn(HELPER_TOKEN_SYMBOL, sum_rep["summary_text"])
                    rendered = render_helper_exposure(
                        HELPER_SPECS["reconcile_wire_entry"],
                        "reconcile_wire_entry",
                        "generated_summary",
                        generated_summary_text=sum_rep["summary_text"],
                    )
                    self.assertIn("SUMMARY:", rendered)

                    # Budget checkpoint interrupts live summary generation cleanly.
                    now = 0
                    def _clk():
                        nonlocal now
                        now += 100
                        return now
                    tiny_budget = ArmBudget(50, synchronize=lambda: None, clock=_clk)
                    with self.assertRaises(OutOfBudget):
                        generate_live_helper_summary(
                            adapter, encode, decode, "reconcile_wire_entry",
                            max_summary_tokens=20, checkpoint=tiny_budget.checkpoint,
                        )

                    # Hard L2 norm projection + separate grad clip + cosine LR in context distillation.
                    corpus = build_context_distillation_corpus(
                        adapter, encode, decode, "reconcile_wire_entry",
                        generate_teacher_demos=False,
                        use_hand_authored_summary_in_teacher=False,
                        max_boundary_cases=3,
                    )
                    so = adapt_arm_context_distill(
                        adapter,
                        arm_name="score_only_alias",
                        distillation_corpus=corpus,
                        setup_budget_steps=10,
                        lr_out=0.05,
                        lr_in=0.10,
                        max_delta_in_norm=0.25,
                        separate_grad_clip=True,
                        use_cosine_lr=True,
                    )
                    si = adapt_arm_context_distill(
                        adapter,
                        arm_name="score_and_input_alias",
                        distillation_corpus=corpus,
                        setup_budget_steps=10,
                        lr_out=0.05,
                        lr_in=0.10,
                        max_delta_in_norm=0.25,
                        separate_grad_clip=True,
                        use_cosine_lr=True,
                    )
                    self.assertTrue(si["delta_in_cap_respected"])
                    self.assertLessEqual(si["delta_in_l2"], 0.2501)
                    self.assertGreaterEqual(si["delta_in_norm_capped_steps"], 1)
                    self.assertTrue(si["invariance"]["backbone_and_other_rows_exact"])
                    self.assertEqual(so["loss_position_counts"], si["loss_position_counts"])
                    self.assertLess(si["final_loss"], si["initial_loss"])
                    self.assertIsNotNone(si["post_kl_relative_drop"])
                    self.assertEqual(len(si["delta_in_norm_trace"]), 10)

                    # Equal-budget adaptation also respects max_delta_in_norm.
                    prob = SUMMARY_HOSTILE_DEV_PROBLEMS[0]
                    snap = build_switch_point(
                        problem=prob, tokenizer_encode=encode, helper_token_id=259,
                        remaining_attempt_cap=4, remaining_token_budget=1024, setup_budget_steps=8,
                    )
                    seqs = build_switch_adaptation_sequences(snap, encode)
                    eb = adapt_arm_equal_budget(
                        adapter,
                        arm_name="score_and_input_alias",
                        adaptation_examples=seqs,
                        setup_budget_steps=8,
                        lr=0.05,
                        lr_in=0.10,
                        max_delta_in_norm=0.20,
                        separate_grad_clip=True,
                    )
                    self.assertTrue(eb["delta_in_cap_respected"])
                    self.assertLessEqual(eb["delta_in_l2"], 0.2001)
                finally:
                    adapter.close()

    def test_step1a_forced_call_isolation_and_step1b_budget_denominator(self):
        tok = ByteLevelTestTokenizer(helper_symbol=HELPER_TOKEN_SYMBOL, helper_token_id=259)
        encode = tok.encode
        decode = tok.decode

        model = build_synthetic_transformer(
            vocab_size=tok.vocab_size,
            hidden_size=32,
            num_hidden_layers=2,
            num_attention_heads=4,
            tie_word_embeddings=True,
            seed=23,
            device="cpu",
        )
        adapter = PairedSwitchAdapter(model, helper_token_id=259)
        try:
            prob = SUMMARY_HOSTILE_DEV_PROBLEMS[0]
            snap = build_switch_point(
                problem=prob, tokenizer_encode=encode, helper_token_id=259,
                remaining_attempt_cap=4, remaining_token_budget=1024, setup_budget_steps=4,
            )
            prefill = adapter.prefill_prefix(snap["prefix_token_ids"])
            corpus = build_context_distillation_corpus(
                adapter, encode, decode, prob["helper_name"],
                generate_teacher_demos=False,
                use_hand_authored_summary_in_teacher=False,
                max_boundary_cases=2,
            )
            so = adapt_arm_context_distill(
                adapter,
                arm_name="score_only_alias",
                distillation_corpus=corpus,
                setup_budget_steps=4,
                lr_out=0.02,
                lr_in=0.05,
                max_delta_in_norm=0.30,
                separate_grad_clip=True,
                use_cosine_lr=True,
            )
            si = adapt_arm_context_distill(
                adapter,
                arm_name="score_and_input_alias",
                distillation_corpus=corpus,
                setup_budget_steps=4,
                lr_out=0.02,
                lr_in=0.05,
                max_delta_in_norm=0.30,
                separate_grad_clip=True,
                use_cosine_lr=True,
            )
            cell = evaluate_forced_first_call_cell(
                adapter,
                problem=prob,
                snapshot=snap,
                prefill=prefill,
                tokenizer_encode=encode,
                tokenizer_decode=decode,
                exposure_mode="compact_signature",
                ordinary_exposure_mode="generated_summary",
                generated_summary_text="Returns 6-tuple (status, ledger, net, reserve, fee, flags).",
                shared_delta_out=si["delta_out"],
                adapted_delta_in=si["delta_in"],
                independent_score_only_delta_out=so["delta_out"],
                eos_ids={0},
                max_new_tokens=16,
                verifier_timeout=1.0,
                include_ordinary_control=True,
            )
            self.assertEqual(cell["pre_call_max_abs_diff"], 0.0)
            self.assertTrue(cell["pre_call_isolation_exact"])
            self.assertIn("ordinary_named_fn", cell)
            self.assertIn("copied_out_input_disabled", cell)
            self.assertIn("score_only_independent", cell)
            self.assertEqual(
                cell["copied_out_input_disabled"]["delta_out_sha256"],
                cell["score_and_input"]["delta_out_sha256"],
            )

            # Step 1b tight budget exhaustion keeps all family problems in denominator.
            fam_probs = [p for p in SUMMARY_HOSTILE_DEV_PROBLEMS if p["family"] == "ledger_settlement" and p["utility_regime"] != "irrelevant_decoy"]
            snaps = {
                p["problem_id"]: build_switch_point(
                    problem=p, tokenizer_encode=encode, helper_token_id=259,
                    remaining_attempt_cap=3, remaining_token_budget=1024, setup_budget_steps=4,
                )
                for p in fam_probs
            }
            prefs = {pid: adapter.prefill_prefix(s["prefix_token_ids"]) for pid, s in snaps.items()}

            res_tight = run_budgeted_forced_call_arm_for_family(
                adapter,
                arm_name="score_and_input_alias",
                family="ledger_settlement",
                helper_name="reconcile_wire_entry",
                family_problems=fam_probs,
                snapshots_by_pid=snaps,
                prefills_by_pid=prefs,
                tokenizer_encode=encode,
                tokenizer_decode=decode,
                eos_ids={0},
                family_budget_seconds=0.001,
                shared_setup_ns=0,
                synchronize=lambda: None,
                distillation_corpus=corpus,
                corpus_setup_ns=2_000_000,  # exceeds 1ms budget immediately!
                setup_steps=4,
                max_new_tokens=16,
            )
            self.assertTrue(res_tight["budget_exhausted_in_setup"])
            self.assertEqual(res_tight["total_problems"], 3)
            self.assertEqual(res_tight["solved_count"], 0)
            self.assertTrue(all(r["status"] == "budget_timeout" for r in res_tight["records"]))

            # Ordinary arm does NOT get billed distillation corpus_setup_ns.
            res_ord = run_budgeted_forced_call_arm_for_family(
                adapter,
                arm_name="ordinary_named_fn",
                family="ledger_settlement",
                helper_name="reconcile_wire_entry",
                family_problems=fam_probs,
                snapshots_by_pid=snaps,
                prefills_by_pid=prefs,
                tokenizer_encode=encode,
                tokenizer_decode=decode,
                eos_ids={0},
                family_budget_seconds=10.0,
                shared_setup_ns=0,
                synchronize=lambda: None,
                distillation_corpus=corpus,
                corpus_setup_ns=99_000_000_000,
                max_summary_tokens=10,
                max_new_tokens=12,
                max_attempts_per_problem=1,
            )
            self.assertEqual(res_ord["corpus_setup_seconds_billed"], 0.0)
            self.assertFalse(res_ord["budget_exhausted_in_setup"])
            self.assertTrue(res_ord["generated_summary_text"])

            # Step 1b copied_out_input_disabled arm shares exact delta_out, bills joint fit time,
            # and maintains bit-exact pre-call isolation against score_and_input_alias.
            res_si = run_budgeted_forced_call_arm_for_family(
                adapter,
                arm_name="score_and_input_alias",
                family="ledger_settlement",
                helper_name="reconcile_wire_entry",
                family_problems=fam_probs[:1],
                snapshots_by_pid=snaps,
                prefills_by_pid=prefs,
                tokenizer_encode=encode,
                tokenizer_decode=decode,
                eos_ids={0},
                family_budget_seconds=10.0,
                shared_setup_ns=1_000_000,
                resident_model_setup_ns=2_000_000,
                synchronize=lambda: None,
                distillation_corpus=corpus,
                corpus_setup_ns=3_000_000,
                return_internal_tensors=True,
                setup_steps=2,
                max_new_tokens=8,
                max_attempts_per_problem=1,
            )
            si_dout = res_si.pop("_delta_out")
            si_pre = res_si.pop("_pre_call_logits_attempt0")
            res_copied = run_budgeted_forced_call_arm_for_family(
                adapter,
                arm_name="copied_out_input_disabled",
                family="ledger_settlement",
                helper_name="reconcile_wire_entry",
                family_problems=fam_probs[:1],
                snapshots_by_pid=snaps,
                prefills_by_pid=prefs,
                tokenizer_encode=encode,
                tokenizer_decode=decode,
                eos_ids={0},
                family_budget_seconds=10.0,
                shared_setup_ns=1_000_000,
                resident_model_setup_ns=2_000_000,
                synchronize=lambda: None,
                distillation_corpus=corpus,
                corpus_setup_ns=3_000_000,
                precomputed_delta_out=si_dout,
                copied_fit_setup_ns=res_si["fit_setup_ns"],
                reference_pre_call_logits=si_pre,
                setup_steps=2,
                max_new_tokens=8,
                max_attempts_per_problem=1,
            )
            self.assertEqual(res_copied["delta_out_sha256"], res_si["delta_out_sha256"])
            self.assertTrue(res_copied["pre_call_isolation_exact"])
            self.assertEqual(res_copied["pre_call_isolation_max_abs_diff"], 0.0)
            self.assertGreater(res_copied["copied_fit_setup_seconds_billed"], 0.0)
            self.assertEqual(
                res_copied["resident_model_setup_seconds_billed"],
                res_si["resident_model_setup_seconds_billed"],
            )
        finally:
            adapter.close()

    def test_step1_evaluator_verdict_boundaries(self):
        def _cell(pid, fam, so_p, si_p, ord_p):
            return {
                "problem_id": pid,
                "family": fam,
                "utility_regime": "useful_once",
                "exposure_mode": "compact_signature",
                "pre_call_isolation_exact": True,
                "pre_call_max_abs_diff": 0.0,
                "score_only": {"continuation_passed": so_p, "decision_choice_correct": so_p},
                "score_and_input": {"continuation_passed": si_p, "decision_choice_correct": si_p},
                "ordinary_named_fn": {"continuation_passed": ord_p, "decision_choice_correct": ord_p},
            }

        distill = {
            "h1": {"score_and_input": {"delta_in_cap_respected": True, "post_kl_relative_drop": 0.5}},
            "h2": {"score_and_input": {"delta_in_cap_respected": True, "post_kl_relative_drop": 0.5}},
        }
        sums = {"h1": {"summary_tokens": 55, "full_manual_tokens": 350, "compression_ratio": 0.16, "wall_seconds": 2.0}}

        # Case 1: Zero joint-only solves -> PARK_ON_DEV_STEP1A_NO_CAUSAL_WIN
        c_zero = [_cell("p1", "f1", False, False, True), _cell("p2", "f2", True, True, True)]
        ev1 = evaluate_step1_summary_hostile(step1a_cells=c_zero, step1b_family_runs=[], distillation_reports=distill, summary_reports=sums)
        self.assertEqual(ev1["verdict"], "PARK_ON_DEV_STEP1A_NO_CAUSAL_WIN")
        self.assertFalse(ev1["proceed_to_rung2"])

        # Case 2: Beats score_only in 2 families, but loses to ordinary+summary -> PARK_ON_DEV_STEP1A_SUMMARY_BEATS_JOINT
        c_sum_wins = [
            _cell("p1", "f1", False, True, True),
            _cell("p2", "f1", False, False, True),
            _cell("p3", "f2", False, True, True),
        ]
        ev2 = evaluate_step1_summary_hostile(step1a_cells=c_sum_wins, step1b_family_runs=[], distillation_reports=distill, summary_reports=sums)
        self.assertEqual(ev2["verdict"], "PARK_ON_DEV_STEP1A_SUMMARY_BEATS_JOINT")

        # Case 3: Passes 1a, loses 1b budget -> PARK_ON_DEV_STEP1B_BUDGET_LOSS
        c_win = [_cell("p1", "f1", False, True, False), _cell("p2", "f2", False, True, False)]
        runs_1b_lose = [
            {"family": "f1", "arm": "score_only_alias", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 40.0, "phase_seconds": {"setup": 20.0}},
            {"family": "f1", "arm": "score_and_input_alias", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 60.0, "phase_seconds": {"setup": 45.0}},
            {"family": "f1", "arm": "ordinary_named_fn", "solved_count": 1, "total_problems": 1, "elapsed_seconds": 30.0, "phase_seconds": {"setup": 3.0}},
            {"family": "f2", "arm": "score_only_alias", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 40.0, "phase_seconds": {"setup": 20.0}},
            {"family": "f2", "arm": "score_and_input_alias", "solved_count": 1, "total_problems": 1, "elapsed_seconds": 55.0, "phase_seconds": {"setup": 40.0}},
            {"family": "f2", "arm": "ordinary_named_fn", "solved_count": 1, "total_problems": 1, "elapsed_seconds": 30.0, "phase_seconds": {"setup": 3.0}},
        ]
        ev3 = evaluate_step1_summary_hostile(step1a_cells=c_win, step1b_family_runs=runs_1b_lose, distillation_reports=distill, summary_reports=sums)
        self.assertEqual(ev3["verdict"], "PARK_ON_DEV_STEP1B_BUDGET_LOSS")

        # Case 4: Passes BOTH 1a and 1b across 2 families (including beating copied_out_input_disabled) -> PROCEED_TO_RUNG2_PREDICTOR_ONLY
        runs_1b_win = [
            {"family": "f1", "arm": "score_only_alias", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 40.0, "phase_seconds": {"setup": 20.0}},
            {"family": "f1", "arm": "score_and_input_alias", "solved_count": 1, "total_problems": 1, "elapsed_seconds": 55.0, "phase_seconds": {"setup": 35.0}, "delta_out_sha256": "abc"},
            {"family": "f1", "arm": "copied_out_input_disabled", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 55.0, "phase_seconds": {"setup": 35.0}, "delta_out_sha256": "abc", "pre_call_isolation_exact": True},
            {"family": "f1", "arm": "ordinary_named_fn", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 30.0, "phase_seconds": {"setup": 3.0}},
            {"family": "f2", "arm": "score_only_alias", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 40.0, "phase_seconds": {"setup": 20.0}},
            {"family": "f2", "arm": "score_and_input_alias", "solved_count": 1, "total_problems": 1, "elapsed_seconds": 55.0, "phase_seconds": {"setup": 35.0}, "delta_out_sha256": "def"},
            {"family": "f2", "arm": "copied_out_input_disabled", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 55.0, "phase_seconds": {"setup": 35.0}, "delta_out_sha256": "def", "pre_call_isolation_exact": True},
            {"family": "f2", "arm": "ordinary_named_fn", "solved_count": 0, "total_problems": 1, "elapsed_seconds": 30.0, "phase_seconds": {"setup": 3.0}},
        ]
        ev4 = evaluate_step1_summary_hostile(step1a_cells=c_win, step1b_family_runs=runs_1b_win, distillation_reports=distill, summary_reports=sums)
        self.assertEqual(ev4["verdict"], "PROCEED_TO_RUNG2_PREDICTOR_ONLY")
        self.assertTrue(ev4["proceed_to_rung2"])
        self.assertFalse(ev4["eligible_for_rung3"])
        self.assertEqual(ev4["holdout_status"], "SEALED")

        # Case 5: Ties copied_out_input_disabled in Step 1b -> PARK_ON_DEV_STEP1B_BUDGET_LOSS
        runs_1b_tie_copied = [dict(r) for r in runs_1b_win]
        runs_1b_tie_copied[2]["solved_count"] = 1
        runs_1b_tie_copied[6]["solved_count"] = 1
        ev5 = evaluate_step1_summary_hostile(step1a_cells=c_win, step1b_family_runs=runs_1b_tie_copied, distillation_reports=distill, summary_reports=sums)
        self.assertEqual(ev5["verdict"], "PARK_ON_DEV_STEP1B_BUDGET_LOSS")

    def test_separate_summary_hostile_contract_is_pinned_and_matches_files(self):
        import hashlib
        import json

        contract_path = HERE / "summary_hostile_contract.json"
        self.assertTrue(contract_path.exists(), "Missing summary_hostile_contract.json")
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        self.assertEqual(contract["experiment_id"], "paired-switch-summary-hostile-v1")
        self.assertEqual(contract["holdout_status"], "SEALED")
        self.assertEqual(contract["rung4_status"], "LOCKED_PENDING_RUNG3_WIN")
        self.assertEqual(
            set(contract["fresh_families"]),
            {"ledger_settlement", "packet_router_acl", "grid_drone_dispatch"},
        )
        self.assertEqual(
            set(contract["arms"]),
            {
                "ordinary_named_fn",
                "score_only_alias",
                "score_and_input_alias",
                "copied_out_input_disabled",
            },
        )
        self.assertEqual(contract["equal_total_time_budget"]["family_budget_seconds"], 240.0)
        # Shared engine files (`context_scarce.py`, `switch_engine.py`, `switch_point.py`, `helpers.py`)
        # preserve concurrent `main` (`cdfb45294`) additions after rebase; verify the immutable
        # summary-hostile protocol, families, frozen base protocol, and runner hashes remain exact.
        immutable_files = (
            "SUMMARY_HOSTILE_PROTOCOL.md",
            "summary_hostile_families.py",
            "dev_families.py",
            "predictor.py",
            "run_experiment.py",
            "verifier.py",
            "work_budget.py",
            "PROTOCOL.md",
            "rung3_contract.json",
        )
        for rel_name in immutable_files:
            expected_sha = contract["pinned_file_sha256"][rel_name]
            actual_sha = hashlib.sha256((HERE / rel_name).read_bytes()).hexdigest()
            self.assertEqual(actual_sha, expected_sha, f"SHA-256 mismatch for {rel_name}")

    def test_rung2_alternative_aware_predictor_and_overlap_guard(self):
        tok = ByteLevelTestTokenizer(helper_symbol=HELPER_TOKEN_SYMBOL, helper_token_id=259)
        encode = tok.encode

        items = []
        # Summary-hostile useful problems (positive realized utility) + decoys (negative utility)
        for prob in SUMMARY_HOSTILE_DEV_PROBLEMS:
            snap = build_switch_point(
                problem=prob, tokenizer_encode=encode, helper_token_id=259,
                remaining_attempt_cap=8, remaining_token_budget=2048, setup_budget_steps=16,
            )
            is_decoy = prob["utility_regime"] == "irrelevant_decoy"
            pred = predict_installation_vs_alternatives(snap)
            if is_decoy:
                self.assertEqual(pred.decision, "SKIP", f"Decoy {prob['problem_id']} should predict SKIP")
            items.append({"snapshot": snap, "realized_net_utility": -0.5 if is_decoy else 0.8})

        # Add summary-friendly negative controls from DEV_VAL_PROBLEMS (helper useful, but cheap summary suffices -> negative utility)
        for prob in DEV_VAL_PROBLEMS:
            if prob["helper_name"] == "shift_business_day" and prob["utility_regime"] != "irrelevant_decoy":
                snap = build_switch_point(
                    problem=prob, tokenizer_encode=encode, helper_token_id=259,
                    remaining_attempt_cap=8, remaining_token_budget=2048, setup_budget_steps=16,
                )
                pred = predict_installation_vs_alternatives(snap)
                self.assertEqual(pred.decision, "SKIP", f"Summary-friendly {prob['problem_id']} should predict SKIP")
                items.append({"snapshot": snap, "realized_net_utility": -0.4})

        # Rejects overlap with train families fail-closed.
        with self.assertRaises(ValueError):
            evaluate_rung2_vs_alternatives(items, train_families={"ledger_settlement"})

        ev = evaluate_rung2_vs_alternatives(items, train_families={"run_codec", "interval_algebra", "protocol_fsm"})
        self.assertTrue(ev["earned"], f"Expected Rung 2 alternative-aware predictor to pass: {ev}")
        self.assertTrue(all(ev["beats_baselines"].values()))
        self.assertTrue(ev["win_and_loss_recall_ok"])


if __name__ == "__main__":
    unittest.main()
