"""Synthetic validation only. Run python3 -B -m unittest -v test_judge.py."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import judge


def fixture():
    prompts = {}
    for task, letter in zip(judge.SINGLES, "ABC"):
        lines = [f"{task.capitalize()} table (first match wins):",
                 f"{letter} & !J -> YES", f"{letter} -> NO"]
        lines += [f"{x} & J -> NO" for x in "ABCDEFGHI"]
        prompts[task] = "\n".join(lines + ["otherwise -> NO"])
    prompts[judge.COMPOSED] = prompts["intake"] + "\n\n" + prompts["appeal"] + "\nUse both."
    train, valid, preds = {}, {}, []
    pair_id = 0
    for split, tasks, count in [(train, judge.SINGLES, 4), (valid, judge.TASKS, 8)]:
        for task, toggle in zip(tasks, "ABCA"):
            rows = split[task] = []
            for pair in range(count):
                bits = ["DEFGHI"[k] for k in range(6) if (pair_id >> k) & 1]
                if task == judge.COMPOSED:
                    bits.append("B")
                for yes in (False, True):
                    uid = str(2 * pair_id + int(yes))
                    flags = bits + ([toggle] if yes else [])
                    rows.append(dict(id=uid, pair=pair, flags=" ".join(flags),
                                     gold="YES" if yes else "NO", matches=["deliberately ignored"]))
                pair_id += 1
    for task, rows in valid.items():
        for i, row in enumerate(rows):
            for arm, hits in dict(base=8, icl4=8, icl8=9, rank4=12).items():
                yes = (i < hits) == (row["gold"] == "YES")
                preds.append(dict(id=row["id"], arm=arm, margin=0.5 if yes else 0))
    return prompts, train, valid, preds


def change_arm(data, task, arm, correct):
    rows = data[2][task]
    by_id = {row["id"]: i for i, row in enumerate(rows)}
    for pred in data[3]:
        if pred["arm"] == arm and pred["id"] in by_id:
            i = by_id[pred["id"]]
            yes = (i in correct) == (rows[i]["gold"] == "YES")
            pred["margin"] = 1 if yes else -1


class Rules(unittest.TestCase):
    def test_first_match_negation_default_and_composition(self):
        tables = judge.parse_prompts(fixture()[0])
        for flags, result in [("A", True), ("AJ", False), ("", False), ("B", False)]:
            self.assertIs(judge.explicit_decision(tables["intake"], set(flags)), result)
        for flags, result in [("A", False), ("B", False), ("AB", True), ("ABJ", False)]:
            self.assertIs(judge.explicit_decision(tables[judge.COMPOSED], set(flags)), result)

    def test_bad_tables(self):
        for before, after in [("otherwise -> NO", ""), ("A -> NO", "A -> YES\nA -> NO"),
                              ("A -> NO", ""), ("A -> NO", "A & !A -> NO"), ("A -> NO", "K -> YES"),
                              ("A -> NO", "unknown"), ("A -> NO", "A -> YES"),
                              ("otherwise -> NO", "otherwise -> NO\nA -> YES")]:
            data = fixture()
            prompts = data[0]
            prompts["intake"] = prompts["intake"].replace(before, after)
            with self.subTest(after=after), self.assertRaises(ValueError):
                judge.score(*data)

    def test_disjointness_pair_and_label_validation(self):
        for split in [1, 2]:
            for field, value in [("id", "1"), ("flags", "A A"), ("flags", "AB"),
                                 ("flags", "K"), ("flags", "J I H"), ("pair", True),
                                 ("pair", 5), ("gold", "YES"), ("gold", True)]:
                data = fixture()
                data[split]["intake"][0][field] = value
                with self.subTest(split=split, field=field, value=value), self.assertRaises(ValueError):
                    judge.score(*data)
        data = fixture()
        data[2]["intake"][:2] = [dict(r, id=str(1000 + i)) for i, r in enumerate(data[1]["intake"][:2])]
        with self.assertRaisesRegex(ValueError, "repeated flag set"):
            judge.score(*data)
        data = fixture()
        data[1]["intake"][1].update(flags="J", gold="NO")
        with self.assertRaisesRegex(ValueError, "opposite labels"):
            judge.score(*data)

    def test_invalid_predictions(self):
        for field, value in [("arm", "icl4"), ("arm", "other"), ("id", "0"), ("id", None),
                             ("margin", True), ("margin", "1"), ("margin", None),
                             ("margin", float("inf")), ("margin", float("nan"))]:
            data = fixture()
            data[3][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(ValueError):
                judge.score(*data)
        for change in (lambda d: d[3].pop(), lambda d: d[3][0].pop("margin"),
                       lambda d: d[1].pop("release"), lambda d: d[2]["appeal"].pop()):
            data = fixture()
            change(data)
            with self.assertRaises(ValueError):
                judge.score(*data)


class Screen(unittest.TestCase):
    def test_all_four_and_counts(self):
        data = fixture()
        result = judge.score(*data)
        self.assertTrue(result["pass_all_four"])
        self.assertFalse(result["unseal_authorized"])
        for task, row in result["tasks"].items():
            self.assertEqual(row["rank4_over_base_pp"], 25)
            self.assertEqual(row["rank4_over_best_icl_pp"], 18.75)
            self.assertEqual(row["explicit_rule"]["correct"], 16)
            self.assertEqual(row["arms"]["base"]["complete_pairs"], 4)
            self.assertEqual(row["arms"]["rank4"]["complete_pairs"], 6)
            self.assertEqual(row["arms"]["rank4"]["changed_ids_vs_base"],
                             [r["id"] for r in data[2][task][8:12]])
        for split in data[1:3]:
            for rows in split.values():
                rows.reverse()
        data[3].reverse()
        self.assertEqual(result, judge.score(*data))

    def test_base_cutoffs(self):
        for hits, expected in [(3, False), (4, True), (8, True), (9, False)]:
            data = fixture()
            change_arm(data, "appeal", "base", range(hits))
            change_arm(data, "appeal", "rank4", range(16))
            self.assertIs(judge.score(*data)["pass_all_four"], expected)
        for direction in (0, 1):
            data = fixture()
            change_arm(data, "appeal", "base", range(direction, 16, 2))
            out = judge.score(*data)
            self.assertFalse(out["tasks"]["appeal"]["base_bidirectional_errors"])
            self.assertFalse(out["pass_all_four"])

    def test_lift_and_stronger_icl(self):
        for task in judge.TASKS:
            for arm in ("icl4", "icl8"):
                data = fixture()
                change_arm(data, task, arm, range(10))
                out = judge.score(*data)
                self.assertFalse(out["pass_all_four"])
                self.assertEqual(out["tasks"][task]["strongest_icl"], [arm])
                self.assertFalse(out["tasks"][task]["icl_lift_pass"])
            data = fixture()
            change_arm(data, task, "rank4", range(11))
            change_arm(data, task, "icl8", range(8))
            out = judge.score(*data)
            self.assertFalse(out["pass_all_four"])
            self.assertFalse(out["tasks"][task]["base_lift_pass"])
            self.assertTrue(out["tasks"][task]["icl_lift_pass"])

    def test_cli(self):
        data = fixture()
        with tempfile.TemporaryDirectory(dir=".") as tmp:
            paths = [Path(tmp) / name for name in ("prompts.json", "train.json", "validation.json", "predictions.jsonl")]
            for path, obj in zip(paths[:3], data[:3]):
                path.write_text(json.dumps(obj))
            paths[3].write_text("".join(json.dumps(r) + "\n" for r in data[3]).replace("0.5", "1e-400"))
            cmd = [sys.executable, "judge.py", *paths]
            result = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(json.loads(result.stdout), judge.score(*data))
            for invalid in ('{"arm":0,"arm":1}', '[broken', 'null', ''):
                paths[3].write_text(invalid)
                result = subprocess.run(cmd, capture_output=True, text=True)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
