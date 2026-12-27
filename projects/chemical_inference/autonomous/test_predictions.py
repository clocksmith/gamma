"""Causality and replay tests plus a development-only leave-one-out report."""

import argparse
import hashlib
import json
import sys
import unittest
from pathlib import Path

from predictions import draft_conditional, lookup, predict, predict_shared, predict_without_copy


HERE = Path(__file__).parent
CASE_KEYS = ("input", "anchor", "top")
PILOT_GROUPS = ("prose",) * 4 + ("code",) * 2 + ("pattern",) * 2


def _visible(row):
    return {key: row[key].copy() if isinstance(row[key], list) else row[key] for key in CASE_KEYS}


def _continuations(raw):
    document = json.loads(raw)
    return document["cases"] if isinstance(document, dict) else document


def _committed(output, supports, k):
    matched = 0
    for target, support in zip(output[:k], supports):
        if target not in support:
            break
        matched += 1
    return min(matched + 1, len(output))


def _exact(output, draft, k):
    return _committed(output, ((token,) for token in draft), k)


def _resident_bytes(rows):
    seen = set()

    def measure(value):
        identity = id(value)
        if identity in seen:
            return 0
        seen.add(identity)
        size = sys.getsizeof(value)
        if isinstance(value, dict):
            size += sum(measure(key) + measure(item) for key, item in value.items())
        elif isinstance(value, list):
            size += sum(map(measure, value))
        return size

    return measure(rows)


def development_report(path):
    raw = path.read_bytes()
    rows = _continuations(raw)
    report = {
        "dataset": path.name,
        "sha256": hashlib.sha256(raw).hexdigest(),
        "evaluation": "leave-one-out development",
        "dataset_file_bytes": len(raw),
        "full_training_rows_python_bytes": _resident_bytes(rows),
        "case_results": [],
    }
    for index, row in enumerate(rows):
        case = _visible(row)
        output = row["output"]
        train = [other for other in rows if other["input"] != case["input"]]
        seen = set(case["top"]) | set(case["input"]) | {case["anchor"]}
        for other in train:
            seen.update(other["output"])
        packed_bytes = 4 + sum(
            16 + 4 * (len(other["input"]) + len(other["top"]) + len(other["output"]))
            for other in train
        )
        group = row.get("group", PILOT_GROUPS[index] if path.name == "traces.json" else "unknown")
        for k in (32, 64):
            digital = _exact(output, lookup(case, k), k)
            for size in (32, 64):
                supports = predict(train, case, k, size)
                no_copy = predict_without_copy(train, case, k, size)
                shared = predict_shared(train, case, k, size)
                top1 = draft_conditional(train, case, k, size, coupling=0)
                coupled = draft_conditional(train, case, k, size)
                if top1 != [support[0] for support in supports if support]:
                    raise AssertionError("unary control diverged from support ranks")
                report["case_results"].append({
                    "index": index,
                    "group": group,
                    "k": k,
                    "size": size,
                    "observed_target_positions": len(output),
                    "short_trace": len(output) < k + 1,
                    "prefill_ceiling": _committed(output, [case["top"][:size]] * k, k),
                    "prefill_plus_prompt_ceiling": _committed(output, [set(case["top"][:size]) | set(case["input"])] * k, k),
                    "position_ceiling": _committed(output, supports, k),
                    "no_copy_ceiling": _committed(output, no_copy, k),
                    "shared_ceiling": _committed(output, shared, k),
                    "uncapped_available_ids_ceiling": _committed(output, [seen] * k, k),
                    "lookup_committed": digital,
                    "unary_committed": _exact(output, top1, k),
                    "coupled_committed": _exact(output, coupled, k),
                    "raw_case_input_bits": 64 + 18 * (len(case["input"]) + 1 + len(case["top"])),
                    "position_table_bits": sum(size.bit_length() + 18 * len(support) for support in supports),
                    "shared_table_bits": size.bit_length() + 18 * len(shared[0]),
                    "resident_training_packed_bytes": packed_bytes,
                })
    return report


class PredictorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.traces = _continuations((HERE / "traces.json").read_bytes())

    def test_real_leave_one_out_supports_and_controls(self):
        for index, row in enumerate(self.traces):
            train = self.traces[:index] + self.traces[index + 1 :]
            case = _visible(row)
            for k in (32, 64):
                with self.subTest(index=index, k=k):
                    full = predict(train, case, k)
                    narrow = predict(train, case, k, 32)
                    self.assertEqual(len(full), k)
                    self.assertEqual(narrow, [support[:32] for support in full])
                    available = set(case["input"]) | set(case["top"])
                    available.update(token for other in train for token in other["output"])
                    for support in full:
                        self.assertEqual(len(support), len(set(support)))
                        self.assertLessEqual(len(support), 64)
                        self.assertTrue(set(support) <= available)
                        self.assertTrue(all(type(token) is int for token in support))
                    self.assertEqual(draft_conditional(train, case, k, coupling=0), [s[0] for s in full])
                    coupled = draft_conditional(train, case, k)
                    self.assertEqual(len(coupled), k)
                    self.assertTrue(all(t in s for t, s in zip(coupled, full)))
                    digital = lookup(case, k)
                    self.assertLessEqual(len(digital), k)
                    self.assertTrue(set(digital) <= set(case["input"]))

    def test_uses_other_examples_and_never_reads_case_future(self):
        case = {"input": [1, 2], "anchor": 3, "top": [3]}
        train = [{"input": [8], "anchor": 3, "top": [3], "output": [7, 9, 10]}]
        baseline = predict(train, case, 3, 1)
        self.assertEqual(baseline, [[7], [9], [10]])
        self.assertEqual(baseline, predict(train + [{"input": [1, 2]}], case, 3, 1))
        augmented = dict(case, output=[999, 999, 999], prompt="unused")
        self.assertEqual(baseline, predict(train, augmented, 3, 1))
        self.assertEqual(lookup(case, 3), lookup(augmented, 3))

    def test_prompt_lookup_extends_repeat_and_abstains(self):
        case = {"input": [1, 2, 3] * 3, "anchor": 1, "top": [1, 100]}
        self.assertEqual(lookup(case, 8), [2, 3, 1, 2, 3, 1, 2, 3])
        self.assertEqual(lookup(dict(case, anchor=100), 8), [])
        row = self.traces[-1]
        self.assertEqual(lookup(_visible(row), 64), row["output"][:64])

    def test_conditional_resolves_an_unary_tie(self):
        case = {"input": [], "anchor": 30, "top": []}
        train = [
            {"input": [100], "anchor": 30, "top": [], "output": [5, 20] * 30},
            {"input": [200], "anchor": 40, "top": [], "output": [6, 10] * 30},
        ]
        # Equalize the case affinity to both rows, then test pair consistency.
        case["anchor"] = 999
        unary = draft_conditional(train, case, 2, coupling=0)
        coupled = draft_conditional(train, case, 2)
        self.assertEqual(unary, [5, 10])
        self.assertIn(coupled, ([5, 20], [6, 10]))

    def test_empty_support_and_size_checks(self):
        case = {"input": [], "anchor": 30, "top": []}
        for method in (predict, predict_shared, predict_without_copy):
            self.assertEqual(method([], case, 0), [])
            self.assertEqual(method([], case, 2), [[], []])
            self.assertEqual(method([], case, 2, 0), [[], []])
            with self.assertRaises(ValueError):
                method([], case, 2, -1)
        self.assertEqual(draft_conditional([], case, 2), [])

    def test_short_outputs_never_award_unobserved_correction(self):
        self.assertEqual(_committed([2, 3], [[2], [3], [4]], 32), 2)
        self.assertEqual(_committed([2, 3], [[7], [3]], 32), 1)
        self.assertEqual(_committed([], [[7]], 32), 0)


if __name__ == "__main__":
    if "--report" in sys.argv:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--report", choices=("traces.json", "train.json"), required=True)
        args = parser.parse_args()
        print(json.dumps(development_report(HERE / args.report), indent=2))
    else:
        unittest.main()
