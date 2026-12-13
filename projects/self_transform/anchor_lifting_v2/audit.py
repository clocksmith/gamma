"""Verify the saved comparison and report costs without access to the checkpoint."""

import re
import hashlib, json, sys
from pathlib import Path
from statistics import mean
from collections import Counter
import make
import score


def read(path):
    return json.loads(path.read_text())


def audit(root):
    cases = read(Path("cases.json"))
    assert cases == make.generate()
    pred = root / "screen" / "predictions.json"
    raw = read(pred)
    scored = read(root / "score.json")
    recalc = score.score(cases, raw)
    for k, v in recalc.items():
        assert scored[k] == v, k
    for name, p in [
        ("cases", Path("cases.json")),
        ("predictions", pred),
        ("scorer", Path("score.py")),
    ]:
        assert hashlib.sha256(p.read_bytes()).hexdigest() == scored["sha256"][name]
    original = {x["id"]: x for x in read(root / "screen" / "native.json")}
    base = {x["id"]: x for x in raw if x["arm"] == "base"}
    assert len(original) == len(base) == 48 and original.keys() == base.keys()
    changed = [k for k in base if original[k]["ids"] != base[k]["ids"]]
    print("Original vs Q16 generated token differences", changed)
    print(
        "Independent screen",
        scored["pass"],
        "eligible including parity",
        scored["pass"] and not changed,
    )
    print("Base counts", scored["base"])

    def group(arm):
        return {
            x["id"]: x
            for x in raw
            if x["arm"] == arm and x.get("specialist") == "format"
        }

    fmt = group("anchor")
    reset = group("lora")
    assert sum(fmt[k]["ids"] == reset[k]["ids"] for k in fmt) == 47
    rows = [x for x in cases if x["split"] == "test" and x["skill"] == "format"]
    for g, prefixes, initials in [(base, 14, 0), (fmt, 0, 12)]:
        texts = [g[r["id"]]["output"].strip(" \t") for r in rows]
        assert sum(x.startswith("1.") for x in texts) == prefixes
        assert (
            sum(x.startswith(r["answer"][0]) for r, x in zip(rows, texts)) == initials
        )
    assert all(fmt[r["id"]]["ids"] == reset[r["id"]]["ids"] for r in rows)
    nums = [x for x in cases if x["split"] == "test" and x["skill"] == "math"]
    assert sum(fmt[x["id"]]["ids"] != base[x["id"]]["ids"] for x in nums) == 14
    for x in nums:
        assert (
            base[x["id"]]["output"].strip() == re.search(r"\d\d", x["prompt"])[0] + "."
        )

    arms = read(root / "screen" / "selection.json")
    run = read(root / "screen" / "run.json")
    assert run["restored"] == arms["base"] and run["predictions"] == len(raw)
    print("Run", run)
    for s, results in scored["specialists"].items():
        print(s)
        for arm, values in results.items():
            rows = [x for x in raw if x.get("specialist") == s and x["arm"] == arm]
            assert len(rows) == 48
            print(
                arm,
                [values[t]["correct"] for t in score.TASKS],
                dict(Counter(x["stop"] for x in rows)),
                "mean prompt tokens",
                round(mean(x["prompt_tokens"] for x in rows), 1),
            )
            if arm == "icl":
                continue
            fit = arms["arms"][s][arm]
            packet = bytes.fromhex(fit["packet"])
            assert (
                len(packet) == fit["bytes"] <= 512
                and hashlib.sha256(packet[:-32]).digest() == packet[-32:]
            )
            assert fit["scores"] == 12 and fit["backbone"] == 4
            losses = [mean(c["nll"]) for c in fit["candidates"]]
            assert fit["candidates"][losses.index(min(losses))]["sign"] == fit["chosen"]
            print(
                "  support nll",
                *[round(x, 5) for x in losses],
                "sign",
                fit["chosen"],
                "bytes",
                len(packet),
                "fit/apply/undo seconds",
                *[
                    round(fit[k], 4)
                    for k in ("seconds", "apply_seconds", "revert_seconds")
                ],
            )
            if not fit["chosen"]:
                assert all(x["ids"] == base[x["id"]]["ids"] for x in rows)
    stack = read(root / "stack.json")
    h = stack["hashes"]
    assert (
        h["AB"] == h["BA"]
        and h["AB-A"] == h["B"]
        and h["BA-B"] == h["A"]
        and h["base1"] == h["base2"] == arms["base"]
    )
    assert [x["hashes"] for x in stack["log"]] == list(h.values())
    print("Stack packet sizes", [len(bytes.fromhex(p)) for p in stack["programs"]])
    print(
        "Remove A from AB",
        stack["log"][2]["passes"],
        "prefix passes",
        stack["log"][2]["seconds"],
        "seconds",
    )
    trials = read(root / "hybrid.json")
    assert [
        (row["old"], row["query"], row["bytes"]) for row in trials["original"].values()
    ] == [(-25, 64, 80), (-166, 156, 116)]
    fresh = trials["fresh"]
    assert Counter(x["kind"] for x in fresh) == dict(sparse=16, dense=16, mixed=16)
    assert all(
        x["base"] == x["restored"] and x["query"] > 0 and x["bytes"] <= 512
        for x in fresh + list(trials["original"].values())
    )
    replay = read(root / "reconstruction.json")
    assert (
        replay["selected_weight_hashes"]
        == replay["checksummed_corruption_rejections"]
        == 8
    )
    assert replay["intermediate_steps"] == sum(len(x["steps"]) for x in stack["log"])
    assert len(replay["support_suffix_checks"]) == 8
    assert all(
        x["key_sha"] == x["changed_suffix_sha"] for x in replay["support_suffix_checks"]
    )
    print(
        "Verified independent scoring, receipts, packet integrity, calibration, costs and exact rollback"
    )


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("run without -O")
    audit(Path(sys.argv[1]))
