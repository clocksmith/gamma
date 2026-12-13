"""Offline verification of the four operators and the independent replication."""

import json, hashlib, sys
from pathlib import Path


def stream(f):
    return [json.loads(r) for r in Path(f).read_text().splitlines()]


def hashed(value):
    return hashlib.sha256(json.dumps(value, separators=(",", ":")).encode()).hexdigest()


def subset(rows, t):
    return [r for r in rows if r["type"] == t]


def verify(f, runner):
    log = stream(f)
    assert log[-1]["type"] == "done" and log[-1]["end"] == log[0]["start"]
    assert (
        log[0]["source"]
        == hashlib.sha256(Path(runner + ".mjs").read_bytes()).hexdigest()
    )
    assert subset(log, "setup")[0]["base"] == base
    return log


def evaluate():
    p = verify("profile2.jsonl", "profile")
    a, b = subset(p, "profile")
    x, y, z = subset(p, "move")
    assert x["hashes"] == json.loads(Path("reference.json").read_text())["expected"]
    assert y["hashes"] == [base[0], x["hashes"][1]] and z["hashes"] == base
    assert y["factors"] + z["factors"] == x["factors"][::-1]
    assert [a["passes"], b["passes"]] == [4, 8]
    assert b["scoreMs"] / b["elapsedMs"] > 0.90
    dev = verify("dev.jsonl", "dev")
    seq = subset(dev, "move")
    assert len(seq) == 16
    for i in range(4):
        on, off = seq[2 * i : 2 * i + 2]
        assert on["kind"] == off["kind"] == i
        assert all(
            a["q"] != b["q"] and a["gpu"] != b["gpu"]
            for a, b in zip(on["hashes"], base)
        )
        assert off["hashes"] == base
    A, B, AB, BA = [seq[i]["hashes"] for i in (2, 6, 9, 13)]
    assert [r["hashes"] for r in seq[8:]] == [
        A,
        AB,
        A,
        base,
        B,
        BA,
        B,
        base,
    ] and AB != BA
    assert subset(dev, "probe")[0]["text"] == subset(dev, "reset")[0]["text"]
    assert hashed(A) == Path("lift.sha").read_text().strip()
    assert (
        Path("lift.bin").read_bytes().hex() == json.loads(Path("packets.json").read_text())[1]["hex"]
    )
    fitloss = subset(dev, "nll")
    assert fitloss[2]["mean"] < fitloss[0]["mean"] and seq[3]["verifiedMs"] < 3000
    return A


base = subset(stream("../inkling_warp_v3/result.jsonl"), "setup")[0]["base"]


def blind(A):
    logs = sorted(Path("fresh").glob("blind*.jsonl"))
    final = verify(logs[-1], "blind")
    answers = []
    for p in logs:
        log = stream(p)
        assert log[0]["source"] == final[0]["source"]
        active = None
        for r in log:
            if r["type"] == "setup":
                assert r["base"] == base
                active = "base"
            if r["type"] == "move":
                assert r["hashes"] == (A if r["sign"] == 1 else base)
                active = "lift" if r["sign"] == 1 else "base"
            if r["type"] == "answer":
                assert r["arm"] == active
                answers.append(r)
    assert (
        len(answers) == 48 and answers[0]["text"] == subset(final, "reset")[0]["text"]
    )
    assert subset(final, "move")[-1]["hashes"] == base
    cases = json.loads(Path("fresh/cases.json").read_text())
    assert [{k: v for k, v in c.items() if k != "expected"} for c in cases] == stream(
        "blind-input.jsonl"
    )
    d = {r["id"]: r for r in cases}
    for r in answers:
        assert r["id"] in d
    score = json.loads(Path("fresh/score.json").read_text())["arms"]
    ids = {}
    for arm in score:
        pred = [r for r in stream("fresh/predictions.jsonl") if r["arm"] == arm]
        ids[arm] = {
            r["id"]
            for r in pred
            if d[r["id"]]["task"] == "range"
            and r["text"].strip() == json.dumps(d[r["id"]]["expected"])
        }
        assert len(ids[arm]) == score[arm]["exact"]

    def rule(c):
        record = json.loads(c["messages"][1]["content"])
        start = record["offset"]
        return f"bytes={start}-{start + record['storedBytes'] - 1}"

    oracle = sum(rule(c) == c["expected"] for c in cases if c["task"] == "range")
    assert oracle == 16
    report = {
        "direct_rule": oracle,
        "corrections": sorted(ids["lift"] - ids["base"]),
        "losses": sorted(ids["base"] - ids["lift"]),
        "vs_formatter": {
            "fixed": sorted(ids["lift"] - ids["format"]),
            "lost": sorted(ids["format"] - ids["lift"]),
        },
    }
    for arm in ("base", "lift"):
        rows = [r for r in answers if r["arm"] == arm]
        report[arm] = {
            "prompt_tokens": sum(r["promptTokens"] for r in rows),
            "generation_ms": sum(r["ms"] for r in rows),
        }
    report["verified_ms"] = [r["verifiedMs"] for r in subset(final, "move")]
    report["peak_rss_KiB"] = final[-1]["peakKiB"]
    report["passes_vs_base"] = bool(
        len(ids["lift"]) > len(ids["base"])
        and score["lift"]["vs_base"]["exact"]["p_one_sided"] <= 0.025
        and not score["lift"]["vs_base"]["retained"]["lost_ids"]
        and report["verified_ms"][-1] < 3000
        and Path("lift.bin").stat().st_size <= 512
    )
    return report


if __name__ == "__main__":
    active = evaluate()
    if "--dev" not in sys.argv:
        print(json.dumps(blind(active), indent=2))
