"""Replay only fit and dev records. Usage: python3 devscore.py cases.json study.jsonl"""
from collections import defaultdict
import json
import math
import sys

SPECIALTIES = ("schema", "policy", "time", "missing")
TRAINABLE = ("translation", "rotation", "sine", "sineOnly", "lora")
BASELINES = ("fp", "q")
ARMS = (*BASELINES, *TRAINABLE, "retrieve")


def require(value, reason):
    if not value:
        raise ValueError(reason)


def unique_fields(items):
    obj = {}
    for k, v in items:
        require(k not in obj, f"duplicate JSON field {k!r}")
        obj[k] = v
    return obj


def finite(value):
    return type(value) in (float, int) and math.isfinite(value)


def index_cases(path):
    with open(path, encoding="utf8") as stream:
        cases = json.load(stream, object_pairs_hook=unique_fields)
    require(isinstance(cases, list), "expected a case array")
    labels = {}
    groups = defaultdict(set)
    pairs = defaultdict(lambda: defaultdict(list))
    for n, row in enumerate(cases):
        require(isinstance(row, dict), f"case {n} must be an object")
        key, task, part, pair, gold = (row.get(k) for k in ("id", "t", "part", "pair", "gold"))
        require(isinstance(key, str) and key and key not in labels, f"bad or duplicate case ID {key!r}")
        require(task in (*SPECIALTIES, "retain") and part in ("fit", "dev")
                and (task != "retain" or part == "dev"), f"invalid case group for {key}")
        require(gold in ("YES", "NO"), f"invalid gold value for {key}")
        labels[key] = gold
        groups[task, part].add(key)
        if task != "retain":
            require(type(pair) in (str, int), f"invalid pair for {key}")
            pairs[task, part][pair].append(key)
    for task in SPECIALTIES:
        for part in ("fit", "dev"):
            group = pairs[task, part]
            require(len(group) == 4 and all(len(p) == 2 for p in group.values()),
                    f"expected four pairs for {task}/{part}")
    require(len(groups["retain", "dev"]) == 4, "expected four shared retention cases")
    return labels, groups, pairs


def read_log(path, labels, groups):
    retained = groups["retain", "dev"]
    evaluation = {(task, arm): {} for task in SPECIALTIES for arm in ARMS}
    fit = {(task, arm, s): {} for task in SPECIALTIES for arm in TRAINABLE for s in (1, -1)}
    choices = {}
    with open(path, encoding="utf8") as stream:
        for n, line in enumerate(stream, start=1):
            if not line.strip():
                continue
            row = json.loads(line, object_pairs_hook=unique_fields)
            if not isinstance(row, dict) or row.get("type") not in ("fit", "eval", "selection"):
                continue
            kind, task, arm = row["type"], row.get("t"), row.get("arm")
            prefix = f"line {n} ({task}/{arm})"
            require(task in SPECIALTIES and arm in (ARMS if kind == "eval" else TRAINABLE),
                    f"{prefix} invalid task or arm")
            if kind == "selection":
                require((task, arm) not in choices, f"{prefix} duplicate selection")
                require(finite(row.get("loss")), f"{prefix} invalid selection loss")
                choices[task, arm] = row.get("winner"), row["loss"]
                continue
            key, values = row.get("id"), row.get("scores")
            require(isinstance(values, list) and len(values) == 2 and all(map(finite, values)),
                    f"{prefix} invalid scores")
            yes, no = values
            prediction = "YES" if yes > no else "NO"
            require(prediction == row.get("answer"), f"{prefix} answer mismatch for {key}")
            if kind == "fit":
                sign = row.get("sign")
                require(type(sign) is int and sign in (-1, 1), f"{prefix} invalid sign")
                bucket = fit[task, arm, sign]
                allowed = groups[task, "fit"]
            else:
                bucket = evaluation[task, arm]
                allowed = groups[task, "dev"] | retained
            require(isinstance(key, str) and key in allowed and key not in bucket,
                    f"{prefix} unexpected or duplicate {kind} ID {key}")
            if kind == "fit":
                gap = no - yes if labels[key] == "YES" else yes - no
                bucket[key] = max(0, gap) + math.log1p(math.exp(-abs(gap)))
            else:
                bucket[key] = prediction == labels[key]
    for (task, arm), records in evaluation.items():
        missing = (groups[task, "dev"] | retained) - records.keys()
        require(not missing, f"{task}/{arm} missing eval {sorted(missing)}")
    return evaluation, fit, choices


def replay_selection(fit, choices):
    report = {}
    for task in SPECIALTIES:
        report[task] = {}
        for arm in TRAINABLE:
            name = f"{task}/{arm}"
            losses = {}
            for sign in (1, -1):
                sample = fit[task, arm, sign]
                require(len(sample) == 8, f"{name}/{sign} expected eight fit scores")
                losses[sign] = math.fsum(sample.values()) / 8
            sign = 1 if losses[1] <= losses[-1] else -1
            require((task, arm) in choices, f"{name} missing selection")
            winner, loss = choices[task, arm]
            expected = f"{name}/{sign}"
            require(expected == winner, f"{name} expected winner {expected}, got {winner}")
            require(math.isclose(loss, losses[sign], rel_tol=1e-6, abs_tol=1e-7),
                    f"{name} expected loss {losses[sign]}, got {loss}")
            report[task][arm] = {"winner": expected, "positive_loss": losses[1],
                                "negative_loss": losses[-1], "recorded_loss": loss}
    return report


def changes(hits, reference, subset):
    return {"fixed": sorted((hits - reference) & subset),
            "lost": sorted((reference - hits) & subset)}


def replay(cases_path, log_path):
    labels, groups, pairs = index_cases(cases_path)
    evaluations, fit, choices = read_log(log_path, labels, groups)
    selections = replay_selection(fit, choices)
    retained = groups["retain", "dev"]
    hits = {k: {key for key, ok in records.items() if ok} for k, records in evaluations.items()}
    metrics = {}
    totals = {}
    new = {}
    for task in SPECIALTIES:
        dev = groups[task, "dev"]
        metrics[task] = {}
        for arm in ARMS:
            passed = hits[task, arm]
            metrics[task][arm] = {
                "correct": len(passed & dev),
                "complete_pairs": sum(set(p) <= passed for p in pairs[task, "dev"].values()),
                "retained": len(passed & retained),
                "vs": {base: {"dev": changes(passed, hits[task, base], dev),
                              "retention": changes(passed, hits[task, base], retained)}
                       for base in BASELINES},
            }
        new[task] = sorted((hits[task, "sine"] & dev) - hits[task, "translation"]
                           - hits[task, "rotation"])
    for arm in ARMS:
        totals[arm] = {field: sum(metrics[task][arm][field] for task in SPECIALTIES)
                       for field in ("correct", "complete_pairs", "retained")}
    return {
        "scope": "development only",
        "denominators": {"per_task": {"correct": 8, "complete_pairs": 4, "retained": 4},
                         "overall": {"correct": 32, "complete_pairs": 16, "retained": 16}},
        "totals": totals,
        "per_task": metrics,
        "sine_corrections_missed_by_translation_and_rotation": new,
        "selections": selections,
    }


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    try:
        result = replay(*sys.argv[1:])
        print(json.dumps(result, sort_keys=True, indent=2, allow_nan=False))
    except (OSError, ValueError, OverflowError) as exc:
        sys.exit(f"devscore: {exc}")
