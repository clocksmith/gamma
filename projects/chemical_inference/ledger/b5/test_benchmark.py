"""Exercise the B5 scorer, evidence freeze, and subprocess boundary."""

from dataclasses import replace
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest

import benchmark as b


class BenchmarkTests(unittest.TestCase):
    def setUp(self):
        self.case = b.Instance(3, 1, (100, -200, 50), ((0, 1, -800), (1, 2, 600)), 1650, (1,), 0.2)

    def test_milli_units_and_bit_order(self):
        self.assertEqual(b.milli(-1.025), -1025)
        with self.assertRaises(ValueError):
            b.milli(0.0123)
        self.assertEqual(b.spins_from_mask(1, 3), (1, -1, -1))
        self.assertEqual(self.case.score((1, -1, -1)), 1650)
        self.assertEqual(b.mask_from_spins((1, -1, -1)), 1)
        with self.assertRaises(ValueError):
            b.spins_from_mask(8, 3)

    def test_all_b1_ground_witnesses_agree(self):
        cases = b.references(b.B1 / "b1.jsonl")
        self.assertEqual([(case.n, case.index) for case in cases], [
            (n, index) for n in (48, 64, 96) for index in range(1, 6)
        ])
        self.assertTrue(all(len(case.edges) == 2 * case.n for case in cases))
        self.assertEqual(cases[0].payload([99]).splitlines()[-1], b"99")

    def test_seed_domains_and_uint64_width(self):
        other = replace(self.case, index=2)
        sequences = [
            b.seeds_for(case, purpose, b.TRIALS, repeat)
            for case in (self.case, other)
            for purpose in ("evaluation", "timing")
            for repeat in (0, 1)
        ]
        self.assertEqual(sequences[0], b.seeds_for(self.case, "evaluation", b.TRIALS))
        self.assertEqual(sequences[0][0], 0x8A6A55833C25A0A0)
        seeds = [seed for seq in sequences for seed in seq]
        self.assertEqual(len(seeds), len(set(seeds)))
        self.assertTrue(all(0 <= seed < 2**64 for seed in seeds))

    def test_exact_binomial_endpoint_and_restarts(self):
        alpha = 0.05 / 15
        self.assertEqual(b.lower_success(0, 256, alpha), 0)
        self.assertAlmostEqual(b.lower_success(256, 256, alpha)**256, alpha)
        self.assertAlmostEqual(b.lower_success(1, 16, alpha), 1 - (1 - alpha)**(1 / 16))
        self.assertAlmostEqual(b.lower_success(4, 4, alpha), alpha**0.25)
        self.assertIsNone(b.restarts(0))
        self.assertEqual(b.restarts(1), 1)
        for hits in (1, 127, 255, 256):
            p = b.lower_success(hits, 256, alpha)
            r = b.restarts(p)
            self.assertLessEqual(math.exp(r * math.log1p(-p)), b.MISS_LIMIT)
            self.assertGreater(math.exp((r - 1) * math.log1p(-p)), b.MISS_LIMIT)

    def test_output_contract(self):
        self.assertEqual(list(b.assignment_lines(b"+1 -1 1\n", 3, 1)), [(1, -1, 1)])
        for bad in (b"", b"1 -1 0\n", b"1 1 1\n1 1 1\n", b"1 -1\n", b"1 1 1 6\n"):
            with self.subTest(stdout=bad), self.assertRaises(ValueError):
                list(b.assignment_lines(bad, 3, 1))

    def test_fixture_subprocess_counts_and_rescores_assignment(self):
        with tempfile.TemporaryDirectory() as tmp:
            script = Path(tmp) / "fixture.py"
            script.write_text(
                "import sys\n"
                "a = sys.stdin.buffer.read().split()\n"
                "assert a[:14] == b'3 2 100 -200 50 0 1 -800 1 2 600 9 10 11'.split()\n"
                "for seed in a[11:]:\n"
                "    print('+1 -1 -1' if int(seed) % 2 else '-1 +1 +1')\n"
            )
            command = [sys.executable, "-B", str(script)]
            result, timing = b.invoke(command, self.case, [9, 10, 11], time.perf_counter() + 5)
            self.assertEqual(result, [(1650, 1), (1150, 6), (1650, 1)])
            self.assertEqual(timing["input_bytes"], len(self.case.payload([9, 10, 11])))
            self.assertGreater(timing["wall_seconds"], 0)
            self.assertGreater(timing["cpu_seconds"], 0)
            with self.assertRaisesRegex(ValueError, "contradicts B1"):
                b.invoke(command, replace(self.case, optimum=1600), [9, 10, 11], time.perf_counter() + 5)

    def test_nonzero_exit_is_not_a_miss(self):
        command = [sys.executable, "-B", "-c", "raise SystemExit(2)"]
        with self.assertRaises(subprocess.CalledProcessError):
            b.invoke(command, self.case, [1], time.perf_counter() + 5)


if __name__ == "__main__":
    unittest.main()
