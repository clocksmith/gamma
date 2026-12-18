"""Same FD policy with all reads and with bounded ranking. Inputs contain no reference answers."""

from bound import bounded, ceiling, priority, ranking
from common import check, clock


def schedule(batch):
    return ("full", "skip") if batch % 2 == 0 else ("skip", "full")


def compute(batch, mode, weights, local, coda):
    check(mode in ("full", "skip") and len(batch) == len({r["id"] for r in batch}) == 20, "run")
    start = clock()
    observations = []
    pending = {}
    peak = first_ns = second_ns = local_ns = 0
    first = {}
    sizes = 0

    def evaluate(rid):
        nonlocal first_ns
        begin = clock()
        first[rid] = coda(pending.pop(rid))
        first_ns += clock() - begin
        return first[rid]

    for item in batch:
        begin = clock()
        row, early, later = local(item)
        row["local_ns"] = clock() - begin
        local_ns += row["local_ns"]
        rid = item["id"]
        check(row["id"] == rid, "request identity")
        began = clock()
        row["second"] = coda(later)
        second_ns += clock() - began
        del later
        observations.append(row)
        pending[rid] = early
        del early
        sizes += row["tap_bytes"]
        peak = max(peak, sizes)
        if mode == "full":
            evaluate(rid)
            sizes -= row["tap_bytes"]
    if mode == "full":
        scores = {
            r["id"]: priority(r["gap"], first[r["id"]], r["second"], weights) for r in observations
        }
        choices = dict(scores=scores, ids=ranking(scores), order=list(first))
    else:
        choices = bounded(observations, weights, evaluate)
    pending.clear()
    elapsed = clock() - start
    return dict(
        path=mode,
        rows=observations,
        first=first,
        ranking=choices,
        batch_ns=elapsed,
        local_ns=local_ns,
        first_ns=first_ns,
        second_ns=second_ns,
        retained_bytes=peak,
    )


def compare(one, two, w):
    check({one["path"], two["path"]} == {"full", "skip"}, "methods")
    a, b = (one, two) if one["path"] == "full" else (two, one)
    fields = ("id", "gap", "C", "second", "prompt_sha", "tokens", "tap_bytes")
    check(len(a["rows"]) == len(b["rows"]) == 20, "observations")
    for left, right in zip(a["rows"], b["rows"], strict=True):
        check(all(left[k] == right[k] for k in fields), "different local pass")
    for record in (a, b):
        check(
            0 < record["local_ns"] + record["first_ns"] + record["second_ns"] <= record["batch_ns"],
            "timing",
        )
        check(
            sum(r["local_ns"] for r in record["rows"]) == record["local_ns"]
            and all(r["render_ns"] + r["C_ns"] <= r["local_ns"] for r in record["rows"]),
            "local",
        )
        sizes = [r["tap_bytes"] for r in record["rows"]]
        check(record["retained_bytes"] == (max(sizes) if record is a else sum(sizes)), "retention")
    ids = [r["id"] for r in a["rows"]]
    check(len(set(ids)) == 20 and set(a["first"]) == set(ids), "full coverage")
    scores = {}
    for r in a["rows"]:
        rid = r["id"]
        score = priority(r["gap"], a["first"][rid], r["second"], w)
        check(score <= ceiling(r["gap"], r["second"], w), "ceiling failure")
        scores[rid] = score
    check(a["ranking"] == dict(scores=scores, ids=ranking(scores), order=ids), "full selection")
    check(b["ranking"] == bounded(b["rows"], w, b["first"].__getitem__), "shortcut selection")
    check(a["ranking"]["ids"] == b["ranking"]["ids"], "mismatched winners")
    check(set(b["ranking"]["order"]) == set(b["first"]), "unreported extra calls")
    check(
        all(
            a["first"][k] == v and scores[k] == b["ranking"]["scores"][k] for k, v in b["first"].items()
        ),
        "changed first pass",
    )
    return a, b
