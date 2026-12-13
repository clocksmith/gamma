"""Exact single-input distance in the real-valued margin model."""

from itertools import product
import json


def distance(x):
    raw = sum(x)
    s = 1 if raw > 0 else -1
    left = raw
    for n, v in enumerate(sorted(x, key=lambda t: -s * t), 1):
        left -= 2 * v
        if (left > 0) != (raw > 0):
            return n
    return None


def exhaustive(x):
    return min(
        (
            sum(bits)
            for bits in product((0, 1), repeat=len(x))
            if (sum((1 - 2 * b) * v for v, b in zip(x, bits)) > 0) != (sum(x) > 0)
        ),
        default=None,
    )


if __name__ == "__main__":
    for x in product(range(-2, 3), repeat=5):
        assert distance(x) == exhaustive(x)
    from fit import X, cases

    records = {r["id"]: distance(x.tolist()) for r, x in zip(cases, X) if r["pair"] > 2}
    print(json.dumps(records, indent=2))
