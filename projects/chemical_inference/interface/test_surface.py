"""Synthetic wire examples only. No training, material response or language score."""
import math
import unittest

from surface import drive, encode, observe, propose, settle


class Boundary(unittest.TestCase):
    def test_signed_write(self):
        packet = encode([0.5, -1, 0, 2] * 16, [(i, 0, 1) for i in range(64)])
        self.assertEqual(packet, bytes([0xb0, 0x7e]) * 16)
        self.assertEqual(drive(packet)[:4], [(11, 3), (0, 14), (7, 7), (14, 0)])
        with self.assertRaises(ValueError):
            drive(b'\xff' * 32)
        with self.assertRaises(ValueError):
            encode([math.nan], [(0, 0, 1)] * 64)
        with self.assertRaises(ValueError):
            encode([1.0], [(0, 0, 1)] * 64)

    def test_transmission_to_ordered_digits(self):
        # Only the first pair differs. Its contrast chooses between digits 1 and 2.
        def frame(a, b):
            return bytes([10, 210, a, b] + [110, 110] * 63)

        sample = observe(frame(60, 110))
        self.assertAlmostEqual(sample[0], math.log(2))
        self.assertEqual(sample[1:], [0.0] * 63)
        zero = [0.0] * 65
        def fixed(digit):
            return [[float(i == digit)] + [0.0] * 64 for i in range(64)]
        varying = [zero] * 64
        varying[1] = [0.0, 1.0] + [0.0] * 63
        varying[2] = [0.0, -1.0] + [0.0] * 63
        heads = [[varying, fixed(2), fixed(1)]] + [[fixed(i), fixed(0), fixed(0)] for i in (7, 8, 9)]
        self.assertEqual(propose(sample, heads, 8192), (4225, 7, 8, 9))
        self.assertEqual(propose(observe(frame(110, 60)), heads, 8192), (4226, 7, 8, 9))
        self.assertEqual(propose(sample, heads, 4096), ())
        with self.assertRaises(ValueError):
            observe(frame(10, 110))
        with self.assertRaises(ValueError):
            observe(frame(60, 210))

    def test_only_verified_prefix_advances(self):
        draft = (4225, 7, 8, 9)
        for i in range(5):
            target = draft[:i] + (42,) + (99,) * (4 - i)
            self.assertEqual(settle(draft, target, 8192), (draft[:i] + (42,), i, i + 1))
        self.assertEqual(settle(draft, draft + (42,), 8192, stops=(7,)), ((4225, 7), 2, 2))
        self.assertEqual(settle(draft, draft + (42,), 8192, remaining=1), ((4225,), 1, 1))
        with self.assertRaises(ValueError):
            settle(draft, draft + (-1,), 8192)
