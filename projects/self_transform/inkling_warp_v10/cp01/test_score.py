"""Synthetic tests for CP01. Run python3 -B -m unittest -v test_score.py."""
import json
import math
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import score


def fixture():
    data, scores = [], []
    for task in ("S1", "S2", "S3", "S4"):
        for split in ("fit", "val"):
            for i in range(32):
                uid = f"{task}-{split}-{i}"
                yes = i % 2 == 0
                data.append(dict(task=task, split=split, pair=i // 2, id=uid,
                                 gold="YES" if yes else "NO", text="test " + uid))
                for arm in (("q16",) if split == "fit" else ("fp16", "q16", "heuristic")):
                    value = -1.0 if split == "fit" else (2 if yes == (i < 16) else -2)
                    scores.append(dict(id=uid, arm=arm, margin=value))
    return data, scores


def set_correct(scores, task, arm, correct):
    for row in scores:
        t, split, index = row["id"].split("-")
        if (t, split, row["arm"]) == (task, "val", arm):
            i = int(index)
            row["margin"] = 2 if (i % 2 == 0) == (i in correct) else -2


class Intercept(unittest.TestCase):
    def test_shift_and_symmetry(self):
        for x in (0, 5.5, -4, 1e308):
            self.assertEqual(score.fit_intercept([x] * 32), -x)
        for gap in (1, 500, 10000):
            self.assertEqual(score.fit_intercept([-gap + 3] * 16 + [gap + 3] * 16), -3)

    def test_logistic_equation(self):
        values = [-15] * 5 + [-0.25] * 18 + [2.5] * 3 + [11] * 6
        offset = score.fit_intercept(values)
        self.assertAlmostEqual(sum(1 / (1 + math.exp(-x - offset)) for x in values), 16, places=12)
        self.assertAlmostEqual(score.fit_intercept([x + 100 for x in values]), offset - 100, places=12)

    def test_fit_only_and_offset_gain(self):
        for count in (1, 2):
            data, scores = fixture()
            for row in scores:
                if row["arm"] == "q16" and row["id"] in {f"S2-val-{16+2*k}" for k in range(count)}:
                    row["margin"] = -0.5
            result = score.score(data, scores)
            task = result["tasks"]["S2"]
            self.assertEqual(task["q16_fit_intercept"], 1)
            self.assertEqual(task["offset_gain_pp"], 100 * count / 32)
            self.assertIs(result["eligible_to_train"], count == 1)
            self.assertTrue(result["blind_locked"])


class Screen(unittest.TestCase):
    def test_counts_and_order(self):
        data, scores = fixture()
        result = score.score(data, scores)
        self.assertEqual(result, score.score(data[::-1], scores[::-1]))
        self.assertTrue(result["eligible_to_train"])
        self.assertTrue(result["blind_locked"])
        for task in result["tasks"].values():
            for arm in task["arms"].values():
                self.assertEqual(arm["correct"], 16)
                self.assertEqual(arm["complete_pair_ids"], list(range(8)))
                self.assertEqual(arm["wrong_yes"], 8)
                self.assertEqual(arm["wrong_no"], 8)

    def test_base_cutoffs_and_all_tasks(self):
        for task in score.TASKS:
            for arm in ("q16", "fp16"):
                for hits, expected in [(9, False), (10, True), (17, True), (18, False)]:
                    data, scores = fixture()
                    set_correct(scores, task, arm, range(hits))
                    result = score.score(data, scores)
                    self.assertIs(result["eligible_to_train"], expected)
                    self.assertIs(result["tasks"][task]["gates"][arm], expected)

    def test_error_directions(self):
        for arm in ("fp16", "q16"):
            for parity in (0, 1):
                for errors in (3, 4):
                    data, scores = fixture()
                    correct = list(range(parity, 32, 2))[errors:] + list(range(1-parity, 32, 2))[:errors]
                    set_correct(scores, "S1", arm, correct)
                    result = score.score(data, scores)
                    row = result["tasks"]["S1"]["arms"][arm]
                    self.assertEqual(row["wrong_no" if parity else "wrong_yes"], errors)
                    self.assertIs(result["eligible_to_train"], errors == 4)

    def test_heuristic_and_zero_margin(self):
        for hits in (19, 20):
            data, scores = fixture()
            set_correct(scores, "S3", "heuristic", range(hits))
            self.assertIs(score.score(data, scores)["eligible_to_train"], hits == 19)
        for row in scores:
            if row["arm"] == "heuristic":
                row["margin"] = 0
        report = score.score(data, scores)["tasks"]["S3"]["arms"]["heuristic"]
        self.assertEqual(report["wrong_yes"], 16)
        self.assertEqual(report["wrong_no"], 0)
        self.assertEqual(report["complete_pairs"], 0)


class Validation(unittest.TestCase):
    def test_reject_invalid(self):
        for group, i, key, value in [
            (0, 0, "id", "S1-fit-1"), (0, 0, "id", ""), (0, 0, "pair", False),
            (0, 0, "pair", 1), (0, 0, "task", "S5"), (0, 0, "split", "test"),
            (0, 0, "text", None), (0, 0, "gold", "NO"), (0, 0, "gold", "yes"),
            (1, 0, "arm", "fp16"), (1, 32, "arm", "q16"), (1, 32, "arm", "other"),
            (1, 0, "id", "unknown"), (1, 0, "id", []), (1, 0, "margin", True),
            (1, 32, "margin", "1"), (1, 0, "margin", None),
            (1, 0, "margin", float("nan")), (1, 32, "margin", float("inf")),
        ]:
            with self.subTest(key=key, value=value):
                pair = fixture()
                pair[group][i][key] = value
                with self.assertRaises(ValueError):
                    score.score(*pair)
        for group in range(2):
            for change in (lambda x: x.pop(), lambda x: x.append(x[0]), lambda x: x[0].pop("id"),
                           lambda x: x[0].update(extra=1)):
                pair = fixture()
                change(pair[group])
                with self.assertRaises(ValueError):
                    score.score(*pair)

    def test_cli(self):
        data, scores = fixture()
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            paths = [Path(tmp) / f for f in ("data.json", "scores.jsonl")]
            paths[0].write_text(json.dumps(data))
            paths[1].write_text("".join(json.dumps(row) + "\n" for row in scores))
            cmd = [sys.executable, "score.py", *paths]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), score.score(data, scores))
            for bad in ('{"id":"a","id":"b"}', '[invalid', 'null', ''):
                paths[1].write_text(bad)
                result = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
