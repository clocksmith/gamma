"""Synthetic inputs only. Run with python3 -B -m unittest."""
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import score


class SyntheticRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "run.jsonl"
        self.questions = []
        self.keys = {}
        self.rows = []
        for t in (*score.TASKS, "retain"):
            for p in range(4 if t == "retain" else 8):
                for i in range(2):
                    key = f"{t}-{p}-{i}"
                    self.questions.append(dict(id=key, pair=p, t=t, text="toy"))
                    self.keys[key] = "YES" if (p+i) % 2 else "NO"
        for arm in score.ARMS:
            for t in score.TASKS:
                for q in self.questions:
                    if q["t"] in (t, "retain"):
                        key = q["id"]
                        hit = arm == "sine" or q["t"] == "retain"
                        yes = (self.keys[key] == "YES") == hit
                        self.rows.append(dict(type="eval", arm=arm, t=t, id=key,
                                              scores=[int(yes), 0]))

    def run_score(self):
        self.path.write_text("\n".join(map(json.dumps, self.rows)))
        return score.score(self.questions, self.keys, self.path)

    def flip(self, arm, t, key):
        for row in self.rows:
            if (row["arm"], row["t"], row["id"]) == (arm, t, key):
                row["scores"][0] ^= 1
                return
        self.fail("bad test entry")

    def test_cli(self):
        self.rows.extend([dict(self.rows[0], type="train"), "log", {}, None])
        result = self.run_score()
        self.assertTrue(result["sine_quality_gate"]["passed"])
        self.assertEqual(result["metrics"]["sine"]["time"]["complete_pairs_of_8"], 8)
        self.assertEqual(result["metrics"]["fp"]["time"]["correct_of_16"], 0)
        self.assertEqual(result["sine_vs"]["fp"]["policy"]["p_holm"], 4 / 256)
        self.assertEqual(result["metrics"]["q"]["time"]["retained_correct_of_8"], 8)
        self.rows.reverse()
        self.questions.reverse()
        self.assertEqual(self.run_score(), result)
        questions, keys = self.path.parent / "questions.json", self.path.parent / "keys.json"
        questions.write_text(json.dumps(self.questions))
        keys.write_text(json.dumps(self.keys))
        out = subprocess.check_output([sys.executable, "-B", score.__file__, questions,
                                       keys, self.path], text=True)
        self.assertEqual(out, json.dumps(result, sort_keys=True, indent=2) + "\n")

    def test_retention(self):
        self.flip("sine", "time", "retain-2-0")
        self.flip("fp", "time", "retain-2-0")
        result = self.run_score()
        self.assertFalse(result["sine_quality_gate"]["passed"])
        self.assertTrue(result["sine_quality_gate"]["beats_fp_and_q_all_tasks"])
        self.assertEqual(result["metrics"]["sine"]["time"]["retention_losses"],
                         {"fp": [], "q": ["retain-2-0"]})
        self.assertEqual(result["metrics"]["sine"]["schema"]["retained_correct_of_8"], 8)
        self.assertEqual(result["sine_vs"]["q"]["time"]["lost"], [])

    def test_pair_signs(self):
        self.assertEqual(score.sign_test([0]*8), (0, 0, 1))
        self.assertEqual(score.sign_test([2, -1, 1, 0, 0]), (2, 1, Fraction(1, 2)))
        self.assertEqual(score.sign_test([-2, -1, 0]), (0, 2, 1))
        ps = dict(a=Fraction(1, 64), b=Fraction(1, 256), c=Fraction(1, 128), d=Fraction(1, 64))
        self.assertEqual(score.holm(ps), dict(a=2/64, b=4/256, c=3/128, d=2/64))

    def test_holm_per_reference(self):
        for t in score.TASKS:
            for i in range(2):
                self.flip("q", t, f"{t}-3-{i}")
        result = self.run_score()
        self.assertFalse(result["sine_quality_gate"]["passed"])
        for t in score.TASKS:
            self.assertEqual(result["sine_vs"]["q"][t]["p_one_sided"], 1/128)
            self.assertFalse(result["sine_vs"]["q"][t]["beats_reference"])
            self.assertTrue(result["sine_vs"]["fp"][t]["beats_reference"])

    def test_fixed_lost_and_overlap(self):
        for arm, i in (("sine", 0), ("fp", 0), ("translation", 1), ("rotation", 2)):
            self.flip(arm, "missing", f"missing-{i}-1")
        result = self.run_score()
        m = result["metrics"]["sine"]["missing"]
        self.assertEqual(m["lost_vs_fp"], ["missing-0-1"])
        self.assertEqual(len(m["fixed_vs_fp"]), 15)
        self.assertEqual(m["complete_pairs_of_8"], 7)
        new = result["sine_new_corrections_vs_both_translation_and_rotation"]["missing"]
        self.assertEqual(new, sorted(set(m["fixed_vs_fp"]) - {"missing-1-1", "missing-2-1"}))

    def test_reject_bad_inputs(self):
        row = self.rows[0]
        for change in [dict(id="invalid"), dict(id="time-0-0"), dict(arm="other"),
                       dict(t="retain"), dict(type="skip")] + [
                           dict(scores=s) for s in ([0], [False, 0], [0, "1"], [0, 1, 2],
                                                   [float("nan"), 0], [0, float("inf")])]:
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.rows[0] = dict(row, **change)
                self.run_score()
        self.rows[0] = row
        self.rows.append(row)
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_score()
        self.rows.pop()
        self.keys["schema-0-0"] = "YES"
        with self.assertRaisesRegex(ValueError, "unbalanced"):
            self.run_score()
        self.questions.append(self.questions[0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.run_score()
        with self.assertRaisesRegex(ValueError, "duplicate"):
            json.loads('{"id":1,"id":2}', object_pairs_hook=score.unique_object)


if __name__ == "__main__":
    unittest.main()
