"""Generate a fixed paired order. No alternative, inference or grade is involved."""

from hashlib import sha256
import json
from pathlib import Path
import re
import sys

sys.path.append(str(Path(__file__).resolve().parents[1] / "readouts"))
from common import check, compact, sha, write

JOBS = [f"p{j:02d}" for j in range(1, 21)]


def read(path):
    return json.loads(Path(path).read_bytes())


def lines(path):
    return list(map(json.loads, Path(path).read_text().splitlines()))


def digest(s):
    return sha256(("coda-skip-1/" + s).encode()).digest()


def order():
    ids = {j: sorted([f"{j}-{i:02d}" for i in range(1, 13)], key=digest) for j in JOBS}
    for i in range(12):
        jobs = sorted(JOBS, key=lambda j: digest(str(i) + "/" + j))
        for sign in "+-" if i % 2 == 0 else "-+":
            yield [ids[j][i] + sign for j in jobs]


def check_row(t):
    check(isinstance(t, str) and re.fullmatch("[ -~]+", t) and "|" not in t, "input characters")


def check_rows(rows):
    check([r["id"] for r in rows] == [rid for batch in order() for rid in batch], "order")
    for r in rows:
        check(set(r) == {"id", "question", "item"}, "unknown input")
        for k in ("question", "item"):
            check_row(r[k])
    return rows


def construct(rows):
    check([r["id"] for r in rows] == [f"{j}-{i:02d}" for j in JOBS for i in range(1, 13)], "cases")
    by_id = {r["id"]: r for r in rows}
    for r in rows:
        check(set(r) == {"id", "item", "rule"}, "unexpected field")
        check_row(r["item"])
        check_row(r["rule"])
        check(90 <= len(r["item"] + r["rule"]) <= 155, "length")
    for j in JOBS:
        group = [r for r in rows if r["id"].startswith(j)]
        check(len({r["item"] for r in group}) == 12 and len({r["rule"] for r in group}) == 1, "job")
    check(len({r["rule"] for r in rows}) == 20, "jobs")
    panel = []
    for batch in order():
        for rid in batch:
            case = by_id[rid[:-1]]
            prefix = "Is this item eligible? " if rid[-1] == "+" else "Is this item ineligible? "
            panel.append(dict(id=rid, question=prefix + case["rule"], item=case["item"]))
    return check_rows(panel)


def prepare(source, dest):
    rows = lines(source / "author/inputs.jsonl")
    panel = construct(rows)
    labels = read(source / "author/labels.json")
    judge = read(source / "judge/labels.json")
    check(set(labels) == {r["id"] for r in rows} and set(labels.values()) == {"Yes", "No"}, "key")
    for j in JOBS:
        check(4 <= sum(v == "Yes" for k, v in labels.items() if k.startswith(j)) <= 8, "balance")
    check(sha(source / "author/inputs.jsonl") == sha(source / "judge/inputs.jsonl"), "judged version")
    conflicts = [rid for rid in labels if judge.get(rid) != labels[rid]]
    ambiguous = read(source / "judge/ambiguous.json")
    check(labels == judge and not ambiguous, f"resolve IDs {conflicts}, ambiguous IDs {ambiguous}")
    pins = {
        name: sha(source / name)
        for name in (
            "author/inputs.jsonl",
            "author/labels.json",
            "judge/inputs.jsonl",
            "judge/labels.json",
            "judge/ambiguous.json",
            "author/generate.py",
        )
    }
    dest.mkdir()
    with (dest / "requests.jsonl").open("x") as f:
        f.writelines(map(compact, panel))
    pins["requests.jsonl"] = sha(dest / "requests.jsonl")
    write(dest / "CASES.json", pins)
    print(len(panel), pins["requests.jsonl"])


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), Path(sys.argv[2]))
