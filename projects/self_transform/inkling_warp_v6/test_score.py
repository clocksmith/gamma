"""Synthetic fixtures only. Run with python3 -m unittest -v."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import score


class Scoring(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(temp.cleanup)
        self.paths = [Path(temp.name, name) for name in
                      ("examples.json", "gold.json", "answers.jsonl")]
        self.examples = []
        self.gold = {}
        self.answers = []
        for b in range(1, 13):
            policy = "refund" if b % 2 else "delivery"
            for pair in range(1, 5):
                for j in range(2):
                    key = f"{b}.{pair}.{j}"
                    self.examples.append(dict(id=key, block=b, policy=policy, pair=pair, text=key))
                    label = "YES" if (b + j) % 2 else "NO"
                    self.gold[key] = label
                    if pair <= 2:
                        continue
                    for arm in ("base", "prompt", "fixed", "evolving", "textFixed",
                                "textEvolving", "adapter", "online"):
                        prediction = label
                        if arm == "base":
                            prediction = "NO" if label == "YES" else "YES"
                        elif arm == "prompt":
                            prediction = "NO"
                        elif arm == "fixed" and policy == "refund" and pair == 3:
                            prediction = "YES"
                        self.answers.append(dict(id=key, arm=arm, answer=prediction))

    def write_files(self):
        self.paths[0].write_text(json.dumps(self.examples), encoding="utf-8")
        self.paths[1].write_text(json.dumps(self.gold), encoding="utf-8")
        self.paths[2].write_text("".join(json.dumps(a) + "\n" for a in self.answers),
                                 encoding="utf-8")

    def run_cli(self):
        cmd = [sys.executable, score.__file__] + [str(p) for p in self.paths]
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def test_end_to_end(self):
        self.write_files()
        proc = self.run_cli()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        result = json.loads(proc.stdout)
        self.assertEqual((result["queries"], result["pairs"]), (48, 24))
        arms = result["arms"]
        self.assertEqual(len(arms), 8)
        self.assertEqual(arms["fixed"], dict(
            correct=42, fully_correct_pairs=18, correct_by_block=[3, 4] * 6,
            correct_by_policy={"refund": 18, "delivery": 24},
            false_positives=6, false_negatives=0))
        self.assertEqual(arms["prompt"]["false_negatives"], 24)
        self.assertEqual(arms["prompt"]["fully_correct_pairs"], 0)
        self.assertEqual(arms["base"]["correct"], 0)
        self.assertEqual(arms["evolving"]["fully_correct_pairs"], 24)
        tests = result["evolving_vs"]
        self.assertEqual(set(tests), set(arms) - {"evolving"})
        self.assertEqual(tests["base"], dict(gains_by_block=[4]*12,
                                             gain=48, p=1/4096, holm_p=7/4096))
        self.assertEqual(tests["prompt"]["holm_p"], 7/4096)
        self.assertEqual(tests["fixed"], dict(gains_by_block=[1, 0]*6,
                                              gain=6, p=1/64, holm_p=5/64))
        self.assertEqual(tests["online"]["holm_p"], 1)
        self.answers.reverse()
        self.write_files()
        self.assertEqual(self.run_cli().stdout, proc.stdout)

    def test_signed_inclusive_tail(self):
        self.assertEqual(score.sign_flip_p([2, -1] + [0]*10), 0.5)
        self.assertEqual(score.sign_flip_p([-2, 1] + [0]*10), 0.75)
        self.assertEqual(score.sign_flip_p([0]*12), 1.0)
        self.assertEqual(score.sign_flip_p([1, -1] + [0]*10), 0.75)

    def test_bad_examples(self):
        for change in ({"block": True}, {"block": 1.0}, {"pair": 2},
                       {"text": 4}, {"policy": "delivery"}, {"id": "1.1.1"}):
            rows = [dict(self.examples[0], **change)] + self.examples[1:]
            with self.subTest(change=change), self.assertRaises(ValueError):
                score.queries(rows, self.gold)
        with self.assertRaises(ValueError):
            score.queries(self.examples[:-1], self.gold)

    def test_bad_gold(self):
        for change in ({"1.1.0": "NO"}, {"1.3.0": "yes"}, {"unknown": "YES"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                score.queries(self.examples, {**self.gold, **change})
        del self.gold["1.1.0"]
        with self.assertRaises(ValueError):
            score.queries(self.examples, self.gold)
        with self.assertRaisesRegex(ValueError, "duplicate JSON key"):
            score.parse('{"x":"YES","x":"NO"}', "gold")

    def test_bad_answers(self):
        original = self.answers
        for rows in (original[1:], original + original[:1],
                     [a for a in original if a["arm"] != "online"],
                     *([dict(original[0], **change)] + original[1:]
                       for change in ({"id": "1.1.0"}, {"id": "unknown"}, {"arm": "extra"},
                                      {"answer": "Y"}, {"answer": False}, {"extra": 1}))):
            self.answers = rows
            self.write_files()
            with self.assertRaises(ValueError):
                score.score(*self.paths)
        self.paths[2].write_text('{"id":"1.3.0","arm":"base","answer":"YES","answer":"NO"}\n')
        proc = self.run_cli()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("duplicate JSON key", proc.stderr)
        self.assertEqual(proc.stdout, "")


if __name__ == "__main__":
    unittest.main()
