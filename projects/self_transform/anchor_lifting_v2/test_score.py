"""Synthetic fixtures only. Run with python3 -B -m unittest -v."""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import score


def fixture():
    cases, predictions = [], []
    for task in ("format", "math", "retain"):
        for i in range(-4 if task != "retain" else 0, 16):
            key = f"{task}{i}"
            split = "support" if i < 0 else "test"
            cases.append(dict(id=key, skill=task, split=split, prompt=key, answer="Ab"))
            if i < 0:
                continue
            out = "Ab" if i < 3 else "no"
            predictions.append(dict(id=key, arm="base", output=out))
            for s in ("format", "math"):
                for arm in ("icl", "seed", "coord", "lora", "anchor"):
                    right = i < 3 or (task == s and (arm == "anchor" or i < 5))
                    predictions.append(dict(id=key, arm=arm, specialist=s, extra="ignored",
                                            output="Ab" if right else "no"))
    return cases, predictions


class Gate(unittest.TestCase):
    def setUp(self):
        self.c, self.p = fixture()

    def change(self, key, output, arm="anchor", s="math"):
        for row in self.p:
            if row["id"] == key and row["arm"] == arm and row.get("specialist") == s:
                row["output"] = output
                return
        self.fail(key)

    def report(self):
        return score.score(self.c, self.p)

    def test_pass(self):
        r = self.report()
        self.assertTrue(r["pass"])
        self.assertEqual(r["failures"], [])
        self.assertEqual((r["case_count"], r["prediction_count"]), (56, 528))
        self.assertEqual(len(r["comparisons"]), 10)
        self.assertEqual(r["base"]["retain"], dict(correct=3, total=16))
        m = r["specialists"]["math"]["anchor"]
        self.assertEqual(m["format"]["net"], 0)
        self.assertEqual(m["math"]["net"], 13)
        self.assertEqual(m["math"]["fixed"][0], dict(id="math3", answer="Ab", base="no", output="Ab"))
        self.p.reverse()
        self.assertEqual(r, self.report())

    def test_exact(self):
        for task in ("math", "format", "retain"):
            for good in ("Ab", " Ab \t", "Ab\nno", "Ab\r\nno", "Ab\rno"):
                self.assertTrue(score.matches(task, "Ab", good))
            for bad in ("", "\nAb", "Ab.", "A b", "Ab\v", "\u00a0Ab", "Ab\u2028no"):
                self.assertFalse(score.matches(task, "Ab", bad))
            self.assertEqual(score.matches(task, "Ab", "aB"), task == "retain")

    def test_one_cross_break_even_if_net_positive(self):
        for task in ("format", "retain"):
            self.c, self.p = fixture()
            self.change(task + "1", "no\nAb")
            for i in (7, 9):
                self.change(task + str(i), "Ab")
            r = self.report()
            self.assertFalse(r["pass"])
            self.assertEqual(r["failures"], [f"math anchor broke 1 on {task}"])
            changes = r["specialists"]["math"]["anchor"][task]
            self.assertEqual(changes["net"], 1)
            self.assertEqual(changes["broken"], [dict(id=task+"1", answer="Ab", base="Ab", output="no\nAb")])

    def test_lora_gate(self):
        self.change("math4", "no", "lora")
        self.assertEqual(self.report()["failures"], ["math lora net gain over base below 2"])

    def test_base_gate(self):
        for count in (1, 2, 12, 13):
            for i in range(16):
                self.change(f"math{i}", "Ab" if i < count else "no", "base", None)
            self.assertEqual("math base outside 10-80%" in self.report()["failures"], count in (1, 13))

    def test_controls_and_holm(self):
        for arm in ("icl", "seed", "coord", "lora"):
            self.c, self.p = fixture()
            for i in range(15):
                self.change(f"math{i}", "Ab", arm)
            r = self.report()
            self.assertFalse(r["pass"])
            self.assertIn(f"math anchor vs {arm} net gain below 2", r["failures"])
        self.c, self.p = fixture()
        for s in ("math", "format"):
            for arm in ("icl", "seed", "coord", "lora"):
                for i in range(5, 8):
                    self.change(f"{s}{i}", "Ab", arm, s)
        r = self.report()
        self.assertEqual(len(r["failures"]), 8)
        self.assertTrue(all("failed Holm" in f for f in r["failures"]))
        self.assertEqual(r["comparisons"][1]["holm_p"], 8 / 256)

    def test_paired_loss(self):
        self.change("math1", "")
        m = self.report()["comparisons"][-1]
        self.assertEqual((m["wins"], m["losses"], m["ties"], m["net"]), (11, 1, 4, 10))
        self.assertEqual(m["p"], 13 / 4096)

    def test_stats(self):
        self.assertEqual(score.sign_test(0, 0), 1)
        self.assertEqual(score.sign_test(1, 3), Fraction(15, 16))
        self.assertEqual(score.sign_test(3, 1), Fraction(5, 16))
        self.assertEqual(score.holm([Fraction(i, 100) for i in (5, 99, 1, 1)]),
                         [Fraction(i, 100) for i in (10, 99, 4, 4)])

    def test_invalid_cases(self):
        for rows in (self.c[1:], self.c + [self.c[0]], self.c[:-1],
                     [{**self.c[0], "answer": 1}] + self.c[1:],
                     [{**self.c[0], "split": "test"}] + self.c[1:]):
            with self.assertRaises(ValueError):
                score.score(rows, self.p)

    def test_invalid_predictions(self):
        for rows in (self.p[1:], self.p[:-1], self.p + [self.p[0]], [self.p[0]] + self.p[:-1],
                     [{**self.p[0], "id": "math-1"}] + self.p[1:],
                     [{**self.p[0], "output": None}] + self.p[1:],
                     [self.p[0], {**self.p[1], "specialist": None}] + self.p[2:]):
            with self.assertRaises(ValueError):
                score.score(self.c, rows)

    def test_cli(self):
        with tempfile.TemporaryDirectory(dir=Path(__file__).parent) as d:
            c, p = Path(d)/"c.json", Path(d)/"p.json"
            cmd = [sys.executable, "-B", score.__file__, str(c), str(p)]
            c.write_text(json.dumps(self.c))
            p.write_text(json.dumps(self.p))
            r = json.loads(subprocess.check_output(cmd))
            self.assertTrue(r["pass"])
            self.assertEqual(r["sha256"]["predictions"], hashlib.sha256(p.read_bytes()).hexdigest())
            p.write_text('[{"id":1,"id":2}]')
            bad = subprocess.run(cmd, capture_output=True)
            self.assertEqual(bad.returncode, 2)
            self.assertFalse(json.loads(bad.stdout)["pass"])
            self.assertIn("duplicate JSON field", json.loads(bad.stdout)["error"])


if __name__ == "__main__":
    unittest.main()
