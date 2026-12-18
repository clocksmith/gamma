"""Reconstruct all visible turns and active revisions and independently check the selected effects."""

from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from inputs import BASE, HERE, PRIOR, inputs, prepare, read, records
from stage import stage, PRIOR as REWIND
from common import check, sha, write

sys.path.append(str(REWIND))
from protocol import OPENING, QUESTIONS, append, pack, probe, single

SOURCE = HERE.parent / "readouts/evidence"
EVIDENCE = HERE / "evidence"


def digest(buf):
    return sha256(buf).hexdigest()


def vote(state):
    return "Yes" if state["gap"] > 0 else "No"


def pins(root, file):
    for line in file.read_text().splitlines():
        expected, name = line.split("  ", 1)
        check(sha(root / name) == expected, name)


def original():
    chosen, policy, _, _ = inputs()
    plain = {r["id"]: r for r in records(PRIOR)}
    probes = {
        r["id"]: r
        for r in records(BASE / "out/probes.jsonl")
        if r["lessons"] == [policy[r["id"][:3]]["AB"]]
    }
    return {
        (r["id"], present): log[r["id"]]
        for r in chosen
        for present, log in [(False, plain), (True, probes)]
    }


def trace(folder, prior):
    live = folder.name == "live"
    work = read(folder / "work.json")
    jobs = read(folder / "jobs.json")
    visible = read(folder / "out/visible.json")
    if not live:
        check(visible == read(folder / "answers.json"), "visible replay")
    revisions = {j: digest(pack(rows)) for j, rows in jobs.items()}
    total = Counter()
    stream = iter(records(folder / "out/events.jsonl"))
    interventions, chats, anchors, plain = [], [], [], []

    def take(kind, text, **keys):
        event = next(stream)
        check(
            event["kind"] == kind and all(event[k] == v for k, v in keys.items()),
            "order",
        )
        s = event["state"]
        check(
            s["text"] == digest(text.encode())
            and event["prompt_bytes"] == len(text.encode()),
            "input",
        )
        check(0 < s["tokens"] <= 1024 and event["forward_ns"] > 0, "model call")
        total.update(
            {
                "calls": 1,
                "tokens": s["tokens"],
                "forward_ns": event["forward_ns"],
                kind + "_ns": event["forward_ns"],
                "render_ns": event.get("render_ns", 0),
                "encode_ns": event["encode_ns"],
                "hash_ns": event["hash_ns"],
            }
        )
        return s

    def skill(kind, k):
        row = work[k]
        rid = row["id"]
        lessons = [] if kind == "reduced" else jobs[rid[:3]]
        state = take(
            kind, single(row, lessons), id=rid, lessons=[r["id"] for r in lessons]
        )
        ref = prior[rid, bool(lessons)]
        check(
            state["gap"] == ref["gap"]
            and state["tokens"] == ref["tokens"]
            and state["text"] == ref["prompt_sha"],
            "original measurement",
        )
        if not lessons:
            plain.append(state)
        return state

    def turn(i, text):
        chats.append(take("chat", text, index=i))
        if i in (0, 10):
            for q in range(4):
                anchors.append(take("probe", probe(text, q), index=i, question=q))

    history = OPENING
    turn(0, history)
    check(len(visible) == 10, "ten turns")
    for t, pair in enumerate(visible):
        i = t * 2
        if live:
            full = [skill("full", k) for k in (i, i + 1)]
            check(list(map(vote, full)) == pair, "visible answer")
        for k in (i, i + 1):
            empty = skill("reduced", k)
            if not live:
                continue
            first = full[k % 2]
            check(skill("partner", k ^ 1) == full[(k % 2) ^ 1], "partner")
            check(skill("restored", k) == first, "restored")
            r = next(stream)
            rid = work[k]["id"]
            j = rid[:3]
            check(
                r["kind"] == "undo" and r["id"] == rid and r["dropped"] == 0,
                "undo event",
            )
            check(r["before"] == r["during"] == r["after"] == chats[-1], "visible chat")
            check(
                r["active"] == {**revisions, j: digest(pack([]))}
                and r["restored"] == revisions,
                "active files",
            )
            check(
                r["backup_bytes"] == len(pack(jobs[j]))
                and min(r["delete_ns"], r["restore_ns"]) > 0,
                "backup",
            )
            interventions.append(
                dict(
                    id=rid,
                    lesson=jobs[j][0]["id"],
                    full=vote(first),
                    plain=vote(empty),
                    backup=r["backup_bytes"],
                    remove_ns=r["delete_ns"],
                    restore_ns=r["restore_ns"],
                )
            )
        history = append(history, work[i : i + 2], pair)
        turn(t + 1, history)
    check(
        not list(stream)
        and len(plain) == 20
        and total["calls"] == (99 if live else 39),
        "coverage",
    )
    return dict(
        chats=chats,
        probes=anchors,
        empty=plain,
        active=revisions,
        interventions=interventions,
        components=dict(total),
        bytes=sum(len(pack(rows)) for rows in jobs.values()),
        visible_bytes=len(history.encode()),
    )


def bind(folder, run):
    out = folder / "out"
    ledger = read(out / "ledger.json")
    r = read(out / "receipt.json")
    check(
        ledger["worker"] == sha(HERE / "WORKER.sha256")
        and ledger["receipt"] == sha(out / "receipt.json")
        and ledger["inputs"] == sha(folder / "INPUTS.sha256")
        and ledger["verified"] == sha(SOURCE / "teach/verified.json"),
        "worker",
    )
    check(
        r["phase"] == folder.name
        and r["events"] == sha(out / "events.jsonl")
        and r["replies"] == sha(out / "visible.json"),
        "records",
    )
    check(
        ledger["elapsed_ns"]
        == ledger["compile_ns"] + ledger["verify_ns"] + ledger["run_ns"]
        and ledger["run_ns"]
        >= r["elapsed_ns"]
        >= r["result"]["elapsed_ns"]
        >= run["components"]["forward_ns"],
        "timers",
    )
    ref = read(REWIND / "evidence/live/out/receipt.json")
    check(
        all(
            r[k] == ref[k]
            for k in ("python", "torch", "tokenizer", "reader", "expert", "model")
        ),
        "runtime",
    )
    check(r["after"] == r["before"] == ref["before"], "weights")
    result = r["result"]
    check(
        result["removed_all"]
        and result["denied"]
        and result["starting_files"] == run["active"]
        and result["chat"] == run["chats"][-1]
        and result["calls"] == run["components"]["calls"]
        and result["visible_bytes"] == run["visible_bytes"],
        "session",
    )


def rebuild():
    pins(HERE, HERE / "FREEZE.sha256")
    with TemporaryDirectory() as tmp:
        root = Path(tmp)
        for phase in ("live", "cold"):
            prepare(root, phase)
            original = EVIDENCE / phase
            if phase == "live":
                (root / "live/out").mkdir()
                write(
                    root / "live/out/visible.json", read(original / "out/visible.json")
                )
            check(
                sha(root / phase / "INPUTS.sha256") == sha(original / "INPUTS.sha256"),
                "input selection",
            )
            stage(root / ("worker-" + phase), phase)


def summarize():
    rebuild()
    prior = original()
    live, cold = [trace(EVIDENCE / p, prior) for p in ("live", "cold")]
    for name, run in [("live", live), ("cold", cold)]:
        bind(EVIDENCE / name, run)
    check(all(live[k] == cold[k] for k in ("empty", "chats", "probes")), "cold replay")
    grade = [
        sys.executable,
        "-I",
        "-B",
        HERE / "independent.py",
        BASE / "support.json",
        BASE / "requests.json",
        BASE / "policy.json",
        PRIOR,
        BASE / "out/probes.jsonl",
        SOURCE / "test.json",
        EVIDENCE / "live/out/events.jsonl",
        EVIDENCE / "cold/out/events.jsonl",
    ]
    second = json.loads(subprocess.check_output(grade))
    key = read(SOURCE / "test.json")
    changes = live["interventions"]
    ours = dict(
        jobs=len(changes),
        changes_available=36,
        changed=sum(r["plain"] != r["full"] for r in changes),
    )
    for name in ("plain", "full"):
        outcomes = [r[name] == key[r["id"]] for r in changes]
        ours[name + "_correct"] = sum(outcomes)
        ours[name + "_pairs_correct"] = sum(
            a and b for a, b in zip(outcomes[::2], outcomes[1::2], strict=True)
        )
    ours["repairs_on_removal"] = sum(
        r["plain"] == key[r["id"]] != r["full"] for r in changes
    )
    ours["losses_on_removal"] = sum(
        r["full"] == key[r["id"]] != r["plain"] for r in changes
    )
    check(ours == second and ours["changed"] == 17, "independent grade")
    actual = list(map(vote, live["probes"]))
    expected = [q[1] for q in QUESTIONS] * 2
    return dict(
        independent=second,
        interventions=changes,
        live=live["components"],
        cold=cold["components"],
        active_bytes=live["bytes"],
        empty_bytes=cold["bytes"],
        probes=actual,
        expected=expected,
        facts_exact=actual == expected,
        visible_tokens=[s["tokens"] for s in live["chats"]],
    )


if __name__ == "__main__":
    summary = summarize()
    if sys.argv[1:] == ["--save"]:
        write(EVIDENCE / "report.json", summary)
    else:
        check(read(EVIDENCE / "report.json") == summary, "report")
        pins(HERE, HERE / "RESULT.sha256")
    print(summary["independent"], summary["probes"])
