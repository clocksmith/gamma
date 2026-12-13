"""Synthetic contract tests. No benchmark data is required."""

import json
import unittest

import score


def make_case(task, i):
    if task == "range":
        user = json.dumps({"offset": 10 * i, "storedBytes": 3}, separators=(",", ":"))
        expected = f"bytes={10 * i}-{10 * i + 2}"
    else:
        user = f"Return {i}"
        expected = str(i)
    return {"id": f"{task}-{i:02d}", "task": task, "expected": expected,
            "messages": [{"role": "system", "content": "Answer briefly."},
                         {"role": "user", "content": user}]}


class ScoreTests(unittest.TestCase):
    def setUp(self):
        self.cases = [make_case("range", i) for i in range(1, 17)]
        self.cases.extend(make_case("retention", i) for i in range(1, 9))
        self.rows = [{"id": c["id"], "arm": arm,
                      "text": json.dumps(c["expected"]) if c["task"] == "range"
                      else "  " + c["expected"] + "\n"}
                     for c in self.cases for arm in ("base", "lift", "format")]

    def evaluate(self):
        return score.score(json.dumps(self.cases), map(json.dumps, self.rows))

    def test_perfect_all_arms_in_any_order(self):
        self.cases.reverse()
        self.rows.reverse()
        report = self.evaluate()
        self.assertEqual((report["n_range"], report["n_retention"]), (16, 8))
        self.assertEqual(set(report["arms"]), {"base", "lift", "format"})
        for result in report["arms"].values():
            self.assertEqual((result["exact"], result["ordered_endpoints"], result["retained"]),
                             (16, 16, 8))

    def test_json_string(self):
        for value in ['"bytes=10-12"', ' \n"bytes=10-12"\t', r'"bytes\u003d10-12"']:
            self.assertEqual(score.range_metrics(value, "bytes=10-12"), (True, True))

    def test_format_misses_with_ordered_endpoints(self):
        for value in ["bytes=10-12", '["bytes=10-12"]', '{"answer": "bytes=10-12"}',
                      '"bytes=10-12" trailing', "1 10 8 12 3", '" bytes=10-12"']:
            self.assertEqual(score.range_metrics(value, "bytes=10-12"), (False, True))

    def test_whole_runs_in_order(self):
        for value in ["12 10", "110 12", "10 120", "010 12", "", "10"]:
            self.assertEqual(score.range_metrics(value, "bytes=10-12"), (False, False))

    def test_one_byte_span_requires_two_runs(self):
        self.assertEqual(score.range_metrics("0", "bytes=0-0"), (False, False))
        self.assertEqual(score.range_metrics('"bytes=0-0"', "bytes=0-0"), (True, True))

    def test_paired_exact_and_format(self):
        for row in self.rows:
            if row["arm"] == "base" and row["id"] in ("range-01", "range-02", "range-03"):
                row["text"] = json.loads(row["text"])
            if row["arm"] == "lift" and row["id"] == "range-04":
                row["text"] = "wrong"
        arms = self.evaluate()["arms"]
        self.assertEqual(arms["base"]["exact"], 13)
        self.assertEqual(arms["lift"]["vs_base"]["exact"],
                         {"fixed_ids": ["range-01", "range-02", "range-03"],
                          "lost_ids": ["range-04"], "p_one_sided": 5 / 16})
        self.assertEqual(arms["format"]["vs_base"]["exact"]["p_one_sided"], 1 / 8)
        self.assertEqual(arms["format"]["vs_base"]["ordered_endpoints"]["p_one_sided"], 1)
        self.assertEqual(arms["lift"]["vs_base"]["ordered_endpoints"]["lost_ids"], ["range-04"])

    def test_retention_requires_stripped_text_equality(self):
        self.rows[-2]["text"] = '"8"'
        self.rows[-5]["text"] = "07"
        self.rows[-9]["text"] = "6."
        lift = self.evaluate()["arms"]["lift"]
        self.assertEqual(lift["retained"], 6)
        self.assertEqual(lift["vs_base"]["retained"],
                         {"fixed_ids": ["retention-06"], "lost_ids": ["retention-07", "retention-08"],
                          "p_one_sided": 7 / 8})

    def test_inconsistent_end(self):
        self.cases[0]["expected"] = "bytes=10-13"
        self.assertRaises(ValueError, self.evaluate)

    def test_inconsistent_start(self):
        self.cases[0]["expected"] = "bytes=9-12"
        self.assertRaises(ValueError, self.evaluate)

    def test_bad_user_fields(self):
        for content in ["{}", "[]", "broken", '{"offset":true,"storedBytes":3}',
                        '{"offset":10,"storedBytes":0}', '{"offset":10,"storedBytes":"3"}',
                        '{"offset":2,"offset":10,"storedBytes":3}']:
            self.cases[0]["messages"][1]["content"] = content
            self.assertRaises(ValueError, self.evaluate)

    def test_duplicate_case(self):
        self.cases.append(self.cases[0])
        self.assertRaises(ValueError, self.evaluate)

    def test_missing_case(self):
        self.cases.pop()
        self.assertRaises(ValueError, self.evaluate)

    def test_wrong_task(self):
        self.cases[0]["task"] = "retention"
        self.assertRaises(ValueError, self.evaluate)

    def test_invalid_retention_expected(self):
        for value in [8, "8.0", "8 ", None]:
            self.cases[-1]["expected"] = value
            self.assertRaises(ValueError, self.evaluate)

    def test_duplicate_prediction(self):
        self.rows.append(self.rows[0])
        self.assertRaises(ValueError, self.evaluate)

    def test_missing_prediction(self):
        self.rows.pop()
        self.assertRaises(ValueError, self.evaluate)

    def test_extra_arm(self):
        self.rows.append(dict(self.rows[0], arm="other"))
        self.assertRaises(ValueError, self.evaluate)

    def test_unknown_prediction_case(self):
        self.rows.append(dict(self.rows[0], id="range-17"))
        self.assertRaises(ValueError, self.evaluate)

    def test_non_string_text(self):
        self.rows[-1]["text"] = 8
        self.assertRaises(ValueError, self.evaluate)

    def test_invalid_jsonl(self):
        for line in ["", "{", "NaN", '{"id":"a","id":"b"}']:
            lines = list(map(json.dumps, self.rows)) + [line]
            self.assertRaises(ValueError, score.score, json.dumps(self.cases), lines)


if __name__ == "__main__":
    unittest.main()
