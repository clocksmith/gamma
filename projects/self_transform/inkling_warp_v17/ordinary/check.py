"""Audit the frozen classifier against owner feedback. No external inputs."""
import json
import sys
import hashlib
from pathlib import Path

sys.dont_write_bytecode = True
import ordinary

data = json.loads(Path("feedback.json").read_bytes())["items"]
assert {row["job"] for row in data} == set(ordinary.FAMILIES)
assert len(ordinary.FAMILIES) == 20
summary = {}
for job in sorted({row["job"] for row in data}):
    scores = dict(n=0, a=0, b=0, pair=0)
    for row in (r for r in data if r["job"] == job):
        txt, label = row["text"], row["after"]
        answer = ordinary.predict(job, txt)
        assert answer in ("00", "01", "10", "11")
        assert ordinary.predict(job, txt) == answer
        scores["n"] += 1
        scores["a"] += answer[0] == label[0]
        scores["b"] += answer[1] == label[1]
        scores["pair"] += answer == label
        if answer != label:
            print(job, label, "got", answer, txt, file=sys.stderr)
    assert scores["n"] == 16
    summary[job] = scores
totals = {k: sum(v[k] for v in summary.values()) for k in ("n", "a", "b", "pair")}
print(json.dumps(dict(source_sha256=hashlib.sha256(Path("ordinary.py").read_bytes()).hexdigest(),
                      teaching_set=totals, families=summary, deterministic=True), indent=2))
