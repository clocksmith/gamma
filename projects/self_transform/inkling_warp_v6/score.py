"""Validate the 12-block evaluation and score each arm on its 48 queries."""

import argparse
import itertools
import json
import sys

ARMS = ("base", "prompt", "fixed", "evolving", "textFixed", "textEvolving",
        "adapter", "online")
POLICIES = ("refund", "delivery")
LABELS = ("YES", "NO")
N_BLOCKS = 12


def require(condition, message):
    if not condition:
        raise ValueError(message)


def unique_keys(items):
    obj = {}
    for key, value in items:
        require(key not in obj, f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def parse(raw, location):
    try:
        return json.loads(raw, object_pairs_hook=unique_keys)
    except ValueError as exc:
        raise ValueError(f"{location}: {exc}") from exc


def read_json(path):
    with open(path, encoding="utf-8") as handle:
        return parse(handle.read(), path)


def queries(examples, gold):
    require(isinstance(examples, list) and len(examples) == N_BLOCKS * 8,
            "examples must be an array of 96 messages")
    require(isinstance(gold, dict), "gold must be an object")
    seen = set()
    result = []
    for i, row in enumerate(examples):
        where = f"example {i+1}"
        require(isinstance(row, dict) and set(row) == {"id", "block", "policy", "pair", "text"},
                f"{where}: invalid fields")
        block = i // 8 + 1
        pair = i % 8 // 2 + 1
        policy = POLICIES[(block - 1) % 2]
        require(type(row["block"]) is int and row["block"] == block and
                type(row["pair"]) is int and row["pair"] == pair and row["policy"] == policy,
                f"{where}: expected block {block}, pair {pair}, policy {policy}")
        key = row["id"]
        require(isinstance(key, str) and key.strip() and isinstance(row["text"], str),
                f"{where}: invalid id or text")
        require(key not in seen, f"{where}: duplicate id {key!r}")
        seen.add(key)
        require(gold.get(key) in LABELS, f"missing or invalid gold label for {key!r}")
        if i % 2:
            first = examples[i-1]["id"]
            require(gold[first] != gold[key], f"block {block}, pair {pair}: expected YES and NO")
            if pair >= 3:
                result.append((block, policy, (first, key)))
    require(seen == set(gold), "gold contains unknown ids")
    return result


def read_answers(path, ids):
    answers = {arm: {} for arm in ARMS}
    with open(path, encoding="utf-8") as handle:
        for line_no, line in enumerate(handle, 1):
            where = f"{path}:{line_no}"
            row = parse(line, where)
            require(isinstance(row, dict) and set(row) == {"id", "arm", "answer"},
                    f"{where}: invalid fields")
            key, arm, answer = row["id"], row["arm"], row["answer"]
            require(isinstance(key, str) and key in ids, f"{where}: expected query id")
            require(arm in ARMS, f"{where}: unknown arm")
            require(answer in LABELS, f"{where}: expected YES or NO")
            require(key not in answers[arm], f"{where}: duplicate answer for {arm}, {key!r}")
            answers[arm][key] = answer
    for arm, rows in answers.items():
        missing = sorted(ids.difference(rows))
        if missing:
            raise ValueError(f"missing {len(missing)} answers for {arm}, first id {missing[0]!r}")
    return answers


def metrics(pairs, gold, answers):
    by_block = [0] * N_BLOCKS
    by_policy = dict.fromkeys(POLICIES, 0)
    full_pairs = fp = fn = 0
    for block, policy, keys in pairs:
        hits = 0
        for key in keys:
            if answers[key] == gold[key]:
                hits += 1
            elif answers[key] == "YES":
                fp += 1
            else:
                fn += 1
        full_pairs += hits == 2
        by_block[block - 1] += hits
        by_policy[policy] += hits
    return {"correct": sum(by_block), "fully_correct_pairs": full_pairs,
            "correct_by_block": by_block, "correct_by_policy": by_policy,
            "false_positives": fp, "false_negatives": fn}


def sign_flip_p(gains):
    """Inclusive right tail over every block sign assignment, including ties."""
    observed = sum(gains)
    signs = itertools.product((-1, 1), repeat=len(gains))
    tail = sum(sum(s * g for s, g in zip(pattern, gains)) >= observed
               for pattern in signs)
    return tail / (2 ** len(gains))


def compare(arms):
    baseline = arms["evolving"]["correct_by_block"]
    tests = {}
    for arm, values in arms.items():
        if arm == "evolving":
            continue
        gains = [a - b for a, b in zip(baseline, values["correct_by_block"])]
        tests[arm] = {"gains_by_block": gains, "gain": sum(gains), "p": sign_flip_p(gains)}
    adjusted = 0.0
    for i, test in enumerate(sorted(tests.values(), key=lambda t: t["p"])):
        adjusted = max(adjusted, min(1.0, (len(tests) - i) * test["p"]))
        test["holm_p"] = adjusted
    return tests


def score(examples_path, gold_path, answers_path):
    gold = read_json(gold_path)
    pairs = queries(read_json(examples_path), gold)
    ids = {key for _, _, keys in pairs for key in keys}
    answers = read_answers(answers_path, ids)
    arms = {arm: metrics(pairs, gold, answers[arm]) for arm in ARMS}
    return {"queries": len(ids), "pairs": len(pairs), "arms": arms,
            "evolving_vs": compare(arms)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("examples")
    parser.add_argument("gold")
    parser.add_argument("answers")
    args = parser.parse_args()
    try:
        result = score(args.examples, args.gold, args.answers)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    json.dump(result, sys.stdout, sort_keys=True, allow_nan=False, separators=(",", ":"))
    print()


if __name__ == "__main__":
    main()
