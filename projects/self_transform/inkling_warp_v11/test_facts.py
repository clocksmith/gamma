"""Synthetic tests for judge_facts.py. Run with python3 -B -m unittest -v."""
from itertools import product
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import judge_facts as judge


# Gold cell, explicit target bits. Include abbreviated S4 cells.
EXAMPLES = {
    "S1": (("10", "10"), ("00", "00")),
    "S2": (("1100", "1100"), ("1000", "1000")),
    "S3": (("1", "100"), ("2", "110")),
    "S4": (("1", "1000"), ("11", "1100")),
}
YES_MASKS = {
    "S1": {1, 2},
    "S2": {3, 5, 6, 9, 10, 12},
    "S3": {4, 5, 7},
    "S4": {1, 2, 4, 7, 8, 11, 13, 14},
}


def synthetic():
    data, direct, facts = [], [], []
    for task, examples in EXAMPLES.items():
        wins = {"q16": 13 if task in ("S1", "S2") else 14,
                "fp16": 12, "icl4": 16, "icl8": 11}
        for split, count in (("fit", 24), ("val", 16)):
            for pair in range(count):
                for gold, (cell, bits) in zip(("YES", "NO"), examples):
                    uid = f"{task}-{split}-{pair}-{gold}"
                    data.append(dict(id=uid, task=task, split=split, pair=pair,
                                     text="synthetic", gold=gold, cell=cell))
                    for arm in (("q16",) if split == "fit" else tuple(wins)):
                        good = gold == "YES" and pair < wins[arm]
                        direct.append(dict(id=uid, arm=arm, margin=1 if good else -1))
                    if split == "val":
                        for i, bit in enumerate(bits):
                            facts.append(dict(id=uid, q=i, margin=2 if bit == "1" else -2))
    return data, direct, facts


def replace_facts(facts, uid, values):
    for row in facts:
        if row["id"] == uid:
            row["margin"] = values[row["q"]]


class RuleTests(unittest.TestCase):
    def test_cell_encoding(self):
        for i, expected in enumerate(("000", "100", "110", "111")):
            self.assertEqual(judge.truth("S3", str(i)), tuple(map(int, expected)))
        for cell in ("0", "1", "01", "001", "1101"):
            self.assertEqual(judge.truth("S4", cell), tuple(map(int, cell.ljust(4, "0"))))
        self.assertEqual(judge.truth("S1", "01"), (0, 1))
        self.assertEqual(judge.truth("S2", "0101"), (0, 1, 0, 1))

    def test_all_decisions_and_signed_margins(self):
        # Independently enumerate bit masks and compare with minimum cost of
        # flipping a hard prediction into the other class.
        for task, n in (("S1", 2), ("S2", 4), ("S3", 3), ("S4", 4)):
            for logits in product((-3, 0, 1, 5), repeat=n):
                on = tuple(x > 0 for x in logits)
                hard_mask = int("".join("1" if b else "0" for b in on), 2)
                yes = hard_mask in YES_MASKS[task]
                self.assertEqual(judge.decision(task, on), yes)
                costs = []
                for mask in range(1 << n):
                    if (mask in YES_MASKS[task]) != yes:
                        flip = mask ^ hard_mask
                        costs.append(sum(abs(x) for i, x in enumerate(reversed(logits))
                                         if flip & (1 << i)))
                expected = min(costs) * (1 if yes else -1)
                self.assertEqual(judge.signed_margin(task, logits), expected, (task, logits))

    def test_inconsistent_assignments_and_numeric_extremes(self):
        # S3 YES via 101. Restricting to permissible cells would give 6.
        self.assertEqual(judge.signed_margin("S3", [10, -2, 6]), 8)
        self.assertEqual(judge.signed_margin("S3", [4, -3, 0]), 3)
        self.assertEqual(judge.signed_margin("S2", [-9, -3, -1, -4]), -4)
        self.assertEqual(judge.signed_margin("S2", [9, 3, 1, 4]), -4)
        self.assertEqual(judge.signed_margin("S1", [1e308, -1]), 1)
        self.assertEqual(judge.signed_margin("S4", [1e308, 1e308, -1, -2]), -1)
        self.assertEqual(judge.signed_margin("S1", [1e308, 5e-324]), -5e-324)


class ControlTests(unittest.TestCase):
    def test_perfect_and_exact_gate_boundary(self):
        data, direct, facts = synthetic()
        report = judge.evaluate(data, direct, facts)
        self.assertIs(report["control_gate_passed"], True)
        self.assertEqual(report["tasks_with_plus_3"], 2)
        self.assertIs(report["blind_locked"], True)
        self.assertIs(report["training_authorized"], False)
        for task, result in report["tasks"].items():
            self.assertEqual(result["hard"], {"correct": 32, "complete_pairs": 16, "accuracy": 1})
            self.assertEqual(result["fact_errors_by_question"], [0] * len(EXAMPLES[task][0][1]))
            self.assertEqual(result["all_facts_correct"], 32)
            self.assertEqual(result["erroneous_facts_correct_decision"], 0)
            expected = 3 if task in ("S1", "S2") else 2
            self.assertEqual(result["gains"]["q16"], {"correct": expected, "complete_pairs": expected})
            self.assertEqual(result["gains"]["icl4"], {"correct": 0, "complete_pairs": 0})
            self.assertEqual(result["gains"]["icl8"], {"correct": 5, "complete_pairs": 5})
            signed = result["signed_margin"]
            self.assertEqual(signed["correct"], 32)
            self.assertEqual(signed["ordered"], 16)
            self.assertEqual(signed["complete_pairs"], 16)
            self.assertEqual(signed["accuracy"], 1)
            self.assertEqual(signed["zero_margins"], 0)
        for row in direct:
            if row["id"] == "S2-val-13-YES" and row["arm"] == "q16":
                row["margin"] = 2
        changed = judge.evaluate(data, direct, facts)
        self.assertEqual(changed["tasks_with_plus_3"], 1)
        self.assertIs(changed["control_gate_passed"], False)
        self.assertIs(changed["blind_locked"], True)
        self.assertIs(changed["training_authorized"], False)

    def test_wrong_facts_and_right_decisions(self):
        data, direct, facts = synthetic()
        replace_facts(facts, "S1-val-0-YES", [-1, 1])
        replace_facts(facts, "S1-val-0-NO", [1, 1])
        replace_facts(facts, "S1-val-1-NO", [1, -1])
        replace_facts(facts, "S1-val-1-YES", [-1, -1])
        replace_facts(facts, "S4-val-0-YES", [2, -1, -1, 1])
        report = judge.evaluate(data, direct, facts)
        first = report["tasks"]["S1"]
        self.assertEqual(first["hard"]["correct"], 30)
        self.assertEqual(first["hard"]["complete_pairs"], 15)
        self.assertEqual(first["all_facts_correct"], 28)
        self.assertEqual(first["erroneous_facts_correct_decision"], 2)
        self.assertEqual(first["fact_errors_by_question"], [4, 2])
        self.assertEqual(first["gains"]["icl4"], {"correct": -2, "complete_pairs": -1})
        self.assertEqual(first["signed_margin"]["reversed"], 1)
        self.assertEqual(report["tasks"]["S4"]["fact_errors_by_question"], [0, 0, 0, 1])

    def test_zero_margin_and_pair_tie_are_distinct(self):
        data, direct, facts = synthetic()
        replace_facts(facts, "S1-val-0-YES", [2, 0])
        replace_facts(facts, "S1-val-0-NO", [0, 0])
        replace_facts(facts, "S1-val-1-YES", [2, -0.0])
        report = judge.evaluate(data, direct, facts)
        first = report["tasks"]["S1"]
        self.assertEqual(first["hard"]["complete_pairs"], 16)
        self.assertEqual(first["all_facts_correct"], 32)
        signed = first["signed_margin"]
        self.assertEqual(signed["zero_margins"], 3)
        self.assertEqual(signed["hard_yes_on_zero_margin"], 2)
        self.assertEqual(signed["tied"], 1)
        self.assertEqual(signed["ordered"], 15)
        self.assertEqual(signed["complete_pairs"], 14)
        self.assertEqual(signed["correct"], 30)
        self.assertEqual(signed["accuracy"], 30 / 32)
        self.assertIs(report["control_gate_passed"], True)

    def test_order_invariance(self):
        args = synthetic()
        result = judge.evaluate(*args)
        for i, rows in enumerate(args):
            random.Random(100 + i).shuffle(rows)
        self.assertEqual(judge.evaluate(*args), result)


class InputTests(unittest.TestCase):
    def test_bad_facts(self):
        data, direct, facts = synthetic()
        for bad in (facts[1:], facts[:-1], facts + facts[:1], facts + [None], facts + [{}]):
            with self.assertRaises(ValueError):
                judge.evaluate(data, direct, bad)
        for change in (dict(id="S1-fit-0-YES"), dict(id=[]), dict(id="unknown"),
                       dict(q=True), dict(q=0.0), dict(q=-1), dict(q=2), dict(extra=1),
                       dict(margin=True), dict(margin="1"), dict(margin=math.inf),
                       dict(margin=-math.inf), dict(margin=math.nan), dict(margin=10**400)):
            with self.subTest(change=change), self.assertRaises(ValueError):
                judge.evaluate(data, direct, [dict(facts[0], **change)] + facts[1:])

    def test_inconsistent_data_and_direct(self):
        data, direct, facts = synthetic()
        for uid, bad_cell in (("S1-fit-0-YES", "11"), ("S1-val-0-YES", "101"),
                              ("S2-fit-0-YES", "1000"), ("S2-val-0-NO", "100x"),
                              ("S3-val-0-YES", "2"), ("S3-fit-0-NO", "4"),
                              ("S4-val-0-YES", "10000"), ("S4-val-0-NO", "1")):
            rows = [dict(r, cell=bad_cell) if r["id"] == uid else r for r in data]
            with self.subTest(uid=uid), self.assertRaises(ValueError):
                judge.evaluate(rows, direct, facts)
        for bad in (direct[1:], direct[:-1], direct + direct[:1], direct + [None]):
            with self.assertRaises(ValueError):
                judge.evaluate(data, bad, facts)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        data, direct, facts = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            base = Path(tmp)
            (base / "facts").mkdir()
            inputs = (base / "data.json", base / "margins.jsonl", base / "facts/margins.jsonl")
            inputs[0].write_text(json.dumps(data), encoding="utf-8")
            for path, records in zip(inputs[1:], (direct, facts)):
                path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "judge_facts.py", *inputs],
                                      capture_output=True, text=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(json.loads(good.stdout), judge.evaluate(data, direct, facts))
            self.assertEqual(good.stdout, run().stdout)
            for raw in ("\n", '{"id":"S1-val-0-YES","q":0,"margin":1e999}',
                        '{"id":0,"q":0,"q":1,"margin":0}', "NaN", "{"):
                inputs[-1].write_text(raw, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)
                self.assertIn("line 1", bad.stderr)


if __name__ == "__main__":
    unittest.main()
