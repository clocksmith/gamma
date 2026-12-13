"""Independent synthetic tests. Run with python3 -B -m unittest -v."""
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import score


def synthetic():
    """All five gates sit exactly at their inclusive limits."""
    data, predictions = [], []
    for task in ("S1", "S2", "S3", "S4"):
        for split, count in (("fit", 24), ("val", 16)):
            for pair in range(count):
                for label in ("YES", "NO"):
                    uid = f"{task}-{split}-{pair}-{label}"
                    data.append(dict(id=uid, task=task, split=split, pair=pair,
                                     text=f"synthetic {uid}", gold=label, cell="a"))
                    for arm in (("q16",) if split == "fit"
                                else ("fp16", "q16", "icl4", "icl8")):
                        if split == "fit":
                            p, n = -1, -3
                        elif pair < 9 or (pair == 9 and arm in ("icl4", "icl8")):
                            p, n = 1, 0
                        elif pair == 9:
                            p, n = 3, 2
                        else:
                            p, n = -1, 1
                        predictions.append(dict(id=uid, arm=arm,
                                                margin=p if label == "YES" else n))
    return data, predictions


def set_pair(predictions, task, arm, index, p, n, split="val"):
    new = {f"{task}-{split}-{index}-YES": p, f"{task}-{split}-{index}-NO": n}
    for row in predictions:
        if row["arm"] == arm and row["id"] in new:
            row["margin"] = new[row["id"]]


class MetricsTests(unittest.TestCase):
    def test_zero_and_ties(self):
        result = score.metrics([(0, 0), (1, 1), (1, 0), (0, -1), (-2, 3)])
        self.assertEqual(result, dict(correct=5, complete_pairs=1, ordered=2,
                                      tied=2, reversed=1, increasing_ceiling=1,
                                      decreasing_ceiling=1, yes_to_no=3, no_to_yes=2))
        self.assertEqual(score.metrics([(1, 0)], -1)["complete_pairs"], 0)
        self.assertEqual(score.metrics([(1, 0)], 0)["complete_pairs"], 1)
        self.assertEqual(score.metrics([(3, 3)] * 16)["increasing_ceiling"], 0)
        self.assertEqual(score.metrics([(3, 3)] * 16)["decreasing_ceiling"], 0)

    def test_shared_endpoints_cannot_both_win(self):
        result = score.metrics([(1, 0), (2, 1), (3, 2), (4, 3)])
        self.assertEqual(result["ordered"], 4)
        self.assertEqual(result["increasing_ceiling"], 1)
        self.assertEqual(score.metrics([(1, 2), (2, 3)])["decreasing_ceiling"], 1)
        x = math.nextafter(1.0, math.inf)
        self.assertEqual(score.metrics([(x, 1.0)])["increasing_ceiling"], 1)

    def test_negative_slope(self):
        result = score.metrics([(-4, 0), (-1, 0), (-1, 5), (-2, 7)])
        self.assertEqual(result["decreasing_ceiling"], 4)
        self.assertEqual(result["increasing_ceiling"], 0)
        self.assertEqual(result["reversed"], 4)

    def test_exhaustive_thresholds(self):
        # Enumerate decisions at every distinct value and every interval.
        for flat in itertools.product((-1, 0, 1), repeat=6):
            pairs = list(zip(flat[::2], flat[1::2]))
            got = score.metrics(pairs)
            for direction, field in ((1, "increasing_ceiling"), (-1, "decreasing_ceiling")):
                best = 0
                for threshold in (-2, -1, -.5, 0, .5, 1, 2):
                    votes = [direction * (m - threshold) > 0 for m in flat]
                    wins = sum(votes[i:i + 2] == [True, False] for i in (0, 2, 4))
                    best = max(best, wins)
                self.assertEqual(got[field], best)


class InterceptTests(unittest.TestCase):
    def test_symmetric_and_saturated(self):
        for fit, expected in [([0, 0], 0), ([3, 3], -3), ([-1, -3] * 24, 2),
                              ([-2000, 1000] * 24, 500),
                              ([-1e308, 1e308] * 24, 0),
                              ([1e308, 1e308], -1e308)]:
            self.assertEqual(score.fit_intercept(fit), expected)

    def test_asymmetric_mle(self):
        fit = [-8, -7, -6, 1, 2, 9, 14, 14]
        b = score.fit_intercept(fit)
        self.assertAlmostEqual(sum(1 / (1 + math.exp(-m - b)) for m in fit), 4, places=13)
        self.assertAlmostEqual(score.fit_intercept([m + 5 for m in fit]), b - 5, places=13)
        self.assertEqual(score.fit_intercept(fit[::-1]), b)

    def test_fit_only_and_task_local(self):
        data, predictions = synthetic()
        for i in range(16):
            set_pair(predictions, "S3", "q16", i, -1, -3)
        before = score.score(data, predictions)
        task = before["tasks"]["S3"]
        self.assertEqual(task["q16_intercept"], 2)
        self.assertEqual(task["fit_expected_yes"], 24)
        self.assertEqual(task["arms"]["q16"]["complete_pairs"], 0)
        self.assertEqual(task["arms"]["q16_intercept"]["complete_pairs"], 16)
        for i in range(24):
            set_pair(predictions, "S3", "q16", i, 1, -1, split="fit")
        after = score.score(data, predictions)
        self.assertEqual(after["tasks"]["S3"]["q16_intercept"], 0)
        for task in ("S1", "S2", "S4"):
            self.assertEqual(before["tasks"][task], after["tasks"][task])
        for arm in ("q16", "fp16", "icl4", "icl8"):
            self.assertEqual(before["tasks"]["S3"]["arms"][arm],
                             after["tasks"]["S3"]["arms"][arm])


class GateTests(unittest.TestCase):
    def test_at_limits_and_deterministic(self):
        rows, preds = synthetic()
        report = score.score(rows, preds)
        self.assertIs(report["blind_locked"], True)
        self.assertIs(report["eligible_to_train"], True)
        for task in report["tasks"].values():
            self.assertIs(task["passed"], True)
            self.assertEqual(task["max_icl_complete"], 10)
            self.assertEqual(len(task["checks"]), 5)
            for arm in ("fp16", "q16"):
                result = task["arms"][arm]
                self.assertEqual(result["ordered"], 10)
                self.assertEqual(result["increasing_ceiling"], 9)
                self.assertEqual(result["complete_pairs"], 9)
        random.Random(70).shuffle(rows)
        random.Random(71).shuffle(preds)
        self.assertEqual(report, score.score(rows, preds))

    def test_each_gate_alone_blocks(self):
        for arm in ("fp16", "q16", "icl4", "icl8"):
            cases = ([(10, 3, 2, arm + "_ordered_le_10"),
                      (9, 1, 0, arm + "_increasing_ceiling_le_9")]
                     if arm in ("fp16", "q16") else [(10, 1, 0, "max_icl_complete_le_10")])
            for i, p, n, gate in cases:
                with self.subTest(arm=arm, gate=gate):
                    data, predictions = synthetic()
                    set_pair(predictions, "S4", arm, i, p, n)
                    report = score.score(data, predictions)
                    failed = [(t, k) for t, task in report["tasks"].items()
                              for k, passed in task["checks"].items() if not passed]
                    self.assertEqual(failed, [("S4", gate)])
                    self.assertIs(report["eligible_to_train"], False)
                    self.assertIs(report["blind_locked"], True)

    def test_diagnostics_do_not_gate(self):
        data, predictions = synthetic()
        for i in range(16):
            set_pair(predictions, "S1", "fp16", i, -2, 1)
            set_pair(predictions, "S2", "icl4", i, 2, 1)
            set_pair(predictions, "S3", "q16", i, 0, 0)
        report = score.score(data, predictions)
        self.assertIs(report["eligible_to_train"], True)
        self.assertEqual(report["tasks"]["S1"]["arms"]["fp16"]["decreasing_ceiling"], 16)
        self.assertEqual(report["tasks"]["S2"]["arms"]["icl4"]["increasing_ceiling"], 16)
        self.assertEqual(report["tasks"]["S3"]["arms"]["q16"]["tied"], 16)


class InputTests(unittest.TestCase):
    def test_data_rejections(self):
        data, predictions = synthetic()
        for bad in (None, {}, data[:-1], data[2:], data + data[:1], [None] + data[1:]):
            with self.assertRaises(ValueError):
                score.score(bad, predictions)
        for patch in (dict(task="S0"), dict(split="other"), dict(pair=True), dict(pair=1.0),
                      dict(gold="NO"), dict(gold="yes"), dict(id=True), dict(id=[]),
                      dict(id=""), dict(text=" "), dict(cell=None), dict(extra=1)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                score.score([dict(data[0], **patch)] + data[1:], predictions)

    def test_margin_rejections(self):
        data, preds = synthetic()
        for bad in (preds[1:], preds[:-1], preds + preds[:1], preds + [None],
                    preds + [dict(preds[0], arm="fp16")]):
            with self.assertRaises(ValueError):
                score.score(data, bad)
        for patch in (dict(arm="unexpected"), dict(id="nope"), dict(id=[]), dict(extra=1),
                      dict(margin=True), dict(margin="1.0"), dict(margin=None),
                      dict(margin=math.nan), dict(margin=-math.inf), dict(margin=math.inf),
                      dict(margin=10**400)):
            with self.subTest(patch=patch), self.assertRaises(ValueError):
                score.score(data, [dict(preds[0], **patch)] + preds[1:])

    def test_json_rejections(self):
        for line in ("", " ", "null null", '{"a":0,"a":1}', "NaN", "Infinity", "-Infinity"):
            with self.assertRaises(ValueError):
                score.decode(line)

    def test_end_to_end_cli(self):
        directory = Path(__file__).resolve().parent
        data, preds = synthetic()
        with tempfile.TemporaryDirectory(dir=directory) as d:
            path, lines = Path(d, "data.json"), Path(d, "margins.jsonl")
            path.write_text(json.dumps(data), encoding="utf-8")
            lines.write_text("".join(json.dumps(p) + "\n" for p in preds), encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", directory / "score.py", path, lines],
                                      capture_output=True, text=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(json.loads(good.stdout), score.score(data, preds))
            self.assertEqual(run().stdout, good.stdout)
            for raw in ("\n", '{"id":"S1-fit-0-YES","arm":"q16","margin":1e999}',
                        '{"id":0,"id":0}', "{"):
                lines.write_text(raw, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)
                self.assertIn("line 1", bad.stderr)


if __name__ == "__main__":
    unittest.main()
