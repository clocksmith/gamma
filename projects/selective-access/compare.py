"""Empirical crossover map. A decision rule based on realized costs, not a predictor."""

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, median
from run import table


def analyze(out):
    files = json.loads((out / "files.json").read_bytes())
    samples = defaultdict(dict)
    with (out / "pairs.csv").open() as f:
        for row in csv.DictReader(f):
            if row["policy"] != "ranges" or row["limit"] == "128":
                continue
            key = tuple(
                row[k] for k in ("package", "block", "query", "first", "second")
            )
            samples[key][row["codec"]] = row
    splits = {
        k: median(
            mean(files[n][x][k] for x in (a, b))
            for n, size, query, a, b in samples
            if size == "256" and query == "diff"
        )
        for k in ("repeat", "entropy")
    }
    records = []
    bins = defaultdict(list)
    for (name, size, query, a, b), arms in samples.items():

        def prop(k):
            return mean(files[name][x][k] for x in (a, b))

        def bin_label(k):
            return "high" if prop(k) >= splits[k] else "low"

        h = arms["core"]
        for compare in ("flat", "global", "local", "zstd", "trained"):
            baseline = arms[compare]

            def saved(k):
                return int(baseline[k]) - int(h[k])

            cold = saved("cold")
            warm = saved("warm")
            payload = saved("first_payload") + saved("second_payload")
            definitions = sum(
                saved(p + "_" + k)
                for k in ("local", "shared")
                for p in ("first", "second")
            )
            if payload + definitions != cold + warm:
                raise ValueError("index or directory inconsistent")
            if a < b:
                records.append(
                    dict(
                        package=name,
                        block=size,
                        query=query,
                        baseline=compare,
                        first=a,
                        second=b,
                        repeat=prop("repeat"),
                        entropy=prop("entropy"),
                        payload_saved=payload,
                        definition_savings=definitions,
                        net=warm + cold,
                    )
                )
                for bucket in ("all", bin_label("repeat") + "-" + bin_label("entropy")):
                    bins[size, query, compare, bucket].append(warm + cold)
    cross = []
    for (block, query, baseline, bucket), values in sorted(bins.items()):
        cross.append(
            dict(
                block=block,
                query=query,
                baseline=baseline,
                repeat_entropy=bucket,
                n=len(values),
                wins=sum(v > 0 for v in values),
                ties=values.count(0),
                mean_pair_bytes_saved=round(mean(values), 3),
            )
        )
    table(out / "map.csv", cross)
    table(out / "deltas.csv", records)
    (out / "bins.json").write_text(json.dumps(splits, indent=2) + "\n")
    for base in ["flat", "global", "core", "local", "trained", "zstd"]:
        lines = []
        for (n, size, q, x, y), arms in samples.items():
            if size == "256" and q == "diff":
                lines.append(arms[base])

        def cost(*keys):
            return round(mean(sum(int(r[k]) for k in keys) for r in lines), 2)

        print(
            base,
            "first definitions",
            cost("first_shared", "first_local"),
            "warm",
            cost("second_shared", "second_local"),
            "payloads",
            cost("first_payload", "second_payload"),
        )
    for q in ("diff", "64B"):
        rows = [
            r
            for r in records
            if r["block"] == "256" and r["query"] == q and r["baseline"] == "global"
        ]
        for row in (
            min(rows, key=lambda r: r["net"]),
            max(rows, key=lambda r: r["net"]),
        ):
            print(row)
        print(
            "beats all",
            sum(
                all(
                    r["net"] > 0
                    for r in records
                    if r["block"] == "256"
                    and r["query"] == q
                    and r["package"] == x["package"]
                    and r["first"] == x["first"]
                    and r["second"] == x["second"]
                )
                for x in rows
            ),
        )


if __name__ == "__main__":
    analyze(Path(sys.argv[1]))
