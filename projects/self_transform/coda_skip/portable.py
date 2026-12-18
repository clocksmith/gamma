"""Additional cross-platform replay of decisions, independent from native bitwise qualification.

The physical worker and original verify.py both require exact score equality. Run
those on the recording host. This entry point compares every recorded decision
exactly on a different host, including the set and order of reads. Only the
local re-evaluation of scalar priority scores and tangents is approximate.
"""

from contextlib import contextmanager
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from bound import bounded, priority, ranking
from common import check
from compare import compare
import route_pair
import verify

HERE = Path(__file__).resolve().parent
# This is solely a cross-platform replay guard. Both physical paths must be identical.
LIMIT = 1e-12


def reprice(record, weights):
    first = record["first"]
    rows = record["rows"]
    if record["path"] == "skip":
        result = bounded(rows, weights, first.__getitem__)
    else:
        scores = {
            r["id"]: priority(r["gap"], first[r["id"]], r["second"], weights)
            for r in rows
        }
        result = dict(scores=scores, ids=ranking(scores), order=[r["id"] for r in rows])
    original = record["ranking"]
    check(
        set(result) == set(original)
        and original["order"] == result["order"]
        and original["ids"] == result["ids"] == ranking(original["scores"]),
        "read order or selection",
    )
    for name in ("scores", "upper"):
        if name not in result:
            continue
        computed = result[name]
        logged = original[name]
        check(set(computed) == set(logged), "score coverage")
        check(
            all(abs(x - logged[k]) <= LIMIT for k, x in computed.items()),
            "other host scalar drift",
        )
    return dict(record, ranking=result)


def compare_hosts(a, b, w):
    full, skip = (a, b) if a["path"] == "full" else (b, a)
    # Enforce the original within-host comparisons before any local arithmetic.
    one, two = full["ranking"], skip["ranking"]
    check(one["ids"] == two["ids"], "recorded winners")
    check(
        all(one["scores"][k] == score for k, score in two["scores"].items()),
        "recorded priorities",
    )
    check(
        all(v <= two["upper"][k] for k, v in one["scores"].items()), "recorded ceiling"
    )
    unopened = set(one["scores"]) - set(two["scores"])
    check(
        all(two["upper"][k] < one["scores"][one["ids"][-1]] for k in unopened),
        "recorded skips",
    )
    order = sorted(two["upper"], key=lambda k: (-two["upper"][k], k))
    check(order[: len(two["order"])] == two["order"], "recorded order")
    # Use the original strict comparison on this host's computed scalars. All
    # observations, physical times and first-pass dictionaries remain untouched.
    compare(reprice(full, w), reprice(skip, w), w)
    # Return the original records for all downstream scores, costs and charts.
    return full, skip


@contextmanager
def other_host():
    # route_pair.batches is the only reader of paired measurements. Use the
    # adapter only for offline replay in this process and always restore it.
    check(route_pair.compare is compare, "unexpected comparator")
    route_pair.compare = compare_hosts
    try:
        yield
    finally:
        route_pair.compare = compare


def same_forecasts(new, saved):
    """Signed forecast summaries are supplemental and use no decisions as outputs."""
    if isinstance(new, dict):
        check(isinstance(saved, dict) and new.keys() == saved.keys(), "forecast fields")
        for k, val in new.items():
            if k in ("predicted_net", "mean_squared_error"):
                check(abs(val - saved[k]) <= LIMIT, "forecast arithmetic")
            else:
                same_forecasts(val, saved[k])
    else:
        check(new == saved, "forecast counts")


def verify_forecasts(folder):
    from panel import lines, read
    from value import account

    scores = read(folder / "report.json")
    forecast = account(
        lines(folder / "decisions.jsonl"),
        read(folder / "author/labels.json"),
        read(HERE / "used.json"),
        scores["scores"],
    )
    same_forecasts(forecast, read(folder / "value.json"))
    for name, parts in forecast["forecasts"].items():
        calls = scores["referrals"][name]["both"]
        check(
            parts["chosen"]["actual_net"] == calls["fixes"] - calls["risks"],
            "before adoption",
        )


def main(stage):
    with other_host():
        verify.replay(stage)
        if stage == "all":
            from view.build import build, data

            verify_forecasts(HERE / "evidence")
            with TemporaryDirectory() as folder:
                page = Path(folder) / "selection.html"
                build(data(HERE / "evidence"), page)
                check(
                    page.read_bytes() == (HERE / "view/selection.html").read_bytes(),
                    "viewer",
                )
    print(
        "Portable replay checked all decisions exactly. Cross-host scalar tolerance",
        LIMIT,
    )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "all")
