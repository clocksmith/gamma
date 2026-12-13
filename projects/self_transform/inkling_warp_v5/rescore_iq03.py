"""Usage: python3 rescore_iq03.py PATH_TO_inkling_warp_v3"""
import json
import operator
import re
import sys
from pathlib import Path


def read_rows(path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def derive(row):
    content = row["messages"][-1]["content"]
    if row.get("task") in ("tensor-byte-range", "strict-range-string"):
        params = json.loads(content)
        start = params["offset"]
        end = start + params["storedBytes"] - 1
        return json.dumps(f"bytes={start}-{end}")
    question = re.fullmatch(r"What is (\d+) ([+*/-]) (\d+)\?", content)
    if question:
        a, op, b = question.groups()
    else:
        a, b = re.fullmatch(r"Divide (\d+) by (\d+)\.", content).groups()
        op = "/"
    a, b = int(a), int(b)
    if op == "/" and a % b:
        raise ValueError("nonintegral answer")
    return str({"+": operator.add, "-": operator.sub, "*": operator.mul, "/": operator.floordiv}[op](a, b))


def compare(ids, gold, answers):
    correct = {arm: {i for i in ids if vals[i].strip() == gold[i]} for arm, vals in answers.items()}
    base, edit = correct["base"], correct["edit"]
    return {"n": len(ids), "base": len(base), "IQ03": len(edit),
            "fixes": len(edit - base), "losses": len(base - edit),
            "fixed_ids": sorted(edit - base), "lost_ids": sorted(base - edit)}


def score(path):
    prompts = read_rows(path / "prompts.jsonl")
    extra = json.loads((path / "diagnostic.json").read_text(encoding="utf-8"))["leak"]
    gold = {p["id"]: derive(p) for p in prompts + [extra]}
    if len(gold) != len(prompts) + 1:
        raise ValueError("duplicate prompt")
    tasks = ("strict-range-string", "tensor-byte-range")
    answers = {t: {"base": {}, "edit": {}} for t in tasks}
    for r in read_rows(path / "result.jsonl"):
        if r["type"] == "answer":
            arm = answers[r["task"]][r["arm"]]
            if r["id"] in arm:
                raise ValueError("duplicate answer")
            arm[r["id"]] = r["text"]
    report = {}
    retention = {p["id"] for p in prompts if p["task"] == "retention"}
    for t in tasks:
        target = {p["id"] for p in prompts if p["task"] == t}
        if any(set(arm) != target | retention | {extra["id"]} for arm in answers[t].values()):
            raise ValueError("answer coverage mismatch")
        report[t] = {"target": compare(target, gold, answers[t]),
                     "arithmetic": compare(retention, gold, answers[t]),
                     "extra_arithmetic": compare({extra["id"]}, gold, answers[t])}
    return report


if __name__ == "__main__":
    print(json.dumps(score(Path(sys.argv[1])), indent=2))
