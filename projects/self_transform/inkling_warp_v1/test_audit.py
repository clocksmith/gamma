"""Tamper tests use links for large immutable fixture files and never modify originals."""

import json, contextlib, tempfile, unittest
from pathlib import Path
import audit, walk_audit


class ReceiptTests(unittest.TestCase):
    @contextlib.contextmanager
    def altered(self, name, change):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            for p in Path("first").iterdir():
                if p.name != name:
                    (root / p.name).symlink_to(p.resolve())
            data = (Path("first") / name).read_bytes()
            (root / name).write_bytes(change(data))
            yield root

    def mutate(self, fn, name="answers.jsonl", check=None):
        def change(data):
            rows = list(map(json.loads, data.splitlines()))
            fn(rows)
            return b"".join(json.dumps(x).encode() + b"\n" for x in rows)

        with self.altered(name, change) as root, self.assertRaises(AssertionError):
            if check:
                check(root)
            else:
                audit.audit(root)

    def test_clean(self):
        audit.audit(Path("first"))
        walk_audit.score(Path("first"))

    def test_omission(self):
        self.mutate(
            lambda rows: rows.remove(next(x for x in rows if x["type"] == "answer"))
        )

    def test_duplicate(self):
        self.mutate(
            lambda rows: rows.insert(-1, next(x for x in rows if x["type"] == "answer"))
        )

    def test_restore(self):
        def edit(rows):
            x = next(x for x in rows if x["type"] == "upload" and x["label"] is None)
            x["actual"][next(iter(x["actual"]))] = "0" * 64

        self.mutate(edit)

    def test_packet(self):
        def flip(data):
            return data[:17] + bytes([data[17] ^ 1]) + data[18:]

        with (
            self.altered("tensor-byte-range-plane-v2.packet", flip) as root,
            self.assertRaises(AssertionError),
        ):
            audit.audit(root)

    def test_selection(self):
        def edit(rows):
            choice = next(x for x in rows if x["type"] == "choice")
            choice["idx"] = (choice["idx"] + 1) % 7

        self.mutate(edit, "walks.jsonl", walk_audit.score)

    def test_rebuilt_hashes(self):
        def edit(rows):
            next(x for x in rows if x["type"] == "rebuild")["actual"][0] = "0" * 64

        self.mutate(edit, "walks.jsonl", walk_audit.score)

    def test_scores(self):
        goal = "bytes=8-11"
        for text, flags in [
            ('{"start":8,"end":11}', (False, False, True)),
            ('{"range":"bytes=8-11"}', (False, True, True)),
            ('"bytes=8-12"', (True, False, False)),
            ('"bytes=8-11"', (True, True, True)),
        ]:
            self.assertEqual(walk_audit.decompose(text, goal), flags)


if __name__ == "__main__":
    unittest.main()
