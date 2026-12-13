import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from score import score


def fixture(base, examples):
    assert len(base) == len(examples)
    cases = [{"id": str(i), "pair": str(i // 2), "expected": ("YES", "NO")[i % 2]}
             for i in range(len(base))]
    answers = [{"arm": arm, "id": str(i), "text": {"Y": "YES", "N": "NO"}.get(v, v)}
               for arm, values in [("base", base), ("examples", examples)]
               for i, v in enumerate(values)]
    return cases, answers


class ScoreTest(unittest.TestCase):
    def test_counts_and_whitespace(self):
        cases, answers = fixture("NNYYYN??", "YNYNNNYN")
        answers[0]["text"] = "\t NO\n"
        answers[8]["text"] = "\nYES "
        result = score(cases[::-1], answers[::-1])
        self.assertEqual(result["arms"]["base"], dict(
            correct=4, both_correct_pairs=1, wrong_yes=1, wrong_no=1, malformed=2,
            fixes=0, losses=0, pair_fixes=0, pair_losses=0, net_correct_pairs=0))
        self.assertEqual(result["arms"]["examples"], dict(
            correct=7, both_correct_pairs=3, wrong_yes=0, wrong_no=1, malformed=0,
            fixes=4, losses=1, pair_fixes=3, pair_losses=1, net_correct_pairs=2))
        self.assertTrue(result["qualified"])

    def test_exact_uppercase_only(self):
        bad = ["yes", "no", '"YES"', "NO.", "YES\nNO", "N O", "", "  "]
        result = score(*fixture(bad, "YN" * 4))
        self.assertEqual(result["arms"]["base"]["malformed"], len(bad))
        self.assertEqual(result["arms"]["base"]["correct"], 0)
        self.assertFalse(result["qualified"])

    def test_percent_thresholds(self):
        def first(k):
            return ("YN" * 10)[:k] + "?" * (20 - k)
        for base, examples, qualified in [(2, 15, True), (13, 18, True),
                                          (1, 20, False), (14, 20, False),
                                          (2, 14, False)]:
            with self.subTest(base=base, examples=examples):
                result = score(*fixture(first(base), first(examples)))
                self.assertEqual(result["qualified"], qualified)

    def test_pair_gain_is_net(self):
        result = score(*fixture("YN" * 3 + "??" * 5, "YNYNY?YNYNY?Y?Y?"))
        self.assertEqual(result["arms"]["examples"]["pair_fixes"], 2)
        self.assertEqual(result["arms"]["examples"]["net_correct_pairs"], 1)
        self.assertEqual([k for k, v in result["checks"].items() if not v],
                         ["net_at_least_two_more_pairs"])
        self.assertFalse(result["qualified"])

    def test_wrong_no_blocks(self):
        result = score(*fixture("YYYYYYYY", "YNYNYNNN"))
        self.assertEqual([k for k, v in result["checks"].items() if not v],
                         ["no_increase_in_wrong_no"])
        self.assertFalse(result["qualified"])

    def test_invalid_cases(self):
        cases, answers = fixture("YN??", "YNYN")
        for bad in (None, [], cases[:-1], cases + [cases[0]],
                    [dict(cases[0], expected="yes")] + cases[1:],
                    [dict(cases[0], expected="NO")] + cases[1:],
                    [dict(cases[0], id=0)] + cases[1:],
                    [dict(row, pair="same") for row in cases]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                score(bad, answers)

    def test_arm_integrity(self):
        cases, a = fixture("YN??", "YNYN")
        extra = [dict(row, arm="control") for row in a[:4]]
        for bad in ([], a[:4], a[4:], a[:-1], a + [a[0]], a + extra[:-1],
                    a + [dict(a[0], id="other")], [dict(a[0], text=None)] + a[1:]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                score(cases, bad)
        self.assertEqual(score(cases, a + extra)["arms"]["control"]["correct"], 2)

    def test_cli(self):
        cases, answers = fixture("YN??????", "YNYNYN??")
        with tempfile.TemporaryDirectory() as directory:
            keys = Path(directory) / "cases.json"
            rows = Path(directory) / "answers.jsonl"
            keys.write_text(json.dumps(cases), encoding="utf-8")
            args = [sys.executable, Path(__file__).with_name("score.py"), keys, rows]
            valid = "".join(json.dumps(r) + "\n" for r in answers)
            rows.write_text(valid, encoding="utf-8")
            self.assertEqual(json.loads(subprocess.check_output(args)), score(cases, answers))
            for bad in (valid + "\n", valid.replace('"id":', '"id":"extra","id":', 1)):
                rows.write_text(bad, encoding="utf-8")
                run = subprocess.run(args, capture_output=True)
                self.assertNotEqual(run.returncode, 0)
                self.assertFalse(run.stdout)


if __name__ == "__main__":
    unittest.main()
