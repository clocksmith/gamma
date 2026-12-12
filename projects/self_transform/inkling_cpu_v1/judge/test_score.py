"""Synthetic tests. Run python3 -B -m unittest from this directory."""

import json
import unittest

if __package__:
    from .score import evaluate
else:
    from score import evaluate


def sample(n=24, base_errors=None, adapter=None, program=None):
    if base_errors is None:
        base_errors = (n + 4) // 5
    if adapter is None:
        adapter = n // 8
    if program is None:
        program = n // 12
    numbers = range(500 - n // 2, 500 + n // 2)
    rows = []
    for number_index, number in enumerate(numbers):
        for task in ("even", "below"):
            truth = (number & 1) == 0 if task == "even" else number <= 499
            base = not truth if number_index < base_errors else truth
            row = dict(number=number, task=task, base=base)
            for skill in ("even", "below"):
                for arm, count in (("adapter", adapter), ("program", program), ("fixed", 0)):
                    row[f"{skill}_{arm}"] = truth if skill == task and number_index < count else base
            rows.append(row)
    return rows


def flip(rows, task, key, indices):
    for i, row in enumerate(r for r in rows if r["task"] == task):
        if i in indices:
            row[key] = not row[key]


class ScoreTests(unittest.TestCase):
    def test_both_sizes_and_counts(self):
        for n in (24, 48):
            rows = sample(n)
            rows.reverse()
            result = evaluate(rows)
            self.assertEqual(result, json.loads(json.dumps(result)))
            self.assertTrue(result["adapter_pass"])
            self.assertTrue(result["program_pass"])
            for task in result["tasks"].values():
                self.assertEqual(task["base_errors"], (n + 4) // 5)
                self.assertEqual(task["target"]["adapter"]["net"], n // 8)
                self.assertEqual(task["target"]["program"]["correct"], task["base_correct"] + n // 12)
                self.assertEqual(task["cross"]["fixed"]["net"], 0)

    def test_cross_retention_and_attribution(self):
        for arm in ("adapter", "program"):
            rows = sample()
            key = "even_" + arm
            flip(rows, "below", key, [0, 11, 12])
            result = evaluate(rows)
            self.assertTrue(result["program_pass"])
            self.assertEqual(result["tasks"]["even"]["cross"][arm], {
                "correct": 18, "corrected": 1, "broken": 2, "net": -1,
                "corrected_numbers": [488], "broken_numbers": [499, 500],
            })
            for changes in ([0], [1, 13]):  # net -2, or three breaks at net -1
                flip(rows, "below", key, changes)
                failed = evaluate(rows)
                self.assertFalse(failed["program_pass"])
                self.assertEqual(failed["adapter_pass"], arm == "program")
                self.assertTrue(failed["tasks"]["below"]["program_pass"])
                flip(rows, "below", key, changes)

    def test_target_net_and_fixed(self):
        rows = sample()
        flip(rows, "even", "below_fixed", range(5, 24))
        self.assertTrue(evaluate(rows)["program_pass"])
        flip(rows, "below", "below_adapter", [5])
        failed = evaluate(rows)
        self.assertFalse(failed["adapter_pass"])
        self.assertFalse(failed["program_pass"])
        self.assertTrue(failed["tasks"]["even"]["adapter_pass"])

    def test_integer_thresholds(self):
        for n in (24, 48):
            self.assertFalse(evaluate(sample(n, base_errors=n // 5))["adapter_pass"])
            self.assertFalse(evaluate(sample(n, adapter=n // 8 - 1))["adapter_pass"])
            self.assertFalse(evaluate(sample(n, program=n // 12 - 1))["program_pass"])
        self.assertFalse(evaluate(sample(adapter=5, program=2))["program_pass"])
        self.assertTrue(evaluate(sample(adapter=5, program=3))["program_pass"])

    def test_reject_invalid_rows(self):
        rows = sample()
        for invalid in (None, [], sample(20), rows[:-1], rows + [rows[0]]):
            with self.assertRaises(ValueError):
                evaluate(invalid)
        for change in (dict(base=0), dict(number=True), dict(task="odd"),
                       dict(even_adapter=None), dict(extra=1), dict(number=400)):
            with self.assertRaises(ValueError):
                evaluate([{**rows[0], **change}] + rows[1:])
        del rows[0]["below_fixed"]
        with self.assertRaises(ValueError):
            evaluate(rows)
        rows = sample()
        rows[0]["number"] = rows[1]["number"] = 5010
        with self.assertRaises(ValueError):
            evaluate(rows)


if __name__ == "__main__":
    unittest.main()
