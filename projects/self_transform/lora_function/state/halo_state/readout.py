"""Grade collected replies to the bin items and read them out by depth: the share right, the output tokens, how
many items drew both a right and a wrong answer across their samples, and the rule of design.md for going on.

Run: python -m competition.state_tracking.readout --items items.jsonl --replies NAME=replies.jsonl [NAME=...]
Replies come from competition.role_conflict.replies, one line per item and sampling seed.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

GAP_NEEDED = 0.30  # reasoning must beat direct answers by this much, at two adjacent depths
MIXED_NEEDED = 0.30  # the share of items whose samples hold both a right and a wrong answer
DRAWS = 2000  # resamples of whole sets behind each interval


def load(path: str) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line.strip()]


def is_right(item: dict, reply: dict) -> bool | None:
    """Whether ``reply`` states the item's number and nothing else and is known to have ended normally. None for a
    failed request, which is missing data and no answer. A reply cut off at the token limit, or one with no finish
    reason, is wrong."""
    if reply.get("error"):
        return None
    text = reply.get("response")
    return isinstance(text, str) and text.strip() == item["expected"] and reply.get("finish_reason") == "stop"


def grade(items: list[dict], replies: list[dict]) -> dict[tuple[str, int], bool | None]:
    """Every reply's grade by (item, seed). Raises on a reply to an item the file does not hold and on a second
    reply for one item and seed."""
    known = {item["item_id"]: item for item in items}
    grades = {}
    for reply in replies:
        key = (reply["item_id"], reply["seed"])
        if key[0] not in known:
            raise ValueError(f"a reply names {key[0]!r}, which the item file does not hold")
        if key in grades:
            raise ValueError(f"two replies for {key[0]!r} at seed {key[1]}")
        grades[key] = is_right(known[key[0]], reply)
    return grades


def by_depth(items: list[dict], replies: list[dict]) -> dict[int, dict]:
    """Per depth among ``items``: items, graded replies, failed requests, the share of graded replies that are
    right, the mean output tokens of a graded reply, how many items have at least two graded replies, and how many
    of those hold both a right and a wrong one. Raises as ``grade`` does."""
    depth_of = {item["item_id"]: item["depth"] for item in items}
    per_item = defaultdict(list)
    failed = defaultdict(int)
    for (item_id, _), right in grade(items, replies).items():
        if right is None:
            failed[depth_of[item_id]] += 1
        else:
            per_item[item_id].append(right)
    tokens = defaultdict(list)
    for reply in replies:
        if not reply.get("error") and reply.get("completion_tokens") is not None:
            tokens[depth_of[reply["item_id"]]].append(reply["completion_tokens"])
    report = {}
    for depth in sorted(set(depth_of.values())):
        ids = [item_id for item_id, at in depth_of.items() if at == depth]
        graded = [right for item_id in ids for right in per_item[item_id]]
        sampled = [per_item[item_id] for item_id in ids if len(per_item[item_id]) >= 2]
        report[depth] = {
            "items": len(ids),
            "graded": len(graded),
            "failed": failed[depth],
            "right": mean(graded) if graded else None,
            "mean_output_tokens": mean(tokens[depth]) if tokens[depth] else None,
            "sampled_items": len(sampled),
            "mixed_items": sum(len(set(g)) == 2 for g in sampled),
        }
    return report


def interval_over_sets(by_set: dict[str, list[float]]) -> list[float] | None:
    """The 2.5th and 97.5th percentiles of the mean of ``by_set``'s values when whole sets are redrawn with
    replacement, DRAWS times from a fixed seed. None when there is no set."""
    names = sorted(by_set)
    if not names:
        return None
    rng = random.Random(0)
    means = []
    while len(means) < DRAWS:
        values = [value for name in rng.choices(names, k=len(names)) for value in by_set[name]]
        if values:
            means.append(mean(values))
    means.sort()
    return [means[int(0.025 * DRAWS)], means[int(0.975 * DRAWS) - 1]]


def by_length(items: list[dict], replies: list[dict]) -> dict[int, dict]:
    """Per list length among ``items``: items, graded replies, failed requests, the share of graded replies that
    are right with its interval over sets, and the mean output tokens of a graded reply for each operation of
    the list. Raises as ``grade`` does."""
    known = {item["item_id"]: item for item in items}
    right_by_set = defaultdict(lambda: defaultdict(list))
    failed = defaultdict(int)
    for (item_id, _), right in grade(items, replies).items():
        item = known[item_id]
        if right is None:
            failed[item["length"]] += 1
        else:
            right_by_set[item["length"]][item["set_id"]].append(right)
    tokens = defaultdict(list)
    for reply in replies:
        if not reply.get("error") and reply.get("completion_tokens") is not None:
            tokens[known[reply["item_id"]]["length"]].append(reply["completion_tokens"])
    report = {}
    for length in sorted({item["length"] for item in items}):
        graded = [right for rights in right_by_set[length].values() for right in rights]
        report[length] = {
            "items": sum(item["length"] == length for item in items),
            "graded": len(graded),
            "failed": failed[length],
            "right": mean(graded) if graded else None,
            "right_interval": interval_over_sets(right_by_set[length]),
            "output_tokens_per_operation": mean(tokens[length]) / length if tokens[length] else None,
        }
    return report


def paired_gap(items: list[dict], direct: list[dict], reasoned: list[dict]) -> dict[int, dict]:
    """Per depth: how many replies each collection has graded, how many (item, seed) pairs both have graded, the
    share right with reasoning minus the share right without on those pairs, and that difference's interval over
    sets. ``gap`` is None where the collections share no graded pair."""
    without, with_reasoning = grade(items, direct), grade(items, reasoned)
    report = {}
    for depth in sorted({item["depth"] for item in items}):
        set_of = {item["item_id"]: item["set_id"] for item in items if item["depth"] == depth}
        a = {key for key, right in without.items() if key[0] in set_of and right is not None}
        b = {key for key, right in with_reasoning.items() if key[0] in set_of and right is not None}
        by_set = defaultdict(list)
        for key in a & b:
            by_set[set_of[key[0]]].append(with_reasoning[key] - without[key])
        differences = [value for values in by_set.values() for value in values]
        report[depth] = {
            "direct_graded": len(a),
            "reasoned_graded": len(b),
            "both_graded": len(a & b),
            "gap": mean(differences) if differences else None,
            "interval": interval_over_sets(by_set),
        }
    return report


def verdict(items: list[dict], direct: list[dict], reasoned: list[dict], sampled: list[dict]) -> dict:
    """The rule of design.md: on the pairs both collections graded, reasoning beats direct answers by GAP_NEEDED
    at two adjacent depths, and at least MIXED_NEEDED of all the file's items are mixed in ``sampled``. An item
    with fewer than two graded samples is counted as not mixed and reported as unsampled."""
    gaps = paired_gap(items, direct, reasoned)
    wide = [gap["gap"] is not None and gap["gap"] >= GAP_NEEDED for gap in gaps.values()]
    known = {item["item_id"]: item for item in items}
    per_item = defaultdict(list)
    for (item_id, _), right in grade(items, sampled).items():
        if right is not None:
            per_item[item_id].append(right)
    mixed_by_set = defaultdict(list)
    for item_id, item in known.items():
        mixed_by_set[item["set_id"]].append(len(set(per_item[item_id])) == 2)
    mixed = [value for values in mixed_by_set.values() for value in values]
    share = mean(mixed) if mixed else None
    return {
        "paired_gap_by_depth": gaps,
        "gap_at_two_adjacent_depths": any(first and second for first, second in zip(wide, wide[1:], strict=False)),
        "mixed_items": sum(mixed),
        "unsampled_items": sum(len(per_item[item_id]) < 2 for item_id in known),
        "mixed_share": share,
        "mixed_share_interval": interval_over_sets(mixed_by_set),
        "enough_mixed": share is not None and share >= MIXED_NEEDED,
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--items", required=True)
    ap.add_argument("--replies", nargs="+", required=True, metavar="NAME=FILE")
    a = ap.parse_args()
    items = load(a.items)
    replies = {}
    for spec in a.replies:
        name, _, path = spec.partition("=")
        replies[name] = load(path)
    report = {name: by_depth(items, rows) for name, rows in replies.items()}
    if {"direct", "reasoned", "sampled"} <= set(replies):
        report["verdict"] = verdict(items, replies["direct"], replies["reasoned"], replies["sampled"])
    sys.stdout.write(json.dumps(report, indent=1) + "\n")


if __name__ == "__main__":
    main()
