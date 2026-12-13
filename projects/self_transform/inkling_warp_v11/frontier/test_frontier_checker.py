"""Synthetic-only checks. Run python3 -B -m unittest -v test_frontier_checker."""
from itertools import permutations, product
import json
import math
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import unittest

import verify_frontier as judge

GROUPS = ("solo-S2", "solo-S4", "binding-S2", "binding-S4", "binding-S1")
SOURCES = ("plain_lora", "svd_lora", "both")
METRICS = ("correct", "complete", "ordered")


def brute(pairs, points):
    """Enumerate every total order of distinct coordinate tuples and every cut."""
    classes = sorted(set(points.values()))
    best = dict(correct=0, complete=0, ordered=0)
    for order in permutations(classes):
        rank = {x: i for i, x in enumerate(order)}
        if any(rank[u] > rank[v] and all(x <= y for x, y in zip(u, v))
               for u in classes for v in classes):
            continue
        positions = [(rank[points[p]], rank[points[n]]) for p, n in pairs]
        best["ordered"] = max(best["ordered"], sum(p > n for p, n in positions))
        for cut in range(len(classes) + 1):
            votes = [(p >= cut, n < cut) for p, n in positions]
            best["correct"] = max(best["correct"], sum(a + b for a, b in votes))
            best["complete"] = max(best["complete"], votes.count((True, True)))
    return best


def coordinate(group, index, positive):
    if group == 0:
        # Each one-dimensional source sees only half the positive items
        # above the negatives. The maximum of both coordinates is perfect.
        return ((2, 0) if index < 8 else (0, 2)) if positive else (1, 1)
    if group == 1:
        return (0, 0)
    if group == 2:
        # Half the pairs demand each of two conflicting strict inequalities.
        return (1, 0) if positive == (index < 8) else (0, 1)
    if group == 3:
        return (0, 0) if positive else (1, 1)
    return (1, 1) if positive else (0, 0)


def synthetic():
    data, results, bounds, expected = [], [], {}, {}
    for j, g in enumerate(GROUPS):
        controls = ("fp16", "q16", "icl4", "icl8", "ridge", "contrast")
        controls += ("facts",) if j < 2 else ("role_ridge", "role_contrast", "focused")
        coords = {}
        for split, count in (("fit", 24), ("val", 16)):
            for i in range(count):
                for side, gold in enumerate(("YES", "NO")):
                    uid = f"{split}-{i}-{side}"
                    data.append(dict(group=g, id=uid, split=split, pair=i, gold=gold))
                    if split == "val":
                        coords[uid] = coordinate(j, i, not side)
                        for a in SOURCES[:2] + controls:
                            margin = coords[uid][SOURCES.index(a)] if a in SOURCES[:2] else 0
                            results.append(dict(group=g, id=uid, arm=a, margin=margin))
        bounds[g], expected[g] = {}, {}
        for source in SOURCES:
            if j == 0:
                counts = (32, 16, 16) if source == "both" else (24, 8, 8)
            elif j == 1 or j == 3:
                counts = (16, 0, 0)
            elif j == 2:
                counts = (16, 8, 8)
            else:
                counts = (32, 16, 16)
            witness = {}
            for uid, (x, y) in coords.items():
                s = y if source == "svd_lora" else x
                if j == 0:
                    s = (max(x, y) if source == "both" else s) - 1
                elif j == 3:
                    s = 0
                witness[uid] = s
            # For ordering only, translate the entire witness above zero.
            bounds[g][source] = {
                key: {"maximum": val, "scores": {uid: s + (5 if key == "ordered" else 0)
                                                 for uid, s in witness.items()}}
                for key, val in zip(METRICS, counts)
            }
            expected[g][source] = dict(zip(METRICS, counts))
    return data, results, bounds, expected


class OptimizationTests(unittest.TestCase):
    def test_all_four_item_binary_coordinate_tables(self):
        pairs = [(0, 1), (2, 3)]
        for points in product(tuple(product((0, 1), repeat=2)), repeat=4):
            coords = dict(enumerate(points))
            self.assertEqual(judge.maxima(pairs, judge.dominance(coords)), brute(pairs, coords), coords)

    def test_six_item_tables_against_total_orders(self):
        pairs = [(0, 1), (2, 3), (4, 5)]
        rng = random.Random(109)
        for width in (1, 2):
            for _ in range(60):
                coords = {i: tuple(rng.randrange(4) for _ in range(width)) for i in range(6)}
                self.assertEqual(judge.maxima(pairs, judge.dominance(coords)),
                                 brute(pairs, coords), coords)

    def test_three_way_strict_cycle_without_opposite_two_cycle(self):
        a, b, c = (0, 2), (1, 1), (2, 0)
        points = dict(enumerate((a, b, b, c, c, a)))
        pairs = [(0, 1), (2, 3), (4, 5)]
        self.assertEqual(judge.maxima(pairs, judge.dominance(points)),
                         {"correct": 3, "complete": 1, "ordered": 2})

    def test_zero_boundary_and_separate_optima(self):
        # The sole YES attainable without losing two negatives completes a
        # pair, while ordering counts ties strictly as failures.
        pairs = [(0, 1), (2, 3), (4, 5)]
        coords = dict(enumerate(((2,), (0,), (1,), (1,), (0,), (1,))))
        self.assertEqual(judge.maxima(pairs, judge.dominance(coords)),
                         {"correct": 4, "complete": 1, "ordered": 1})


class VerificationTests(unittest.TestCase):
    def test_full_shape_and_determinism(self):
        data, results, bounds, expected = synthetic()
        self.assertEqual((len(data), len(results)), (400, 1632))
        self.assertEqual(judge.verify(data, results, bounds), expected)
        rng = random.Random(48)
        rng.shuffle(data)
        rng.shuffle(results)
        self.assertEqual(judge.verify(data, results, bounds), expected)
        self.assertEqual(sum(len(obj) for g in expected.values() for obj in g.values()), 45)

    def test_feasible_but_suboptimal_witness_each_metric(self):
        for key, achievable in (("correct", 16), ("complete", 0), ("ordered", 0)):
            data, results, bounds, _ = synthetic()
            witness = bounds[GROUPS[-1]]["both"][key]
            witness["scores"] = dict.fromkeys(witness["scores"], 0)
            witness["maximum"] = achievable
            with self.subTest(metric=key), self.assertRaisesRegex(ValueError, "independent maximum"):
                judge.verify(data, results, bounds)

    def test_monotonicity_for_equal_points_and_strictly_dominated_points(self):
        data, results, bounds, _ = synthetic()
        # This negative remains correct, but equal inputs have unequal outputs.
        bounds[GROUPS[1]]["plain_lora"]["correct"]["scores"]["val-0-1"] = -1
        with self.assertRaisesRegex(ValueError, "dominance"):
            judge.verify(data, results, bounds)
        data, results, bounds, _ = synthetic()
        # In the reversed problem, every positive is dominated by every negative.
        witness = bounds[GROUPS[3]]["both"]["correct"]
        witness["scores"] = {uid: -1 if uid.endswith("-1") else 0 for uid in witness["scores"]}
        with self.assertRaisesRegex(ValueError, "dominance"):
            judge.verify(data, results, bounds)

    def test_unattained_claim_and_invalid_scores(self):
        for key in METRICS:
            data, results, bounds, _ = synthetic()
            witness = bounds[GROUPS[-1]]["both"][key]
            witness["scores"] = dict.fromkeys(witness["scores"], 0)
            with self.assertRaisesRegex(ValueError, "does not attain"):
                judge.verify(data, results, bounds)
        for bad in (True, 1.0, "1", None, math.nan, math.inf):
            data, results, bounds, _ = synthetic()
            bounds[GROUPS[0]]["plain_lora"]["correct"]["scores"]["val-0-0"] = bad
            with self.assertRaises(ValueError):
                judge.verify(data, results, bounds)

    def test_keys_and_types(self):
        for case in ("group", "source", "metric", "fields", "missing", "extra", "bool", "float"):
            data, results, bounds, _ = synthetic()
            g = bounds[GROUPS[0]]
            s = g["plain_lora"]
            record = s["complete"]
            if case == "group":
                del bounds[GROUPS[2]]
            elif case == "source":
                g["extra"] = {}
            elif case == "metric":
                del s["ordered"]
            elif case == "fields":
                record["other"] = 1
            elif case == "missing":
                del record["scores"]["val-0-0"]
            elif case == "extra":
                record["scores"]["fit-0-0"] = 1
            else:
                record["maximum"] = True if case == "bool" else 8.0
            with self.subTest(case=case), self.assertRaises(ValueError):
                judge.verify(data, results, bounds)

    def test_malformed_manifest_and_controls(self):
        data, results, bounds, _ = synthetic()
        for bad in (data[:-1], data[1:], data + data[:1], [dict(data[0], pair=True)] + data[1:],
                    [dict(data[0], id="val-0-0")] + data[1:], [dict(data[0], gold="NO")] + data[1:]):
            with self.assertRaises(ValueError):
                judge.verify(bad, results, bounds)
        broken = [results[1:], results[:-1], results + results[:1],
                  [r for r in results if r["arm"] != "focused"]]
        for patch in (dict(arm="invalid"), dict(arm="role_ridge"), dict(group=[]),
                      dict(id="fit-0-0"), dict(margin=math.nan), dict(margin=math.inf),
                      dict(margin=-math.inf), dict(margin=True), dict(margin="0"),
                      dict(margin=10**400), dict(extra=0)):
            broken.append([dict(results[0], **patch)] + results[1:])
        for bad in broken:
            with self.assertRaises(ValueError):
                judge.verify(data, bad, bounds)


class CliTests(unittest.TestCase):
    def test_cli(self):
        here = Path(__file__).resolve().parent
        data, results, bounds, expected = synthetic()
        with tempfile.TemporaryDirectory(dir=here) as tmp:
            paths = [Path(tmp, name) for name in ("manifest.json", "results.jsonl", "bounds.json")]
            paths[0].write_text(json.dumps(data), encoding="utf-8")
            paths[1].write_text("".join(json.dumps(r) + "\n" for r in results), encoding="utf-8")
            paths[2].write_text(json.dumps(bounds), encoding="utf-8")

            def run():
                return subprocess.run([sys.executable, "-B", here / "verify_frontier.py", *paths],
                                      capture_output=True, text=True, check=False)

            ok = run()
            self.assertEqual(ok.returncode, 0, ok.stderr)
            self.assertEqual(ok.stderr, "")
            self.assertEqual(ok.stdout, json.dumps(expected, separators=(",", ":")) + "\n")
            self.assertEqual(ok.stdout, run().stdout)
            for raw in ("", "{}", "{", "NaN", '{"x":{"scores":0,"scores":1}}'):
                paths[2].write_text(raw, encoding="utf-8")
                bad = run()
                self.assertEqual(bad.returncode, 2)
                self.assertEqual(bad.stdout, "")
                self.assertNotIn("Traceback", bad.stderr)


if __name__ == "__main__":
    unittest.main()
