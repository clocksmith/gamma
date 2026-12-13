"""Synthetic v10-shaped fixtures. Run with python3 -B -m unittest -v test_offset."""
import hashlib
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import score_offset as judge

SINGLES = ("intake", "appeal", "release")
JOINT = "intake+appeal"
TASKS = SINGLES + (JOINT,)
CENTERS = {"continued": 3, "schedule": -4, "svd": 0, "both": 2.5,
           "profile": 5, "paired": -3}
REFERENCES = ("continued", "schedule", "svd", "both")
CONTROLS = ("profile", "paired")


def metadata(split, task, count):
    return [dict(id=f"{split}-{task}-{i}", pair=i // 2, flags="A B",
                 gold="YES" if i % 2 == 0 else "NO",
                 matches=[[t, 0] for t in task.split("+")])
            for i in range(count)]


def synthetic():
    train = {t: metadata("train", t, 8) for t in SINGLES}
    val = {t: metadata("validation", t, 16) for t in TASKS}
    archived, ref_fit, ref_val, fit, results = [], [], [], [], []
    for rows in train.values():
        for row in rows:
            for arm, center in CENTERS.items():
                for step in (0, 3, 25):
                    margin = center + (2 if row["gold"] == "YES" else -2)
                    (fit if arm in CONTROLS else ref_fit).append(
                        dict(id=row["id"], step=step, arm=arm, margin=margin if step == 25 else 0))
    for i, (task, rows) in enumerate(val.items()):
        wins = {"base": 2, "rank4": 3, "icl4": (5, 1, 3, 7)[i], "icl8": (1, 4, 3, 7)[i]}
        for row in rows:
            for arm, count in wins.items():
                vote = int(row["gold"] == "YES" and row["pair"] < count)
                archived.append(dict(id=row["id"], arm=arm, margin=vote))
            for arm, center in CENTERS.items():
                cutoff = 0 if task == JOINT else center
                count = 4 if arm in CONTROLS and task != JOINT else 3
                vote = int(row["gold"] == "YES" and row["pair"] < count)
                (results if arm in CONTROLS else ref_val).append(
                    dict(id=row["id"], arm=arm, margin=cutoff + vote))
    return train, val, archived, ref_fit, ref_val, fit, results


def set_margin(rows, uid, arm, value, step=None):
    [row] = [r for r in rows if (r["id"], r["arm"], r.get("step")) == (uid, arm, step)]
    row["margin"] = value


def set_wins(rows, task, arm, count):
    center = 0 if task == JOINT else CENTERS.get(arm, 0)
    for pair in range(8):
        set_margin(rows, f"validation-{task}-{pair * 2}", arm, center + int(pair < count))


class ScoringTests(unittest.TestCase):
    def test_all_six_arms_at_step_25_and_aggregate_boundaries(self):
        args = synthetic()
        self.assertEqual(list(map(len, args[2:])), [256, 288, 256, 144, 128])
        report = judge.evaluate(*args)
        self.assertTrue(report["blind_locked"])
        self.assertFalse(report["training_authorized"])
        self.assertEqual(report["step"], 25)
        self.assertEqual(set(report["arms"]), set(CENTERS))
        self.assertEqual(set(report["qualification"]), set(CONTROLS))
        self.assertEqual(report["best_icl_correct"], {"intake": 13, "appeal": 12, "release": 11})
        for arm, center in CENTERS.items():
            result = report["arms"][arm]
            for t in SINGLES:
                fit = result["fit"][t]
                self.assertEqual(fit["offset"], -center)
                self.assertEqual(fit["adjusted"]["ordered"], 4)
                self.assertEqual(fit["adjusted"]["complete_pairs"], 4)
                self.assertEqual(fit["adjusted"]["correct"], 8)
                self.assertAlmostEqual(fit["adjusted"]["bce"], math.log1p(math.exp(-2)), places=14)
                val = result["validation"][t]
                self.assertEqual(val["offset"], -center)
                self.assertEqual(val["adjusted"]["complete_pairs"], 4 if arm in CONTROLS else 3)
                self.assertEqual(val["adjusted"]["ordered"], val["raw"]["ordered"])
            joint = result["validation"][JOINT]
            self.assertEqual(joint["offset"], 0)
            self.assertEqual(joint["raw"], joint["adjusted"])
            self.assertEqual(joint["adjusted"]["complete_pairs"], 3)
        for arm in CONTROLS:
            q = report["qualification"][arm]
            self.assertTrue(q["fit_gate"])
            self.assertTrue(q["transfer_gate"])
            self.assertTrue(q["qualified"])
            self.assertEqual(q["single_complete_gain"], 3)
            self.assertEqual(q["single_correct"], 36)
            self.assertEqual(q["best_icl_sum"], 36)
            self.assertEqual(q["complete_gains"][JOINT], 0)
            val = report["arms"][arm]["validation"]
            self.assertEqual(val["single_total"]["adjusted"]["pairs"], 24)
            self.assertEqual(val["single_total"]["adjusted"]["complete_pairs"], 12)
            self.assertEqual(val["overall"]["adjusted"]["complete_pairs"], 15)
            # One task below its best ICL is fine when the sum reaches the floor.
            self.assertEqual(val["intake"]["adjusted"]["correct"], 12)

    def test_corrected_and_broken_use_both_adjusted_votes(self):
        data = synthetic()
        set_margin(data[6], "validation-intake-0", "profile", 5)
        set_margin(data[6], "validation-intake-1", "profile", 6)
        report = judge.evaluate(*data)
        intake = report["arms"]["profile"]["validation"]["intake"]
        self.assertEqual(intake["raw"]["complete_pairs"], 0)
        self.assertEqual(intake["adjusted"]["complete_pairs"], 3)
        diff = intake["vs_continued_adjusted"]
        self.assertEqual(diff["corrected_ids"], ["validation-intake-6"])
        self.assertEqual(diff["broken_ids"], ["validation-intake-0", "validation-intake-1"])
        self.assertEqual(diff["correct_gain"], -1)
        self.assertEqual(diff["complete_gain"], 0)
        same = report["arms"]["continued"]["validation"]["overall"]["vs_continued_adjusted"]
        self.assertEqual(same, dict(complete_gain=0, correct_gain=0, broken_ids=[], corrected_ids=[]))

    def test_no_fit_assignment_or_validation_dependence_in_offsets(self):
        data = synthetic()
        before = judge.evaluate(*data)
        for rows in data[0].values():
            for row in rows:
                row["gold"] = "YES" if row["gold"] == "NO" else "NO"
        for row in data[3] + data[5]:
            if row["step"] != 25:
                row["margin"] = 50
        after = judge.evaluate(*data)
        for arm in CENTERS:
            self.assertEqual(before["arms"][arm]["validation"], after["arms"][arm]["validation"])
            for t in SINGLES:
                self.assertEqual(before["arms"][arm]["fit"][t]["offset"],
                                 after["arms"][arm]["fit"][t]["offset"])
        for r in data[6]:
            r["margin"] += 500
        changed = judge.evaluate(*data)
        for arm in CENTERS:
            self.assertEqual(after["arms"][arm]["fit"], changed["arms"][arm]["fit"])

    def test_tanh_saturation_and_large_bce(self):
        margins = [1000] * 4 + [-1000] * 3 + [-3000]
        self.assertAlmostEqual(judge.offset(margins), .5 * math.log(4 / 3), places=12)
        self.assertEqual(judge.offset([2] * 8), -2)
        pairs = [(0, 1)] * 4
        self.assertEqual(judge.bce(pairs, [1e308, -1e308], 0), 0)
        self.assertEqual(judge.bce(pairs, [-1e308, 1e308], 0), 1e308)
        self.assertTrue(math.isfinite(judge.bce(pairs, [1e308, 1e308], 1e308)))

    def test_order_independent(self):
        data = synthetic()
        result = judge.evaluate(*data)
        rng = random.Random(114)
        for rows in [*data[0].values(), *data[1].values(), *data[2:]]:
            rng.shuffle(rows)
        self.assertEqual(judge.evaluate(*data), result)


class NegativeGateTests(unittest.TestCase):
    def test_each_transfer_check_blocks_in_isolation(self):
        for check in ("single_complete_gain_at_least_3", "no_single_complete_decline",
                      "single_correct_at_least_best_icl_sum", "no_joint_complete_decline"):
            with self.subTest(check=check):
                data = synthetic()
                if check == "single_complete_gain_at_least_3":
                    set_wins(data[4], "appeal", "continued", 4)
                elif check == "no_single_complete_decline":
                    set_wins(data[4], "intake", "continued", 5)
                    set_wins(data[4], "appeal", "continued", 1)
                elif check == "single_correct_at_least_best_icl_sum":
                    set_wins(data[2], "release", "icl8", 4)
                else:
                    set_wins(data[6], JOINT, "profile", 2)
                report = judge.evaluate(*data)
                q = report["qualification"]["profile"]
                self.assertEqual([k for k, ok in q["transfer_checks"].items() if not ok], [check])
                self.assertTrue(q["fit_gate"])
                self.assertFalse(q["transfer_gate"])
                self.assertFalse(q["qualified"])
                self.assertIn("validation", report["arms"]["profile"])
                if check == "no_joint_complete_decline":
                    self.assertTrue(report["qualification"]["paired"]["qualified"])

    def test_aggregate_cannot_hide_an_unordered_task(self):
        for task in SINGLES:
            data = synthetic()
            for i in (0, 1):
                set_margin(data[5], f"train-{task}-{i}", "paired", -3, 25)
            report = judge.evaluate(*data)
            q = report["qualification"]["paired"]
            self.assertEqual(q["fit_checks"][task], {"ordered_4_of_4": False, "bce_below_0_35": True})
            self.assertFalse(q["fit_gate"])
            self.assertTrue(q["transfer_gate"])
            self.assertFalse(q["qualified"])
            self.assertTrue(report["qualification"]["profile"]["qualified"])

    def test_strict_bce_boundary_each_task(self):
        for task in SINGLES:
            for diff in (-1e-7, 0, 1e-7):
                data = synthetic()
                z = -math.log(math.expm1(.35)) + diff
                for i in range(8):
                    set_margin(data[5], f"train-{task}-{i}", "profile", (-1)**i * z, 25)
                for row in data[6]:
                    if row["arm"] == "profile" and row["id"].startswith(f"validation-{task}-"):
                        row["margin"] -= CENTERS["profile"]
                report = judge.evaluate(*data)
                q = report["qualification"]["profile"]
                if diff == 0:
                    self.assertEqual(report["arms"]["profile"]["fit"][task]["adjusted"]["bce"], .35)
                self.assertTrue(q["fit_checks"][task]["ordered_4_of_4"])
                self.assertEqual(q["fit_gate"], diff > 0)
                self.assertTrue(q["transfer_gate"])
                self.assertEqual(q["qualified"], diff > 0)


class BadInputTests(unittest.TestCase):
    def test_mixed_duplicate_missing_unknown_nonfinite_and_extra_rows(self):
        args = synthetic()
        for idx in range(2, 7):
            orig = args[idx]
            other = "profile" if idx < 5 else "continued"
            patches = [dict(id="unknown"), dict(id=[]), dict(arm=other), dict(extra=1),
                       dict(margin="1"), dict(margin=True), dict(margin=math.inf),
                       dict(margin=-math.inf), dict(margin=math.nan), dict(margin=10**400)]
            patches += ([dict(step=1), dict(step=True), dict(step=3.0)] if idx in (3, 5)
                        else [dict(step=25)])
            invalid = [orig[1:], orig[:-1], orig + orig[:1], [orig[-1]] + orig[1:], orig + [None],
                       [r for r in orig if r["arm"] != orig[0]["arm"]]]
            invalid += [[dict(orig[0], **patch)] + orig[1:] for patch in patches]
            if idx in (3, 5):
                invalid += [[r for r in orig if r["step"] != step] for step in (0, 3, 25)]
            for i, bad in enumerate(invalid):
                modified = list(args)
                modified[idx] = bad
                with self.subTest(file=idx, case=i), self.assertRaises(ValueError):
                    judge.evaluate(*modified)

    def test_malformed_pairs(self):
        for index in (0, 1):
            for patch in (dict(id="unknown"), dict(gold="NO"), dict(pair=False),
                          dict(pair=-1), dict(matches=[]), dict(flags=None), dict(extra=1)):
                args = synthetic()
                args[index]["intake"][0].update(patch)
                with self.assertRaises(ValueError):
                    judge.evaluate(*args)
            args = synthetic()
            del args[index]["release"]
            with self.assertRaises(ValueError):
                judge.evaluate(*args)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, x) for x in ("train.json", "validation.json", "predictions.jsonl",
                     "reference_fits.jsonl", "reference_results.jsonl", "fits.jsonl", "results.jsonl")]
            for path, rows in zip(paths, args):
                raw = json.dumps(rows) if path.suffix == ".json" else "".join(
                    json.dumps(row) + "\n" for row in rows)
                path.write_text(raw, encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "score_offset.py", *paths],
                                      text=True, capture_output=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(run().stdout, good.stdout)
            report = json.loads(good.stdout)
            self.assertEqual(report.pop("input_sha256"),
                             {p.stem: hashlib.sha256(p.read_bytes()).hexdigest() for p in paths})
            self.assertEqual(report, judge.evaluate(*args))
            for bad in ("", "\n", "{}", '{"id":1,"id":2}', "NaN", "{",
                        '{"id":"validation-intake-0","arm":"paired","margin":1e999}'):
                paths[-1].write_text(bad, encoding="utf-8")
                proc = run()
                self.assertEqual(proc.returncode, 2)
                self.assertEqual(proc.stdout, "")
                self.assertTrue(proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)


if __name__ == "__main__":
    unittest.main()
