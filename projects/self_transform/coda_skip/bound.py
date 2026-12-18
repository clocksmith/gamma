"""Rank the original FD consultant exactly, skipping provably uncompetitive first reads."""

import math
from pathlib import Path
import sys

sys.path.append(str(Path(__file__).resolve().parents[1] / "readouts"))
from common import check
from policy import apply, expectation, features

BUDGET = 5


def priority(gap, first, second, w):
    return apply(w, features(dict(gap=gap, D=[first, second, gap]), "D"))


def ceiling(gap, second, w):
    """Upper tangent of the concave FD score as the missing Yes probability varies."""
    check(len(w) == 8 and w[7] < 0 and max(map(abs, w)) < 1, "expected the original FD fit")
    u = expectation(gap)
    sign = 1 if gap > 0 else -1
    v = expectation(second)
    fixed = apply(w, [u, abs(u), sign, 0, sign * v, sign * u, 0])
    q, r = 0.5 * (1 + v), 0.5 * (1 + u)
    slope = w[4] * sign

    def derivative(p):
        m = (p + q + r) / 3
        return 2 * slope + (w[7] / 3) * (math.log((1 - m) / m) - math.log((1 - p) / p))

    # Concavity makes any interior tangent valid. Search for a nearly horizontal one.
    left, right = 0.0, 1.0
    for _ in range(24):
        p = (left + right) / 2
        if derivative(p) > 0:
            left = p
        else:
            right = p
    p = (left + right) / 2

    def h(x):
        return -sum(z * math.log(z) for z in (x, 1 - x) if z > 0)

    js = h((p + q + r) / 3) - (h(p) + h(q) + h(r)) / 3
    value = fixed + slope * (2 * p - 1) + w[7] * js
    d = derivative(p)
    # Charge a safety margin far above observed CPU rounding. Never drop equality.
    return value + max(-p * d, (1 - p) * d) + 1e-7


def ranking(scores):
    return sorted(scores, key=lambda name: (-scores[name], name))[:BUDGET]


def bounded(rows, w, get_first):
    """Only get_first can access the hidden first Coda. No peer values or labels."""
    check(len(rows) == len({r["id"] for r in rows}) == 20, "round")
    estimates = {r["id"]: ceiling(r["gap"], r["second"], w) for r in rows}
    scores = {}
    trace = []
    for row in sorted(rows, key=lambda r: (-estimates[r["id"]], r["id"])):
        rid = row["id"]
        if len(scores) >= BUDGET and estimates[rid] < scores[ranking(scores)[-1]]:
            break
        first = get_first(rid)
        value = priority(row["gap"], first, row["second"], w)
        check(value <= estimates[rid], "score above bound")
        scores[rid] = value
        trace.append(rid)
    winners = ranking(scores)
    check(len(winners) == BUDGET, "missing winners")
    return dict(upper=estimates, order=trace, scores=scores, ids=winners)
