"""Synthetic, self-contained tests for the public v10 revisit scorer."""
import hashlib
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


TASKS = ("intake", "appeal", "release", "intake+appeal")
ARMS = ("continued", "schedule", "svd", "both")


def examples(split, task, pairs):
    return [
        {"id": f"{split}-{task}-{i}", "pair": i // 2,
         "gold": "YES" if i % 2 == (i // 2) % 2 else "NO",
         "flags": "A B", "matches": [[name, 0] for name in task.split("+")]}
        for i in range(2 * pairs)
    ]


def synthetic():
    train = {t: examples("train", t, 4) for t in TASKS[:3]}
    validation = {t: examples("validation", t, 8) for t in TASKS}
    archived, fits, results = [], [], []
    for rows in train.values():
        for row in rows:
            for arm in ARMS:
                for step, strength in [(0, 0), (3, .2), (25, 2)]:
                    fits.append({"id": row["id"], "arm": arm, "step": step,
                                 "margin": strength if row["gold"] == "YES" else -strength})
    for i, rows in enumerate(validation.values()):
        wins = {"base": 4, "rank4": 3, "icl4": 5 - i % 2, "icl8": 4 + i % 2}
        for row in rows:
            for arm, n in wins.items():
                yes = row["gold"] == "YES" and row["pair"] < n
                archived.append({"id": row["id"], "arm": arm, "margin": 1 if yes else -1})
            for arm in ARMS:
                yes = row["gold"] == "YES" and row["pair"] < 5
                results.append({"id": row["id"], "arm": arm, "margin": 1 if yes else -1})
    return train, validation, archived, fits, results


def change(rows, uid, arm, value, step=None):
    matches = [r for r in rows if (r["id"], r["arm"], r.get("step")) == (uid, arm, step)]
    assert len(matches) == 1
    matches[0]["margin"] = value


class MetricTests(unittest.TestCase):
    def test_ce_stable_for_extreme_margins(self):
        pairs = [(0, 1)] * 4
        for value in (0, .1, -3, 5):
            expected = -math.log(1 / (1 + math.exp(-value)))
            self.assertAlmostEqual(score.bce(pairs, [value, -value]), expected, places=14)
        for magnitude in (1000, 1e308, sys.float_info.max):
            self.assertEqual(score.bce(pairs, [magnitude, -magnitude]), 0)
            self.assertEqual(score.bce(pairs, [-magnitude, magnitude]), magnitude)

    def test_ordering_threshold_and_zero(self):
        pairs = [(0, 1), (2, 3), (4, 5)]
        for margins in itertools.product((-1, 0, 1), repeat=6):
            results = score.metrics(pairs, margins)
            best = 0
            for t in (-2, -1, -.5, 0, .5, 1, 2):
                votes = list(zip(*[iter(x > t for x in margins)] * 2))
                complete = votes.count((True, False))
                best = max(best, complete)
                if t == 0:
                    self.assertEqual(results["complete_pairs"], complete)
                    self.assertEqual(results["correct"],
                                     sum(v[0] + (not v[1]) for v in votes))
            self.assertEqual(results["increasing_ceiling"], best)
            self.assertEqual(results["ordered"], sum(margins[p] > margins[n] for p, n in pairs))
            self.assertEqual(results["ordered"] + results["tied"] + results["reversed"], 3)

    def test_corrected_lost_at_item_and_pair_levels(self):
        pairs = [(0, 1), (2, 3), (4, 5), (6, 7)]
        current = [1, 1, 1, 0, 0, 1, 0, 0]
        before = [1, 0, 0, 1, 0, 0, 1, 1]
        self.assertEqual(score.compare(pairs, current, before),
                         dict(corrected=3, lost=3, correct_gain=0, pairs_gained=1,
                              pairs_lost=1, complete_gain=0))

    def test_overall_one_threshold(self):
        data = synthetic()
        for i, (task, rows) in enumerate(data[1].items()):
            for row in rows:
                change(data[-1], row["id"], "both", i + int(row["gold"] == "YES"))
        report = score.evaluate(*data)["arms"]["both"]["validation"]
        self.assertEqual(report["overall"]["ordered"], 32)
        self.assertEqual(report["overall"]["increasing_ceiling"], 8)
        self.assertEqual(sum(report[t]["increasing_ceiling"] for t in TASKS), 32)


class GateTests(unittest.TestCase):
    def test_exact_generalization_cutoffs_and_final_fit(self):
        data = synthetic()
        report = score.evaluate(*data)
        self.assertTrue(report["blind_locked"])
        self.assertFalse(report["v11_qualified"])
        self.assertEqual(set(report["archived"]), {"rank4", "base", "icl4", "icl8"})
        for row in data[2]:
            self.assertEqual(report["archived_margins"][row["arm"]][row["id"]], row["margin"])
        self.assertEqual(set(report["arms"]), set(ARMS))
        for arm in report["arms"].values():
            self.assertIs(arm["training_criterion"], True)
            self.assertIs(arm["generalization_criterion"], True)
            self.assertEqual(set(arm["fit"]), {"0", "3", "25"})
            for step, tasks in arm["fit"].items():
                self.assertEqual(set(tasks), set(TASKS[:3]))
                for item in tasks.values():
                    self.assertEqual(item["qualified"], step == "25")
                    self.assertEqual(item["ordered"], 0 if step == "0" else 4)
                    self.assertEqual(item["complete_pairs"], 0 if step == "0" else 4)
                    self.assertEqual(item["correct"], 4 if step == "0" else 8)
            val = arm["validation"]
            for t in TASKS:
                self.assertEqual(val[t]["complete_pairs"], 5)
                self.assertEqual(val[t]["correct"], 13)
                self.assertEqual(val[t]["accuracy"], 13 / 16)
                self.assertEqual(val[t]["best_icl_correct"], 13)
                self.assertEqual(val[t]["vs_rank4"]["complete_gain"], 2)
                self.assertEqual(val[t]["vs_base"]["complete_gain"], 1)
            self.assertEqual(val["overall"]["correct"], 52)
            self.assertEqual(val["overall"]["complete_pairs"], 20)
            self.assertEqual(val["overall"]["vs_rank4"]["corrected"], 8)
            self.assertEqual(val["overall"]["vs_base"]["lost"], 0)

    def test_fit_requires_all_four_ordered_each_task(self):
        for task in TASKS[:3]:
            data = synthetic()
            for i in range(2):
                change(data[3], f"train-{task}-{i}", "schedule", 0, 25)
            arm = score.evaluate(*data)["arms"]["schedule"]
            item = arm["fit"]["25"][task]
            self.assertEqual(item["ordered"], 3)
            self.assertLess(item["bce"], .35)
            self.assertFalse(arm["training_criterion"])
            self.assertTrue(arm["generalization_criterion"])

    def test_strict_ce_boundary(self):
        for delta in (-1e-6, 0, 1e-6):
            data = synthetic()
            z = -math.log(math.expm1(.35)) + delta
            for row in data[0]["intake"]:
                change(data[3], row["id"], "svd", z if row["gold"] == "YES" else -z, 25)
            arm = score.evaluate(*data)["arms"]["svd"]
            item = arm["fit"]["25"]["intake"]
            if delta == 0:
                self.assertEqual(item["bce"], .35)
            self.assertEqual(item["ordered"], 4)
            self.assertEqual(arm["training_criterion"], delta > 0)

    def test_each_stream_and_each_icl_arm_can_block(self):
        for t in TASKS:
            for baseline in ("icl4", "icl8", "rank4"):
                with self.subTest(t=t, baseline=baseline):
                    data = synthetic()
                    n = 4 if baseline == "rank4" else 6
                    for r in data[1][t]:
                        if r["pair"] < n and r["gold"] == "YES":
                            change(data[2], r["id"], baseline, 1)
                    arm = score.evaluate(*data)["arms"]["continued"]
                    val = arm["validation"][t]
                    self.assertEqual(val["plus_2_vs_rank4"], baseline != "rank4")
                    self.assertEqual(val["matches_best_icl_accuracy"], baseline == "rank4")
                    self.assertFalse(arm["generalization_criterion"])
                    self.assertTrue(arm["training_criterion"])

    def test_shuffling_input_order(self):
        data = synthetic()
        report = score.evaluate(*data)
        rng = random.Random(410)
        for rows in [*data[0].values(), *data[1].values(), *data[2:]]:
            rng.shuffle(rows)
        self.assertEqual(score.evaluate(*data), report)


class InputTests(unittest.TestCase):
    def test_bad_public_pairs(self):
        for idx in (0, 1):
            data = synthetic()
            del data[idx]["release"]
            with self.assertRaises(ValueError):
                score.evaluate(*data)
            for patch in ({"pair": True}, {"pair": -1}, {"gold": "NO"}, {"gold": "Y"},
                          {"id": "bogus"}, {"flags": None}, {"matches": []}, {"extra": 1}):
                data = synthetic()
                data[idx]["intake"][0].update(patch)
                with self.subTest(idx=idx, patch=patch), self.assertRaises(ValueError):
                    score.evaluate(*data)
            data = synthetic()
            rows = data[idx]["intake"]
            rows[0]["id"] = rows[1]["id"]
            with self.assertRaises(ValueError):
                score.evaluate(*data)

    def test_inexact_coverage(self):
        for i in (2, 3, 4):
            for operation in ("duplicate", "missing", "replace", "drop_arm"):
                data = synthetic()
                rows = data[i]
                if operation == "duplicate":
                    rows.append(rows[0])
                if operation == "missing":
                    rows.pop()
                if operation == "replace":
                    rows[0] = rows[-1]
                if operation == "drop_arm":
                    rows[:] = [r for r in rows if r["arm"] != rows[0]["arm"]]
                with self.subTest(idx=i, mode=operation), self.assertRaises(ValueError):
                    score.evaluate(*data)

    def test_invalid_predictions(self):
        for idx in (2, 3, 4):
            patches = [dict(id=[]), dict(id="blind-1"), dict(arm="wrong"), dict(extra=0),
                       dict(margin=True), dict(margin=None), dict(margin="1"),
                       dict(margin=math.inf), dict(margin=-math.inf), dict(margin=math.nan),
                       dict(margin=10**400)]
            patches += ([dict(step=1), dict(step=3.0), dict(step=False)] if idx == 3
                        else [dict(step=25)])
            for patch in patches:
                data = synthetic()
                data[idx][0].update(patch)
                with self.subTest(idx=idx, patch=patch), self.assertRaises(ValueError):
                    score.evaluate(*data)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        data = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            inputs = [Path(tmp, name) for name in
                      ("train.json", "validation.json", "predictions.jsonl",
                       "fits.jsonl", "results.jsonl")]
            for path, obj in zip(inputs, data):
                text = json.dumps(obj) if path.suffix == ".json" else "".join(
                    json.dumps(r) + "\n" for r in obj)
                path.write_text(text, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "score.py", *inputs],
                                      capture_output=True, text=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(good.stdout, run().stdout)
            report = json.loads(good.stdout)
            hashes = report.pop("input_sha256")
            self.assertEqual(hashes, {p.stem: hashlib.sha256(p.read_bytes()).hexdigest()
                                      for p in inputs})
            self.assertEqual(report, score.evaluate(*data))
            for broken in ("", "\n", "{}", "NaN", "{", '{"id":1,"id":1}',
                           '{"id":"validation-intake-0","arm":"svd","margin":1e999}'):
                inputs[-1].write_text(broken, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertTrue(bad.stderr)
                self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
