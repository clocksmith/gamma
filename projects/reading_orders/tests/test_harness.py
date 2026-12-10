"""Comprehensive offline unit and end-to-end tests for the Reading Orders harness."""

from __future__ import annotations

import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

try:
    from projects.reading_orders.harness.agy_adapter import (
        AgyAdapter,
        parse_agy_stream_json,
    )
    HAVE_AGY_ADAPTER = True
except ImportError:  # agy_adapter.py was never committed
    HAVE_AGY_ADAPTER = False
from projects.reading_orders.harness import dry_run_budget as dry_run_module
from projects.reading_orders.harness import runner as runner_module
from projects.reading_orders.harness.pricing import DEFAULT_CANDIDATE_MODELS, rates_for
from projects.reading_orders.harness.dry_run_budget import (
    compute_analytical_r6_load,
    run_dry_run_budget,
)
from projects.reading_orders.harness.isolation_test import (
    IsolationViolationError,
    SandboxedReaderWorkspace,
    run_isolation_test,
)
from projects.reading_orders.harness.ledger import (
    OUTCOME_NO_CHANGE,
    OUTCOME_REVISED,
    Ledger,
)
from projects.reading_orders.harness.passages import (
    format_passages,
    split_passages,
)
from projects.reading_orders.harness.patterns import (
    RewindEvent,
    RewindSchedule,
    rewind_allowance,
)
from projects.reading_orders.harness.runner import (
    FreezeManifest,
    FreezeMismatchError,
    MockModelAdapter,
    PricingRates,
    ReadingOrderRunner,
    RunBudget,
    SpendCapExceededError,
    compute_file_sha256,
    read_receipts_jsonl,
)
from projects.reading_orders.harness.scorer import (
    TYPE_LOOKALIKE,
    TYPE_REAL_QUALIFIER,
    TYPE_REASON_FAILS,
    compare_arms_paired,
    score_revisions,
    score_run,
    summarize_arm,
)

PROJECT_DIR = Path(__file__).resolve().parent.parent
DEV_CORPUS_DIR = PROJECT_DIR / "dev_corpus"


class TestPassages(unittest.TestCase):
    def test_prose_and_contract_splitting_deterministic(self) -> None:
        contract = (
            "Section 1. Scope. Base scope text.\n\n"
            "Section 2. Payment. Due in 30 days.\n"
            "Section 3. Override. Extended to 45 days."
        )
        p_first = split_passages(contract, kind="contracts")
        p_second = split_passages(contract, kind="contracts")
        self.assertEqual([p.span_id for p in p_first], ["P1", "P2", "P3"])
        self.assertEqual(p_first, p_second)
        for p in p_first:
            self.assertEqual(contract[p.start_char:p.end_char], p.text)
        tagged = format_passages(p_first)
        self.assertIn("[P1]", tagged)
        self.assertIn("[P3]", tagged)

    def test_code_splitting_preserves_top_level_defs(self) -> None:
        code = (
            '"""Module doc."""\n\n'
            "X = 1\n"
            "Y = 2\n\n"
            "def alpha():\n"
            "    a = 1\n\n"
            "    return a\n\n"
            "class Beta:\n"
            "    pass\n"
        )
        passages = split_passages(code, kind="code")
        self.assertEqual([p.span_id for p in passages], ["P1", "P2", "P3", "P4"])
        self.assertIn("def alpha():", passages[2].text)
        self.assertIn("return a", passages[2].text)
        self.assertIn("class Beta:", passages[3].text)

    def test_invalid_kind_raises(self) -> None:
        with self.assertRaises(ValueError):
            split_passages("hello", kind="unknown")


class TestLedger(unittest.TestCase):
    def test_claims_revisions_and_no_change_roundtrip(self) -> None:
        ledger = Ledger()
        ledger.upsert_claim("c1", "Uptime is 99.90%", ["P2"])
        ledger.record_revision(
            claim_id="c1",
            old_reading="Uptime is 99.90%",
            new_reading="Single-zone uptime is 99.50%",
            earlier_span="P2",
            later_span="P13",
            step=13,
            reason="Single-zone override",
        )
        ledger.record_no_change(
            claim_id="c1",
            current_reading="Uptime is 99.90%",
            earlier_span="P2",
            later_span="P12",
            step=12,
            reason="Sandbox lookalike does not apply to production",
        )

        self.assertEqual(len(ledger.revised_records()), 1)
        self.assertEqual(len(ledger.no_change_records()), 1)
        self.assertEqual(ledger.no_change_records()[0].outcome, OUTCOME_NO_CHANGE)
        self.assertEqual(ledger.revised_records()[0].outcome, OUTCOME_REVISED)

        restored = Ledger.from_dict(ledger.to_dict())
        self.assertEqual(restored.to_dict(), ledger.to_dict())


class TestPatternsAndRunner(unittest.TestCase):
    def setUp(self) -> None:
        self.text = "\n\n".join(
            f"Section {i}. Policy statement number {i} for unit testing."
            for i in range(1, 17)
        )
        self.passages = split_passages(self.text, kind="contracts")
        self.questions = [
            {"decision_id": "d1", "question": "Lookalike question?", "choices": ["keep", "change"]},
            {"decision_id": "d2", "question": "Qualifier question?", "choices": ["revised", "old"]},
        ]

    def test_r0_r1_r8_r7_execution_and_r7_replay_fidelity(self) -> None:
        adapter = MockModelAdapter(
            rewind_triggers={
                "P12": ["P2"],
                "P13": ["P2", "P5"],
                "P15": ["P4"],
            },
            revisions_on_rewind={
                ("P2", "P13"): {
                    "claim_id": "claim_P2",
                    "old_reading": "old",
                    "new_reading": "revised",
                    "outcome": OUTCOME_REVISED,
                    "reason": "real qualifier",
                },
                ("P2", "P12"): {
                    "claim_id": "claim_P2",
                    "old_reading": "keep",
                    "new_reading": "keep",
                    "outcome": OUTCOME_NO_CHANGE,
                    "reason": "lookalike",
                },
            },
            default_answers={
                "d1": {"reading": "keep", "cited_spans": ["P2", "P12"]},
                "d2": {"reading": "revised", "cited_spans": ["P2", "P13"]},
            },
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            receipt_file = Path(tmpdir) / "receipts.jsonl"
            runner = ReadingOrderRunner(
                adapter=adapter,
                budget=RunBudget(token_ceiling=50000, search_ceiling=0),
                receipt_path=receipt_file,
            )

            rec_r0 = runner.run_pattern("R0", "doc1", self.passages, self.questions)
            self.assertEqual(rec_r0["calls_made"], 1)
            self.assertFalse(rec_r0["cutoff_reached"])
            self.assertEqual(rec_r0["coverage"], 1.0)

            rec_r1 = runner.run_pattern("R1", "doc1", self.passages, self.questions)
            self.assertEqual(rec_r1["calls_made"], 3)  # read + self_check + answer
            self.assertFalse(rec_r1["cutoff_reached"])

            rec_r8 = runner.run_pattern("R8", "doc1", self.passages, self.questions)
            self.assertFalse(rec_r8["cutoff_reached"])
            self.assertEqual(len(rec_r8["rewinds"]), 3)
            self.assertEqual([r["step"] for r in rec_r8["rewinds"]], [12, 13, 15])
            self.assertEqual([r["span_count"] for r in rec_r8["rewinds"]], [1, 2, 1])
            self.assertLessEqual(
                sum(r["span_count"] for r in rec_r8["rewinds"]),
                rewind_allowance(len(self.passages)),
            )

            # Extract blind schedule from R8 for R7 (only step, current_span, span_count).
            r8_events = [
                RewindEvent(
                    step=r["step"],
                    current_span=r["current_span"],
                    target_spans=r["target_spans"],
                    span_count=r["span_count"],
                    reason=r["reason"],
                )
                for r in rec_r8["rewinds"]
            ]
            schedule = RewindSchedule.from_r8_events("doc1", 0, r8_events)

            rec_r7_a = runner.run_pattern(
                "R7", "doc1", self.passages, self.questions,
                r8_schedule=schedule, seed_r7=12345,
            )
            rec_r7_b = runner.run_pattern(
                "R7", "doc1", self.passages, self.questions,
                r8_schedule=schedule, seed_r7=12345,
            )
            rec_r7_other_seed = runner.run_pattern(
                "R7", "doc1", self.passages, self.questions,
                r8_schedule=schedule, seed_r7=99999,
            )

            # R7 replays R8's exact rewind count, step positions, and span lengths.
            self.assertEqual(len(rec_r7_a["rewinds"]), len(rec_r8["rewinds"]))
            self.assertEqual(
                [r["step"] for r in rec_r7_a["rewinds"]],
                [r["step"] for r in rec_r8["rewinds"]],
            )
            self.assertEqual(
                [r["span_count"] for r in rec_r7_a["rewinds"]],
                [r["span_count"] for r in rec_r8["rewinds"]],
            )
            # Every R7 drawn span must be strictly earlier than its step.
            for rw in rec_r7_a["rewinds"]:
                for sid in rw["target_spans"]:
                    self.assertLess(int(sid[1:]), rw["step"])
            # Same seed is deterministic; different seed changes drawn spans.
            self.assertEqual(rec_r7_a["rewinds"], rec_r7_b["rewinds"])
            self.assertNotEqual(
                [r["target_spans"] for r in rec_r7_a["rewinds"]],
                [r["target_spans"] for r in rec_r7_other_seed["rewinds"]],
            )

            # Verify JSONL receipts were written cleanly.
            receipts = read_receipts_jsonl(receipt_file)
            self.assertEqual(len(receipts), 6)

            # Verify R1/R7/R8 answer calls never loaded raw passages.
            answer_calls = [c for c in adapter.call_history if c.role == "answer"]
            self.assertTrue(len(answer_calls) >= 4)
            for call in answer_calls:
                self.assertEqual(call.passages_loaded, [])

    def test_r8_rewind_allowance_capped_to_r5(self) -> None:
        # Request 5 earlier spans at every step from P6 onward; total must not exceed n - 1 = 15.
        triggers = {f"P{i}": ["P1", "P2", "P3", "P4", "P5"] for i in range(6, 17)}
        adapter = MockModelAdapter(rewind_triggers=triggers)
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(token_ceiling=100000, search_ceiling=0),
        )
        rec = runner.run_pattern("R8", "doc1", self.passages, self.questions)
        total_reopened = sum(r["span_count"] for r in rec["rewinds"])
        self.assertEqual(total_reopened, rewind_allowance(len(self.passages)))

    def test_token_ceiling_cutoff_records_stop_passage_and_coverage(self) -> None:
        adapter = MockModelAdapter(tokens_per_call_overhead=80)
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(token_ceiling=450, search_ceiling=0),
        )
        rec = runner.run_pattern("R8", "doc1", self.passages, self.questions)
        self.assertTrue(rec["cutoff_reached"])
        self.assertEqual(rec["cutoff_reason"], "token_ceiling")
        self.assertIsNotNone(rec["stop_passage"])
        self.assertGreater(rec["passages_read"], 0)
        self.assertLess(rec["passages_read"], len(self.passages))
        self.assertGreater(rec["coverage"], 0.0)
        self.assertLess(rec["coverage"], 1.0)

    def test_search_ceiling_cutoff(self) -> None:
        adapter = MockModelAdapter(searches_per_read=2)
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(token_ceiling=50000, search_ceiling=3),
        )
        rec = runner.run_pattern("R8", "doc1", self.passages, self.questions)
        self.assertTrue(rec["cutoff_reached"])
        self.assertEqual(rec["cutoff_reason"], "search_ceiling")
        self.assertLess(rec["passages_read"], len(self.passages))

    def test_freeze_hash_verification_passes_and_refuses_mismatch(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            f1 = base / "doc.txt"
            f1.write_text("Frozen content v1", encoding="utf-8")

            manifest = FreezeManifest(
                freeze_id="test-freeze-1",
                protocol_version="2026-12-09",
                model_id="mock-offline-v1",
                token_ceiling=50000,
                search_ceiling=0,
                seed_r7=7,
                file_hashes={"doc.txt": compute_file_sha256(f1)},
            )
            runner = ReadingOrderRunner(
                adapter=MockModelAdapter(),
                budget=RunBudget(token_ceiling=50000, search_ceiling=0),
                freeze_manifest=manifest,
                base_dir=base,
            )
            rec = runner.run_pattern("R0", "doc1", self.passages, self.questions)
            self.assertEqual(rec["freeze_sha256"], manifest.manifest_sha256())

            # Mutate the frozen file: runner MUST refuse to start.
            f1.write_text("Tampered content v2", encoding="utf-8")
            with self.assertRaises(FreezeMismatchError):
                runner.run_pattern("R0", "doc1", self.passages, self.questions)

    def test_pre_call_spend_reservation_blocks_before_dispatch(self) -> None:
        """Regression test: single call whose worst-case reservation (~$0.009)
        exceeds $0.005 spend_cap_usd MUST raise SpendCapExceededError with
        zero calls dispatched and $0.00 spent.
        """
        neon_rates = rates_for("gemini-4-neon-medium")
        adapter = MockModelAdapter(
            model_id="gemini-4-neon-medium",
            model_revision="agy-1.1.27-pinned",
            max_output_tokens=300,
            max_thinking_tokens=300,  # 600 * $15/1M = $0.0090 reserved > $0.005 cap
        )
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(
                token_ceiling=49000,
                search_ceiling=0,
                max_retries_per_call=1,
                spend_cap_usd=0.005,
                pricing=neon_rates,
            ),
        )
        with self.assertRaises(SpendCapExceededError):
            runner.run_pattern("R0", "doc1", self.passages, self.questions)

        self.assertEqual(adapter.call_count, 0)
        self.assertEqual(runner.cumulative_spend.total_spend_usd, 0.0)
        self.assertEqual(runner.cumulative_spend.reserved_spend_usd, 0.0)

    def _assert_over_cap_dispatches_nothing(self, pattern: str) -> None:
        """An over-cap pilot pattern must refuse before any provider call."""
        adapter = MockModelAdapter(
            model_id="gemini-4-neon-medium",
            model_revision="agy-1.1.27-pinned",
            max_output_tokens=300,
            max_thinking_tokens=300,  # worst case per call ~= $0.0090 > $0.005 cap
            rewind_triggers={"P12": ["P2"]},
        )
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(
                token_ceiling=49000,
                search_ceiling=0,
                max_retries_per_call=1,
                spend_cap_usd=0.005,
                pricing=rates_for("gemini-4-neon-medium"),
            ),
        )
        with self.assertRaises(SpendCapExceededError):
            runner.run_pattern(pattern, "doc1", self.passages, self.questions)
        self.assertEqual(adapter.call_count, 0, f"{pattern} dispatched a provider call over the cap")
        self.assertEqual(runner.cumulative_spend.total_spend_usd, 0.0)
        self.assertEqual(runner.cumulative_spend.reserved_spend_usd, 0.0)

    def test_r1_over_cap_dispatches_zero_calls(self) -> None:
        self._assert_over_cap_dispatches_nothing("R1")

    def test_r8_over_cap_dispatches_zero_calls(self) -> None:
        self._assert_over_cap_dispatches_nothing("R8")

    def test_runner_and_dry_run_share_one_pricing_source(self) -> None:
        """The dry run prices and the runner guards from the same table."""
        self.assertIs(dry_run_module.DEFAULT_CANDIDATE_MODELS, DEFAULT_CANDIDATE_MODELS)
        self.assertIs(runner_module.PricingRates, type(rates_for("gemini-4-neon-medium")))
        for m in DEFAULT_CANDIDATE_MODELS:
            r = rates_for(m.model_id)
            self.assertEqual(
                (r.input_per_1m_usd, r.cache_read_per_1m_usd, r.output_per_1m_usd),
                (m.input_per_1m_usd, m.cache_read_per_1m_usd, m.output_per_1m_usd),
            )
        with self.assertRaises(KeyError):
            rates_for("unpriced-model")

    def test_retry_reservation_blocked_before_dispatch(self) -> None:
        """If a failed attempt leaves insufficient budget for the retry's
        worst-case reservation, the retry MUST NOT be dispatched.
        """
        neon_rates = rates_for("gemini-4-neon-medium")
        # Worst-case reservation for R0 on self.passages: ~350 input ($0.0009) + 200 out+think ($0.0030) = ~$0.0039.
        # Set spend_cap_usd = $0.0042 so attempt 1 reserves (~$0.0039 <= $0.0042) and fails,
        # billing ~$0.0009; remaining ~$0.0033 < retry reservation ~$0.0039 -> retry blocked!
        adapter = MockModelAdapter(
            model_id="gemini-4-neon-medium",
            model_revision="agy-1.1.27-pinned",
            max_output_tokens=100,
            max_thinking_tokens=100,
            fail_first_n_calls=1,
        )
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(
                token_ceiling=49000,
                search_ceiling=0,
                max_retries_per_call=1,
                spend_cap_usd=0.0042,
                pricing=neon_rates,
            ),
        )
        with self.assertRaises(SpendCapExceededError):
            runner.run_pattern("R0", "doc1", self.passages, self.questions)

        # Only attempt 1 ran; retry was blocked BEFORE dispatch.
        self.assertEqual(adapter.call_count, 1)
        self.assertGreater(runner.cumulative_spend.total_spend_usd, 0.0)
        self.assertLessEqual(runner.cumulative_spend.total_spend_usd, 0.0042)
        self.assertEqual(runner.cumulative_spend.reserved_spend_usd, 0.0)

    def test_spend_cap_usd_thinking_retries_and_model_revision(self) -> None:
        neon_rates = rates_for("gemini-4-neon-medium")
        # First test: retry succeeds and reconciles spend under a generous cap,
        # recording model_revision, retries_used, and thinking_tokens in receipt.
        adapter = MockModelAdapter(
            model_id="gemini-4-neon-medium",
            model_revision="agy-1.1.27-pinned",
            max_output_tokens=500,
            max_thinking_tokens=500,
            thinking_tokens_per_call=200,
            fail_first_n_calls=1,
        )
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(
                token_ceiling=49000,
                search_ceiling=0,
                max_retries_per_call=1,
                spend_cap_usd=1.00,
                pricing=neon_rates,
            ),
        )
        rec = runner.run_pattern("R0", "doc1", self.passages, self.questions)
        self.assertEqual(rec["model_id"], "gemini-4-neon-medium")
        self.assertEqual(rec["model_revision"], "agy-1.1.27-pinned")
        self.assertEqual(rec["budget"]["retries_used"], 1)
        self.assertEqual(rec["budget"]["tokens_thinking"], 200)
        self.assertEqual(runner.cumulative_spend.reserved_spend_usd, 0.0)
        self.assertGreater(rec["budget"]["run_spend_usd"], 0.0)


class TestScorer(unittest.TestCase):
    def test_accuracy_false_alarms_missed_corrections_and_paired_diff(self) -> None:
        key_items = [
            {
                "decision_id": "f1_q1",
                "file_id": "f1",
                "decision_type": TYPE_LOOKALIKE,
                "correct_reading": "keep",
                "superseded_reading": "change",
                "earlier_span": "P2",
                "later_span": "P12",
            },
            {
                "decision_id": "f1_q2",
                "file_id": "f1",
                "decision_type": TYPE_REAL_QUALIFIER,
                "correct_reading": "revised",
                "superseded_reading": "old",
                "earlier_span": "P3",
                "later_span": "P13",
            },
            {
                "decision_id": "f2_q1",
                "file_id": "f2",
                "decision_type": TYPE_LOOKALIKE,
                "correct_reading": "keep",
                "superseded_reading": "change",
                "earlier_span": "P2",
                "later_span": "P12",
            },
            {
                "decision_id": "f2_q2",
                "file_id": "f2",
                "decision_type": TYPE_REAL_QUALIFIER,
                "correct_reading": "revised",
                "superseded_reading": "old",
                "earlier_span": "P4",
                "later_span": "P14",
            },
        ]

        r8_f1 = {
            "run_id": "R8__f1__rep0",
            "pattern": "R8",
            "file_id": "f1",
            "repeat_index": 0,
            "answers": {
                "f1_q1": {"reading": "keep", "cited_spans": ["P2", "P12"]},
                "f1_q2": {"reading": "revised", "cited_spans": ["P3", "P13"]},
            },
        }
        r8_f2 = {
            "run_id": "R8__f2__rep0",
            "pattern": "R8",
            "file_id": "f2",
            "repeat_index": 0,
            "answers": {
                "f2_q1": {"reading": "keep", "cited_spans": ["P2", "P12"]},
                "f2_q2": {"reading": "revised", "cited_spans": ["P4", "P14"]},
            },
        }
        r1_f1 = {
            "run_id": "R1__f1__rep0",
            "pattern": "R1",
            "file_id": "f1",
            "repeat_index": 0,
            "answers": {
                "f1_q1": {"reading": "change", "cited_spans": ["P12"]},  # false alarm
                "f1_q2": {"reading": "old", "cited_spans": ["P3"]},  # missed correction
            },
        }
        r1_f2 = {
            "run_id": "R1__f2__rep0",
            "pattern": "R1",
            "file_id": "f2",
            "repeat_index": 0,
            "answers": {
                "f2_q1": {"reading": "keep", "cited_spans": ["P2", "P12"]},
                "f2_q2": {"reading": "old", "cited_spans": ["P4"]},  # missed correction
            },
        }

        scores = [
            score_run(r8_f1, key_items),
            score_run(r8_f2, key_items),
            score_run(r1_f1, key_items),
            score_run(r1_f2, key_items),
        ]
        sum_r8 = summarize_arm(scores, "R8")
        sum_r1 = summarize_arm(scores, "R1")

        self.assertAlmostEqual(sum_r8.mean_file_accuracy, 1.0)
        self.assertEqual(sum_r8.false_alarms, 0)
        self.assertEqual(sum_r8.missed_corrections, 0)
        self.assertAlmostEqual(sum_r8.evidence_credit_rate, 1.0)

        self.assertAlmostEqual(sum_r1.mean_file_accuracy, 0.25)
        self.assertEqual(sum_r1.false_alarms, 1)
        self.assertEqual(sum_r1.missed_corrections, 2)

        paired = compare_arms_paired(sum_r8, sum_r1)
        self.assertEqual(paired.n_files, 2)
        self.assertAlmostEqual(paired.mean_diff, 0.75)
        self.assertEqual(paired.n_a_better, 2)
        self.assertEqual(paired.n_b_better, 0)
        self.assertAlmostEqual(paired.disagreement_rate, 1.0)

        ledger = Ledger()
        ledger.record_revision("c2", "old", "revised", "P3", "P13", step=13)
        ledger.record_no_change("c1", "keep", "P2", "P12", step=12)
        rev_score = score_revisions(ledger, key_items[:2])
        self.assertEqual(rev_score["correct_revisions"], 1)
        self.assertEqual(rev_score["missed_revisions"], 0)
        self.assertEqual(rev_score["false_revisions"], 0)
        self.assertEqual(rev_score["correct_no_change"], 1)

    def test_reason_fails_conclusion_stands_tracking(self) -> None:
        rf_keys = [
            {
                "decision_id": "rf1",
                "file_id": "f1",
                "decision_type": TYPE_REASON_FAILS,
                "correct_reading": "stands_new_reason",
                "superseded_reading": "stands_old_reason",
                "earlier_span": "P6",
                "later_span": "P17",
            },
            {
                "decision_id": "rf2",
                "file_id": "f1",
                "decision_type": TYPE_REASON_FAILS,
                "correct_reading": "stands_new_reason",
                "superseded_reading": "stands_old_reason",
                "earlier_span": "P6",
                "later_span": "P17",
            },
            {
                "decision_id": "rf3",
                "file_id": "f1",
                "decision_type": TYPE_REASON_FAILS,
                "correct_reading": "stands_new_reason",
                "superseded_reading": "stands_old_reason",
                "earlier_span": "P6",
                "later_span": "P17",
            },
        ]
        receipt = {
            "run_id": "R1__f1__rep0",
            "pattern": "R1",
            "file_id": "f1",
            "repeat_index": 0,
            "answers": {
                "rf1": {"reading": "stands_new_reason", "cited_spans": ["P6", "P17"]},
                "rf2": {"reading": "stands_old_reason", "cited_spans": ["P6"]},
                "rf3": {"reading": "conclusion_dropped", "cited_spans": ["P17"]},
            },
        }
        rs = score_run(receipt, rf_keys)
        self.assertEqual(rs.reason_fails_total, 3)
        self.assertEqual(rs.reason_fails_correct, 1)
        self.assertEqual(rs.kept_failed_reasons, 1)
        self.assertEqual(rs.dropped_conclusions, 1)

        summary = summarize_arm([rs], "R1")
        self.assertEqual(summary.reason_fails_total, 3)
        self.assertAlmostEqual(summary.reason_fails_accuracy, 1 / 3)
        self.assertEqual(summary.kept_failed_reasons, 1)
        self.assertEqual(summary.dropped_conclusions, 1)
        self.assertAlmostEqual(summary.kept_failed_reason_rate, 1 / 3)
        self.assertAlmostEqual(summary.dropped_conclusion_rate, 1 / 3)


class TestDevCorpusValidation(unittest.TestCase):
    def test_dev_corpus_schema_passages_and_key_alignment(self) -> None:
        questions_data = json.loads((DEV_CORPUS_DIR / "dev_questions.json").read_text(encoding="utf-8"))
        key_data = json.loads((DEV_CORPUS_DIR / "dev_key.json").read_text(encoding="utf-8"))

        files = questions_data["files"]
        self.assertEqual(len(files), 12)

        by_kind = {}
        for f in files:
            by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
        self.assertEqual(by_kind, {"code": 3, "contracts": 3, "manuals": 3, "papers": 3})

        decisions_by_id = {d["decision_id"]: d for d in key_data["decisions"]}
        self.assertEqual(len(decisions_by_id), len(key_data["decisions"]))

        seen_question_ids = set()
        for f in files:
            file_path = DEV_CORPUS_DIR / f["file_name"]
            self.assertTrue(file_path.is_file(), f"Missing corpus file {file_path}")
            passages = split_passages(file_path.read_text(encoding="utf-8"), kind=f["kind"])
            self.assertGreaterEqual(len(passages), 15, f"{f['file_name']} has < 15 passages")
            self.assertLessEqual(len(passages), 20, f"{f['file_name']} has > 20 passages")
            valid_spans = {p.span_id: p.index for p in passages}

            file_keys = [d for d in key_data["decisions"] if d["file_id"] == f["file_id"]]
            real_count = sum(1 for d in file_keys if d["decision_type"] == TYPE_REAL_QUALIFIER)
            lookalike_count = sum(1 for d in file_keys if d["decision_type"] == TYPE_LOOKALIKE)
            self.assertGreaterEqual(real_count, 2, f"{f['file_id']} needs >= 2 real qualifiers")
            self.assertGreaterEqual(lookalike_count, 1, f"{f['file_id']} needs >= 1 lookalike")

            for q in f["questions"]:
                did = q["decision_id"]
                seen_question_ids.add(did)
                self.assertIn(did, decisions_by_id)
                k = decisions_by_id[did]
                self.assertEqual(k["file_id"], f["file_id"])
                self.assertEqual(k["kind"], f["kind"])
                self.assertIn(k["earlier_span"], valid_spans)
                self.assertIn(k["later_span"], valid_spans)
                e_idx = valid_spans[k["earlier_span"]]
                l_idx = valid_spans[k["later_span"]]
                self.assertLess(e_idx, l_idx)
                self.assertEqual(k["distance"], l_idx - e_idx)
                self.assertIn(k["correct_reading"], q["choices"])
                self.assertIn(k["superseded_reading"], q["choices"])

        self.assertEqual(seen_question_ids, set(decisions_by_id.keys()))

        # Confirm reason_fails_conclusion_stands appears in all four domains.
        rf_kinds = {
            d["kind"]
            for d in key_data["decisions"]
            if d["decision_type"] == TYPE_REASON_FAILS
        }
        self.assertEqual(rf_kinds, {"code", "contracts", "manuals", "papers"})

    def test_dry_run_budget_offline_and_r6_analytical(self) -> None:
        report = run_dry_run_budget(corpus_dir=DEV_CORPUS_DIR, repeats=3)
        self.assertEqual(report["n_files"], 12)
        self.assertEqual(report["total_pilot_runs"], 72)
        self.assertEqual(report["search_ceiling"], 0)
        self.assertEqual(report["answer_time_access"], "ledger_only")
        self.assertEqual(report["spend_cap_usd"], 20.0)
        self.assertTrue(report["per_run_ceiling_covers_full_r8"])
        self.assertEqual(report["recommended_per_run_token_ceiling"], 49000)
        self.assertGreater(report["audit_old_89k_neon_80_20_usd"], 20.0)
        self.assertEqual(len(report["cost_table_72_runs"]), 3)
        neon_row = report["cost_table_72_runs"][0]
        self.assertEqual(neon_row["model_id"], "gemini-4-neon-medium")
        self.assertEqual(neon_row["cli"], "agy")
        self.assertEqual(neon_row["input_per_1m_usd"], 2.50)
        self.assertEqual(neon_row["output_per_1m_usd"], 15.00)
        self.assertLessEqual(neon_row["pilot_72_hard_ceiling_cap_usd"], 20.0)
        for row in report["per_file"]:
            self.assertEqual(row["R6_analytical"]["r6_model_calls_used"], 0)
            self.assertGreater(row["R6_analytical"]["r6_raw_multiplier"], 4.0)

        sample_passages = split_passages("A.\n\nB.\n\nC.\n\nD.", kind="prose")
        r6 = compute_analytical_r6_load(sample_passages, token_ceiling=3)
        self.assertEqual(r6["r6_model_calls_used"], 0)
        self.assertIsNotNone(r6["r6_projected_raw_cutoff_passage"])

    def test_end_to_end_dev_corpus_offline_run(self) -> None:
        questions_data = json.loads((DEV_CORPUS_DIR / "dev_questions.json").read_text(encoding="utf-8"))
        key_data = json.loads((DEV_CORPUS_DIR / "dev_key.json").read_text(encoding="utf-8"))
        key_items = key_data["decisions"]

        first_file = questions_data["files"][0]
        passages = split_passages(
            (DEV_CORPUS_DIR / first_file["file_name"]).read_text(encoding="utf-8"),
            kind=first_file["kind"],
        )
        file_keys = [k for k in key_items if k["file_id"] == first_file["file_id"]]
        perfect_answers = {
            k["decision_id"]: {
                "reading": k["correct_reading"],
                "cited_spans": [k["earlier_span"], k["later_span"]],
            }
            for k in file_keys
        }
        triggers = {k["later_span"]: [k["earlier_span"]] for k in file_keys}
        adapter = MockModelAdapter(rewind_triggers=triggers, default_answers=perfect_answers)
        runner = ReadingOrderRunner(
            adapter=adapter,
            budget=RunBudget(token_ceiling=50000, search_ceiling=0),
        )
        rec_r8 = runner.run_pattern("R8", first_file["file_id"], passages, first_file["questions"])
        run_score = score_run(rec_r8, key_items)
        self.assertAlmostEqual(run_score.accuracy, 1.0)
        self.assertEqual(run_score.false_alarms, 0)
        self.assertEqual(run_score.missed_corrections, 0)


class TestIsolationAccess(unittest.TestCase):
    def test_isolation_access_test_passes_and_writes_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            receipt_path = Path(tmpdir) / "isolation_receipt.json"
            receipt = run_isolation_test(receipt_path=receipt_path)
            self.assertTrue(receipt["passed"])
            self.assertFalse(receipt["canary_leaked"])
            self.assertEqual(receipt["checks_total"], receipt["checks_passed"])
            self.assertTrue(receipt_path.is_file())
            loaded = json.loads(receipt_path.read_text(encoding="utf-8"))
            self.assertEqual(loaded["passed"], True)

    def test_sandbox_workspace_rejects_escape(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            root = Path(tmpdir)
            allowed = root / "allowed"
            allowed.mkdir()
            secret = root / "secret.json"
            secret.write_text('{"secret": true}', encoding="utf-8")
            assigned = allowed / "assigned.json"
            assigned.write_text(
                json.dumps({"passages": [{"span_id": "P1", "text": "hello"}]}),
                encoding="utf-8",
            )
            ws = SandboxedReaderWorkspace(allowed, assigned)
            self.assertEqual(ws.get_passage("P1"), "hello")
            with self.assertRaises(IsolationViolationError):
                ws.read_file("../secret.json")
            with self.assertRaises(IsolationViolationError):
                ws.list_dir("..")


@unittest.skipUnless(HAVE_AGY_ADAPTER, "agy_adapter.py is not in the repository")
class TestAgyAdapter(unittest.TestCase):
    def test_parse_agy_stream_json_additive_cache_and_thinking(self) -> None:
        ndjson = "\n".join(
            [
                json.dumps(
                    {
                        "event": "step_update",
                        "step_update": {
                            "usage": {
                                "input_tokens": 120,
                                "cache_read_tokens": 900,
                                "output_tokens": 40,
                                "thinking_tokens": 60,
                            }
                        },
                    }
                ),
                json.dumps(
                    {
                        "event": "result",
                        "result": {
                            "status": "SUCCESS",
                            "model_revision": "gemini-4-neon-medium@20261209",
                            "response": '```json\n{"answers": {"d1": {"reading": "keep", "cited_spans": ["P1"]}}}\n```',
                            "usage": {
                                "input_tokens": 150,
                                "cache_read_tokens": 1200,
                                "output_tokens": 55,
                                "thinking_tokens": 85,
                            },
                        },
                    }
                ),
            ]
        )
        parsed = parse_agy_stream_json(ndjson)
        self.assertEqual(parsed.status, "success")
        self.assertEqual(parsed.input_tokens, 150)
        self.assertEqual(parsed.cache_read_tokens, 1200)
        self.assertEqual(parsed.output_tokens, 55)
        self.assertEqual(parsed.thinking_tokens, 85)
        self.assertEqual(parsed.model_revision, "gemini-4-neon-medium@20261209")

    @unittest.skipUnless(HAVE_AGY_ADAPTER, "agy_adapter.py is not in the repository")
    def test_agy_adapter_fake_cli_env_isolation_and_spend_reconciliation(self) -> None:
        with tempfile.TemporaryDirectory() as tmpdir:
            fake_agy = Path(tmpdir) / "fake_agy.py"
            env_dump_path = Path(tmpdir) / "captured_env.json"
            fake_agy.write_text(
                f"#!{sys.executable}\n"
                "import json, os, sys\n"
                f"with open({str(env_dump_path)!r}, 'w', encoding='utf-8') as f:\n"
                "    json.dump({'env_keys': sorted(os.environ.keys()), 'argv': sys.argv[1:]}, f)\n"
                "payload = {'answers': {'d1': {'reading': 'keep', 'cited_spans': ['P1']}}}\n"
                "print(json.dumps({\n"
                "    'event': 'result',\n"
                "    'result': {\n"
                "        'status': 'SUCCESS',\n"
                "        'model_revision': 'gemini-4-neon-medium@rev-test',\n"
                "        'response': json.dumps(payload),\n"
                "        'usage': {\n"
                "            'input_tokens': 200,\n"
                "            'cache_read_tokens': 1000,\n"
                "            'output_tokens': 50,\n"
                "            'thinking_tokens': 100,\n"
                "        },\n"
                "    },\n"
                "}))\n",
                encoding="utf-8",
            )
            os.chmod(fake_agy, os.stat(fake_agy).st_mode | stat.S_IXUSR)

            adapter = AgyAdapter(
                model_id="gemini-4-neon-medium",
                model_revision="agy-1.1.27",
                effort="medium",
                max_output_tokens=300,
                max_thinking_tokens=300,
                timeout_secs=30,
                agy_bin=str(fake_agy),
            )
            passages = split_passages("Passage one.\n\nPassage two.", kind="prose")
            questions = [{"decision_id": "d1", "question": "Q1?", "choices": ["keep", "change"]}]
            neon_rates = rates_for("gemini-4-neon-medium")

            # 1) Pre-call guard blocks fake_agy when cap ($0.005) < reservation (~$0.009).
            tight_runner = ReadingOrderRunner(
                adapter=adapter,
                budget=RunBudget(
                    token_ceiling=49000,
                    search_ceiling=0,
                    spend_cap_usd=0.005,
                    pricing=neon_rates,
                ),
            )
            with self.assertRaises(SpendCapExceededError):
                tight_runner.run_pattern("R0", "doc1", passages, questions)
            self.assertEqual(adapter.call_count, 0)
            self.assertFalse(env_dump_path.exists())

            # 2) Under a $1.00 cap, fake_agy executes with sensitive env stripped and exact billing.
            old_gh = os.environ.get("GITHUB_TOKEN")
            os.environ["GITHUB_TOKEN"] = "secret-should-be-stripped"
            try:
                runner = ReadingOrderRunner(
                    adapter=adapter,
                    budget=RunBudget(
                        token_ceiling=49000,
                        search_ceiling=0,
                        spend_cap_usd=1.00,
                        pricing=neon_rates,
                    ),
                )
                rec = runner.run_pattern("R0", "doc1", passages, questions)
            finally:
                if old_gh is None:
                    os.environ.pop("GITHUB_TOKEN", None)
                else:
                    os.environ["GITHUB_TOKEN"] = old_gh

            self.assertEqual(adapter.call_count, 1)
            self.assertEqual(rec["model_revision"], "gemini-4-neon-medium@rev-test")
            self.assertEqual(rec["answers"]["d1"]["reading"], "keep")
            self.assertEqual(rec["budget"]["tokens_cache_read"], 1000)
            self.assertEqual(rec["budget"]["tokens_thinking"], 100)
            # Exact billed cost: 200*2.50/1e6 + 1000*0.25/1e6 + (50+100)*15.00/1e6 = $0.003000
            self.assertAlmostEqual(rec["budget"]["run_spend_usd"], 0.003, places=6)
            self.assertEqual(runner.cumulative_spend.reserved_spend_usd, 0.0)

            captured = json.loads(env_dump_path.read_text(encoding="utf-8"))
            self.assertNotIn("GITHUB_TOKEN", captured["env_keys"])
            self.assertIn("--model", captured["argv"])
            self.assertIn("gemini-4-neon-medium", captured["argv"])
            self.assertIn("--output-format", captured["argv"])
            self.assertIn("stream-json", captured["argv"])


if __name__ == "__main__":
    unittest.main()
