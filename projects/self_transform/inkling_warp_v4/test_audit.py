import json
import unittest
from pathlib import Path
from unittest.mock import patch
import audit


class Audit(unittest.TestCase):
    def test_reject_corrupted_run(self):
        read = audit.stream
        for name, key, value in [
            ("dev.jsonl", "source", "broken"),
            ("profile2.jsonl", "start", "other"),
        ]:
            rec = read(name)
            rec[0][key] = value
            with patch(
                "audit.stream", side_effect=lambda n: rec if name == n else read(n)
            ):
                self.assertRaises(AssertionError, audit.evaluate)

    def test_intermediate_stack(self):
        read = audit.stream
        rec = read("dev.jsonl")
        audit.subset(rec, "move")[12]["hashes"][0]["scale"] = "fault"
        with patch(
            "audit.stream", side_effect=lambda n: rec if n == "dev.jsonl" else read(n)
        ):
            self.assertRaises(AssertionError, audit.evaluate)

    def test_wrong_program(self):
        self.assertRaises(AssertionError, audit.blind, [])

    def test_reported_losses(self):
        for rec in audit.subset(audit.stream("dev.jsonl"), "nll"):
            self.assertEqual(len(rec["loss"]), 4)
            self.assertAlmostEqual(sum(rec["loss"]) / 4, rec["mean"])
        self.assertEqual(len(json.loads(Path("packets.json").read_text())), 4)
