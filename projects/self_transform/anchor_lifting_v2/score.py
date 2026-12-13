"""Score a frozen paired comparison. See criteria.md for the gate."""
import hashlib
import json
import math
import re
import sys
from collections import Counter
from fractions import Fraction
from pathlib import Path

PRIMARY = ("format", "math")
TASKS = PRIMARY + ("retain",)
CONTROLS = ("base", "icl", "seed", "coord", "lora")
ARMS = CONTROLS[1:] + ("anchor",)
ALPHA = Fraction(1, 40)
N = 16


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique_fields(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate JSON field {key!r}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def read_rows(file):
    raw = Path(file).read_bytes()
    rows = json.loads(raw, object_pairs_hook=unique_fields, parse_constant=reject_constant)
    return rows, hashlib.sha256(raw).hexdigest()


def validate(rows, fields, label):
    require(isinstance(rows, list), f"{label} must be a JSON array")
    for i, row in enumerate(rows):
        name = f"{label}[{i}]"
        require(isinstance(row, dict) and fields <= row.keys(), f"{name} missing fields")
        key = row["id"]
        require(type(key) is int or isinstance(key, str) and key.strip(), f"{name} invalid id")
        yield key, row


def index_cases(cases):
    seen, counts, tests = set(), Counter(), {task: {} for task in TASKS}
    for key, row in validate(cases, {"id", "skill", "split", "prompt", "answer"}, "cases"):
        require(key not in seen, f"duplicate case {key!r}")
        seen.add(key)
        task, split, answer = row["skill"], row["split"], row["answer"]
        require(task in TASKS and split in ("support", "test"), f"bad skill/split for {key!r}")
        require(isinstance(row["prompt"], str) and row["prompt"].strip(), f"bad prompt {key!r}")
        require(isinstance(answer, str) and answer.strip(" \t") and
                not re.search(r"[\r\n]", answer), f"bad answer {key!r}")
        counts[task, split] += 1
        if split == "test":
            tests[task][key] = answer
    expected = {(task, "test"): N for task in TASKS}
    expected.update({(task, "support"): 4 for task in PRIMARY})
    require(counts == expected, f"wrong case counts {dict(counts)}")
    return tests


def index_outputs(predictions, tests):
    ids = {key for task in tests.values() for key in task}
    groups = {(None, "base"): {}}
    groups.update({(s, arm): {} for s in PRIMARY for arm in ARMS})
    for key, row in validate(predictions, {"id", "arm", "output"}, "predictions"):
        arm, specialist = row["arm"], row.get("specialist")
        require(key in ids, f"non-test or unknown prediction id {key!r}")
        require((arm == "base" and specialist is None) or
                (arm in ARMS and specialist in PRIMARY), f"bad arm/specialist for {key!r}")
        require(isinstance(row["output"], str), f"bad output for {key!r}")
        group = groups[specialist, arm]
        require(key not in group, f"duplicate prediction {specialist}/{arm}/{key!r}")
        group[key] = row["output"]
    for pair, group in groups.items():
        missing = ids - group.keys()
        require(not missing, f"missing predictions {pair}: {sorted(map(repr, missing))}")
    return groups


def matches(task, answer, output):
    first = re.split(r"[\r\n]", output, maxsplit=1)[0].strip(" \t")
    if task == "retain":
        return first.casefold() == answer.casefold()
    return first == answer


def sign_test(wins, losses):
    n = wins + losses
    return Fraction(sum(math.comb(n, k) for k in range(wins, n + 1)), 2 ** n)


def holm(pvalues):
    """Exact step-down adjusted p-values, in original order."""
    adjusted = [None] * len(pvalues)
    largest = Fraction(0)
    for rank, i in enumerate(sorted(range(len(pvalues)), key=pvalues.__getitem__)):
        largest = max(largest, pvalues[i] * (len(pvalues) - rank))
        adjusted[i] = min(largest, Fraction(1))
    return adjusted


def score(cases, predictions):
    tests = index_cases(cases)
    outputs = index_outputs(predictions, tests)
    base = outputs[None, "base"]
    correct = {
        pair: {task: {key for key, answer in items.items()
                      if matches(task, answer, group[key])}
               for task, items in tests.items()}
        for pair, group in outputs.items()
    }
    baseline = correct[None, "base"]
    failures, comparisons, pvalues = [], [], []
    specialists = {}
    for skill in PRIMARY:
        arms = specialists[skill] = {}
        b = len(baseline[skill])
        if not 10 * N <= 100 * b <= 80 * N:
            failures.append(f"{skill} base outside 10-80%")
        if len(correct[skill, "lora"][skill]) - b < 2:
            failures.append(f"{skill} lora net gain over base below 2")
        for arm in ARMS:
            tasks = arms[arm] = {}
            for task, items in tests.items():
                before, after = baseline[task], correct[skill, arm][task]
                result = tasks[task] = dict(correct=len(after), total=N, net=len(after)-len(before))
                for label, changed in (("fixed", after - before), ("broken", before - after)):
                    result[label] = [
                        dict(id=key, answer=answer, base=base[key], output=outputs[skill, arm][key])
                        for key, answer in items.items() if key in changed
                    ]
                if arm == "anchor" and task != skill and result["broken"]:
                    failures.append(f"{skill} anchor broke {len(result['broken'])} on {task}")
        anchor = correct[skill, "anchor"][skill]
        for ref in CONTROLS:
            control = baseline[skill] if ref == "base" else correct[skill, ref][skill]
            wins, losses = len(anchor - control), len(control - anchor)
            p = sign_test(wins, losses)
            pvalues.append(p)
            comparisons.append(dict(skill=skill, control=ref, wins=wins, losses=losses,
                                    ties=N-wins-losses, net=wins-losses, p=float(p)))
    for comparison, adjusted in zip(comparisons, holm(pvalues)):
        comparison.update(holm_p=float(adjusted), significant=adjusted <= ALPHA)
        title = "{skill} anchor vs {control}".format(**comparison)
        if comparison["net"] < 2:
            failures.append(f"{title} net gain below 2")
        if adjusted > ALPHA:
            failures.append(f"{title} failed Holm")
    return {
        "pass": not failures, "failures": failures,
        "case_count": len(cases), "prediction_count": len(predictions),
        "base": {task: dict(correct=len(keys), total=N) for task, keys in baseline.items()},
        "specialists": specialists, "comparisons": comparisons, "holm_alpha": float(ALPHA)
    }


def main():
    if len(sys.argv) != 3:
        sys.exit("usage: python3 score.py cases.json predictions.json")
    try:
        cases, case_hash = read_rows(sys.argv[1])
        predictions, pred_hash = read_rows(sys.argv[2])
        report = score(cases, predictions)
        report["sha256"] = dict(cases=case_hash, predictions=pred_hash,
                                scorer=hashlib.sha256(Path(__file__).read_bytes()).hexdigest())
    except (ValueError, OSError, RecursionError) as exc:
        print(json.dumps({"pass": False, "error": str(exc)}))
        return 2
    print(json.dumps(report, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
