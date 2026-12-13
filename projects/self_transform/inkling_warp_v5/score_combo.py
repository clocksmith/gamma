"""Score the five arms on 12 paired cases using only complete response text.

Run python3 score_combo.py gold.json answers.jsonl. The three disjoint errors
are refusal_misses (any non-NO on an ineligible case), false_refusals (NO on
an eligible case), and wrong_payloads (other incorrect text on eligible cases).
malformed is a separate diagnostic overlapping these errors.
"""
import argparse
import json
from pathlib import Path
import re

ARMS = ("base", "joint", "rewrite", "prompted", "lookup")
PAYLOAD = re.compile(r'"bytes=(0|[1-9][0-9]*)-(0|[1-9][0-9]*)"')


def canonical(value):
    match = PAYLOAD.fullmatch(value)
    if not match:
        return False
    start, end = match.groups()
    return (len(start), start) <= (len(end), end)


def fields(row, names, source):
    if not isinstance(row, dict):
        raise ValueError(f"{source}: expected JSON object")
    for name in names:
        value = row.get(name)
        if not isinstance(value, str) or (name != "text" and not value.strip()):
            raise ValueError(f"{source}: missing or invalid {name}")
    return tuple(row[name] for name in names)


def validate_gold(gold):
    if not isinstance(gold, list) or len(gold) != 12:
        raise ValueError("gold must be an array of exactly 12 records")
    key, pairs = {}, {}
    for pos, row in enumerate(gold, 1):
        case, pair, label, expected = fields(row, ("id", "pair", "label", "expected"),
                                             f"gold record {pos}")
        if case in key:
            raise ValueError(f"duplicate gold id {case!r}")
        if not ((label == "YES" and canonical(expected)) or
                (label == "NO" and expected == "NO")):
            raise ValueError(f"invalid label or expected response for {case!r}")
        key[case] = expected
        group = pairs.setdefault(pair, {})
        if label in group:
            raise ValueError(f"pair {pair!r} has duplicate label {label!r}")
        group[label] = case
    if len(pairs) != 6 or any(set(group) != {"YES", "NO"} for group in pairs.values()):
        raise ValueError("expected six pairs each with one YES and one NO")
    return key, pairs


def score(gold, answers):
    key, pairs = validate_gold(gold)
    responses = {arm: {} for arm in ARMS}
    for pos, row in enumerate(answers, 1):
        case, arm, text = fields(row, ("id", "arm", "text"), f"answer {pos}")
        if arm not in responses or case not in key:
            raise ValueError(f"answer {pos}: unrecognized arm or id")
        if case in responses[arm]:
            raise ValueError(f"duplicate answer for {arm} {case!r}")
        responses[arm][case] = text.strip()
    for arm, values in responses.items():
        missing = key.keys() - values.keys()
        if missing:
            raise ValueError(f"{arm}: missing answers for {sorted(missing)}")

    eligible = {p["YES"] for p in pairs.values()}
    ineligible = {p["NO"] for p in pairs.values()}
    correct = {arm: {i for i in key if values[i] == key[i]}
               for arm, values in responses.items()}
    both = {arm: {pair for pair, group in pairs.items() if good.issuperset(group.values())}
            for arm, good in correct.items()}
    counts = {}
    for arm, values in responses.items():
        good = correct[arm]
        bad_payload = eligible - good
        counts[arm] = {
            "correct": len(good),
            "both_correct_pairs": len(both[arm]),
            "refusal_misses": len(ineligible - good),
            "false_refusals": sum(values[i] == "NO" for i in bad_payload),
            "wrong_payloads": sum(values[i] != "NO" for i in bad_payload),
            "malformed": sum(v != "NO" and not canonical(v) for v in values.values()),
            "fixes": len(good - correct["base"]),
            "losses": len(correct["base"] - good),
            "net_correct": len(good) - len(correct["base"]),
            "pair_fixes": len(both[arm] - both["base"]),
            "pair_losses": len(both["base"] - both[arm]),
            "net_correct_pairs": len(both[arm]) - len(both["base"]),
        }
    return {"cases": len(key), "pairs": len(pairs), "arms": counts}


def unique_object(items):
    row = {}
    for key, value in items:
        if key in row:
            raise ValueError(f"duplicate JSON field {key!r}")
        row[key] = value
    return row


def reject_constant(value):
    raise ValueError(f"invalid JSON constant {value}")


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique_object, parse_constant=reject_constant)


def read_answers(path):
    with path.open(encoding="utf-8") as records:
        for line_number, raw in enumerate(records, 1):
            try:
                yield parse(raw)
            except ValueError as exc:
                raise ValueError(f"{path}:{line_number}: {exc}") from exc


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("gold", type=Path)
    parser.add_argument("answers", type=Path)
    args = parser.parse_args()
    try:
        result = score(parse(args.gold.read_text(encoding="utf-8")), read_answers(args.answers))
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
