#!/usr/bin/env python3
"""Unit tests for the dev search-policy ablation and read-only offline failure-mode audit."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

from audit_asymmetric_failure_modes import _audit_arm_failure_modes  # noqa: E402
from option_b_asymmetric_dev import (  # noqa: E402
    ASYMMETRIC_GROUPS,
    PUBLIC_DIAGNOSTIC_INPUTS,
    MidCoreSpec,
    build_asymmetric_dev_panel,
)
from run_asymmetric_search_policy_ablation import (  # noqa: E402
    _build_tier3_gc_indices,
    _select_from_matches,
)


class TestAsymmetricSearchPolicyAblation(unittest.TestCase):
    def test_zero_offline_audit_imports_in_baselines(self) -> None:
        src = (HERE / "option_b_asymmetric_baselines.py").read_text(encoding="utf-8")
        self.assertNotIn("audit_asymmetric_failure_modes", src)
        self.assertNotIn("run_asymmetric_search_policy_ablation", src)

    def test_tier3_traversal_orders_are_distinct_and_in_bounds(self) -> None:
        for mode in ("stride_25", "prefix", "permuted"):
            idxs = _build_tier3_gc_indices(1440, mode)
            self.assertEqual(len(idxs), 1440)
            self.assertEqual(len(set(idxs)), 1440)
            self.assertTrue(all(0 <= i < 63 * 1023 for i in idxs))

    def test_selection_policies_behave_as_specified(self) -> None:
        ctx, bug = ASYMMETRIC_GROUPS[0]
        c1 = MidCoreSpec(0, 1, bug.c_op, bug.c_a, bug.c_b, bug.b_op, bug.b_hi)
        c2a = MidCoreSpec(0, 1, 2, 1, 1, bug.b_op, bug.b_hi)
        c2b = MidCoreSpec(0, 1, 3, 2, 1, bug.b_op, bug.b_hi)
        c3 = MidCoreSpec(1, 3, 4, 5, 2, 1, 20)

        ch_raw, src_raw, _ = _select_from_matches(
            [c1], [c2a, c2b], [c3], ctx=ctx, probes=PUBLIC_DIAGNOSTIC_INPUTS, selection_policy="raw_lowest_tier_midpoint"
        )
        self.assertEqual((ch_raw, src_raw), (c1, "tier1"))

        ch_flat, _, _ = _select_from_matches(
            [c1], [c2a, c2b], [c3], ctx=ctx, probes=PUBLIC_DIAGNOSTIC_INPUTS, selection_policy="raw_flat_pool_midpoint"
        )
        self.assertEqual(ch_flat, c2b)

        ch_dedup_lt, src_lt, dcnt = _select_from_matches(
            [], [c2a, c2b], [c3], ctx=ctx, probes=PUBLIC_DIAGNOSTIC_INPUTS, selection_policy="dedup_vec_lowest_tier"
        )
        self.assertIn(ch_dedup_lt, (c2a, c2b))
        self.assertEqual(src_lt, "tier2")
        self.assertGreaterEqual(dcnt, 1)

        ch_pool, _, dcnt_pool = _select_from_matches(
            [], [c2a], [c3], ctx=ctx, probes=PUBLIC_DIAGNOSTIC_INPUTS, selection_policy="dedup_vec_pool_t2_t3"
        )
        self.assertIn(ch_pool, (c2a, c3))
        self.assertEqual(dcnt_pool, 2)

    def test_committed_ablation_receipt_mutually_exclusive_and_incumbent_wins(self) -> None:
        rec_path = HERE / "asymmetric_search_policy_ablation_receipt.json"
        self.assertTrue(rec_path.exists())
        rec = json.loads(rec_path.read_text(encoding="utf-8"))
        self.assertTrue(rec["read_only_offline_audit"])
        self.assertTrue(rec["zero_imports_into_baselines"])
        self.assertFalse(rec["jupiter_reserved"])
        self.assertFalse(rec["holdout_authored"])
        self.assertEqual(rec["gpu_spend_usd"], 0.0)

        audits = rec["arm_failure_mode_audits"]
        self.assertGreaterEqual(len(audits), 7)
        for name, a in audits.items():
            ov = a["overall_mutually_exclusive_counts"]
            self.assertEqual(sum(ov.values()), 128, f"{name} sum != 128")
            self.assertEqual(ov["PASS"], a["passed"], f"{name} PASS != passed")
            self.assertEqual(a["budget_exhausted_cases"], 0, f"{name} exhausted wall budget")
            for sk, exp_n in (("1_site", 32), ("2_site", 32), ("3_site", 64)):
                self.assertEqual(sum(a["by_site_mutually_exclusive_counts"][sk].values()), exp_n)

        # Incumbent early-stop matches or beats every continuing-past-T2 challenger
        inc = audits["incumbent_early_stop_stride25"]["passed"]
        self.assertEqual(inc, 67)
        self.assertGreater(inc, audits["cont_past_t2_dedup_vec_pool"]["passed"])
        self.assertGreater(inc, audits["cont_past_t2_lowest_tier_prec"]["passed"])
        self.assertGreater(inc, audits["cont_all128_flat_pool"]["passed"])

        # Empirical clumping audit is present and sensible
        cl = rec["distinct_output_vector_clumping"]
        self.assertEqual(cl["groups_measured"], 8)
        self.assertGreater(cl["tier2_mean_clump_size_c_eq"], 1.0)
        self.assertGreater(cl["tier3_783k_sample_mean_clump_size_c_eq_lower_bound"], 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
