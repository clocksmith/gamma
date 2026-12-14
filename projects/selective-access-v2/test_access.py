"""Unit and corruption tests for SR02 codecs, Meter accounting, and warm caching."""

import unittest
from collections import Counter
from reader import Reader
from writer import encode


def verify_full(blob: bytes, files: dict[str, bytes]) -> dict[str, int]:
    r = Reader(blob, dense=True)
    if list(r.files) != list(files):
        raise ValueError("directory mismatch")
    for name, x in files.items():
        if r.read(name, 0, len(x)) != x:
            raise ValueError(f"mismatch on {name}")
    if sum(r.io.cost.values()) != len(blob):
        raise ValueError(f"unaccounted bytes: {sum(r.io.cost.values())} != {len(blob)}")
    return dict(r.io.cost)


class TestSR02(unittest.TestCase):
    def setUp(self) -> None:
        self.files = {
            "a.py": ("def compute_alpha(value):\n    return value * value + 1\n" * 18).encode(),
            "b.py": ("def compute_beta(value):\n    return value * value + 2\n" * 18).encode(),
            "c.py": ("# unique γ header\ndef compute_gamma(value):\n    return value * 3\n" * 16).encode(),
        }

    def test_all_codecs_roundtrip_and_full_accounting(self) -> None:
        kinds = [
            "raw", "zstd", "trained-256", "trained-1024",
            "flat", "global", "local", "core",
            "sr02-core-local-nolz", "sr02-core-local", "sr02-core",
        ]
        for kind in kinds:
            blob = encode(self.files, 256, kind, 256)
            verify_full(blob, self.files)
            for dense in (False, True):
                for name, raw in self.files.items():
                    r = Reader(blob, dense=dense)
                    self.assertEqual(r.read(name, 10, 300), raw[10:300])
                    cost_before = r.io.cost.copy()
                    # Re-reading subset inside already-fetched blocks must cost 0 extra bytes
                    self.assertEqual(r.read(name, 20, 200), raw[20:200])
                    self.assertEqual(r.io.cost, cost_before)
                    self.assertEqual(r.read(name, len(raw) - 37, len(raw)), raw[-37:])

    def test_sr02_demand_paging_and_sibling_isolation(self) -> None:
        blob = encode(self.files, 256, "sr02-core-local", 256)
        r = Reader(blob, dense=False)
        self.assertEqual(r.read("a.py", 0, 50), self.files["a.py"][:50])
        c1 = r.io.cost.copy()
        self.assertGreater(c1["shared"], 6)
        self.assertEqual(r.read("b.py", 0, 50), self.files["b.py"][:50])
        # Directory is cached; shared overhead on second file is strictly less than full shared bank
        self.assertEqual(r.io.cost["directory"], c1["directory"])
        self.assertLess(r.io.cost["shared"] - c1["shared"], r.core_size)
        # Sibling c.py local bank and payload must remain completely unread
        _, extra, index = r.files["c.py"]
        self.assertFalse(any(r.io.seen[index - extra :]))

    def test_sr02_corruption_rejection(self) -> None:
        blob = encode(self.files, 256, "sr02-core-local", 256)
        # Truncated payload rejected
        with self.assertRaises(ValueError):
            Reader(blob[:-1]).read("c.py", len(self.files["c.py"]) - 10, len(self.files["c.py"]))
        # Bad magic rejected
        with self.assertRaises(ValueError):
            Reader(b"XXXX" + blob[4:])
        # Corrupting a band bit length to 0 or >15 rejected
        bad = bytearray(blob)
        dir_end = Reader(blob).base
        bad[dir_end + 7] = 0  # first band bit_len = 0
        with self.assertRaises(ValueError):
            Reader(bytes(bad)).read("a.py", 0, 10)

    def test_direct_control(self) -> None:
        blob = encode(self.files, 0, "direct")
        r = Reader(blob)
        self.assertEqual(r.read("b.py", 5, 69), self.files["b.py"][5:69])
        self.assertEqual(r.io.cost["payload"], 64)
        self.assertEqual(r.io.cost["index"], 0)


if __name__ == "__main__":
    unittest.main()
