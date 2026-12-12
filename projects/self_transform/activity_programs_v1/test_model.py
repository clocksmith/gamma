import struct
import unittest
import numpy as np
from model import step, replay, candidate


class ModelChecks(unittest.TestCase):
    def test_atomic(self):
        w = np.zeros((562, 6), dtype="<i2")
        w[1, 1] = -32768
        code = 1 | (1 << 15) | (1 << 20)
        prev = w.copy()
        with self.assertRaises(OverflowError):
            step(w, code, 1)
        self.assertTrue(np.array_equal(w, prev))
        with self.assertRaises(ValueError):
            replay(w, struct.pack("<4sII", b"ACT1", 1, code | (1 << 31)))

    def test_synthetic(self):
        rng = np.random.default_rng(92)
        x = rng.normal(size=(100, 562))
        y = rng.integers(1, 7, 100)
        w = np.zeros((562, 6), dtype="<i2")
        for offset in [0, 3]:
            for arm in ["program", "fixed", "adapter"]:
                new, packet = candidate(w, x, y, offset, arm, 1.0)
                self.assertFalse(new[:, 3 - offset : 6 - offset].any())
                self.assertTrue(new[:, offset : offset + 3].any())
                if packet:
                    self.assertLessEqual(len(packet), 200)
                    end, trace = replay(w, packet)
                    self.assertTrue(np.array_equal(new, end))
                    self.assertEqual(len(trace), 1 + (len(packet) - 8) // 4)
        self.assertFalse(w.any())
