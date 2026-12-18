"""Select the earliest preexisting vote change per job. Only the demonstration text needs feedback."""

from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
BASE = HERE.parent / "lesson_choice/evidence/evaluation"
PRIOR = HERE.parent / "readouts/evidence/test/local/local.jsonl"
sys.path.append(str(HERE.parent / "readouts"))
from common import check, sha, write


def read(path):
    return json.loads(path.read_bytes())


def records(path):
    return list(map(json.loads, path.read_text().splitlines()))


def choose(questions, policy, plain, probes):
    grouped = {}
    for r in questions:
        grouped.setdefault(r["id"][:3], []).append(r)
    check(set(grouped) == set(policy) and len(grouped) == 20, "jobs")
    chosen = []
    changes = 0
    for j, rows in grouped.items():
        check(
            len(rows) == 6 and len({r["id"] for r in rows}) == 6, "six later requests"
        )
        lesson = policy[j]["AB"]
        flip = [
            r for r in rows if (plain[r["id"]] > 0) != (probes[r["id"], (lesson,)] > 0)
        ]
        changes += len(flip)
        chosen.append((flip or rows)[0])
    return chosen, changes


def inputs():
    questions = read(BASE / "requests.json")
    policy = read(BASE / "policy.json")
    plain = {r["id"]: r["gap"] for r in records(PRIOR)}
    probes = {
        (r["id"], tuple(r["lessons"])): r["gap"]
        for r in records(BASE / "out/probes.jsonl")
    }
    chosen, changes = choose(questions, policy, plain, probes)
    check(changes == 36, "known development cases")
    check(all(set(r) == {"id", "item", "question"} for r in chosen), "prompt fields")
    return chosen, policy, plain, probes


def prepare(root, phase):
    check(phase in ("live", "cold"), "phase")
    rows, policy, _, _ = inputs()
    work = root / phase
    work.mkdir(mode=0o700)
    jobs = {j: [] for j in policy}
    if phase == "live":
        for j, lessons in read(BASE / "support.json").items():
            (one,) = [r for r in lessons if r["id"] == policy[j]["AB"]]
            jobs[j] = [{k: one[k] for k in ("id", "item", "label")}]
    else:
        visible = read(root / "live/out/visible.json")
        check(
            len(visible) == 10
            and all(len(r) == 2 and set(r) <= {"Yes", "No"} for r in visible),
            "answers",
        )
        write(work / "answers.json", visible)
    write(work / "jobs.json", jobs)
    write(work / "work.json", rows)
    manifest = "".join(
        sha(p) + "  " + str(p.relative_to(root)) + "\n"
        for p in sorted(work.glob("*.json"))
    )
    with (work / "INPUTS.sha256").open("x") as f:
        f.write(manifest)
    print(phase, len(rows), sha256(manifest.encode()).hexdigest())


if __name__ == "__main__":
    prepare(Path(sys.argv[1]), sys.argv[2])
