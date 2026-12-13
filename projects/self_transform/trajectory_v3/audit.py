"""Replay the frozen scoring rule and check the saved AL03 deployment chains offline."""

import json, hashlib
from pathlib import Path
from score import score, read_array


def run():
    assert __debug__
    data, chash = read_array("dev.json")
    predictions, phash = read_array("dev/predictions.json")
    report = score("dev", data, predictions)
    report.update(cases_sha256=chash, predictions_sha256=phash)
    assert report == json.loads(Path("dev/score.json").read_text())
    receipt = json.loads(Path("dev/receipt.json").read_text())
    selection = json.loads(Path("dev/selection.json").read_text())
    trace = [json.loads(s) for s in Path("dev/trace.jsonl").read_text().splitlines()]
    assert len(trace) == len(predictions) == receipt["predictions"] == 440
    for x, y in zip(trace, predictions):
        assert (x["id"], x["arm"], x["specialist"]) == (
            y["id"],
            y["arm"],
            y.get("specialist"),
        )
        assert len(x["tokens"]) <= 16 and (len(x["tokens"]) == 16 or x["ended"])
    tests = {x["id"]: x for x in data if x["split"] == "test"}
    assert len(selection) == 8
    for name, item in selection.items():
        arm, skill = name.split("/")
        if arm == "lora":
            assert item["factor_bytes"] == 73728 and len(item["losses"]) == 11
        else:
            p = bytes.fromhex(item["packet"])
            assert p[:4] == b"AL03" and len(p) == item["size"] <= 512
            assert p[-16:] == hashlib.sha256(p[:-16]).digest()[:16]
            assert p[6] == item["supports"] and 3 <= p[6] <= 4
            assert sorted(row[0] for row in item["grid"]) == list(range(-5, 6))
            assert (
                min(item["grid"], key=lambda r: r[1])[0]
                == item["selected"]
                == int.from_bytes(p[5:6], signed=True)
            )
            a, b = item["apply"]
            assert item["undo"] == [a, receipt["restored"]]
            assert a == [receipt["restored"][0], b[1]]
        rows = report["specialists"][skill][arm]
        row = rows[skill]
        selected = [
            x
            for x in trace
            if x["arm"] == arm
            and x["specialist"] == skill
            and tests[x["id"]]["skill"] == skill
        ]
        print(
            name,
            row["correct"],
            "fix/break",
            row["fixes"],
            row["breaks"],
            "retain",
            rows["retain"]["correct"],
            "caps",
            sum(not x["ended"] for x in selected),
        )
    print("base", {s: x["correct"] for s, x in report["base"].items()})
    print("failed checks", [k for k, v in report["checks"].items() if not v])
    print("passed", report["passed"])


if __name__ == "__main__":
    run()
