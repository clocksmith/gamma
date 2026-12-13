"""Recompute every completed supplemental trial. Count incomplete trials separately."""

import base64, hashlib, json, math, statistics, sys
from pathlib import Path


def records(p):
    return list(map(json.loads, Path(p).read_text().splitlines()))


def hashfile(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


cases = json.load(open("deadline.json"))
primary = json.load(open("summary.json"))
base = {r["id"]: r for r in records("d1.jsonl") if r["type"] == "decision"}
names = ["rank", "nonlinear-act", "linear-act", "random", "retrieve"]
actual = {}
partial = {}
for filename in sys.argv[1:]:
    rows = records(filename)
    # The common header hardcodes run.mjs. Require the independent live pin.
    assert rows[0]["source"] == hashfile("run.mjs")
    pin = Path(filename).with_suffix(".pin").read_text().splitlines()
    for name in ("run.mjs", "controls.mjs"):
        assert hashfile(name) + "  " + name in pin
    assert pin[-1].split()[1:] == ["node", "controls.mjs", filename, "prompt"]
    for line in Path("controls.sha256").read_text().splitlines():
        digest, path = line.split()
        assert path + ": OK" in pin
        if Path(path).is_file():
            assert hashfile(path) == digest
    assert rows[0]["pin"] == records("d1.jsonl")[0]["pin"]
    for row in rows:
        if row["type"] != "off":
            continue
        idx = row["idx"]
        assert idx not in actual and row["state"] == primary["base_sha"]
        assert row["replay"]["scores"] == next(
            r["warm"]["scores"] for r in rows if "warm" in r
        )
        on = next(r for r in rows if r["type"] == "on" and r["idx"] == idx)
        arm = names[idx // 2]
        assert row["arm"] == on["arm"] == arm
        assert row["sign"] == on["sign"] == (-1 if idx % 2 else 1)
        obs = [r for r in rows if r["type"] == "obs" and r["idx"] == idx]
        assert [r["id"] for r in obs] == list(range(8 if idx == 8 else 0, 28))
        assert row["total"] == sum(r["tokens"] for r in obs)
        assert all(
            r["arm"] == arm
            and r["sign"] == row["sign"]
            and r["answer"] == ("YES" if r["scores"][0] > r["scores"][1] else "NO")
            for r in obs
        )
        details = on["details"]
        if arm == "random":
            b = base64.b64decode(details["packet"])
            assert len(b) == 304 and b[-16:] == hashlib.sha256(b[:-16]).digest()[:16]
            assert (
                abs(details["relative"] - 0.5) <= 0.005
                and details["expected"] != row["state"]
            )
        if arm.endswith("act"):
            assert abs(details["relative"] - 0.5) < 0.001
        results = {r["id"]: r for r in obs}

        def hit(i):
            return results[i]["answer"] == cases[i]["gold"]

        def nll(i):
            p, q = results[i]["scores"]
            return math.log1p(
                math.exp((q - p) if cases[i]["gold"] == "YES" else (p - q))
            )

        actual[idx] = dict(
            arm=arm,
            sign=row["sign"],
            source=filename,
            fit_loss=statistics.mean(nll(i) for i in range(8)) if idx < 8 else None,
            dev=sum(hit(i) for i in range(8, 24)),
            pairs=sum(hit(i) and hit(i + 1) for i in range(8, 24, 2)),
            retain=sum(hit(i) for i in range(24, 28)),
            fixed=[
                i
                for i in range(8, 24)
                if hit(i) and base[i]["answer"] != cases[i]["gold"]
            ],
            lost=[
                i
                for i in range(8, 24)
                if not hit(i) and base[i]["answer"] == cases[i]["gold"]
            ],
            details=details,
            setup_ms=on["prepMs"],
            detach_ms=row["detach"],
            verified_ms=row["verified"],
            tokens=sum(results[i]["tokens"] for i in range(8, 24)),
            inference_ms=sum(results[i]["ms"] for i in range(8, 24)),
        )
    partial[filename] = [
        r["idx"]
        for r in rows
        if r["type"] == "on"
        and not any(t["type"] == "off" and r["idx"] == t["idx"] for t in rows)
    ]
assert sorted(actual) == list(range(9))
winners = {
    names[i // 2]: min([i, i + 1], key=lambda j: actual[j]["fit_loss"])
    for i in [0, 2, 4, 6]
}
winners[names[-1]] = 8
print(
    json.dumps(
        dict(
            winners=winners,
            selected={a: actual[i] for a, i in winners.items()},
            all=actual,
            partial=partial,
        ),
        indent=2,
    )
)
