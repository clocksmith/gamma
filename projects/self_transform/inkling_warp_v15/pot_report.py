"""Replay all 30 policy scores, including gains and charges."""

import math
import json
import sys
from recount import RAW, read, base, logits
from calls_report import INPUTS
from choice_report import SCHEMA


def main(label):
    e = [json.loads(s) for s in (RAW / (label + ".jsonl")).read_bytes().splitlines()]
    detail = read(RAW / (label + ".grades.json"))

    def find(k):
        return [q for q in e if q["event"] == k]

    def one(k):
        (r,) = find(k)
        return r

    assert __debug__ and one("complete") == e[-1] and one("runtime")["threads"] == 6
    assert e[-1]["seconds"] < 4800 and e[-1]["peak_kib"] < 52 * 2**20
    assert one("open")["model"] == base and one("open")["logits"] == logits
    assert one("input")["source"] == INPUTS and one("input")["schema"] == SCHEMA
    assert one("input")["weights"] == "e48ab1b8d12c6d747644170aa8424653b5ebfc74372774e9aac2946e97b04aac"
    assert len(set(detail["order"])) == 64 and len(detail["solo"]) == 64
    assert sum(t[0] for t in detail["tests"]) == 1092 and max(t[2] for t in detail["tests"]) < 1.0e-11
    names = ["near", "shared", "combined"]
    assert [(q["arm"], q["model"], q["sha"]) for q in find("restored")] == [
        (a, base, logits) for a in names
    ]
    assert [q["arm"] for q in find("begin")] == [q["arm"] for q in find("finish")] == names
    for name in names:
        k = next(j for j, r in enumerate(e) if r["event"] == "begin" and r["arm"] == name)
        z = e[k + 1 : next(j for j, r in enumerate(e) if r["event"] == "finish" and r["arm"] == name)]
        assert len(z) == 24 and all(t["event"] == "batch" for t in z)
        assert [sum(t[a] for t in z) for a in ("size", "positions", "choices")] == [64, 894, 422]
    print("# Prospective field scores on the 64 known validation requests\n")
    print(
        "Pure early reader,",
        sum(detail["solo"]),
        "greedy paths. Reconstructed coefficients,",
        detail["fitted"]["bytes"],
        "bytes.\n",
    )
    print(
        "| Source | Shift | Gain | Correct /64 | Won | Lost | Action tokens | Name tokens | Value stage | Mean loss |"
    )
    print("|---|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    stages = [("base", 0.0)] + [(h, g) for h in ["field", "linked", "all"] for g in (0.25, 0.5, 1.0)]
    assert len(detail["results"]) == 30
    for name in names:
        choices = []
        group = [r for r in detail["results"] if r["name"] == name]
        assert [(r["stage"], r["gain"]) for r in group] == stages
        for j, r in enumerate(group):
            assert len(r["exact"]) == 64 and set(r["exact"]) <= {"0", "1"}
            hits = {k for k, v in enumerate(r["exact"]) if v == "1"}
            assert sum(r["hits"]) <= 422 and 0 <= r["loss"] and math.isfinite(r["loss"])
            if j == 0:
                initial = hits
            if len(hits) >= 40 and len(hits) >= len(initial) + 5:
                choices.append((len(hits), -r["loss"], -j))
            row = [
                name,
                r["stage"],
                r["gain"],
                len(hits),
                len(hits - initial),
                len(initial - hits),
                *r["hits"],
                f"{r['loss']:.5f}",
            ]
            print("| " + " | ".join(map(str, row)) + " |")
        if choices:
            best = group[-max(choices)[-1]]
            print(
                "| "
                + name
                + " | Advance "
                + best["stage"]
                + " | "
                + str(best["gain"])
                + " | | | | | | | |"
            )
        else:
            print("| " + name + " | Stop | | | | | | | | |")
    print(
        "\nSeconds by policy including capture and projection checks, "
        + ", ".join(r["arm"] + " " + f"{r['seconds']:.2f}" for r in find("finish"))
        + "."
    )
    print(
        f"Total {e[-1]['seconds']:.2f} s. Peak {e[-1]['peak_kib']:,} KiB. All three recoveries matched."
    )


if __name__ == "__main__":
    main(sys.argv[1])
