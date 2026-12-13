"""CPU unit tests independent of Qwen files and of held-out predictions."""

import unittest
import torch as t
from lift import pack, unpack, Stack
from model import sha
from hybrid import replay


class Tiny:
    def __init__(self):
        rng = t.Generator().manual_seed(13)
        self.head = t.randn(10, 8, generator=rng)
        self.gamma = t.ones(8)
        self.w = [t.randn(8, 8, generator=rng) for _ in range(2)]
        self.calls = 0

    def prefix(self, ids, layer, all_rows):
        self.calls += 1
        assert all_rows
        x = self.head[ids]
        k = x if layer == 22 else x @ self.down(22).T
        return x, k

    def down(self, layer):
        return self.w[layer - 22]


class TestPackets(unittest.TestCase):
    def test_examples(self):
        data = replay()
        self.assertEqual(
            [(x["old"], x["query"], x["bytes"]) for x in data.values()],
            [(-25, 64, 80), (-166, 156, 116)],
        )

    def test_token_bits(self):
        # Include tokens above 16-bit range and odd-length bit strings.
        row = ([0, 65535, 65536, 248319, 17], 2, 101000, 235000)
        p = pack([row], 0, -1, 3)
        self.assertEqual(unpack(p), ([row], 0, -1, 3))
        for bad in (p[:-1], p + b"x", bytes([1]) + p[1:]):
            with self.assertRaises(AssertionError):
                unpack(bad)
        for bad in [([248320], 0, 0, 1), ([2], 1, 0, 1), ([1] * 200, 0, 0, 1)]:
            with self.assertRaises(AssertionError):
                pack([bad], 0, 1)
        body = p[:8] + bytes(32) + p[40:-32]
        with self.assertRaises(AssertionError):
            unpack(body + bytes.fromhex(sha(body)))

    def test_two_layer_stack(self):
        m = Tiny()
        stack = Stack(m)
        A = pack([([1, 2], 1, 3, 4)], 0, 1, 3)
        B = pack([([5, 6], 1, 1, 0)], 0, -1, 3)
        a = stack.move([A])
        ab = stack.move([A, B])
        b = stack.move([B])
        self.assertEqual(stack.move([]), stack.base)
        self.assertEqual(stack.move([B]), b)
        self.assertEqual(stack.move([B, A]), ab)
        self.assertEqual(stack.move([A]), a)
        self.assertEqual(stack.move([]), stack.base)
        self.assertEqual(len({tuple(h) for h in (stack.base, a, b, ab)}), 4)

    def test_overflow_rejected(self):
        stack = Stack(Tiny())
        with self.assertRaises(AssertionError):
            stack.update(23, t.ones_like(stack.q[23]) * 200, 1)
        self.assertEqual(stack.hashes(), stack.base)
