"""Price completed session logs, keeping file commits separate from verified behavior."""

from collections import defaultdict
import json
from pathlib import Path
from statistics import median
import sys

from protocol import load
from common import check, write


def distribution(values):
    return dict(
        count=len(values),
        total=sum(values),
        median=median(values),
        low=min(values),
        high=max(values),
    )


def cost(event):
    return sum(
        event.get(k, 0) for k in ("render_ns", "encode_ns", "forward_ns", "hash_ns")
    )


def process(folder, report):
    ledger = load(folder / "ledger.json")
    receipt = load(folder / "receipt.json")
    result = receipt["result"]
    rows = list(map(json.loads, (folder / "events.jsonl").read_text().splitlines()))
    counts = defaultdict(list)
    calls = [r for r in rows if r["kind"] != "undo"]
    for r in calls:
        counts[r["kind"]].append(cost(r))
    check(len(calls) == report["calls"] == result["calls"], "coverage")
    check(sum(x["state"]["tokens"] for x in calls) == report["tokens"], "token count")
    check(sum(x["forward_ns"] for x in calls) == report["forward_ns"], "forward time")
    check(
        ledger["elapsed_ns"]
        == sum(ledger[k] for k in ("compile_ns", "verify_ns", "run_ns")),
        "worker",
    )
    checks = sum(receipt[k] for k in ("setup_ns", "load_ns", "before_ns", "after_ns"))
    check(
        ledger["run_ns"] >= receipt["elapsed_ns"] >= result["elapsed_ns"] + checks,
        "overlap",
    )
    measured = sum(map(cost, calls)) + result["build_ns"] + result["clear_ns"]
    measured += sum(
        r["delete_ns"] + r["restore_ns"] for r in rows if r["kind"] == "undo"
    )
    remainder = result["elapsed_ns"] - measured
    check(remainder >= 0, "overlapping calls")
    return rows, dict(
        by_call_ns={k: distribution(v) for k, v in counts.items()},
        session_other_ns=remainder,
        worker_ns=ledger["elapsed_ns"],
        peak_bytes=receipt["peak_bytes"],
        hash_parameters_ns=receipt["before_ns"] + receipt["after_ns"],
    )


def summarize(folder):
    report = load(folder / "report.json")
    live, first = process(folder / "live/out", report["live"])
    cold, second = process(folder / "cold/out", report["cold"])
    base = {r["id"]: r["state"] for r in live if r["kind"] == "full"}
    rebuilt = {r["id"]: r["state"] for r in cold if r["kind"] == "reduced"}
    undos = []
    per_job = {}
    for i, event in enumerate(live):
        if event["kind"] != "undo":
            continue
        chunk = live[i - 3 : i]
        rid = event["id"]
        check(
            [r["kind"] for r in chunk] == ["reduced", "partner", "restored"],
            "intervention order",
        )
        check(
            chunk[0]["id"] == chunk[2]["id"] == rid
            and chunk[0]["state"] == rebuilt[rid],
            "fresh replay",
        )
        check(all(r["state"] == base[r["id"]] for r in chunk[1:]), "partner or restore")
        undos.append(event)
        per_job[rid] = dict(
            verified_components_ns=sum(map(cost, chunk))
            + event["delete_ns"]
            + event["restore_ns"],
            full_gap=base[rid]["gap"],
            reduced_gap=rebuilt[rid]["gap"],
        )
    check(len(undos) == len(per_job) == len(rebuilt) == len(base) == 20, "jobs")
    return dict(
        live=first,
        cold=second,
        jobs=per_job,
        changes={
            k: sum(s[k] != rebuilt[rid][k] for rid, s in base.items())
            for k in ("text", "ids", "hidden", "logits", "gap")
        },
        gap_movement=distribution(
            [abs(r["full_gap"] - r["reduced_gap"]) for r in per_job.values()]
        ),
        verified_components_ns=distribution(
            [r["verified_components_ns"] for r in per_job.values()]
        ),
        delete_ns=distribution([r["delete_ns"] for r in undos]),
        restore_ns=distribution([r["restore_ns"] for r in undos]),
        largest_backup_bytes=max(r["backup_bytes"] for r in undos),
        worker_total_ns=first["worker_ns"] + second["worker_ns"],
    )


if __name__ == "__main__":
    target = Path("evidence")
    result = summarize(target)
    if sys.argv[1:] == ["--save"]:
        write(target / "timings.json", result)
    else:
        check(result == load(target / "timings.json"), "timing report")
    print({k: v for k, v in result.items() if k not in ("jobs", "live", "cold")})
