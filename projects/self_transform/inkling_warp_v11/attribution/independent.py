#!/usr/bin/env python3
"""Independent v10 fit attribution. Read only the fit metadata and logits.

python3 -B independent.py train.json fits.jsonl > independent.json
"""
import argparse
import json
import math
from pathlib import Path
import sys

TASKS = ("intake", "appeal", "release")
ARMS = ("continued", "schedule", "svd", "both")
STEPS = (0, 3, 25)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def decode(text):
    def unique(kvs):
        obj = dict(kvs)
        require(len(obj) == len(kvs), "duplicate JSON key")
        return obj

    def reject(value):
        raise ValueError(f"nonfinite number {value}")

    return json.loads(text, object_pairs_hook=unique, parse_constant=reject)


def read_rows(path):
    with path.open(encoding="utf-8") as reader:
        for i, line in enumerate(reader, 1):
            try:
                row = decode(line)
            except ValueError as exc:
                raise ValueError(f"fits line {i}: {exc}") from exc
            yield row


def group_training(train):
    require(type(train) is dict and train.keys() == set(TASKS), "wrong training tasks")
    groups = {}
    for t in TASKS:
        rows = train[t]
        require(type(rows) is list and len(rows) == 8, f"{t}: expected eight fit items")
        seen = set()
        cells = {}
        for row in rows:
            require(type(row) is dict and row.keys() == {"id", "gold", "pair", "flags", "matches"},
                    f"{t}: invalid training record")
            uid, gold, pair = row["id"], row["gold"], row["pair"]
            require(type(pair) is int and 0 <= pair < 4, f"{t}: invalid pair")
            require(uid in (f"train-{t}-{2 * pair}", f"train-{t}-{2 * pair + 1}"),
                    f"{t}: unexpected id")
            require(uid not in seen, f"{t}: duplicate id")
            seen.add(uid)
            require(gold in ("YES", "NO") and (pair, gold) not in cells,
                    f"{t}: invalid pair labels")
            require(type(row["flags"]) is str and row["flags"].strip(), f"{t}: invalid flags")
            matches = row["matches"]
            require(type(matches) is list and len(matches) == 1 and
                    type(matches[0]) is list and len(matches[0]) == 2 and
                    matches[0][0] == t and type(matches[0][1]) is int and matches[0][1] >= 0,
                    f"{t}: invalid matches")
            cells[pair, gold] = uid
        groups[t] = [(cells[i, "YES"], cells[i, "NO"]) for i in range(4)]
    return groups


def collect_logits(groups, rows):
    valid = {uid for task in groups.values() for pair in task for uid in pair}
    values = {(arm, step): {} for arm in ARMS for step in STEPS}
    for i, row in enumerate(rows, 1):
        prefix = f"fits line {i}: "
        require(type(row) is dict and row.keys() == {"id", "step", "arm", "margin"},
                prefix + "invalid record")
        uid, arm, step, m = row["id"], row["arm"], row["step"], row["margin"]
        require(type(uid) is str and uid in valid, prefix + "unknown id")
        require(arm in ARMS, prefix + "unknown arm")
        require(type(step) is int and step in STEPS, prefix + "invalid step")
        require(type(m) in (float, int), prefix + "nonnumeric logit")
        try:
            m = float(m)
        except OverflowError:
            raise ValueError(prefix + "logit out of range") from None
        require(math.isfinite(m), prefix + "nonfinite logit")
        block = values[arm, step]
        require(uid not in block, prefix + "duplicate logit")
        block[uid] = m
    for (arm, step), block in values.items():
        require(block.keys() == valid, f"{arm} step {step}: incomplete logits")
    return values


def tanh_sum(xs, b):
    """Sum of tanh half-margins, rescaled by a positive factor near saturation.

    With balanced labels the BCE derivative vanishes iff this sum is zero.
    When four positive and four negative terms saturate, their leading ±1s
    cancel. Use tanh(v/2) = sign(v) * (1 - 2/(exp(abs(v))+1)) and factor
    out the largest exponential tail before deciding which way to bisect.
    """
    v = [m + b for m in xs]
    total = math.fsum(math.tanh(x * .5) for x in v)
    if (abs(total) < 1e-7 and sum(x > 0 for x in v) == len(v) // 2
            and sum(x < 0 for x in v) == len(v) // 2):
        nearest = min(abs(x) for x in v)
        return math.fsum(-math.copysign(math.exp(nearest - abs(x)) /
                                       (1 + math.exp(-abs(x))), x) for x in v)
    return total


def offset(margins):
    xs = sorted(margins)
    lo, hi = -xs[-1], -xs[0]
    while lo < hi:
        mid = lo / 2 + hi / 2 if lo < 0 < hi else lo + (hi - lo) / 2
        if mid <= lo or mid >= hi:
            break
        value = tanh_sum(xs, mid)
        if value == 0:
            return mid or 0.0
        if value < 0:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda x: abs(tanh_sum(xs, x))) or 0.0


def loss(pairs):
    """Compute the eight item losses directly from their oriented logits."""
    n = len(pairs) * 2
    return math.fsum((max(0.0, x) + math.log1p(math.exp(-abs(x)))) / n
                     for p, neg in pairs for x in (-p, neg))


def shift(pairs, delta):
    return [(p + delta, n + delta) for p, n in pairs]


def split_loss(pairs):
    b = offset([m for pair in pairs for m in pair])
    raw = loss(pairs)
    shared_optimum = loss(shift(pairs, b))
    private = []
    for p, n in pairs:
        c = .5 * p + .5 * n
        private.append((p - c, n - c))
    gap = loss(private)
    out = {"offset": b, "loss": raw, "gap": gap,
           "centers": shared_optimum - gap, "shared": raw - shared_optimum}
    require(all(math.isfinite(v) for v in out.values()), "nonfinite attribution")
    return out


def verify(pairs):
    """A common translation adds to every center and leaves each gap intact.

    Private recentering cancels the translation. The common optimum cancels
    it with the opposite change in b. Only raw loss and shared cost can move.
    """
    result = split_loss(pairs)
    scale = max(1.0, *(abs(m) for pair in pairs for m in pair))
    tol = 2e-12 + 32 * math.ulp(scale)

    def check(x, y, name):
        require(abs(x - y) <= tol, f"failed {name} check")

    for delta in (0.0, -7.25, 7.25):
        other = result if not delta else split_loss(shift(pairs, delta))
        check(other["offset"], result["offset"] - delta, "offset translation")
        for key in ("gap", "centers"):
            check(other[key], result[key], key + " invariance")
        check(other["shared"] - result["shared"], other["loss"] - result["loss"],
              "change in shared cost")
        pieces = [other[key] for key in ("gap", "centers", "shared")]
        require(min(pieces) >= -tol, "negative attribution beyond rounding tolerance")
        check(math.fsum(pieces), other["loss"], "loss reconstruction")
    return result


def evaluate(train, fits):
    groups = group_training(train)
    logits = collect_logits(groups, fits)
    out = {}
    for arm in ARMS:
        out[arm] = {}
        for step in STEPS:
            block = logits[arm, step]
            out[arm][str(step)] = {
                t: verify([(block[pos], block[neg]) for pos, neg in groups[t]])
                for t in TASKS
            }
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("train", type=Path)
    parser.add_argument("fits", type=Path)
    args = parser.parse_args()
    try:
        result = evaluate(decode(args.train.read_text(encoding="utf-8")), read_rows(args.fits))
        print(json.dumps(result, sort_keys=True, separators=(",", ":"), allow_nan=False))
    except (OSError, ValueError, ArithmeticError, RecursionError) as exc:
        print(f"independent.py: {exc}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
