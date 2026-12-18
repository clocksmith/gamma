"""Inspect the shortcut and both versions of a request using public, independently graded evidence."""

from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from panel import lines, read
from common import check, compact, sha
from route_pair import batches, grade, subset
from ledger import costs


def data(folder):
    model = subset()
    verified = grade(folder, model)
    check(verified == read(folder / "report.json"), "scores")
    times = costs(folder)
    check(times == read(folder / "costs.json"), "measurements")
    questions = {r["id"]: r for r in lines(folder / "requests.jsonl")}
    decisions = {r["id"]: r for r in lines(folder / "decisions.jsonl")}
    labels = read(folder / "author/labels.json")
    records = []
    for i, (full, skip) in enumerate(batches(folder, model)):
        a, b = full["ranking"], skip["ranking"]
        limit = a["scores"][a["ids"][-1]]
        rows = []
        names = sorted(b["upper"], key=lambda k: (-b["upper"][k], k))
        check(b["order"] == names[: len(b["order"])], "read order")
        for rid in names:
            action = decisions[rid]
            question = questions[rid]
            truth = int((labels[rid[:-1]] == "Yes") == rid.endswith("+"))
            final = action["peer"] if action["accept"].get("FD") else action["local"]
            status = (
                "Called" if action["selected"]["FD"] else "Read" if rid in b["scores"] else "Skipped"
            )
            if status == "Skipped":
                check(a["scores"][rid] <= b["upper"][rid] < limit, "unsafe skip")
            rows.append(
                dict(
                    id=rid[:-1],
                    upper=b["upper"][rid],
                    exact=a["scores"][rid],
                    status=status,
                    truth=truth,
                    final=final,
                    local=action["local"],
                    peer=action["peer"],
                    accept=action["accept"].get("FD"),
                    question=question["question"],
                    item=question["item"],
                )
            )
        records.append(
            dict(
                round=i // 2 + 1,
                positive=names[0][-1] == "+",
                cut=limit,
                rows=rows,
                full=full["batch_ns"] / 1e9,
                shortcut=skip["batch_ns"] / 1e9,
            )
        )
    return records


def build(record, dest):
    shell = (HERE.parents[1] / "readouts/view/offline.template").read_text()
    shell = shell.replace("Second opinions", "Coda selection").replace(
        "Intervention study", "Coda replay"
    )
    skin = (HERE / "panel.css").read_text()
    css = "</style>"
    check(shell.count(css) == 1 and shell.count("___PANEL___") == 1, "template")
    script = (HERE / "replay.js").read_text()
    check("</script" not in script, "script")
    panel = (HERE / "panel.template").read_text()
    rendered = panel.replace("___CODE___", script).replace(
        "___RECORDS___", compact(record).replace("<", "\\u003c")
    )
    with dest.open("x", encoding="utf-8") as f:
        f.write(shell.replace(css, skin + css).replace("___PANEL___", rendered))
    print(dest.name, dest.stat().st_size, sha(dest))


if __name__ == "__main__":
    build(data(HERE.parent / "evidence"), Path(sys.argv[1]))
