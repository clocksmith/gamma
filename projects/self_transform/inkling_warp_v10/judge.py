#!/usr/bin/env python3
"""Independently check rule labels and score four validation tasks.

Usage: python3 judge.py prompts.json train.json validation.json predictions.jsonl
Invalid input exits 2. Valid input exits 0 with a JSON report, including
when a screen fails. This evaluator never authorizes unsealing.
"""

import argparse
from decimal import Decimal, InvalidOperation
from fractions import Fraction
import json
import math
import re
import sys

SINGLES = ("intake", "appeal", "release")
COMPOSED = "intake+appeal"
TASKS = SINGLES + (COMPOSED,)
ARMS = ("base", "icl4", "icl8", "rank4")
HEADER = re.compile(r"(intake|appeal|release)\s+table\s*\(first match wins\)\s*:", re.I)
RULE = re.compile(r"(?:(?:\d+[.)]|-)\s*)?(otherwise|!?[A-J](?:\s*&\s*!?[A-J])*)\s*->\s*(YES|NO)")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(fields):
    result = {}
    for name, value in fields:
        check(name not in result, f"duplicate JSON field {name!r}")
        result[name] = value
    return result


def decode(text):
    return json.loads(text, object_pairs_hook=unique_object, parse_float=Decimal)


def read_json(path):
    with open(path, encoding="utf-8") as source:
        return decode(source.read())


def read_jsonl(path):
    with open(path, encoding="utf-8") as source:
        return [decode(line) for line in source]


def nonblank(x):
    return isinstance(x, str) and bool(x.strip())


def parse_prompt(text, task):
    """Compile each table into an ordered sequence of (present, absent, decision)."""
    check(nonblank(text), f"{task} missing prompt")
    tables = {}
    current = None
    for line_number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line:
            continue
        loc = f"{task} prompt line {line_number}"
        header = HEADER.fullmatch(line)
        if header:
            name = header.group(1).lower()
            check(current is None and name not in tables, f"{loc} unexpected table")
            current = name
            tables[name] = []
            continue
        if current is None:
            check("->" not in line, f"{loc} rule outside table")
            continue
        match = RULE.fullmatch(line)
        check(match, f"{loc} malformed rule")
        terms, label = match.groups()
        default = terms == "otherwise"
        check(default == (len(tables[current]) == 11), f"{loc} expected 11 rules then otherwise")
        literals = [] if default else [x.strip() for x in terms.split("&")]
        present = frozenset(x for x in literals if not x.startswith("!"))
        absent = frozenset(x[1:] for x in literals if x.startswith("!"))
        check(len(present | absent) == len(literals), f"{loc} repeated or contradictory flags")
        tables[current].append((present, absent, label == "YES"))
        if default:
            current = None
    check(current is None and set(tables) == set(task.split("+")), f"{task} missing or unexpected table")
    return tables


def parse_prompts(prompts):
    check(type(prompts) is dict and prompts.keys() == set(TASKS), "unexpected prompt names")
    tables = {task: parse_prompt(prompts[task], task) for task in TASKS}
    for name in ("intake", "appeal"):
        check(tables[COMPOSED][name] == tables[name][name], f"{name} table differs in composition")
    return tables


def first_match(rules, flags):
    for present, absent, label in rules:
        if present <= flags and absent.isdisjoint(flags):
            return label
    raise ValueError("missing default")


def explicit_decision(tables, flags):
    return all(first_match(rules, flags) for rules in tables.values())


def validate_split(data, tables, split, tasks, size, seen_ids, seen_flags):
    check(type(data) is dict and data.keys() == set(tasks), f"{split} unexpected task names")
    result = {}
    for task in tasks:
        tag = f"{split}.{task}"
        rows = data[task]
        check(type(rows) is list and len(rows) == size, f"{tag} needs {size} records")
        pairs, flags, gold, explicit = {}, {}, {}, {}
        for i, row in enumerate(rows):
            loc = f"{tag}[{i}]"
            fields = {"id", "pair", "flags", "gold"}
            check(type(row) is dict and fields <= row.keys() <= fields | {"matches"},
                  f"{loc} unexpected or missing fields")
            uid, pair, raw = row["id"], row["pair"], row["flags"]
            check(nonblank(uid) and uid not in seen_ids, f"{loc} invalid or repeated id")
            check(type(pair) is int, f"{loc} invalid pair")
            check(type(raw) is str, f"{loc} flags must be a string")
            tokens = raw.split()
            flag_set = frozenset(tokens)
            check(flag_set <= set("ABCDEFGHIJ") and len(flag_set) == len(tokens), f"{loc} invalid flags")
            check(flag_set not in seen_flags, f"{loc} repeated flag set")
            check(row["gold"] in ("YES", "NO"), f"{loc} invalid gold")
            gold[uid] = row["gold"] == "YES"
            flags[uid] = flag_set
            explicit[uid] = explicit_decision(tables[task], flag_set)
            check(gold[uid] == explicit[uid], f"{loc} label conflicts with first-match rules")
            seen_ids.add(uid)
            seen_flags.add(flag_set)
            pairs.setdefault(pair, []).append(uid)
        for p, members in pairs.items():
            check(len(members) == 2, f"{tag} pair {p} needs two records")
            a, b = members
            check(len(flags[a] ^ flags[b]) == 1, f"{tag} pair {p} must differ by one flag")
            check(gold[a] != gold[b], f"{tag} pair {p} needs opposite labels")
        result[task] = (gold, pairs, explicit)
    return result


def validate_predictions(rows, valid_ids):
    expected = len(valid_ids) * len(ARMS)
    check(type(rows) is list and len(rows) == expected, f"expected {expected} predictions")
    pred = {a: {} for a in ARMS}
    for i, row in enumerate(rows, 1):
        loc = f"predictions line {i}"
        check(type(row) is dict and row.keys() == {"id", "arm", "margin"},
              f"{loc} requires exactly id, arm, margin")
        uid, arm, margin = row["id"], row["arm"], row["margin"]
        check(nonblank(uid) and uid in valid_ids, f"{loc} unknown validation id")
        check(arm in ARMS, f"{loc} unknown arm")
        check(uid not in pred[arm], f"{loc} duplicate prediction")
        check(type(margin) is int or (type(margin) is float and math.isfinite(margin)) or
              (type(margin) is Decimal and margin.is_finite()), f"{loc} invalid margin")
        pred[arm][uid] = margin > 0
    return pred


def summarize(gold, pairs, pred, base):
    ids = sorted(gold)
    correct = {i for i in ids if pred[i] == gold[i]}
    changed = [i for i in ids if pred[i] != base[i]]
    complete = sorted(p for p, members in pairs.items() if correct.issuperset(members))
    return {
        "correct": len(correct), "accuracy": len(correct) / len(ids),
        "wrong_yes_ids": [i for i in ids if pred[i] and not gold[i]],
        "wrong_no_ids": [i for i in ids if not pred[i] and gold[i]],
        "complete_pairs": len(complete), "complete_pair_ids": complete,
        "changed_ids_vs_base": changed, "fix_ids": [i for i in changed if i in correct],
        "loss_ids": [i for i in changed if i not in correct],
    }


def task_score(gold, pairs, explicit, predictions):
    base = predictions["base"]
    arms = {a: summarize(gold, pairs, predictions[a], base) for a in ARMS}
    n = len(gold)
    rate = {a: Fraction(arms[a]["correct"], n) for a in ARMS}
    in_range = Fraction(1, 4) <= rate["base"] <= Fraction(11, 20)
    both = bool(arms["base"]["wrong_yes_ids"] and arms["base"]["wrong_no_ids"])
    best = max(rate["icl4"], rate["icl8"])
    base_gain, icl_gain = rate["rank4"] - rate["base"], rate["rank4"] - best
    base_pass, icl_pass = base_gain >= Fraction(1, 4), icl_gain >= Fraction(3, 20)
    return {
        "items": n, "pairs": len(pairs), "arms": arms,
        "explicit_rule": summarize(gold, pairs, explicit, base),
        "base_in_25_to_55_percent": in_range, "base_bidirectional_errors": both,
        "strongest_icl": [a for a in ("icl4", "icl8") if rate[a] == best],
        "rank4_over_base_pp": float(100 * base_gain), "base_lift_pass": base_pass,
        "rank4_over_best_icl_pp": float(100 * icl_gain), "icl_lift_pass": icl_pass,
        "pass": in_range and both and base_pass and icl_pass,
    }


def score(prompts, train, validation, predictions):
    tables = parse_prompts(prompts)
    seen_ids, seen_flags = set(), set()
    training = validate_split(train, tables, "train", SINGLES, 8, seen_ids, seen_flags)
    valid = validate_split(validation, tables, "validation", TASKS, 16, seen_ids, seen_flags)
    pred = validate_predictions(predictions, {i for gold, _, _ in valid.values() for i in gold})
    tasks = {task: task_score(*valid[task], pred) for task in TASKS}
    return {
        "train_explicit_rule": {t: {"items": len(gold), "correct": sum(gold[i] == rule[i] for i in gold)}
                                for t, (gold, _, rule) in training.items()},
        "tasks": tasks, "pass_all_four": all(result["pass"] for result in tasks.values()),
        "unseal_authorized": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("prompts", "train", "validation", "predictions"):
        parser.add_argument(name)
    args = parser.parse_args()
    try:
        report = score(read_json(args.prompts), read_json(args.train), read_json(args.validation),
                       read_jsonl(args.predictions))
    except (OSError, ValueError, InvalidOperation, RecursionError) as exc:
        parser.error(str(exc))
    json.dump(report, sys.stdout, allow_nan=False, sort_keys=True)
    print()


if __name__ == "__main__":
    main()
