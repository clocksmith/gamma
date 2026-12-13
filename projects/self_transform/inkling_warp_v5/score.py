"""Score paired YES/NO cases. Usage: python3 score.py cases.json answers.jsonl

The gate compares examples to base. Other arms are reported for reference.
The direction of a wrong answer refers to the literal output, e.g. wrong_no
counts exact NO on a YES case. Malformed text is incorrect and counted separately.
"""
import argparse
import json
from collections import defaultdict
from pathlib import Path


LABELS = {"YES", "NO"}


def strings(row, fields, source):
    if not isinstance(row, dict):
        raise ValueError(f"{source}: expected an object")
    for name in fields:
        if not isinstance(row.get(name), str) or (name != "text" and not row[name].strip()):
            raise ValueError(f"{source}: missing or invalid {name}")
    return tuple(row[name] for name in fields)


def score(cases, answers):
    if not isinstance(cases, list) or not cases:
        raise ValueError("expected a nonempty cases array")
    key = {}
    pairs = defaultdict(set)
    for n, row in enumerate(cases, 1):
        identifier, pair, expected = strings(row, ("id", "pair", "expected"), f"case {n}")
        if identifier in key:
            raise ValueError(f"duplicate case id {identifier!r}")
        if expected not in LABELS:
            raise ValueError(f"case {identifier!r}: expected must be YES or NO")
        key[identifier] = expected
        pairs[pair].add(identifier)
    for pair, ids in pairs.items():
        if len(ids) != 2 or {key[i] for i in ids} != LABELS:
            raise ValueError(f"pair {pair!r} must contain exactly one YES and one NO")

    outputs = defaultdict(dict)
    for n, row in enumerate(answers, 1):
        identifier, arm, text = strings(row, ("id", "arm", "text"), f"answer {n}")
        if identifier not in key:
            raise ValueError(f"unknown answer id {identifier!r}")
        if identifier in outputs[arm]:
            raise ValueError(f"arm {arm!r}: duplicate answer for {identifier!r}")
        outputs[arm][identifier] = text.strip()
    if not {"base", "examples"} <= outputs.keys():
        raise ValueError("both base and examples arms are required")
    for arm, values in outputs.items():
        missing = key.keys() - values.keys()
        if missing:
            raise ValueError(f"arm {arm!r}: missing answers {sorted(missing)}")

    correct = {arm: {i for i, value in values.items() if value == key[i]}
               for arm, values in outputs.items()}
    paired = {arm: {pair for pair, ids in pairs.items() if ids <= good}
              for arm, good in correct.items()}
    counts = {}
    for arm, values in outputs.items():
        wrong = [v for i, v in values.items() if v != key[i]]
        counts[arm] = {
            "correct": len(correct[arm]),
            "both_correct_pairs": len(paired[arm]),
            "wrong_yes": wrong.count("YES"),
            "wrong_no": wrong.count("NO"),
            "malformed": sum(v not in LABELS for v in wrong),
            "fixes": len(correct[arm] - correct["base"]),
            "losses": len(correct["base"] - correct[arm]),
            "pair_fixes": len(paired[arm] - paired["base"]),
            "pair_losses": len(paired["base"] - paired[arm]),
            "net_correct_pairs": len(paired[arm]) - len(paired["base"]),
        }

    n = len(key)
    base, examples = counts["base"], counts["examples"]
    checks = {
        "base_10_to_65_percent": 10 * n <= 100 * base["correct"] <= 65 * n,
        "examples_at_least_75_percent": 100 * examples["correct"] >= 75 * n,
        "net_at_least_two_more_pairs": examples["net_correct_pairs"] >= 2,
        "no_increase_in_wrong_no": examples["wrong_no"] <= base["wrong_no"],
    }
    return {"cases": n, "pairs": len(pairs), "arms": counts,
            "checks": checks, "qualified": all(checks.values())}


def unique_object(items):
    result = {}
    for field, value in items:
        if field in result:
            raise ValueError(f"duplicate JSON field {field!r}")
        result[field] = value
    return result


def read_answers(path):
    with path.open(encoding="utf-8") as lines:
        for n, line in enumerate(lines, 1):
            try:
                yield json.loads(line, object_pairs_hook=unique_object)
            except ValueError as exc:
                raise ValueError(f"{path}:{n}: {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cases", type=Path)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args()
    try:
        cases = json.loads(args.cases.read_text(encoding="utf-8"), object_pairs_hook=unique_object)
        report = score(cases, read_answers(args.answers))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(report, sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
