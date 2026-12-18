"""Reject numerical drift that changes a decision or exceeds the cross-host limit."""

from copy import deepcopy
import unittest

from check_other_host import compare
from test_score import fixture, finalize


class CrossHost(unittest.TestCase):
    def test_observations_and_actions_are_exact(self):
        _, plans, m, peers = fixture()
        a = finalize(plans, m, peers)
        for key in ("gap", "selected", "adopt"):
            changed = deepcopy(a)
            if key == "gap":
                changed[0][key] += 1e-15
            else:
                changed[0][key]["A"] ^= 1
            with self.assertRaisesRegex(ValueError, "exact"):
                compare(changed, a)

        changed = deepcopy(a)
        changed[0]["scores"]["A"] -= 1e-15
        with self.assertRaisesRegex(ValueError, "raw margin|priority sign"):
            compare(changed, a)
        changed = deepcopy(a)
        a[0]["scores"]["FC"] = 0.0
        changed[0]["scores"]["FC"] = -1e-16
        with self.assertRaisesRegex(ValueError, "priority sign"):
            compare(changed, a)

    def test_rounding_without_rank_changes(self):
        _, plans, _, _ = fixture()
        original = plans[:20]
        changed = deepcopy(original)
        changed[0]["x"]["D"][0] += 1e-15
        self.assertEqual(len(compare(changed, original)), 20)
        changed[0]["x"]["D"][0] += 1e-8
        with self.assertRaisesRegex(ValueError, "numerical drift"):
            compare(changed, original)

    def test_rank_change_even_inside_top_five(self):
        _, plans, _, _ = fixture()
        original = plans[:20]
        for i, r in enumerate(original):
            r["scores"]["FC"] = 1.0 + (i * 1e-14)
            r["selected"]["FC"] = int(i >= 15)
        changed = deepcopy(original)
        changed[-1]["scores"]["FC"] -= 1.5e-14
        with self.assertRaisesRegex(ValueError, "rank change"):
            compare(changed, original)
