"""Synthetic tests for the historical joint scoring rules."""
import itertools
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import score_joint as judge


JOINT = "intake+appeal"
ARCHIVE = ("base", "rank4", "icl4", "icl8")
CONTROLS = ("A", "B", "R", "AA", "AR", "BB", "BR", "RR")
ARMS = ("base", "AB", "BA") + CONTROLS


def uid(i):
    return f"validation-{JOINT}-{i}"


def synthetic(base=None, ab=None):
    if base is None:
        base = [-1, -.5, .5, 1] + [2, -2] * 6
    if ab is None:
        ab = [1, -.5, .5, -1] + base[4:]
    data, archive, rows = {}, [], []
    for task in ("intake", "appeal", "release", JOINT):
        data[task] = []
        for i in range(16):
            name = f"validation-{task}-{i}"
            data[task].append(dict(id=name, pair=i // 2, gold="YES" if i % 2 == 0 else "NO",
                                   flags="A B", matches=[[t, 1] for t in task.split("+")]))
            for arm in ARCHIVE:
                margin = 0
                if task == JOINT and arm in ("base", "rank4"):
                    margin = (base if arm == "base" else ab)[i]
                archive.append(dict(id=name, arm=arm, margin=margin))
    for i in range(16):
        for arm in ARMS:
            rows.append(dict(id=uid(i), arm=arm, margin=(ab if arm in ("AB", "BA") else base)[i]))
    return data, archive, rows


def change(rows, arm, i, value):
    [row] = [r for r in rows if r["id"] == uid(i) and r["arm"] == arm]
    row["margin"] = value


class FamilyTests(unittest.TestCase):
    def test_full_families_and_costs_against_brute_force(self):
        # Compare every two-pair case with a grid of thresholds and independently
        # enumerated prediction vectors, including tied and constant logits.
        pairs = {0: (0, 1), 1: (2, 3)}
        ids = {0, 1, 2, 3}
        gold = {0, 2}
        for margins in itertools.product((-1, 0, 1), repeat=4):
            scores = dict(enumerate(margins))
            base_yes = {i for i in ids if scores[i] > 0}
            base_right = ids - (gold ^ base_yes)
            possible = {frozenset(i for i in ids if scores[i] > t)
                        for t in (-2, -1, -.5, 0, .5, 1, 2)}
            family = judge.patterns(pairs, scores, base_right)
            found = {frozenset(r["yes_ids"]) for r in family}
            self.assertEqual(possible, found)
            self.assertEqual(len(family), len(possible))
            costs = {}
            free_correct, free_complete, all_complete = [], [], []
            for yes in possible:
                right = ids - (gold ^ yes)
                lost = base_right - right
                complete = int({0, 1} <= right) + int({2, 3} <= right)
                all_complete.append(complete)
                if not lost:
                    free_correct.append(len(right))
                    free_complete.append(complete)
                for i in right - base_right:
                    costs.setdefault(i, []).append(len(lost))
            bounds = judge.threshold_summary(family)
            self.assertEqual(bounds["best_correct_no_loss"], max(free_correct))
            self.assertEqual(bounds["best_complete_no_loss"], max(free_complete))
            self.assertEqual(bounds["max_complete_ignoring_losses"], max(all_complete))
            for i, available in costs.items():
                witness = judge.fix_witness(family, i)
                self.assertEqual(witness["minimum_losses"], min(available))
                yes = set(family[witness["pattern"]]["yes_ids"])
                self.assertIn(i, ids - (gold ^ yes))
                self.assertEqual(set(witness["lost_ids"]), base_right & (gold ^ yes))
            for votes in itertools.product((False, True), repeat=4):
                arm = {i: int(votes[i]) for i in ids}
                predicted = {i for i in ids if votes[i]}
                report = judge.arm_report(pairs, arm, base_right, family)
                self.assertEqual(report["min_hamming_to_base_threshold"],
                                 min(len(predicted ^ yes) for yes in possible))

    def test_ties_as_a_block_and_zero_is_no(self):
        report = judge.evaluate(*synthetic([0] * 16, [1, 0] * 8))
        base = report["arms"]["base"]
        self.assertEqual(base["yes_ids"], [])
        self.assertEqual(base["correct"], 8)
        self.assertEqual(base["ordered"], 0)
        self.assertEqual(base["tied"], 8)
        patterns = report["base_thresholds"]["patterns"]
        self.assertEqual(len(patterns), 2)
        self.assertIsNone(patterns[0]["threshold"])
        self.assertEqual(len(patterns[0]["yes_ids"]), 16)
        self.assertEqual(patterns[1]["threshold"], 0)
        self.assertFalse(patterns[1]["yes_ids"])
        self.assertEqual(report["base_thresholds"]["max_complete_ignoring_losses"], 0)
        ab = report["arms"]["AB"]
        self.assertEqual(ab["min_hamming_to_base_threshold"], 8)
        self.assertEqual(ab["nearest_base_patterns"], [0, 1])
        for cost in ab["base_threshold_fix_costs"].values():
            self.assertEqual(cost["minimum_losses"], 8)
            self.assertEqual(set(cost["lost_ids"]), {uid(i) for i in range(1, 16, 2)})

    def test_distinct_no_loss_optima(self):
        base = [-.5, -1, -3, .5, -3, .5] + [2, -1] * 5
        bounds = judge.evaluate(*synthetic(base, base))["base_thresholds"]
        self.assertEqual(bounds["best_correct_no_loss"], 13)
        self.assertEqual(bounds["best_complete_no_loss"], 6)
        self.assertFalse(set(bounds["best_correct_no_loss_patterns"]) &
                         set(bounds["best_complete_no_loss_patterns"]))

    def test_unrestricted_can_exceed_no_loss(self):
        base = [0, -1, 0, -1, 0, -1, 1, 0] + [2, -2] * 4
        bounds = judge.evaluate(*synthetic(base, base))["base_thresholds"]
        self.assertEqual(bounds["best_complete_no_loss"], 5)
        self.assertEqual(bounds["max_complete_ignoring_losses"], 7)


class ComparisonTests(unittest.TestCase):
    def test_unique_and_specific_witnesses(self):
        data = synthetic()
        self.assertEqual(list(map(len, data)), [4, 256, 176])
        report = judge.evaluate(*data)
        self.assertTrue(report["blind_locked"])
        self.assertFalse(report["training_authorized"])
        self.assertEqual(set(report["arms"]), set(ARMS))
        self.assertEqual(set(report["archived"]), set(ARCHIVE))
        self.assertEqual(report["archived"]["rank4"], report["arms"]["AB"])
        self.assertEqual(report["archived"]["base"], report["arms"]["base"])
        base, ab = report["arms"]["base"], report["arms"]["AB"]
        self.assertEqual(base["correct"], 14)
        self.assertEqual(base["complete_pairs"], 6)
        self.assertEqual(base["ordered"], 6)
        self.assertEqual(base["complete_pair_ids"], list(range(2, 8)))
        self.assertEqual(set(base["complete_ids"]), {uid(i) for i in range(4, 16)})
        self.assertEqual(ab["accuracy"], 1)
        self.assertEqual(ab["complete_pairs"], 8)
        self.assertEqual(ab["ordered"], 8)
        self.assertEqual(ab["corrected_ids"], [uid(0), uid(3)])
        self.assertEqual(ab["min_hamming_to_base_threshold"], 2)
        for fixed, lost in [(0, 1), (3, 2)]:
            witness = ab["base_threshold_fix_costs"][uid(fixed)]
            self.assertEqual(witness["minimum_losses"], 1)
            self.assertEqual(witness["lost_ids"], [uid(lost)])
        self.assertTrue(report["criteria"]["unique_to_mixture"])
        self.assertTrue(report["criteria"]["strong_unique_to_mixture"])
        self.assertEqual(report["criteria"]["matching_or_better_counterexamples"], [])

    def test_each_listed_counterfactual_can_block_and_ba_is_excluded(self):
        for arm in CONTROLS:
            args = synthetic()
            change(args[2], arm, 0, 1)
            change(args[2], arm, 3, -1)
            criteria = judge.evaluate(*args)["criteria"]
            self.assertFalse(criteria["unique_to_mixture"])
            self.assertFalse(criteria["strong_unique_to_mixture"])
            for key in ("zero_loss_covering_counterexamples", "matching_or_better_counterexamples",
                        "accuracy_and_completion_ties", "identical_prediction_sets"):
                self.assertEqual(criteria[key], [arm])

    def test_clean_superset_blocks(self):
        base = [-1, -.5, .5, 1, -2, -2] + [2, -2] * 5
        args = synthetic(base)
        for i, m in [(0, 1), (3, -1), (4, 1)]:
            change(args[2], "AA", i, m)
        criteria = judge.evaluate(*args)["criteria"]
        self.assertEqual(criteria["zero_loss_covering_counterexamples"], ["AA"])
        self.assertEqual(criteria["accuracy_and_completion_ties"], [])
        self.assertFalse(criteria["unique_to_mixture"])

    def test_different_fixes_and_lossy_match_fail_only_strong_gate(self):
        base = [-1, -.5, .5, 1, -2, -2, -2, -2] + [2, -2] * 4
        data = synthetic(base)
        for arm in ("R", "BR"):
            for i in (4, 6):
                change(data[2], arm, i, 1)
        change(data[2], "BR", 0, 1)
        change(data[2], "BR", 9, 1)
        report = judge.evaluate(*data)
        self.assertEqual(report["arms"]["BR"]["lost_ids"], [uid(9)])
        self.assertEqual(report["arms"]["R"]["lost"], 0)
        criteria = report["criteria"]
        self.assertTrue(criteria["unique_to_mixture"])
        self.assertFalse(criteria["strong_unique_to_mixture"])
        self.assertEqual(criteria["zero_loss_covering_counterexamples"], [])
        self.assertEqual(criteria["matching_or_better_counterexamples"], ["BR", "R"])
        self.assertEqual(criteria["accuracy_and_completion_ties"], ["BR", "R"])
        self.assertEqual(criteria["identical_prediction_sets"], [])

    def test_no_fix_or_any_loss_prevents_uniqueness(self):
        base = [-1, -.5, .5, 1] + [2, -2] * 6
        for ab in (base, [1, 1, .5, -1] + base[4:]):
            criteria = judge.evaluate(*synthetic(base, ab))["criteria"]
            self.assertFalse(criteria["ab_has_fix_and_zero_losses"])
            self.assertFalse(criteria["unique_to_mixture"])
            self.assertFalse(criteria["strong_unique_to_mixture"])

    def test_ba_numerical_check_and_zero_crossing(self):
        args = synthetic()
        change(args[2], "BA", 0, 0)
        change(args[2], "BA", 1, 0)
        change(args[2], "BA", 2, -2)
        report = judge.evaluate(*args)
        comparison = report["ab_vs_ba"]
        self.assertEqual(comparison["max_abs_logit_difference"], 2.5)
        self.assertEqual(comparison["sign_changes"], 2)
        self.assertEqual(comparison["sign_change_ids"], [uid(0), uid(2)])
        self.assertEqual(comparison["ternary_sign_change_ids"], [uid(0), uid(1), uid(2)])
        self.assertTrue(report["criteria"]["strong_unique_to_mixture"])

    def test_shuffled_rows_and_nonjoint_logits_do_not_affect_report(self):
        args = synthetic()
        expected = judge.evaluate(*args)
        rng = random.Random(43)
        for row in args[1]:
            if JOINT not in row["id"]:
                row["margin"] = rng.uniform(-50, 50)
        for rows in [*args[0].values(), *args[1:]]:
            rng.shuffle(rows)
        self.assertEqual(judge.evaluate(*args), expected)


class InputTests(unittest.TestCase):
    def test_exact_archive_identity(self):
        for arm in ("AB", "base"):
            data = synthetic()
            change(data[2], arm, 4, math.nextafter(2, math.inf))
            with self.assertRaisesRegex(ValueError, "differs from archived"):
                judge.evaluate(*data)

    def test_bad_records_and_coverage(self):
        args = synthetic()
        for idx in (1, 2):
            orig = args[idx]
            invalid = [orig[1:], orig[:-1], orig + orig[:1], [orig[-1]] + orig[1:],
                       [row for row in orig if row["arm"] != orig[0]["arm"]], [None] + orig]
            for patch in (dict(arm="bad"), dict(id="unknown"), dict(id=[]), dict(extra=1),
                          dict(margin="1"), dict(margin=True), dict(margin=None),
                          dict(margin=math.inf), dict(margin=-math.inf), dict(margin=math.nan),
                          dict(margin=10**400)):
                invalid.append([dict(orig[0], **patch)] + orig[1:])
            if idx == 2:
                invalid.append([dict(orig[0], id="validation-appeal-0")] + orig[1:])
            for bad in invalid:
                new = list(args)
                new[idx] = bad
                with self.assertRaises(ValueError):
                    judge.evaluate(*new)

    def test_bad_metadata(self):
        for task in ("release", JOINT):
            for patch in (dict(id="unknown"), dict(gold="NO"), dict(pair=False),
                          dict(pair=-1), dict(matches=[]), dict(flags=None), dict(extra=1)):
                args = synthetic()
                args[0][task][0].update(patch)
                with self.assertRaises(ValueError):
                    judge.evaluate(*args)
            args = synthetic()
            del args[0][task]
            with self.assertRaises(ValueError):
                judge.evaluate(*args)

    def test_cli(self):
        here = Path(__file__).resolve().parent
        args = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in
                     ("validation.json", "predictions.jsonl", "ablation.jsonl")]
            for path, obj in zip(paths, args):
                path.write_text(json.dumps(obj) if path.suffix == ".json"
                                else "".join(json.dumps(r) + "\n" for r in obj), encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "score_joint.py", *paths],
                                      capture_output=True, text=True, check=False)

            good = run()
            self.assertEqual(good.returncode, 0, good.stderr)
            self.assertEqual(good.stderr, "")
            self.assertEqual(run().stdout, good.stdout)
            self.assertEqual(json.loads(good.stdout), judge.evaluate(*args))
            for raw in ("", "\n", "{", "NaN", '{"id":1,"id":1}',
                        '{"id":"validation-intake+appeal-0","arm":"A","margin":1e999}'):
                paths[-1].write_text(raw, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
