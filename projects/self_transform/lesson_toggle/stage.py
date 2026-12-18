"""Create a narrow worker from pinned sources in a fresh directory without modifying the originals."""

from pathlib import Path
from shutil import copyfile
import sys

from inputs import HERE
from common import check, sha

PRIOR = HERE.parent / "lesson_rewind"
CHANGES = {
    "protocol.py": (
        (b"5 <= len(records) <= 6", b"0 <= len(records) <= 1", 1),
        (b"len(before) == 6 and 0 <= index < 5", b"len(before) == 1 and index == 0", 1),
    ),
    "session.py": (
        (b"6 if live else 5", b"1 if live else 0", 1),
        (b"position % 5", b"0", 2),
    ),
    "worker.sh": ((b"run_name=lesson_rewind_", b"run_name=lesson_toggle_", 1),),
}


def variant(name):
    data = (PRIOR / name).read_bytes()
    for old, new, n in CHANGES[name]:
        check(data.count(old) == n, "worker source changed")
        data = data.replace(old, new)
    return data


def sources(dest):
    for f in (
        PRIOR / "run.py",
        HERE.parent / "readouts/common.py",
        HERE.parent / "inkling_cpu_v1/cpu.py",
        HERE.parent / "inkling_cpu_v1/check.mjs",
        HERE.parent / "inkling_warp_v9/fast.c",
    ):
        copyfile(f, dest / f.name)
    for name in CHANGES:
        with (dest / name).open("xb") as f:
            f.write(variant(name))


def stage(dest, phase):
    check(phase in ("live", "cold"), "phase")
    dest.mkdir(mode=0o700)
    sources(dest)
    copyfile(HERE / "WORKER.sha256", dest / "WORKER.sha256")
    (dest / phase).mkdir(mode=0o700)
    for name in ["INPUTS.sha256", "jobs.json", "work.json"] + (
        ["answers.json"] if phase == "cold" else []
    ):
        copyfile(HERE / "evidence" / phase / name, dest / phase / name)
    for name in ("WORKER.sha256", phase + "/INPUTS.sha256"):
        for row in (dest / name).read_text().splitlines():
            digest, file = row.split("  ", 1)
            check(sha(dest / file) == digest, "worker pin " + file)


if __name__ == "__main__":
    stage(Path(sys.argv[1]), sys.argv[2])
