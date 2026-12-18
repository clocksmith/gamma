"""Offline replay of the two orders, the exact bound, consultation and adoption."""

from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from panel import prepare, read, lines
from route_pair import choices, grade, replies, subset
from common import check, sha
from ledger import costs, local_ledger
from timed import ACTIONS, verify

HERE = Path(__file__).resolve().parent


def manifest(file):
    rows = file.read_text().splitlines()
    check(rows and len(rows) == len(set(rows)), "manifest")
    for line in rows:
        digest, name = line.split("  ", 1)
        check(sha(HERE / name) == digest, name)


def replay(stage):
    check(stage in ("local", "peer", "all"), "stage")
    manifest(HERE / "FREEZE.sha256")
    if stage == "all":
        manifest(HERE / "RESULT.sha256")
    subprocess.run([sys.executable, "-B", HERE / "teaching.py"], check=True)
    folder = HERE / "evidence"
    model = subset()
    check(model == read(HERE / "used.json"), "coefficients")
    with TemporaryDirectory() as work:
        temp = Path(work)
        subprocess.run(["bash", HERE / "stage.sh", temp / "worker"], check=True)
        if stage == "all":
            (temp / "author").mkdir()
            source = folder / "author/generate.py"
            check(sha(source) == read(HERE / "CASES.json")["author/generate.py"], "original author")
            shutil.copyfile(source, temp / "author/generate.py")
            subprocess.run(
                [sys.executable, "-I", "-B", "generate.py"],
                cwd=temp / "author",
                check=True,
                stdout=subprocess.DEVNULL,
            )
            (temp / "judge").mkdir()
            shutil.copyfile(temp / "author/inputs.jsonl", temp / "judge/inputs.jsonl")
            for name in ("labels.json", "ambiguous.json"):
                shutil.copyfile(folder / "judge" / name, temp / "judge" / name)
            prepare(temp, temp / "rebuilt")
            check(sha(HERE / "CASES.json") == sha(temp / "rebuilt/CASES.json"), "data regeneration")
            check(sha(folder / "author/labels.json") == sha(temp / "author/labels.json"), "key")
    speed = local_ledger(folder)
    print(
        "read counts",
        speed["full"]["extra_reads"],
        speed["skip"]["extra_reads"],
        "shortcut",
        speed["shortcut"],
    )
    check(choices(folder, model) == read(folder / "choices.json"), "selection")
    verify(folder, "choose")
    if stage != "local":
        check(replies(folder, model) == lines(folder / "decisions.jsonl"), "adoptions")
        verify(folder, "decide")
        check(costs(folder) == read(folder / "costs.json"), "costs")
        verify(folder, "costs")
    if stage == "all":
        result = grade(folder, model)
        check(result == read(folder / "report.json"), "score")
        for action in ACTIONS:
            verify(folder, action)
        print("all scores matched", result["scores"]["FD"], "quality", result["quality"])


if __name__ == "__main__":
    replay(sys.argv[1] if len(sys.argv) > 1 else "all")
