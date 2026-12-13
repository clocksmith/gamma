"""Audit the supplementary single-token generation comparison."""
import hashlib
import json
import sys
from pathlib import Path


def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


for line in Path("cache-run.sha256").read_text().splitlines():
    pin, name = line.split()
    if Path(name).is_file():
        assert digest(name) == pin
    else:
        assert name.startswith(("node_modules/", "server/", "chat-models."))
cases = json.loads(Path("deadline.json").read_text())
forced = {r["id"]: r for r in load("alt2.jsonl") if r.get("arm") == "retrieve" and r["type"] == "obs"}
rows = load(sys.argv[1])
assert rows[0]["source"] == digest("cache-run.mjs") and rows[0]["pin"] == load("e1.jsonl")[0]["pin"]
assert rows[-1]["type"] == "done" and rows[0]["start"] == rows[-1]["end"]
assert rows[-2]["type"] == "restored" and rows[-2]["after"] == rows[4]["before"] == load("e1.jsonl")[4]["before"]
events = [e for e in rows if e["type"] == "generated"]
by_arm = {a: [e for e in events if e["arm"] == a] for a in ("cold", "cached")}
assert len(events) == 32
for arm, seq in by_arm.items():
    assert [r["id"] for r in seq] == list(range(8, 24))
    assert all(r["ms"] > 0 and 0 < r["prefix"] < r["tokens"] < 512 for r in seq)
warm = by_arm["cached"]
cold = by_arm["cold"]
for i, (w, c) in enumerate(zip(warm, cold)):
    assert all(c[k] == w[k] for k in ["id", "tokens", "prefix", "group", "prepMs"])
    assert events[2*i]["arm"] == ("cached" if w["id"] % 2 else "cold")
    assert c["cache"] is None
    expected = w["prefix"] if i and warm[i-1]["group"] == w["group"] else 0
    assert w["cache"]["reusedTokens"] == expected
print(json.dumps(dict(
    raw_differences=[c["id"] for c, w in zip(cold, warm) if c["text"] != w["text"]],
    forced_disagreement=[c["id"] for c in cold if c["text"].strip() != forced[c["id"]]["answer"]],
    hits=sum(bool(r["cache"]["reusedTokens"]) for r in warm),
    allocated_bytes=max(r["cache"]["allocatedBytes"] for r in warm),
    prefix_reuse=[r["cache"]["reusedTokens"] for r in warm],
    shared_prompt_setup_ms=sum(r["prepMs"] for r in warm),
    arms={a: dict(
        correct=sum(r["text"].strip()==cases[r["id"]]["gold"] for r in seq),
        invalid=[r["id"] for r in seq if r["text"].strip() not in ["YES", "NO"]],
        total_ms=sum(r["ms"] for r in seq),
        total_tokens=sum(r["tokens"] for r in seq),
    ) for a, seq in by_arm.items()}
),indent=2))
