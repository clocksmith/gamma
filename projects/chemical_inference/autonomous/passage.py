"""First-round bounds for one *shared*, prefill-only candidate set.

The oracle gets the order of all in-set tokens right for free. It stops at
the first missing ID. This is a diagnostic on a saved greedy continuation,
never a drafter, a trained model, a throughput measurement or a holdout.
"""

import json
from math import comb
from pathlib import Path
from statistics import mean


def ceiling(output, support, length):
    """Count the correction or bonus exactly once. The anchor is already out."""
    if length < 1 or len(output) < length + 1:
        raise ValueError("need a full block and a target decision after it")
    for index, token in enumerate(output[:length]):
        if token not in support:
            return index + 1
    return length + 1


def fp16_bytes(length, vocab, rank=None):
    """Static pair tables or U[position, token, r] and K[edge, r, r]."""
    if length < 2 or vocab < 1 or (rank is not None and rank < 1):
        raise ValueError("invalid shape")
    edges = comb(length, 2)
    if rank is None:
        return 2 * edges * vocab**2
    return 2 * (length * vocab * rank + edges * rank**2)


def report(data):
    results = {}
    for length in (32, 64):
        rows = {}
        for copy in (False, True):
            counts = []
            for case in data["cases"]:
                top = case["top"]
                if len(set(top)) != 64 or len(top) != 64 or top[0] != case["anchor"]:
                    raise ValueError("expected 64 prefill IDs led by the anchor")
                support = set(top)
                if copy:
                    support.update(case["input"])
                counts.append(ceiling(case["output"], support, length))
            rows["top64_plus_prompt" if copy else "top64"] = {
                "committed_ceiling": counts,
                "mean_ceiling": mean(counts),
                "max_committed_per_scored_position": mean(counts) / (length + 1),
            }
        results[length] = rows
    return results


if __name__ == "__main__":
    data = json.loads(Path(__file__).with_name("traces.json").read_text())
    print(json.dumps(report(data), indent=2))
    for length in (32, 64):
        for vocab in (32768, 128256, 248320):
            print(length, vocab, {r: fp16_bytes(length, vocab, r) for r in (None, 16, 64, 256)})
