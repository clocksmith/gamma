"""Export only completed responses to the independent scorer. Verify packet identities."""

import hashlib, json
from pathlib import Path


def read(name):
    return [json.loads(line) for line in Path(name).read_text().splitlines()]


def extract():
    assert __debug__
    report = read("responses.jsonl")
    first = read("../first/walks.jsonl")
    locked = json.loads(Path("choices.json").read_text())
    prompts = read("prompts.jsonl")
    assert len(prompts) == 56 and all("expected" not in p for p in prompts)
    assert locked == {row["task"]: row for row in first if row["type"] == "choice"}
    source = hashlib.sha256(Path("../confirm.mjs").read_bytes()).hexdigest()
    base = next(r["baseline"] for r in first if r["type"] == "sites")
    assert report[-1]["type"] == "done"
    packet = None
    restored = set()
    seen = set()
    out = []
    for r in report:
        k = r["type"]
        if k == "open":
            packet = None
            assert r["source"] == source
        elif k == "sites":
            assert r["baseline"] == base
        elif k == "loaded":
            assert r["vendor"] == "amd" and r["dtypes"] == ["f16"]
        elif k == "rebuild":
            packet = r["task"]
            sel = locked[packet]
            assert r["actual"] == sel["gridRows"][sel["idx"]]["hashes"]
        elif k == "restored":
            assert packet == r["task"] and r["baseline"] == base
            restored.add(packet)
            packet = None
        elif k == "answer":
            assert packet == (r["task"] if r["arm"] == "trajectory" else None)
            key = (r["task"], r["arm"], r["id"])
            assert key not in seen
            seen.add(key)
            out.append({v: r[v] for v in ["id", "task", "arm", "text"]})
        else:
            assert k == "done" and packet is None
    assert restored == set(locked)
    assert seen == {
        (task, arm, p["id"])
        for task in locked
        for arm in ["base", "lora", "trajectory"]
        for p in prompts
        if p["task"] in [task, "retention"]
    }
    assert len(out) == 192
    return out


if __name__ == "__main__":
    for row in extract():
        print(json.dumps(row, ensure_ascii=False))
