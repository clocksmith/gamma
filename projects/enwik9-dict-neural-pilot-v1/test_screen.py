import unittest

from contract import HERE, MODES, decision, grid, learn, parse, row


class Checks(unittest.TestCase):
    def test_builder(self):
        for mode in MODES:
            wire, words = learn(HERE / "learn", b"aaabcbc", mode, 257)
            self.assertEqual(wire, b"\x01\x01\x02bc")
            _, words = learn(HERE / "learn", b"\xff\xff\x00\x00", mode, 257)
            self.assertEqual(words[-1], b"\x00\x00")
        words += [b"ab", b"abcd", b"bc"]
        self.assertEqual(list(parse(b"abcabcd", words)), [257, 99, 258])

    def test_stop(self):
        rows = [row(c, 99 if c[0] == "candidate" else 100, {}) for c in grid()]
        self.assertEqual(decision(rows)["gap"], 0)
        self.assertEqual(decision(rows)["outcome"], "REQUIRE_GATE_1")
        for i, c in enumerate(grid()):
            if c[0] == "candidate":
                rows[i] = row(c, 99, {"extra": b"x"})
        self.assertEqual(decision(rows)["outcome"], "STOP")
        with self.assertRaises(ValueError):
            decision(rows[:-1])
        with self.assertRaises(ValueError):
            row(("fake",), 1, {"large": bytes(131073)})

    def test_neural(self):
        import neural as n
        import torch
        torch.set_num_threads(2)
        data = n.windows([3, 2, 1], 2)
        self.assertEqual(data.tolist(), [[0, 0, 3], [0, 3, 2], [3, 2, 1]])
        batches = n.batches(7815, 0)
        self.assertEqual([len(b) for b in batches], [3] + [2]*3906)
        self.assertEqual(torch.cat(batches).sort().values.tolist(), list(range(7815)))
        model = n.Model(256, 2, 16)
        regions = n.assets(model, data)
        self.assertEqual(len(regions["weights"]), 256*32 + 64*16 + 16*32)
        self.assertEqual(len(regions["biases"]), 4*(16+32+256))
        self.assertEqual(len(regions["scales"]), 5)
        self.assertEqual(len(regions["lut"]), 1024)
        self.assertGreater(n.tune_bits(model, data), 0)
        self.assertEqual(n.quant(torch.tensor([-1.5, 0.5]), 0, "i1"), b"\xfe\x01")
