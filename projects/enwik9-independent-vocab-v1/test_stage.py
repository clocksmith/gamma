"""No corpus. Exercise the real C entrypoints, independent parse and strict EOF."""

import struct
import subprocess
from pathlib import Path
import tempfile
import unittest

from assets import (
    BYTES,
    clusters,
    d3,
    huffman,
    le,
    pack,
    serialize,
    tokenize,
    tree_check,
    units,
    unpack,
)
from bounded import Budget, compile_all, limit
from grid import grid, header, pick_x, regions


class TestStage(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        cls.d = Path(cls.work.name)
        cls.budget = Budget(cls.d, 0)
        compile_all(cls.budget)
        cls.raw = (bytes(range(256)) + b" aa aaa ababab &amp; &#123; \xff\xfe 987\n" * 10) * 6

    @classmethod
    def tearDownClass(cls):
        print("synthetic CPU", cls.budget.spent())
        cls.work.cleanup()

    def invoke(self, key, src, mode="e", bad=False):
        x = key.startswith("X")
        args = [self.d / ("x" if x else "tc"), mode, self.d / "trace"]
        if not x:
            args.append(self.d / "tokens")
        p = subprocess.run(args, input=src, capture_output=True, preexec_fn=limit, timeout=60)
        self.assertEqual(p.returncode, 2 if bad else 0, p.stderr)
        return p.stdout, p.stderr, (self.d / "trace").read_bytes()

    def test_build(self):
        def learn(key):
            return subprocess.check_output(
                [self.d / "learn", key, "320"], input=self.raw, timeout=60, preexec_fn=limit
            )

        self.assertEqual(learn("ref"), learn("D2"))
        self.assertGreater(len(unpack(learn("D1"))), 256)
        self.assertEqual(
            units(b"&amp; aa \xff\xfe 123\n"), [b"&amp;", b" aa", b" \xff\xfe", b" ", b"123", b"\n"]
        )
        pairs = b"".join(le(i) for i in [1, 1, 1, 3, 2, 3, 5, 3, 1, 5, 1, 2, 2])
        wire = subprocess.check_output(
            [self.d / "cluster", "256", "4"], input=pairs, timeout=60, preexec_fn=limit
        )
        self.assertEqual(clusters(wire, 256, 4)[0], 15)

    def test_grid(self):
        self.assertEqual(len(grid("X1")), 41)
        self.assertEqual(pick_x({"X2": (1, 1), "X1": (1, 1)}), "X1")
        self.assertEqual(pick_x({"X2": (1, 1), "X1": (1, 2)}), "X2")
        self.assertEqual(regions(grid("X3")["Xd"]), (None, "F1", None, None))
        self.assertEqual(regions(grid("X3")["Xe"]), ("F11", None, None, "C5"))

    def test_streams(self):
        g = grid("X1")
        merge = le(264) + b"".join(struct.pack("<HH", 97, i) for i in range(97, 105))
        one = le(257) + le(32) + le(97)
        words = unpack(merge)
        tree = serialize(huffman([0] * 264, 16))
        tree_check(tree, 264, 16)
        cut = self.raw.index(b"abab") + 1
        for key in ("F0", "F1", "N1", "L1", "L5", "H1", "C1", "R2", "X1", "Xa", "Xb", "Xc", "Xd", "Xe"):
            with self.subTest(key=key):
                b, s, t, k, _ = g[key]
                broad = BYTES if key == "F0" else d3(self.raw) if key == "L5" else words
                parts = [
                    pack(broad) if key == "L5" else merge if b else b"",
                    le(257) if t == 1 else one if s is not None else b"",
                    tree if t == 3 else b"",
                    bytes(range(264 * k // 8)) if k and t != 3 else b"",
                ]
                ids = b"".join(
                    tokenize(piece, broad, key == "L5").tobytes()
                    for piece in (self.raw[:cut], self.raw[cut:])
                )
                n = len(self.raw)
                prefix = header(key, g, n, n if key.startswith("X") else len(ids) // 2, cut, parts)
                wire, state, trace = self.invoke(key, prefix + self.raw)
                self.assertTrue(wire.startswith(prefix))
                self.assertEqual(self.invoke(key, wire, "d"), (self.raw, state, trace))
                if not key.startswith("X"):
                    self.assertEqual((self.d / "tokens").read_bytes(), ids)
                if key in ("X1", "L1"):
                    for bad in [wire[:-1], wire + b"x"]:
                        self.invoke(key, bad, "d", True)
                if key == "H1":
                    for bad in [
                        b"\0",
                        b"\x11",
                        b"\1" + le(264),
                        b"\2" + le(0) * 2,
                        b"\1" + le(0),
                        tree + b"\0",
                    ]:
                        parts[2] = bad
                        self.invoke(
                            key, header(key, g, n, len(ids) // 2, cut, parts) + self.raw, bad=True
                        )


if __name__ == "__main__":
    unittest.main()
