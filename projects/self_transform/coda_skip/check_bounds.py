"""Offline check of unread scores using a quadratic and 70-digit arithmetic.

Only the bounded path, frozen coefficients and a public batch number are needed.
This is a numerical cross-check, not a floating-point interval proof.
"""

from decimal import Decimal as D, localcontext
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
EPSILON = D("1e-12")


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def probability(gap):
    require(abs(gap) <= 60, "outside the model score range")
    return 1 / (1 + (-D(gap)).exp())


def entropy(x):
    return sum(-p * p.ln() for p in (x, 1 - x) if p)


def score(p, q, r, sign, w):
    u = 2 * r - 1
    js = entropy((p + q + r) / 3) - (entropy(p) + entropy(q) + entropy(r)) / 3
    terms = [1, u, abs(u), sign, sign * (2 * p - 1), sign * (2 * q - 1), sign * u, js]
    return sum(t * c for t, c in zip(terms, w, strict=True))


def optimum(q, r, sign, w):
    # Solve p(3-p-c) = k(1-p)(p+c) at the unique interior maximum.
    require(0 < q < 1 and 0 < r < 1 and sign in (-1, 1) and w[7] < 0, "concavity")
    c = q + r
    k = (-6 * w[4] * sign / w[7]).exp()
    b = 3 - c - k * (1 - c)
    radical = (b * b + 4 * (k - 1) * k * c).sqrt()
    p = 2 * k * c / (b + radical) if b >= 0 else (radical - b) / (2 * (k - 1))
    require(
        0 < p < 1 and abs(p * (3 - p - c) - k * (1 - p) * (p + c)) < D("1e-57"), "root"
    )
    value = score(p, q, r, sign, w)
    require(value >= max(score(t, q, r, sign, w) for t in (D(0), D(1))), "endpoint")
    return p, value


def batch(record, coefficients):
    with localcontext() as ctx:
        ctx.prec = 70
        w = list(map(D, coefficients))
        rows = record["rows"]
        first = record["first"]
        plan = record["ranking"]
        keys = {r["id"] for r in rows}
        require(
            record["path"] == "skip" and len(rows) == len(keys) == 20, "bounded batch"
        )
        require(
            set(plan["upper"]) == keys and set(plan["scores"]) == set(first) <= keys,
            "coverage",
        )
        by_bound = sorted(keys, key=lambda x: (-plan["upper"][x], x))
        require(
            5 <= len(first)
            and by_bound[: len(first)] == plan["order"]
            and set(plan["order"]) == set(first),
            "opening order",
        )
        exact = {}
        upper = {}
        slack, error = [], []
        for r in rows:
            rid = r["id"]
            q, final = probability(r["second"]), probability(r["gap"])
            sign = 1 if r["gap"] > 0 else -1
            _, value = optimum(q, final, sign, w)
            upper[rid] = value
            slack.append(D(plan["upper"][rid]) - value)
            if rid in first:
                actual = score(probability(first[rid]), q, final, sign, w)
                require(actual <= value, "maximum")
                exact[rid] = actual
                error.append(abs(D(plan["scores"][rid]) - actual))
        require(min(slack) > 0 and max(error) < EPSILON, "upper bound or score")
        winners = sorted(exact, key=lambda i: (-exact[i], i))[:5]
        require(winners == plan["ids"], "different top five")
        fifth = exact[winners[-1]]
        skipped = {}
        for rid in sorted(keys - set(first)):
            margin = fifth - upper[rid]
            require(margin > EPSILON, "an unread item could qualify")
            skipped[rid] = dict(maximum=float(upper[rid]), margin=float(margin))
        return dict(
            cutoff=float(fifth),
            fifth_id=winners[-1],
            skipped=skipped,
            min_slack=float(min(slack)),
            max_error=float(max(error)),
        )


def check_all(log, w):
    results, seen = [], set()
    for record in log:
        require(record["index"] == len(results), "batch index")
        data = record["result"]
        result = batch(data, w)
        ids = {r["id"] for r in data["rows"]}
        require(not seen.intersection(ids), "duplicate request")
        seen.update(ids)
        results.append(result)
    require(len(results) == 24, "incomplete shortcut log")
    margins = [
        (entry["margin"], rid) for r in results for rid, entry in r["skipped"].items()
    ]
    return dict(
        batches=results,
        checked=len(seen),
        skipped=len(margins),
        closest=list(min(margins)) if margins else None,
        min_slack=min(r["min_slack"] for r in results),
        max_error=max(r["max_error"] for r in results),
    )


def main():
    folder = HERE / "evidence"
    coefficients = json.loads((HERE / "used.json").read_text())["ask"]["D"]
    with (folder / "local/batches.jsonl").open() as stream:
        # Discard the full-path records. They never enter either calculation.
        records = (
            rec for rec in map(json.loads, stream) if rec["result"]["path"] == "skip"
        )
        info = check_all(records, coefficients)
    path = folder / "bounds.json"
    if sys.argv[1:] == ["--save"]:
        with path.open("x") as output:
            print(
                json.dumps(
                    info, sort_keys=True, separators=(",", ":"), allow_nan=False
                ),
                file=output,
            )
    else:
        require(info == json.loads(path.read_text()), "numerical replay")
    print({k: v for k, v in info.items() if k != "batches"})


if __name__ == "__main__":
    main()
