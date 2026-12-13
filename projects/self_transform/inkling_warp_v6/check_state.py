"""Check deployment, involution smoke and paired support accounting."""

from pathlib import Path
import base64
import hashlib
import json


def digest(name):
    return hashlib.sha256(Path(name).read_bytes()).hexdigest()


rows = {
    "Y": 146946,
    "N": 145914,
    "width": 2304,
    "dt": "f16",
    "layout": "row",
    "ht": "f32",
    "independent": True,
}
seen = {}
for name in ("base", "check", "prompt"):
    records = [json.loads(l) for l in Path(name + ".jsonl").read_text().splitlines()]
    assert [r["type"] for r in records[:6]] == [
        "open",
        "loaded",
        "layout",
        "base",
        "smoke",
        "data",
    ]
    assert [r["type"] for r in records[-2:]] == ["replay", "done"]
    src, loader, layout, baseline, smoke, data = records[:6]
    assert all(layout[k] == v for k, v in rows.items())
    assert src["source"] == digest("run.mjs") and src["engine"] == "0.2.10"
    assert src["start"] == records[-1]["end"]
    assert data["examples"] == digest("examples.json") and data["support"] == digest(
        "support.json"
    )
    assert data["mode"] == name
    assert len(set(baseline["root"])) == 2
    assert smoke["apply"]["sha"] == baseline["root"][::-1]
    assert baseline["root"] == smoke["undo"]["sha"]
    assert smoke["flipped"]["scores"] == baseline["warm"]["scores"][::-1]
    assert (
        smoke["restored"]["scores"]
        == baseline["warm"]["scores"]
        == records[-2]["replay"]["scores"]
    )
    seen[name] = (src["pin"], baseline["root"], baseline["warm"]["scores"])
    if name == "base":
        assert len(base64.b64decode(records[6]["difference"])) == 9216
        assert all(len(base64.b64decode(r["vector"])) == 9216 for r in records[7:-2])
    if name == "check":
        assert data["plans"] == digest("plans.json")
        expected = [
            (i, a)
            for i in range(1, 13)
            for a in (["fixed", "evolving"] if i % 2 else ["evolving", "fixed"])
        ]
        assert [(r["block"], r["arm"]) for r in records[6:-2]] == expected
        by_packet = {}
        for r in records[6:-2]:
            mask = json.loads(Path("plans.json").read_text())[str(r["block"])][r["arm"]]
            assert (
                by_packet.setdefault(mask, r["install"]["sha"]) == r["install"]["sha"]
            )
            assert r["revert"]["sha"] == baseline["root"]
assert seen["base"] == seen["check"] == seen["prompt"]
assert (
    Path("runtime-extra.sha256").read_text().splitlines()[1].split()
    == Path("hook.sha256").read_text().split()
)
assert len(Path("interrupted.jsonl").read_text().splitlines()) == 1
print("Verified head geometry, smoke inversion, arm order and GPU replay")
