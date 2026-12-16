"""Exact checks for separating mixtures and a public count for 120 reversible moves."""

from fractions import Fraction as F
from itertools import permutations, product
import json
import sys

from recount import RAW, read, base, logits
from calls_report import INPUTS
from choice_report import SCHEMA
from desks import DESKS


ARMS = ("catalog", "shared", "near", "combined")
REFERENCE = (16, 24, 35, 37)
PERM = tuple(permutations(range(5)))
DENOMS = (1, 2, 4, 10)
EDIT = "e48ab1b8d12c6d747644170aa8424653b5ebfc74372774e9aac2946e97b04aac"


def verify_cut(cut):
    """The stated wrong alternatives must beat the target throughout the allowed simplex."""
    d, gates, goal, witness = cut
    assert d in DENOMS and len(gates) == len(goal) == 5 and witness
    weights = sum(F(q) for q in gates)
    assert all(q >= 0 for q in gates) and abs(weights - 1) < F(1, 1000000)
    assert all(z > 0 and len(row) == 5 for z, row in witness)
    a = [sum(F(z) * (F(row[j]) - F(goal[j])) for z, row in witness) for j in range(5)]
    original = sum(v * F(q) for v, q in zip(a, gates, strict=True)) / weights
    assert all((d - 1) * original + component > 0 for component in a)
    return d


def history(name):
    return list(map(json.loads, (RAW / (name + ".jsonl")).read_bytes().splitlines()))


def audit(label):
    events = history(label)
    select = lambda t: [r for r in events if r["event"] == t]
    assert (
        __debug__
        and select("complete") == [events[-1]]
        and events[-1]["seconds"] < 4500
    )
    assert select("runtime")[0]["threads"] == 6 and events[-1]["peak_kib"] < 52 * 2**20
    (initial,) = select("open")
    assert initial["model"] == base and initial["logits"] == logits
    (inp,) = select("input")
    assert (inp["inputs"], inp["edit"], inp["schema"]) == (INPUTS, EDIT, SCHEMA)
    assert [(x["arm"], x["model"], x["sha"]) for x in select("restored")] == [
        (k, base, logits) for k in ARMS
    ]
    assert (
        [x["arm"] for x in select("finish")]
        == [x["arm"] for x in select("begin")]
        == list(ARMS)
    )
    assert all(0 < x["size"] < 2**20 for x in select("finish"))
    slices = {}
    for q in events:
        if q["event"] == "begin":
            arm = q["arm"]
            slices[arm] = []
        elif q["event"] == "slice":
            assert q["error"] < 0.001
            slices[arm].append(q)
    refs = {
        "catalog": [
            x
            for x in history("choice01")
            if x["event"] == "features" and x["split"] == "validation"
        ]
    }
    for x in history("potential01"):
        if x["event"] == "begin":
            arm = x["arm"]
            refs[arm] = []
        elif x["event"] == "batch":
            refs[arm].append(x)
    for k in ARMS:
        assert (
            len(slices[k]) == len(refs[k])
            and sum(x["choices"] for x in slices[k]) == 422
        )
        assert sum(x["positions"] for x in slices[k]) == 894
        for r, t in zip(slices[k], refs[k], strict=True):
            assert all(r[j] == t[j] for j in ("features", "target", "positions"))
            if k != "catalog":
                assert t["inputs"] == r["inputs"] and t["choices"] == r["choices"]
            else:
                assert t["decisions"] == r["choices"]
    return events


def selection(stage, mask):
    # A tie favors fewer moved weights then lexicographic indices.
    cost = [sum(i != v for i, v in enumerate(p)) for p in PERM]
    args = {}
    for a, b in product(range(120), repeat=2):
        wins = stage[0][a] & stage[1][b] & mask
        choice = (cost[a] + cost[b], a, b)
        if wins not in args or choice < args[wins]:
            args[wins] = choice
    _, _, a, b, c = min(
        (-(m & u).bit_count(), fee + cost[c], a, b, c)
        for m, (fee, a, b) in args.items()
        for c, u in enumerate(stage[2])
    )
    return (a, b, c), stage[0][a] & stage[1][b] & stage[2][c]


def rows(items):
    desks = items["domain"]
    assert sorted(desks) == sorted(
        d for d, v in DESKS.items() for _ in range(2 * len(v.split()))
    )
    assert len(set(items["order"])) == len(desks) == 64
    for i, name in enumerate(ARMS):
        r = items["arms"][name]
        assert len(r) == 64 and sum(q["n"] for q in r) == 422
        bits = [tuple(int(s, 16) for s in x["passes"]) for x in r]
        assert all(len(b) == 3 and all(0 <= q < (1 << 120) for q in b) for b in bits)
        assert sum(x["native"] for x in r) == REFERENCE[i]
        assert all(
            a[0] & a[1] & a[2] & 1 == x["projected"]
            for a, x in zip(bits, r, strict=True)
        )
        stage = [
            [
                sum(((a[j] >> p) & 1) << k for k, a in enumerate(bits))
                for p in range(120)
            ]
            for j in range(3)
        ]
        mask = (1 << 64) - 1
        shared = max(
            (stage[0][p] & stage[1][p] & stage[2][p]).bit_count() for p in range(120)
        )
        which, winning = selection(stage, mask)
        other = 0
        for d in DESKS:
            out = sum((q == d) << j for j, q in enumerate(desks))
            other |= selection(stage, mask ^ out)[1] & out
        cuts = [verify_cut(x["cut"]) if x["cut"] is not None else None for x in r]
        bounds = [sum(z is None or z > d for z in cuts) for d in reversed(DENOMS)]
        assert (
            shared <= winning.bit_count() <= bounds[-1]
            and other.bit_count() <= winning.bit_count()
        )
        assert sum(x["projected"] for x in r) <= shared and all(
            z is None or not x["projected"] for x, z in zip(r, cuts, strict=True)
        )
        yield [
            name,
            REFERENCE[i],
            sum(x["diff"] for x in r),
            shared,
            winning.bit_count(),
            other.bit_count(),
            *bounds,
            "/".join(map(str, which)),
        ]


def report(label):
    log = audit(label)
    data = read(RAW / (label + ".depth.json"))
    assert data["origin"] == [q["digest"] for q in log if q["event"] == "finish"]
    print("# What the final five states can still change\n")
    print(
        "| History | Original | Token differences | One order | Three orders | Excluded domains | 10% | 25% | 50% | 100% | Orders |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
    for x in rows(data):
        print("|", " | ".join(map(str, x)), "|")
    print(
        "\n64 known validation paths per history. Differences count changes from the native model on 422 decisions when using the unpermuted real-valued projections. Last four counts are upper limits from exclusions checked with rational arithmetic. Orders are the zero-based lexicographic indices for action, field name and value."
    )
    print(f"\nCapture {log[-1]['seconds']:.2f} s, peak {log[-1]['peak_kib']:,} KiB.")


if __name__ == "__main__":
    report(sys.argv[1])
