"""Recompute the replay decision from the mixed timing and answer stream."""

import hashlib
import json
import runpy
import statistics
from pathlib import Path

old = Path("../inkling_warp_v2")
judge = runpy.run_path("../inkling_warp_v1/fresh/score.py")
tasks = judge["TASKS"]
cases = judge["read_cases"](old / "fresh/cases.json")
reference = judge["read_predictions"](old / "fresh/predictions.jsonl", cases)


def rows(file):
    return [judge["parse"](s) for s in Path(file).read_text().splitlines()]


def median(records, key):
    return round(statistics.median(r[key] for r in records), 2)


def check_switch(seq, base):
    """Verify each intermediate state including each regenerated factor hash."""
    cold, *warm, first, last = seq
    assert [r["path"] for r in seq] == (
        ["cold-on"] + ["resident-off", "resident-on"] * 3 + ["cold-off"] * 2
    )
    applied = cold["hashes"]
    assert len(applied) == len(cold["factors"]) == 2
    assert all(
        a["q"] != b["q"] and a["gpu"] != b["gpu"] and a["scale"] == b["scale"]
        for a, b in zip(applied, base)
    )
    by_site = dict(zip([23, 22], cold["factors"]))
    for r in seq:
        sign = 1 if r["path"].endswith("-on") else -1
        assert r["sign"] == sign and 0 < r["ms"] <= r["verifiedMs"]
        assert r["factors"] == [by_site[l] for l in r["order"]]
    assert cold["order"] == [23, 22]
    for i, r in enumerate(warm):
        assert r["order"] == ([23, 22] if i % 2 else [22, 23])
        assert r["hashes"] == (applied if i % 2 else base)
    assert first["order"] == [22] and first["hashes"] == [base[0], applied[1]]
    assert last["order"] == [23] and last["hashes"] == base
    return {
        path: {k: median(warm[i::2], k) for k in ["ms", "verifiedMs"]}
        for i, path in enumerate(["off", "on"])
    }


def quality(task, answers):
    data = {(r["arm"], r["id"]): r["text"] for r in answers}
    assert len(data) == len(answers) == 66
    texts, metrics, wins, kept = {}, {}, {}, {}
    for arm in ["base", "edit", "native", "trajectory", "lora"]:
        texts[arm] = {
            i: (
                data[arm, i]
                if arm in ("base", "edit")
                else reference[task, "base" if arm == "native" else arm, i]
            )
            for i in cases[task]
        }
        scores = {i: judge["primary"](t, cases[task][i]) for i, t in texts[arm].items()}
        wins[arm] = {i for i, score in scores.items() if score["exact"]}
        metrics[arm] = {
            k: sum(s[k] for s in scores.values()) for k in next(iter(scores.values()))
        }
        if arm in ("base", "edit"):
            kept[arm] = {
                i
                for i, a in cases["retention"].items()
                if data[arm, i].strip() == a.strip()
            }
            metrics[arm].update(
                retained=len(kept[arm]),
                division=data[arm, "retention-03"],
                median_ms=median(
                    [r for r in answers if r["arm"] == arm and r["id"] in cases[task]],
                    "ms",
                ),
            )
    changed = {
        a: [i for i in cases[task] if texts[a][i] != texts[b][i]]
        for a, b in [("native", "base"), ("trajectory", "edit")]
    }
    paired = {a: judge["compare"](wins["edit"], wins[a]) for a in wins if a != "edit"}
    already = [
        i
        for i in paired["base"]["corrections"]
        if judge["primary"](texts["base"][i], cases[task][i])["ordered_endpoints"]
    ]
    return dict(
        metrics=metrics,
        changed_text_vs_replay=changed,
        paired_vs=paired,
        endpoints_already_present=already,
        retention_lost=sorted(kept["base"] - kept["edit"]),
    )


def audit(log):
    assert log[-1]["type"] == "done"
    assert all(
        r["pin"] == "ddc09c8c476cdecd9959c531842907f43f02a7c7db65f2e2fe6f3b522bcead17"
        and r["engine"] == "0.2.10"
        for r in log
        if r["type"] == "open"
    )
    assert all(r["vendor"] == "amd" for r in log if r["type"] == "loaded")
    assert log[-1]["end"] == [r["start"] for r in log if r["type"] == "open"][-1]
    assert all(
        r["source"] == hashlib.sha256(Path("qualify.mjs").read_bytes()).hexdigest()
        for r in log
        if r["type"] == "open"
    )
    setups = [r for r in log if r["type"] == "setup"]
    assert all(
        (r["sites"], r["profile"], r["sessionCap"], r["slidingWindow"])
        == ([22, 23], 8192, 512, 1024)
        for r in setups
    )
    assert all(
        (r["codeBytes"], r["scaleBytes"], r["factorBytes"], r["keyBytes"])
        == (28311552, 18432, 344064, 73728)
        for r in setups
    )
    base = setups[0]["base"]
    assert all(
        s["base"] == base and s["original"] == setups[0]["original"] for s in setups
    )
    iq02 = next(r for r in rows(old / "inverse.jsonl") if r["type"] == "lattice")
    assert setups[0]["original"] == iq02["original"]
    for a, b in zip(base, iq02["base"]):
        assert (a["q"], a["scale"]) == (b["q"], b["scale"])
    answers_all = [r for r in log if r["type"] == "answer"]
    assert len(answers_all) == 132
    assert all(0 < r["promptTokens"] <= 448 and r["ms"] > 0 for r in answers_all)
    for task in tasks:
        moves = [r for r in log if r.get("task") == task and r["type"] == "move"]
        cold = next(m for m in moves if m["path"] == "cold-on")
        for m in moves:
            if m["path"].endswith("-on"):
                assert m["hashes"] == cold["hashes"] and m["factors"] == cold["factors"]
            elif m["path"] == "resident-off":
                assert m["hashes"] == base
    # Each scored answer must come from its own declared state.
    active = None
    for r in log:
        if r["type"] == "setup":
            active = "base"
        elif r["type"] == "move":
            active = (
                "base"
                if r["hashes"] == base
                else r["task"]
                if r["sign"] == 1
                else "partial"
            )
        elif r["type"] == "answer":
            assert active == ("base" if r["arm"] == "base" else r["task"])
        elif r["type"] == "complete":
            assert active == "base"
    assert len([r for r in log if r["type"] == "complete"]) == 2
    out = {}
    for task in tasks:
        subset = [r for r in log if r.get("task") == task]
        answers = [r for r in subset if r["type"] == "answer"]
        (complete,) = [r for r in subset if r["type"] == "complete"]
        assert complete["hashes"] == base
        assert complete["text"] == next(
            r["text"]
            for r in answers
            if r["id"] == complete["reset"] and r["arm"] == "base"
        )
        packets = [r for r in subset if r["type"] == "packet"]
        assert len({p["hex"] for p in packets}) == 1
        packet = packets[-1]
        blob = bytes.fromhex(packet["hex"])
        assert len(blob) == packet["bytes"] < 460 and packet["passes"] == 4
        assert (
            blob[:4] == b"IQ03"
            and hashlib.sha256(blob[:-16]).digest()[:16] == blob[-16:]
        )
        # Do not splice timings from different process lifetimes.
        trial = subset[subset.index(packet) :]
        resident = check_switch([r for r in trial if r["type"] == "move"], base)
        on, off = [r for r in trial if r["type"] == "switch"]
        assert (on["path"], off["path"], on["passes"], off["passes"]) == (
            "cold-on",
            "cold-off",
            4,
            8,
        )
        out[task] = dict(
            quality(task, answers),
            packet_bytes=len(blob),
            peak_rss_KiB=complete["peakKiB"],
            compile_ms=round(packet["ms"], 2),
            apply_ms=round(on["ms"], 2),
            undo_ms=round(off["ms"], 2),
            resident_median=resident,
            cold_off_verified_moves_ms=round(
                sum(
                    r["verifiedMs"]
                    for r in trial
                    if r["type"] == "move" and r["path"] == "cold-off"
                ),
                2,
            ),
            cold_off_outside_moves_ms=round(
                off["ms"]
                - sum(
                    r["verifiedMs"]
                    for r in trial
                    if r["type"] == "move" and r["path"] == "cold-off"
                ),
                2,
            ),
            undo_pass=0 < off["ms"] < 3000,
        )
    totals = {
        a: sum(t["metrics"][a]["exact"] for t in out.values())
        for a in ("native", "base", "edit", "trajectory", "lora")
    }
    gates = dict(
        exact=totals["edit"] >= 30,
        retention=all(not t["retention_lost"] for t in out.values()),
        division=all(
            t["metrics"]["edit"]["division"].strip() == "36" for t in out.values()
        ),
        undo_time=all(t["undo_pass"] for t in out.values()),
        hashes=True,
        packet_size=True,
    )
    return dict(
        tasks=out,
        total_exact=totals,
        gates=gates,
        proceed=all(gates.values()),
        scored_answers=len(answers_all),
        generation_ms=round(sum(r["ms"] for r in answers_all), 2),
        completed_stage_support_passes=sum(r.get("passes", 0) for r in log),
        prompt_tokens=sum(r["promptTokens"] for r in answers_all),
        replayed_digests=len([r for r in log if r["type"] == "move"]),
        loads=len(setups),
        fp16_view_matches_iq02=[
            a["gpu"] == b["gpu"] for a, b in zip(base, iq02["base"])
        ],
        elapsed_ms=log[-1]["at"] - log[0]["at"],
    )


if __name__ == "__main__":
    print(json.dumps(audit(rows("result.jsonl")), indent=2))
