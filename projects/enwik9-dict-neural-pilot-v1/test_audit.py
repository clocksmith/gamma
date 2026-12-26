"""The tracked screen can be checked without a compiler, corpus or PyTorch."""
import json
import unittest

from audit import audit
from contract import HERE


class Receipt(unittest.TestCase):
    def setUp(self):
        self.report = json.loads((HERE / "screen.json").read_text())

    def test_recorded_decision(self):
        result = audit(self.report)
        self.assertEqual((result["outcome"], result["ceiling"], result["gap"]),
                         ("STOP", 2105943, 536879))

    def test_incomplete_grid(self):
        self.report["rows"].pop()
        with self.assertRaisesRegex(ValueError, "incomplete grid"):
            audit(self.report)

    def test_projection(self):
        self.report["rows"][0]["bits"] = 1
        with self.assertRaisesRegex(ValueError, "neural projection"):
            audit(self.report)

    def test_vocabulary_substitution(self):
        candidate = next(r for r in self.report["rows"] if r["config"][0] == "candidate")
        candidate["assets"]["vocab"]["sha256"] = "0"*64
        with self.assertRaisesRegex(ValueError, "vocabulary drift"):
            audit(self.report)

    def test_decision(self):
        self.report["decision"]["gap"] = 0
        with self.assertRaisesRegex(ValueError, "selection"):
            audit(self.report)

    def test_timeout(self):
        self.report["runs"][0]["seconds"] = 601
        with self.assertRaisesRegex(ValueError, "resource caps"):
            audit(self.report)
