"""Cross-check the bounds against exhaustive small paired tables."""

from collections import defaultdict
from itertools import combinations_with_replacement
import unittest

from audit_published_margins import Margins, bounds, paper_audit, witness


def margins(matrix: list[list[int]]) -> tuple[Margins, int]:
    c, w, k = matrix
    return (
        Margins(
            sum(map(sum, matrix)),
            sum(c),
            sum(k),
            c[2] + w[2] + k[2],
            w[0] + k[0],
            c[1] + c[2],
        ),
        w[0] - c[1],
    )


class AuditTest(unittest.TestCase):
    def test_sharp_bounds_and_witnesses(self):
        outcomes = defaultdict(set)
        for n in range(5):
            for slots in combinations_with_replacement(range(9), n):
                flat = [slots.count(i) for i in range(9)]
                m, net = margins([flat[:3], flat[3:6], flat[6:]])
                outcomes[m].add(net)
        for key, nets in outcomes.items():
            self.assertEqual(bounds(key), (min(nets), max(nets)))
            for net in range(min(nets), max(nets) + 1):
                table = witness(key, net)
                self.assertTrue(all(cell >= 0 for row in table for cell in row))
                self.assertEqual(margins(table), (key, net))

    def test_paper_witnesses_share_exact_margins(self):
        audit = paper_audit()
        for case in audit["sessions"].values():
            example = case["two_witnesses_with_identical_exact_margins"]
            expected = Margins(**example["margins"])
            self.assertEqual(
                margins(example["all_net_gain_across_cap_boundary"]), (expected, 0)
            )
            self.assertEqual(
                margins(example["all_net_gain_in_completed_pairs"]),
                (expected, case["net_correct"]),
            )


if __name__ == "__main__":
    unittest.main()
