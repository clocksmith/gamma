"""Score a complete seven-arm run. Usage: python3 score.py questions.json keys.json run.jsonl"""
import json
import math
import sys
from fractions import Fraction

TASKS = ("schema", "policy", "time", "missing")
ARMS = ("fp", "q", "translation", "rotation", "sine", "lora", "retrieve")
ALPHA = Fraction(1, 40)


def check(condition, message):
    if not condition:
        raise ValueError(message)


def unique_object(fields):
    result = {}
    for key, value in fields:
        check(key not in result, f"duplicate JSON field {key!r}")
        result[key] = value
    return result


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f, object_pairs_hook=unique_object)


def validate(questions, keys):
    ids = {t: tuple(f"{t}-{p}-{i}" for p in range(4 if t == "retain" else 8)
                    for i in range(2)) for t in (*TASKS, "retain")}
    expected = set().union(*ids.values())
    check(isinstance(questions, list), "expected question array")
    seen = set()
    for n, item in enumerate(questions):
        check(isinstance(item, dict), f"invalid question at index {n}")
        t, pair, key = (item.get(k) for k in ("t", "pair", "id"))
        check(isinstance(t, str) and t in ids and type(pair) is int
              and key in ids[t] and key in (f"{t}-{pair}-0", f"{t}-{pair}-1")
              and isinstance(item.get("text"), str), f"invalid question at index {n}")
        check(key not in seen, f"duplicate question {key}")
        seen.add(key)
    check(seen == expected, f"missing questions {sorted(expected - seen)}")
    check(isinstance(keys, dict) and set(keys) == expected, "key IDs differ from questions")
    for group in ids.values():
        for a, b in zip(group[::2], group[1::2]):
            check((keys[a], keys[b]) in (("YES", "NO"), ("NO", "YES")),
                  f"invalid or unbalanced key pair {a}, {b}")
    return ids


def read_correct(path, ids, keys):
    seen = set()
    correct = {(arm, t): set() for arm in ARMS for t in TASKS}
    with open(path, encoding="utf-8") as f:
        for n, line in enumerate(f, 1):
            if not line.strip():
                continue
            try:
                row = json.loads(line, object_pairs_hook=unique_object)
            except ValueError as exc:
                raise ValueError(f"line {n}: {exc}") from exc
            if not isinstance(row, dict) or row.get("type") != "eval":
                continue
            arm, t, key = (row.get(k) for k in ("arm", "t", "id"))
            check(arm in ARMS and t in TASKS and key in ids[t] + ids["retain"],
                  f"line {n}: unexpected evaluation")
            entry = arm, t, key
            check(entry not in seen, f"line {n}: duplicate evaluation {entry}")
            seen.add(entry)
            scores = row.get("scores")
            check(isinstance(scores, list) and len(scores) == 2
                  and all(type(x) is int or (type(x) is float and math.isfinite(x))
                          for x in scores), f"line {n}: invalid scores")
            if ("YES" if scores[0] > scores[1] else "NO") == keys[key]:
                correct[arm, t].add(key)
    for arm, t in correct:
        for key in ids[t] + ids["retain"]:
            check((arm, t, key) in seen, f"missing evaluation {(arm, t, key)}")
    return correct


def sign_test(deltas):
    wins = sum(d > 0 for d in deltas)
    losses = sum(d < 0 for d in deltas)
    n = wins + losses
    p = Fraction(sum(math.comb(n, k) for k in range(wins, n + 1)), 2 ** n)
    return wins, losses, p


def holm(p_values):
    adjusted = {}
    highest = Fraction(0)
    for factor, task in zip(range(len(p_values), 0, -1), sorted(p_values, key=p_values.get)):
        highest = max(highest, factor * p_values[task])
        adjusted[task] = min(Fraction(1), highest)
    return adjusted


def score(questions, keys, path):
    ids = validate(questions, keys)
    correct = read_correct(path, ids, keys)
    retained = set(ids["retain"])
    pairs = {(arm, t): [int(a in hits) + int(b in hits)
                        for a, b in zip(ids[t][::2], ids[t][1::2])]
             for (arm, t), hits in correct.items()}
    metrics = {arm: {} for arm in ARMS}
    for (arm, t), hits in correct.items():
        fp = correct["fp", t]
        metrics[arm][t] = {
            "correct_of_16": len(hits - retained),
            "complete_pairs_of_8": pairs[arm, t].count(2),
            "lost_vs_fp": sorted(fp - hits - retained),
            "fixed_vs_fp": sorted(hits - fp - retained),
            "retained_correct_of_8": len(hits & retained),
            "retention_losses": {ref: sorted((correct[ref, t] - hits) & retained)
                                 for ref in ("fp", "q")},
        }
    comparisons = {}
    for ref in ARMS:
        if ref == "sine":
            continue
        tasks = comparisons[ref] = {}
        raw = {}
        for t in TASKS:
            diff = [a - b for a, b in zip(pairs["sine", t], pairs[ref, t])]
            wins, losses, raw[t] = sign_test(diff)
            tasks[t] = {
                "correct_delta": sum(diff),
                "pair_deltas": diff,
                "wins": wins, "losses": losses, "ties": 8 - wins - losses,
                "p_one_sided": float(raw[t]),
                "fixed": sorted(correct["sine", t] - correct[ref, t] - retained),
                "lost": sorted(correct[ref, t] - correct["sine", t] - retained),
            }
        for t, adjusted in holm(raw).items():
            tasks[t]["p_holm"] = float(adjusted)
            tasks[t]["beats_reference"] = adjusted <= ALPHA and tasks[t]["correct_delta"] > 0

    beats_both = all(comparisons[ref][t]["beats_reference"]
                     for ref in ("fp", "q") for t in TASKS)
    no_losses = all(not any(m["retention_losses"].values()) for m in metrics["sine"].values())
    return {
        "metrics": metrics,
        "sine_vs": comparisons,
        "sine_new_corrections_vs_both_translation_and_rotation": {
            t: sorted(correct["sine", t] - correct["translation", t]
                      - correct["rotation", t] - retained) for t in TASKS
        },
        "holm_alpha_per_reference": float(ALPHA),
        "sine_quality_gate": {
            "beats_fp_and_q_all_tasks": beats_both,
            "no_retention_losses_vs_fp_or_q": no_losses,
            "passed": beats_both and no_losses,
        },
    }


if __name__ == "__main__":
    if len(sys.argv) != 4:
        sys.exit(__doc__)
    try:
        result = score(load(sys.argv[1]), load(sys.argv[2]), sys.argv[3])
    except (ValueError, OSError) as error:
        sys.exit(f"score: {error}")
    print(json.dumps(result, sort_keys=True, allow_nan=False, indent=2))
