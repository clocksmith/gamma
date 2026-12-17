#!/usr/bin/env python3
"""Score the exact nonempty subset specified by the key. All results are counts.

Usage: python3 score.py KEY.json PREDICTIONS.json OUTPUT.json
A and B count each project's correct answers. Exact counts require both
answers to be correct. Agree and differ are defined by the authorized key.
"""
import argparse
import json
import os
from pathlib import Path
import re
import tempfile

ITEM_ID = re.compile(r"p(?:0[1-9]|1[0-9]|20)-(?:0[1-9]|1[0-9]|2[0-4])")
PAIRS = {"00", "01", "10", "11"}


def unique_object(entries):
    obj = {}
    for name, value in entries:
        if name in obj:
            raise ValueError("duplicate JSON key")
        obj[name] = value
    return obj


def invalid_number(_):
    raise ValueError("invalid JSON number")


def read_pairs(path):
    data = json.loads(path.read_text(encoding="utf-8"),
                      object_pairs_hook=unique_object, parse_constant=invalid_number)
    if not isinstance(data, dict) or not data:
        raise ValueError("expected a nonempty object")
    for name, pair in data.items():
        if not ITEM_ID.fullmatch(name):
            raise ValueError("invalid item ID")
        if not isinstance(pair, str) or pair not in PAIRS:
            raise ValueError("invalid answer")
    return data


def counts():
    return {
        "total": 0, "exact": 0, "A": 0, "B": 0,
        "agree": {"total": 0, "exact": 0},
        "differ": {"total": 0, "exact": 0},
    }


def score(key, predictions):
    if key.keys() != predictions.keys():
        raise ValueError("predictions must contain exactly the authorized item IDs")
    overall = counts()
    by_job = {job: counts() for job in sorted({k[:3] for k in key})}
    for name, truth in key.items():
        guess = predictions[name]
        subset = "agree" if truth[0] == truth[1] else "differ"
        for group in (overall, by_job[name[:3]]):
            group["total"] += 1
            group["exact"] += guess == truth
            group["A"] += guess[0] == truth[0]
            group["B"] += guess[1] == truth[1]
            group[subset]["total"] += 1
            group[subset]["exact"] += guess == truth
    return {"overall": overall, "by_job": by_job}


def write_result(path, result):
    stream = tempfile.NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, delete=False
    )
    temp = Path(stream.name)
    try:
        with stream:
            json.dump(result, stream, indent=2, sort_keys=True)
            stream.write("\n")
        os.replace(temp, path)
    finally:
        if temp.exists():
            temp.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("key", type=Path)
    parser.add_argument("predictions", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        key = read_pairs(args.key)
        predictions = read_pairs(args.predictions)
        result = score(key, predictions)
        if args.output.exists() and any(args.output.samefile(p)
                                        for p in (args.key, args.predictions)):
            raise ValueError("output cannot overwrite an input")
        write_result(args.output, result)
    except (OSError, ValueError, RecursionError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
