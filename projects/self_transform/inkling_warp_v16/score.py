"""Score anonymous arms on the last eight rounds of the fixed public order."""
import argparse
import hashlib
import json
from pathlib import Path

from chronology import order

ORDER_SHA256 = "ad3ef18eec6de43a6d342b98903940fbabf2e402f70c9044ef536097b1c6cf24"


def compact(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def unique_object(pairs):
    result = {}
    for name, value in pairs:
        if name in result:
            raise ValueError("duplicate JSON member")
        result[name] = value
    return result


def read(path):
    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_object)


def validate(labels, expected, source):
    if not isinstance(labels, dict) or labels.keys() != expected:
        raise ValueError(f"{source} must map exactly the required {len(expected)} IDs")
    if any(label not in ("00", "01", "10", "11") for label in labels.values()):
        raise ValueError(f"{source} values must be two-bit strings")


def score(key, predictions):
    rows = order()
    if hashlib.sha256((compact(rows) + "\n").encode()).hexdigest() != ORDER_SHA256:
        raise ValueError("unexpected public order")
    all_ids = {item for _, _, item in rows}
    test = {item: job for turn, job, item in rows if 16 <= turn < 24}
    validate(key, test.keys(), "key")
    if not isinstance(predictions, dict) or not predictions:
        raise ValueError("expected a nonempty object of prediction arms")
    arms = {}
    for arm, labels in predictions.items():
        if not isinstance(arm, str) or not arm.strip():
            raise ValueError("arm names must be nonempty strings")
        validate(labels, all_ids, "predictions for each arm")
        jobs = {}
        items = {}
        first = second = 0
        for item, job in test.items():
            actual, guess = key[item], labels[item]
            first += actual[0] == guess[0]
            second += actual[1] == guess[1]
            items[item] = int(actual == guess)
            counts = jobs.setdefault(job, {"joint": 0, "n": 0})
            counts["joint"] += items[item]
            counts["n"] += 1
        arms[arm] = {
            "joint": sum(items.values()), "first": first, "second": second,
            "n": len(test), "jobs": jobs, "items": items,
        }
    return {"arms": arms}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", type=Path)
    parser.add_argument("predictions", type=Path)
    args = parser.parse_args()
    try:
        report = score(read(args.key), read(args.predictions))
    except (OSError, ValueError, RecursionError) as exc:
        parser.error(str(exc))
    print(compact(report))
