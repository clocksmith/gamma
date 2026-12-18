"""Supplementary replay. Preserve every observed value, rank, decision and outcome.

The original verify.py also compares serialized derived scores bit for bit.
This separate check is for a host whose math library differs from the recorder.
It never writes a new choice, patches an operator or runs a model.
"""

from collections import Counter
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from common import check, inputs, sha
from ledger import compute, load, nanos, validate
from policy import ARMS, choose, decide, gate, join
from score import score, fidelity
from verify import (
    EVIDENCE,
    HERE,
    verify_data,
    verify_list,
    verify,
    analyze,
    forecast,
    breakdown,
)
from view.build import build

WIDTH = 20
LIMIT = 1e-12


def ranks(items):
    result = {r["id"]: {} for r in items}
    for i in range(0, len(items), WIDTH):
        batch = items[i : i + WIDTH]
        check(len(batch) == WIDTH, "batch size")
        for m in ARMS:
            ordered = sorted(batch, key=lambda r: (-r["scores"][m], r["id"]))
            for position, row in enumerate(ordered, 1):
                check(row["selected"][m] == (position <= 5), "selection")
                result[row["id"]][m] = position
    return result


def compare(records, saved):
    """Tolerance applies only to derived feature coordinates and priorities."""
    worst = 0.0
    counts = Counter()
    for r, s in zip(records, saved, strict=True):
        check(r.keys() == s.keys(), "fields")
        for key in r.keys() - {"scores", "x"}:
            check(r[key] == s[key], "exact " + key)
        for key in ("scores", "x"):
            if key not in r:
                continue
            check(r[key].keys() == s[key].keys(), "methods")
            for m, a in r[key].items():
                b = s[key][m]
                if key == "scores":
                    check((a > 0, a < 0) == (b > 0, b < 0), "priority sign")
                    if m == "A":
                        check(a == b, "raw margin")
                    a, b = [a], [b]
                for x, y in zip(a, b, strict=True):
                    delta = abs(x - y)
                    check(delta <= LIMIT, "numerical drift")
                    worst = max(worst, delta)
                    counts[key] += int(x != y)
    actual = ranks(records)
    check(actual == ranks(saved), "rank change")
    print("Different derived scalars", dict(counts), "maximum", worst)
    return actual


def inspector(fields, observations, peers, actions, expected, positions, truth):
    packed = []
    for i, (q, p, a) in enumerate(zip(fields, peers, actions, strict=True)):
        rid = q["id"]
        check(rid == p["id"] == a["id"], "viewer ID")
        packed.append(
            dict(
                **q,
                truth=int(truth[rid] == "Yes"),
                local=a["local"],
                peer=a["peer"],
                selected=a["selected"],
                adopt=a["adopt"],
                round=i // WIDTH + 1,
                rank=positions[rid],
                ms=p["wall_ns"] / 1e6,
                tokens=p["tokens"],
                bytes=p["bytes"],
            )
        )
    data = dict(
        rows=packed,
        sample="20 evaluation jobs",
        width=WIDTH,
        local=expected["local"]["correct"],
        peer=expected["peer"]["correct"],
        baseMs=sum(x["ns"]["render"] + x["ns"]["original"] for x in observations) / 1e6,
        branchMs={m: sum(nanos(x, gate(m)) for x in observations) / 1e6 for m in ARMS},
    )
    with TemporaryDirectory() as work:
        page = Path(work) / "decisions.html"
        build(data, page)
        check(sha(page) == sha(HERE / "view/decisions.html"), "viewer bytes")


def replay():
    for name in ("FREEZE", "FITTED", "SELECTED", "DECIDED", "RESULT"):
        verify_list(HERE / (name + ".sha256"), HERE)
    with TemporaryDirectory() as temp:
        for name in ("stage.sh", "live/stage.sh"):
            subprocess.run(
                ["bash", HERE / name, Path(temp) / name.replace("/", "_")], check=True
            )
    # Refit all coefficients and require the original serialized model and teaching scores.
    base = EVIDENCE
    verify(base, "teach")
    verify_data(base)
    fields = inputs(base / "test.jsonl", "test")
    verify_list(base / "test.sha256", base)
    local, peer, _, receipt, _ = validate(base, "test")
    ledger = compute(base, "test")
    check(
        ledger == load(base, "test-costs.json")
        and ledger["actual"]["inputs"] == sha(base / "test.sha256"),
        "recorded costs",
    )
    check(receipt["fit"] == load(base, "lenses.json"), "lens receipts")
    model = load(base, "model.json")
    plans = choose(local, model, WIDTH)
    responses = {r["id"]: r for r in peer}
    actions = join(decide(plans, model, responses.__getitem__), peer)
    # Recompute every action before comparing either lock or using the evaluation key.
    stored = load(base, "decisions.json")
    compare(plans, load(base, "choices.json"))
    positions = compare(actions, stored)
    truth = load(base, "test.json")
    report = score(actions, truth, WIDTH)
    report["readouts"] = fidelity(local, truth)
    check(report == load(base, "report.json"), "outcomes")
    other = subprocess.check_output(
        [
            sys.executable,
            "-I",
            "-B",
            HERE / "independent.py",
            base / "test.json",
            base / "decisions.json",
        ]
    )
    check(json.loads(other) == report["summary"], "independent scores")
    # These descriptive summaries are defined on the original logged scores.
    check(
        analyze(stored, truth, report) == load(base, "diagnostics.json"), "diagnostics"
    )
    check(forecast(stored, truth) == load(base, "forecast.json"), "forecasts")
    polarity = breakdown(stored, truth)
    check(polarity == load(base, "polarity.json"), "polarity")
    for method, stats in polarity["by_arm"].items():
        ref = report["summary"]["methods"][method]
        for field, expected in (
            ("wrong", "local_errors_touched"),
            ("repairs", "possible_repairs"),
            ("losses", "possible_losses"),
            ("items", "calls"),
        ):
            check(
                stats["Yes"][field] + stats["No"][field] == ref[expected],
                "answer split",
            )
    inspector(fields, local, peer, actions, report["summary"], positions, truth)
    subprocess.run(["node", HERE / "crosscheck.mjs", base, "all"], check=True)
    sys.path.insert(0, str(HERE / "live"))
    from verify_live import audit

    live = HERE / "live/evidence"
    check(audit(base, live) == load(live, "audit.json"), "resident replay")
    print("All ranks, choices, adoptions, results and viewer bytes matched.")


if __name__ == "__main__":
    replay()
