"""Additional accounting for the original frozen priorities. No fits, choices or new policies."""

import math
from pathlib import Path
import sys

from panel import lines, order, read
from common import check, write
from policy import apply, features


def account(rows, key, model, scores):
    check(
        [r["id"] for r in rows] == [rid for group in order() for rid in group], "order"
    )
    check(
        set(key) == {r["id"][:-1] for r in rows} and set(key.values()) == {"Yes", "No"},
        "key",
    )
    y = [int((key[r["id"][:-1]] == "Yes") == r["id"].endswith("+")) for r in rows]
    local = [int(r["local"] == t) for r, t in zip(rows, y, strict=True)]
    peer = [int(r["peer"] == t) for r, t in zip(rows, y, strict=True)]
    check(
        sum(local) == scores["local"]["correct"]
        and sum(peer) == scores["peer"]["correct"],
        "scores",
    )
    gains = [p - l for l, p in zip(local, peer, strict=True)]
    groups = {"all": list(range(len(rows)))}
    for tag, suffix in [("positive", "+"), ("negative", "-")]:
        indices = [i for i, r in enumerate(rows) if r["id"].endswith(suffix)]
        groups[tag] = indices
        for name, vote in [("yes", 1), ("no", 0)]:
            groups[tag + "_" + name] = [i for i in indices if rows[i]["local"] == vote]
    opportunities = {}
    for subset, ids in groups.items():
        results = [gains[i] for i in ids]
        opportunities[subset] = dict(
            n=len(ids),
            local=sum(local[i] for i in ids),
            peer=sum(peer[i] for i in ids),
            both_correct=sum(local[i] and peer[i] for i in ids),
            both_missed=sum(not (local[i] or peer[i]) for i in ids),
            repairs=results.count(1),
            losses=results.count(-1),
        )
    per_round = [
        gains[start : start + 20].count(1) for start in range(0, len(rows), 20)
    ]
    possible = sum(local) + sum(min(5, x) for x in per_round)
    check(
        possible >= max(scores[k]["correct"] for k in ("A", "N", "F0", "FC", "FD")),
        "ceiling",
    )
    forecasts = {}
    for signal in ("0", "C", "D"):
        method = "F" + signal
        predicted = [apply(model["ask"][signal], features(r, signal)) for r in rows]
        chosen = [i for i, r in enumerate(rows) if r["selected"][method]]
        check(len(chosen) == 120 and all(map(math.isfinite, predicted)), "forecast")
        partitions = {k: groups[k] for k in ("all", "positive", "negative")}
        partitions["chosen"] = chosen
        partitions["skipped"] = [i for i in groups["all"] if i not in chosen]
        evidence = {}
        for name, ids in partitions.items():
            actual = [gains[i] for i in ids]
            errors = [(predicted[i] - gains[i]) ** 2 for i in ids]
            evidence[name] = dict(
                n=len(ids),
                predicted_net=math.fsum(predicted[i] for i in ids),
                actual_net=sum(actual),
                mean_squared_error=math.fsum(errors) / len(ids),
                zero_mean_squared_error=sum(abs(x) for x in actual) / len(ids),
            )
        forecasts[method] = evidence
    return dict(
        available=opportunities,
        per_round_repairs=per_round,
        ceiling=possible,
        forecasts=forecasts,
    )


def main():
    root = Path(__file__).resolve().parent
    folder = root / "evidence"
    report = read(folder / "report.json")
    result = account(
        lines(folder / "decisions.jsonl"),
        read(folder / "author/labels.json"),
        read(root / "used.json"),
        report["scores"],
    )
    for m, forecasts in result["forecasts"].items():
        pre = report["referrals"][m]["both"]
        check(
            forecasts["chosen"]["actual_net"] == pre["fixes"] - pre["risks"],
            "target before adoption",
        )
    if sys.argv[1:] == ["--save"]:
        write(folder / "value.json", result)
    else:
        check(read(folder / "value.json") == result, "frozen forecast accounting")
    print(result["available"]["all"], result["ceiling"])
    for k, row in result["forecasts"].items():
        print(k, row["all"], row["chosen"])


if __name__ == "__main__":
    main()
