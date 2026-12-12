"""Check saved decisions and program structure offline. No weight files required."""

from pathlib import Path
import hashlib
import json
import struct
from judge.score import evaluate


def load(p):
    return json.loads(p.read_bytes())


def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify(root):
    val = root / "validation"
    lock = load(val / "lock.json")
    assert set(lock) == {"rows.json", "score.json", "selection.json", "inputs.json"}
    for file, sha in lock.items():
        assert digest(val / file) == sha
    assert load(root / "verified.json")["size"] == 18884907168
    assert "greedy [152717, 13, 68014]" in (root / "smoke.log").read_text()
    chosen = load(val / "selection.json")
    for name, arm in chosen.items():
        assert arm["cpu_ns"] <= 30_000_000_000
        assert len(arm["candidates"]) == 4
        if "packet" in arm:
            packet = bytes.fromhex(arm["packet"])
            tag, n, den = struct.unpack("<4sHH", packet[:8])
            ops = list(struct.iter_unpack("<Hbb", packet[8:]))
            assert len(ops) == n <= 48 and tag == b"INK1" and den == 64
            assert len({r for r, _, _ in ops}) == n
            assert all(
                r < 2304
                and (a, b) in [(1, 0), (0, 1), (-1, 0), (0, -1), (-1, 1), (1, -1)]
                for r, a, b in ops
            )
            assert (
                len(arm["hashes"]) == n + 1
                and arm["hashes"][0] == load(val / "inputs.json")["rows_sha"]
            )
            assert arm["hashes"][-1] == arm["candidates"][arm["chosen"]]["sha"]
    for stage in ("validation", "test"):
        path = root / stage
        rows = load(path / "rows.json")
        report = evaluate(rows)
        keys = load(path / "inputs.json")["keys"]
        assert [(a, b) for a, b, _ in keys] == [
            (row["task"], row["number"]) for row in rows
        ]
        assert report == load(path / "score.json")
        assert report["n_per_task"] == (24 if stage == "validation" else 48)
        digits = {4, 5} if stage == "validation" else {6, 7, 8, 9}
        assert all(
            100 <= r["number"] < 900 and r["number"] // 10 % 10 in digits for r in rows
        )
        print(stage, report["adapter_pass"], report["program_pass"])
        if stage == "validation":
            for task, values in report["tasks"].items():
                for arm, v in values["target"].items():
                    rec = chosen[task + "_" + arm]
                    pick = rec["candidates"][rec["chosen"]]
                    assert pick["target"] == v["correct"]
                    assert pick["cross"] == values["cross"][arm]["correct"]
                    assert pick["broken"] == values["cross"][arm]["broken"]
            if not report["adapter_pass"]:
                assert not (root / "test").exists()
                return
        else:
            assert [r["number"] for r in rows if r["task"] == "even"] == load(
                Path("blind/cases.json")
            )


if __name__ == "__main__":
    if not __debug__:
        raise ValueError()
    verify(Path("receipt"))
