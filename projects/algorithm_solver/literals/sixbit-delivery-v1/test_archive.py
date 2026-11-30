import unittest

import archive


class SerializedArchive(unittest.TestCase):
    def test_escape_bit_cost_and_materialized_bytes(self):
        vocab = (b"aa", b"bb")
        row = archive.score(["p", "q"], [b"aaZbb", b""], vocab, (1, 0), [[0, -91, 1], []])
        self.assertEqual((row["tokens"], row["payload_bits"], row["file_padding_bits"]), (4, 14, 2))
        self.assertEqual(row["frames_bytes"], [2, 0])
        for mode in ("standalone", "installed"):
            self.assertEqual(row[mode + "_bytes"], 9 + row["directory_bytes"] +
                             row[mode + "_dictionary_bytes"] + 2)

    def test_alphabet_boundary_includes_escape(self):
        vocab = tuple(bytes([i]) for i in range(64))
        for size, width in ((62, 6), (63, 6), (64, 7)):
            row = archive.score(["x"], [b"\0"], vocab, tuple(range(size)), [[0]])
            self.assertEqual(row["id_width"], width)
        r = archive.score(["x"], [bytes(range(256))], (), (), [[-x-1 for x in range(256)]])
        self.assertEqual((r["escaped_bytes"], r["frame_bytes"]), (256, 288))

    def test_dictionary_binding_and_corruption(self):
        vocab = (b"x", b"Z")
        blob = (archive.header(1, 1, 1) + archive.dict_id(vocab) + b"\x01" +
                archive.directory(["a"], [b"Z"], [b"\x80"]) + b"\x80")
        names, read = archive.read_archive(blob, vocab)
        self.assertEqual((names, read(0)), (["a"], b"Z"))
        with self.assertRaises(ValueError):
            archive.read_archive(blob, vocab[::-1])
        with self.assertRaises(ValueError):
            archive.read_archive(blob[:-1] + b"\x81", vocab)[1](0)
        with self.assertRaises(ValueError):
            archive.read_archive(blob[:-1], vocab)
        with self.assertRaises(AssertionError):
            archive.check(blob, ["a"], [b"x"], vocab)

    def test_zstd_and_reverse_seek(self):
        rows = archive.zstd_score(["empty", "full"], [b"", bytes(range(256))], 3)
        self.assertEqual(rows["archive_bytes"], rows["header_bytes"] + rows["directory_bytes"] + sum(rows["frames_bytes"]))


if __name__ == "__main__":
    unittest.main()
