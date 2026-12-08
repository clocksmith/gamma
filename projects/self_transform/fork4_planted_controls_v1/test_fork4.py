"""CPU unit checks for the fork4 protocol library: python3 -m unittest test_fork4 (from this folder)."""
import unittest
import numpy as np
import fork4
from digits_setting import Digits

CONDS = [{'name': 'null', 'kind': 'null'}, {'name': 's4', 'kind': 'spurious', 'extra': 4},
         {'name': 'l1', 'kind': 'real', 'lam': 0.01}]


class Fork4Test(unittest.TestCase):
    def test_sign_test(self):
        self.assertAlmostEqual(fork4.sign_p(12, 0), 1 / 4096)
        self.assertAlmostEqual(fork4.sign_p(6, 6), 2510 / 4096)
        self.assertEqual(fork4.sign_p(0, 0), 1.0)

    def test_costs_and_blocks(self):
        P, A = 16, 24
        budget = 12 * fork4.unit_cost('fork4', P, A, A)
        self.assertEqual(budget, 1056)
        self.assertEqual(budget // fork4.unit_cost('before_after', P, A, A), 26)
        self.assertEqual(budget // fork4.unit_cost('ablation_compute', P, A, A + 12), 10)

    def test_digits_unit_is_charged_and_streams_differ(self):
        d = Digits()
        rec = fork4.run_unit(d, 3, 2, 3, CONDS)
        # 3 prefixes of 2 steps + per budget (3, 7): 5 runs, + 2 runs per condition.
        steps = 3 * 2 + 5 * (3 + 7) + 2 * (3 + 7 + 3)
        self.assertEqual(d.calls, steps * 2 * 1536)
        self.assertNotEqual(rec['F_sh']['3'], rec['Z_sh']['3'])
        self.assertNotEqual(rec['E_sh']['null'], rec['F_sh']['3'])
        for design in fork4.DESIGNS:
            for c in CONDS:
                self.assertTrue(np.isfinite(fork4.effect(design, rec, c, 3)))

    def test_shared_env_stream_prefixes_agree(self):
        d = Digits()
        s0 = d.init(1)
        a = d.run(s0, 3, [1, 10], [1, 11])
        b = d.run(s0, 3, [1, 10], [1, 11])
        np.testing.assert_array_equal(a[0], b[0])


if __name__ == '__main__':
    unittest.main()
