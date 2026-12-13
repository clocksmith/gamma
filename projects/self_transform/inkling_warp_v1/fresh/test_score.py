"""All input fixtures are synthetic. No data outside this directory is used."""
import json
import subprocess
import sys
import tempfile
import unittest
from fractions import Fraction
from pathlib import Path

import score

HERE = Path(__file__).resolve().parent


class MetricTests(unittest.TestCase):
    def test_json(self):
        for raw in ('"bytes=01-20"', '  "\\u0062ytes=01-20"\n'):
            m = score.primary(raw, "bytes=01-20")
            self.assertTrue(m["exact"] and m["valid_bare_range"] and m["ordered_endpoints"])
            self.assertFalse(m["unquoted_raw_range"])
        for raw in ('bytes=01-20', '["bytes=01-20"]', '{"x":"bytes=01-20"}',
                    '"bytes=01-20"\n.', '"bytes=01-20" ""', '" bytes=01-20"',
                    'null', 'true', 'NaN', '42', '', '"bytes=０１-20"'):
            m = score.primary(raw, "bytes=01-20")
            self.assertFalse(m["exact"] or m["valid_bare_range"], raw)
        self.assertTrue(score.primary("bytes=01-20", "bytes=01-20")["unquoted_raw_range"])
        m = score.primary('"bytes=1-20"', "bytes=01-20")
        self.assertTrue(m["valid_bare_range"])
        self.assertFalse(m["exact"] or m["ordered_endpoints"])

    def test_runs(self):
        for raw in ("1 then 20", "20 1 9 20 7", '{"first":1,"second":20}'):
            self.assertTrue(score.primary(raw, "bytes=1-20")["ordered_endpoints"])
        for raw in ("11 20", "1 200", "20 1", "120", "01 20"):
            self.assertFalse(score.primary(raw, "bytes=1-20")["ordered_endpoints"])
        self.assertFalse(score.primary("1", "bytes=1-1")["ordered_endpoints"])
        self.assertTrue(score.primary("1 1", "bytes=1-1")["ordered_endpoints"])

    def test_paired(self):
        self.assertEqual(score.sign_p(0, 0), 1)
        self.assertEqual(score.sign_p(0, 3), 1)
        self.assertEqual(score.sign_p(7, 1), Fraction(9, 256))
        self.assertEqual(score.sign_p(24, 0), Fraction(1, 2**24))
        self.assertEqual(score.holm({"a":Fraction(1, 64), "b":Fraction(1, 64)}),
                         {"a":Fraction(1, 32), "b":Fraction(1, 32)})
        self.assertEqual(score.holm({"a":Fraction(9, 10), "b":Fraction(4, 5)}),
                         {"a":1, "b":1})


class Integration(unittest.TestCase):
    def setUp(self):
        self.cases = []
        self.rows = []
        for task in (*score.TASKS, "retention"):
            for i in range(8 if task == "retention" else 24):
                self.cases.append({"id":f"{task}-{i}", "task":task,
                                   "messages":[{"role":"user", "content":"synthetic"}],
                                   "expected":"yes" if task == "retention" else f"bytes={i}-{100+i}"})
        for t, task in enumerate(score.TASKS):
            for arm, correct in (("base",4), ("lora",16), ("trajectory",11-t)):
                for case in self.cases:
                    if case["task"] not in (task, "retention"):
                        continue
                    i = int(case["id"].split("-")[-1])
                    if case["task"] == "retention":
                        text = " yes\n" if i < 7 else '"yes"'
                    else:
                        text = json.dumps(case["expected"]) if i < correct else "wrong"
                    self.rows.append({"id":case["id"], "task":task, "arm":arm, "text":text})

    def change(self, task, arm, i, correct, retention=False):
        key = f"{'retention' if retention else task}-{i}"
        expected = next(c["expected"] for c in self.cases if c["id"] == key)
        row = next(r for r in self.rows if (r["task"], r["arm"], r["id"]) == (task, arm, key))
        row["text"] = (expected if retention else json.dumps(expected)) if correct else ""

    def run_cli(self, status=2, extra=""):
        with tempfile.TemporaryDirectory(dir=HERE) as d:
            cases, preds = Path(d)/"cases.json", Path(d)/"predictions.jsonl"
            cases.write_text(json.dumps(self.cases), encoding="utf8")
            preds.write_text("".join(json.dumps(r)+"\n" for r in self.rows[::-1])+extra, encoding="utf8")
            p = subprocess.run([sys.executable, "-B", str(HERE/"score.py"), str(cases), str(preds)],
                               capture_output=True, text=True)
            self.assertEqual(p.returncode, status, p.stderr or p.stdout[:200])
            report = json.loads(p.stdout)
            self.assertIs(report["passed"], status == 0)
            self.assertEqual("error" in report, status == 2)
            return report.get("tasks")

    def test_pass(self):
        first, second = score.TASKS
        r = self.run_cli(0)
        for t in score.TASKS:
            self.assertTrue(r[t]["passed"])
            self.assertEqual(r[t]["counts"]["base"]["retention_exact"], 7)
            self.assertEqual(r[t]["trajectory_vs_base_sign_test"]["holm_adjusted_p"], 1/64)
        self.assertEqual(r[second]["counts"]["trajectory"]["exact"], 10)
        self.assertEqual(r[first]["comparisons"]["trajectory_vs_base"]["primary"]["corrections"],
                         sorted(f"{first}-{i}" for i in range(4,11)))
        self.assertEqual(r[second]["comparisons"]["trajectory_vs_lora"]["primary"]["regressions"],
                         [f"{second}-{i}" for i in range(10,16)])

    def test_holm_failure(self):
        self.change(score.TASKS[0], "trajectory", 10, False)
        for report in self.run_cli(1).values():
            self.assertFalse(report["checks"]["holm_p_at_most_0.025"])
            self.assertEqual(report["trajectory_vs_base_sign_test"]["holm_adjusted_p"], 1/32)

    def test_retention_swap(self):
        task = score.TASKS[0]
        self.change(task, "trajectory", 0, False, True)
        self.change(task, "trajectory", 7, True, True)
        r = self.run_cli(1)[task]
        self.assertFalse(r["checks"]["no_base_retention_loss"])
        self.assertEqual(r["comparisons"]["trajectory_vs_base"]["retention"],
                         {"net":0, "corrections":["retention-7"], "regressions":["retention-0"]})

    def test_lora_cutoffs(self):
        a,b = score.TASKS
        for i in range(5,16):
            self.change(a, "lora", i, False)
        self.change(b, "lora", 16, True)
        r = self.run_cli(1)
        self.assertFalse(r[a]["checks"]["lora_net_at_least_2"])
        self.assertFalse(r[b]["checks"]["trajectory_net_at_least_half_lora_net"])

    def test_exact_and_net(self):
        a,b = score.TASKS
        self.change(a, "trajectory", 9, False)
        self.change(a, "trajectory", 10, False)
        for i in range(4,9):
            self.change(b, "base", i, True)
        r = self.run_cli(1)
        self.assertFalse(r[a]["checks"]["trajectory_exact_at_least_10"])
        self.assertFalse(r[b]["checks"]["trajectory_net_at_least_2"])

    def test_discordance_with_losses(self):
        a = score.TASKS[0]
        self.change(a, "trajectory", 0, False)
        self.change(a, "trajectory", 11, True)
        report = self.run_cli(1)[a]
        self.assertEqual(report["trajectory_vs_base_sign_test"]["one_sided_p"], 10/512)
        self.assertEqual(report["comparisons"]["trajectory_vs_base"]["primary"]["regressions"],
                         [f"{a}-0"])

    def test_bad_predictions(self):
        row = self.rows.pop()
        self.run_cli()
        for update in (self.rows[0], {"task":score.TASKS[0]}, {"arm":"other"},
                       {"text":None}, {"id":1}, {"task":"retention"}):
            # The removed row is shared retention, but its other specialist slot is already filled.
            self.rows.append({**row, **update})
            self.run_cli()
            self.rows.pop()
        self.run_cli(extra='{"text":"x",' + json.dumps(row)[1:] + '\n')
        self.run_cli(extra='NaN\n')
        self.run_cli(extra='\n')
        self.run_cli(extra='invalid\n')

    def test_bad_cases(self):
        row = self.cases.pop()
        self.run_cli()
        for update in ({"id":self.cases[0]["id"]}, {"messages":[]}, {"task":"other"},
                       {"expected":10}, {"task":[]}, {"id":"  "}):
            self.cases.append({**row, **update})
            self.run_cli()
            self.cases.pop()
        self.cases.append(row)
        self.cases[0]["expected"] = '"bytes=0-100"'
        self.run_cli()


if __name__ == "__main__":
    unittest.main()
