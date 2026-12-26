import random
import unittest

from classical import decode, encode, frequencies, rank_codes, unrank


class Codec(unittest.TestCase):
    def test_rank(self):
        order = list(reversed(range(1024)))
        for k in (128, 192, 224):
            data = b"".join(rank_codes(order, k))
            self.assertEqual(list(unrank(data, order, k)), list(range(1024)))
            for bad in (bytes([k]), b"\xff\xff"):
                with self.assertRaises(ValueError):
                    list(unrank(bad, order, k))

    def test_range(self):
        r = random.Random(42)
        self.assertEqual(frequencies([1, 1, 1]), [21846, 21845, 21845])
        for v in (2, 512, 1024):
            mixed = frequencies([r.randrange(50) for _ in range(v)])
            skew = frequencies([1000000] + [0]*(v-1))
            for freq in (mixed, skew):
                for ids in ([], [0]*8000, [v-1]*4096, r.choices(range(v), k=20000)):
                    stream = encode(ids, freq)
                    self.assertEqual(list(decode(stream, freq, len(ids))), ids)
                    for bad in (stream[:-1], stream + b"\x00", b"\xff" + stream[1:]):
                        with self.assertRaises(ValueError):
                            list(decode(bad, freq, len(ids)))

    def test_external_tools(self):
        import tempfile
        from pathlib import Path
        from classical import backend
        data = bytes(range(256)) * 50
        with tempfile.TemporaryDirectory() as scratch:
            for tool in ("xz", "zstd"):
                stream, decoded = backend(tool, data, Path(scratch))
                self.assertTrue(stream)
                self.assertEqual(decoded, data)
