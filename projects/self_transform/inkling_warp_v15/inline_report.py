"""Audit annotation boundaries and solve the two shared bias choices exactly."""

from collections import Counter
from fractions import Fraction
from itertools import product
from math import ceil, floor
import json
import sys

from recount import RAW, base, logits
from calls_report import INPUTS
from choice_report import SCHEMA
from desks import DESKS, key

STARTS = (
    "4de141107e80e3a50ae443ff3588c7a138832f0db1e679e4a3556a3bd4f45e44",
    "97f7512832b94e9f0a90506c604c387f2e2dcb8990833e717558f1c241d6b4c0",
)
ARM = ("short", "examples", "edit", "both")
LIMIT = 3072


def cutoff(marker_index, marker, other):
    shift = (Fraction(other) - Fraction(marker)) * 256
    return ceil(shift) if not marker_index else floor(shift) + 1


def rectangle(events):
    bounds = {k: [-LIMIT, LIMIT] for k in ("open", "close")}
    ok = dict(action=True, role=True)
    for kind, *item in events:
        if kind in ok:
            (hit,) = item
            assert hit in (0, 1)
            ok[kind] &= bool(hit)
            continue
        yes, index, marker, other = item
        assert yes in (0, 1) and index in (0, 1) and max(abs(marker), abs(other)) <= 30.00001
        t = cutoff(index, marker, other)
        lo, hi = bounds[kind]
        bounds[kind] = [max(lo, t), hi] if yes else [lo, min(hi, t - 1)]
    return all(ok.values()), bounds["open"], bounds["close"]


def optimal(rows):
    # Any covered set intersects in a box. Its point nearest zero uses
    # only endpoints of successful constraints or zero.
    def masks(j):
        options = {0}
        for ok, a, b in rows:
            if ok and a[0] <= a[1] and b[0] <= b[1]:
                options.update((a, b)[j])
        return [
            (v, sum(1 << i for i, r in enumerate(rows) if r[0] and r[j + 1][0] <= v <= r[j + 1][1]))
            for v in options
        ]

    score, _, _, x, y = min(
        (-(p & q).bit_count(), abs(a) + abs(b), abs(a), a, b)
        for (a, p), (b, q) in product(masks(0), masks(1))
    )
    assert -score == sum(matches(r, x, y) for r in rows)
    return x, y, -score


def matches(r, x, y):
    ok, a, b = r
    return ok and a[0] <= x <= a[1] and b[0] <= y <= b[1]


def audit(label):
    log = [json.loads(s) for s in (RAW / (label + ".jsonl")).read_bytes().splitlines()]
    assert __debug__ and [a["event"] for a in log] == ["runtime", "loaded", "open", "input"] + (
        ["observed"] * 24 + ["done", "restored"]
    ) * 4 + ["complete"]
    runtime, _, init, info = log[:4]
    assert runtime["device"] == "cpu" and runtime["threads"] == 6
    assert init["model"] == base and init["logits"] == logits
    assert info["input"] == INPUTS and info["schema"] == SCHEMA and info["policy_bytes"] == 16173
    assert info["archive"] == "e329e51ade8370829172802e4b2ae70dc7a3795eaf34f44b665a25737a2acfd0"
    assert info["instruction"] == "e254bcfe90e718eeff539eb9367f6ab027eb366c4d77694fd76d10ea2fbc8734"
    assert log[-1]["seconds"] < 90 * 60 and max(r.get("peak_kib", 0) for r in log) < 52 * 2**20
    result = {}
    for k, mode in enumerate(ARM):
        start = 4 + k * 26
        blocks = log[start : start + 24]
        done, reset = log[start + 24 : start + 26]
        assert (
            done["mode"] == reset["arm"] == mode and reset["model"] == base and reset["sha"] == logits
        )
        assert all(r["mode"] == mode for r in blocks)
        assert (
            key([[r["desk"], r["index"], r["source"], [t["id"] for t in r["cases"]]] for r in blocks])
            == STARTS[k % 2]
        )
        assert (
            sum(b["prompt"] for b in blocks) == (8759, 18371)[k % 2]
            and sum(b["answer"] for b in blocks) == 1488
        )
        assert [b["targets"] for b in blocks] == [b["targets"] for b in log[4:28]]
        cases = {item["id"]: (r["desk"], item["steps"]) for r in blocks for item in r["cases"]}
        assert len(cases) == 64 and Counter(e[0] for d, seq in cases.values() for e in seq) == dict(
            action=112, role=114, open=414, close=106
        )
        result[mode] = (cases, done["seconds"])
    return result, log[-1]


def report(label):
    res, wall = audit(label)
    print("# Does in-place annotation help?\n")
    print(
        "| Source | Original | Raw annotation | Names and action | Feasible per case | Fit max | Omit one domain | Open | Close | s |"
    )
    print("|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|")
    candidates = []
    for k, mode in enumerate(ARM):
        cases, time = res[mode]
        # Verify the comparison on exactly the same cases.
        if k == 0:
            from forks_report import audit as original

            paths, _ = original("forks02")
            prior = sum(all(z[3] == 1 for z in seq) for seq in paths)
            assert {
                x["case"]
                for q in map(json.loads, (RAW / "forks02.jsonl").read_bytes().splitlines())
                if q["event"] == "ranked"
                for x in q["cases"]
            } == set(cases)
        else:
            old = json.loads((RAW / "potential01.grades.json").read_bytes())
            assert set(old["order"]) == set(cases)
            source = ("near", "shared", "combined")[k - 1]
            (oldrow,) = [r for r in old["results"] if r["name"] == source and r["stage"] == "base"]
            prior = oldrow["exact"].count("1")
        rows = [(d, rectangle(seq)) for d, seq in cases.values()]
        allrows = [r for d, r in rows]
        raw = sum(matches(r, 0, 0) for r in allrows)
        names = sum(r[0] for r in allrows)
        possible = sum(ok and x[0] <= x[1] and y[0] <= y[1] for ok, x, y in allrows)
        x, y, full = optimal(allrows)
        outside = 0
        for held in DESKS:
            s, e, _ = optimal([r for d, r in rows if d != held])
            outside += sum(matches(r, s, e) for d, r in rows if d == held)
        assert raw <= full <= possible <= names <= 64 and outside <= possible
        print(
            "|",
            mode,
            "|",
            prior,
            "|",
            raw,
            "|",
            names,
            "|",
            possible,
            "|",
            full,
            "|",
            outside,
            "|",
            x,
            "|",
            y,
            "|",
            f"{time:.2f}",
            "|",
        )
        if min(outside, full) >= max(40, prior + 5):
            candidates.append((-outside, -full, k))
    print("\nNext:", "advance " + ARM[min(candidates)[2]] if candidates else "stop")
    print(
        "Thresholds are signed units of 1/256 logit. Names, feasibility and fit maximum can use the answers."
    )
    print(
        f"Six CPU threads took {wall['seconds']:.2f} s. Peak RSS {wall['peak_kib']:,} KiB. Four model and factual logit digests matched on removal."
    )


if __name__ == "__main__":
    report(sys.argv[1])
