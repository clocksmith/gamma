"""Score prequential, paired predictions. Usage: python3 judge/score.py events.json predictions.json result.json"""
import argparse
import json
import math
from pathlib import Path

import numpy as np


USERS = set(range(301, 944))
N = len(USERS)
BLOCK = 25
RESAMPLES = 20_000
SEED = 20261212
ALPHA = 0.05
TARGET = 0.02


def unique_keys(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ValueError(f"duplicate JSON key {key!r}")
        obj[key] = value
    return obj


def require(condition, message):
    if not condition:
        raise ValueError(message)


def validate_events(events):
    require(type(events) is list and len(events) == N, f"expected {N} events")
    seen = set()
    for i, event in enumerate(events):
        loc = f"events[{i}]"
        require(type(event) is dict and set(event) == {"user", "items", "y"}, f"{loc}: invalid keys")
        user, items, y = event["user"], event["items"], event["y"]
        require(type(user) is int and user in USERS and user not in seen, f"{loc}: invalid or duplicate user")
        seen.add(user)
        require(type(items) is list and len(items) >= 20, f"{loc}: expected at least 20 items")
        require(all(type(x) is int and x >= 0 for x in items) and len(set(items)) == len(items),
                f"{loc}: items must be distinct nonnegative integers")
        require(type(y) is list and len(y) == len(items), f"{loc}: misaligned ratings")
        require(all(type(x) in (int, float) and x in (1, 2, 3, 4, 5) for x in y),
                f"{loc}: ratings must be in {{1,2,3,4,5}}")


def losses(events, name, rows):
    require(type(rows) is list and len(rows) == N, f"{name!r}: expected {N} prediction rows")
    result = np.empty((N, 3), dtype=np.float64)
    for i, (event, row) in enumerate(zip(events, rows)):
        loc = f"{name!r}[{i}]"
        require(type(row) is dict and set(row) == {"user", "p5", "p15"}, f"{loc}: invalid keys")
        require(type(row["user"]) is int and row["user"] == event["user"], f"{loc}: user/order mismatch")
        target = np.asarray(event["y"][15:], dtype=np.float64)
        for j, key in enumerate(("p5", "p15")):
            p = row[key]
            require(type(p) is list and len(p) == len(target), f"{loc}.{key}: query length mismatch")
            require(all(type(x) in (int, float) and 1 <= x <= 5 and math.isfinite(x) for x in p),
                    f"{loc}.{key}: expected finite numbers in [1,5]")
            result[i, j + 1] = np.mean(np.square(target - p))
        result[i, 0] = (result[i, 1] + result[i, 2]) / 2
    return result


def lower_bounds(deltas):
    """Percentile lower limits for columns of paired differences, using shared resamples."""
    n, k = deltas.shape
    full, tail = divmod(n, BLOCK)
    rng = np.random.Generator(np.random.PCG64(SEED))
    starts = rng.integers(n, size=(RESAMPLES, full + bool(tail)))

    def block_sums(length):
        idx = (np.arange(n)[:, None] + np.arange(length)) % n
        return deltas[idx].sum(axis=1)

    sums = block_sums(BLOCK)[starts[:, :full]].sum(axis=1)
    if tail:
        sums += block_sums(tail)[starts[:, -1]]
    return np.quantile(sums / n, ALPHA / k, axis=0)


def summarize(arms, comparators, window):
    def average(values):
        return [math.fsum(column) / len(window) for column in values.T]

    means = {name: average(x[window]) for name, x in arms.items()}
    metrics = ("loss", "mse5", "mse15")
    summary = {name: dict(zip(metrics, map(float, values))) for name, values in means.items()}
    paired = {}
    for name in comparators:
        diff = average(arms[name][window] - arms["live"][window])
        baseline = means[name][0]
        paired[name] = {
            "mean_loss_gain": float(diff[0]),
            "relative_reduction": float(diff[0] / baseline) if baseline > 0 else None,
            "mean_mse5_gain": float(diff[1]),
            "mean_mse15_gain": float(diff[2]),
        }
    return {"n_users": len(window), "arms": summary, "paired": paired}


def score(events, predictions):
    validate_events(events)
    require(type(predictions) is dict and "live" in predictions and len(predictions) > 1,
            "expected live and at least one comparator")
    require(all(type(name) is str and name.strip() for name in predictions), "invalid arm name")
    comps = sorted(set(predictions) - {"live"})
    arms = {name: losses(events, name, predictions[name]) for name in ["live", *comps]}
    indices = np.arange(N)
    result = summarize(arms, comps, indices)
    deltas = np.column_stack([arms[name][:, 0] - arms["live"][:, 0] for name in comps])
    bounds = lower_bounds(deltas)
    live = result["arms"]["live"]
    for name, bound in zip(comps, bounds):
        base = result["arms"][name]
        pair = result["paired"][name]
        pair["lower_bound"] = float(bound)
        checks = {
            "reduction_at_least_2pct": base["loss"] > 0 and live["loss"] <= (1 - TARGET) * base["loss"],
            "positive_lower_bound": bool(bound > 0),
            "mse5_not_worse": live["mse5"] <= base["mse5"],
            "mse15_not_worse": live["mse15"] <= base["mse15"],
        }
        pair.update(checks=checks, passed=all(checks.values()))
    result["passed"] = all(p["passed"] for p in result["paired"].values())
    result["bootstrap"] = {
        "method": "paired circular moving blocks, truncated final block, percentile lower bound",
        "block_length": BLOCK, "resamples": RESAMPLES, "seed": SEED, "rng": "PCG64",
        "one_sided_family_confidence": 1 - ALPHA, "bonferroni_comparisons": len(comps),
        "lower_quantile": ALPHA / len(comps), "quantile_interpolation": "linear",
    }
    result["quarters"] = [
        dict(quarter=i, first_position=int(w[0]) + 1, last_position=int(w[-1]) + 1,
             **summarize(arms, comps, w))
        for i, w in enumerate(np.array_split(indices, 4), 1)
    ]
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("events", "predictions", "result"):
        parser.add_argument(name, type=Path)
    args = parser.parse_args()
    try:
        require(args.result.resolve() not in (args.events.resolve(), args.predictions.resolve()),
                "result path must differ from input paths")
        def read(path):
            with path.open(encoding="utf-8") as f:
                return json.load(f, object_pairs_hook=unique_keys)
        result = score(read(args.events), read(args.predictions))
        args.result.write_text(json.dumps(result, allow_nan=False, indent=2) + "\n", encoding="utf-8")
    except (ValueError, OSError) as error:
        parser.error(str(error))


if __name__ == "__main__":
    main()
