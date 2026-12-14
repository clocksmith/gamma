"""Small format and charging tests independent of the downloaded source packages."""

import unittest
from collections import Counter
from reader import Reader
from run import measure, verify
from sensitivity import direct
from writer import encode


class Archive(unittest.TestCase):
    def setUp(self):
        self.files = {
            "a": "α shared XX ".encode() * 80,
            "b": "α shared YY ".encode() * 90,
            "z": "γ shared ZZ ".encode() * 60,
        }

    def test_read(self):
        for kind in ("raw", "zstd", "local", "core", "flat", "global"):
            blob = encode(self.files, 64, kind, 32)
            verify(blob, self.files)
            for dense in (True, False):
                for k, x in self.files.items():
                    r = Reader(blob, dense)
                    self.assertEqual(x[1:129], r.read(k, 1, 129))
                    self.assertEqual(r.io.cost["index"], 16)
                    cost = r.io.cost.copy()
                    self.assertEqual(x[3:41], r.read(k, 3, 41))
                    self.assertEqual(cost, r.io.cost)
                    self.assertEqual(x[-19:], r.read(k, len(x) - 19, len(x)))

    def test_actual_warm_decode(self):
        for kind in ("flat", "core", "local", "global", "zstd"):
            blob = encode(self.files, 64, kind, 32)
            for row in measure(
                blob, {n: (x, 22, 83) for n, x in self.files.items()}, "diff", False
            ):
                r = Reader(blob)
                for phase in ("first", "second"):
                    before = Counter() if phase == "first" else Counter(r.io.cost)
                    n = row[phase]
                    self.assertEqual(r.read(n, 22, 83), self.files[n][22:83])
                    for field in ("directory", "index", "shared", "local", "payload"):
                        self.assertEqual(
                            r.io.cost[field] - before[field], row[phase + "_" + field]
                        )

    def test_raw(self):
        r = Reader(direct(self.files))
        self.assertEqual(r.read("b", 2, 66), self.files["b"][2:66])
        self.assertEqual(r.io.cost["payload"], 64)
        self.assertEqual(r.io.cost["index"], 0)

    def test_one_symbol_and_corruption(self):
        blob = encode({"a": b"k" * 65}, 64, "global", 1)
        self.assertEqual(Reader(blob).read("a", 0, 65), b"k" * 65)
        with self.assertRaises(ValueError):
            Reader(blob[:-1]).read("a", 64, 65)
        with self.assertRaises(ValueError):
            Reader(blob[:-1] + b"\x80").read("a", 64, 65)
        with self.assertRaises(ValueError):
            encode(self.files, 64, "core", 1)

    def test_shared_cost_and_sibling_isolation(self):
        blob = encode(self.files, 128, "core", 32)
        r = Reader(blob)
        r.read("a", 0, 20)
        before = r.io.cost.copy()
        self.assertGreater(before["shared"], 4)
        self.assertGreater(before["local"], 0)
        r.read("b", 0, 20)
        self.assertEqual(r.io.cost["directory"], before["directory"])
        self.assertLess(r.io.cost["shared"] - before["shared"], r.core_size)
        _, extra, index = r.files["z"]
        self.assertFalse(any(r.io.seen[index - extra :]))


if __name__ == "__main__":
    unittest.main()
