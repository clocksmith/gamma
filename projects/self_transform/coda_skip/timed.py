"""Record scoring host costs, including each new process and its I/O."""

from pathlib import Path
import platform
import resource
import subprocess
import sys
from time import monotonic_ns

from panel import read
from common import check, write, sha

HERE = Path(__file__).resolve().parent
ACTIONS = {
    "choose": ("route_pair.py", "choose", "choices.json"),
    "decide": ("route_pair.py", "decide", "decisions.jsonl"),
    "grade": ("route_pair.py", "grade", "report.json"),
    "costs": ("ledger.py", "--save", "costs.json"),
}


def verify(folder, stage):
    record = read(folder / (stage + "-time.json"))
    check(
        record["product"] == ACTIONS[stage][2]
        and record["digest"] == sha(folder / record["product"])
        and record["wall_ns"] > 0
        and record["peak_bytes"] > 0,
        "timing record",
    )


def run(stage):
    folder = HERE / "evidence"
    module, action, name = ACTIONS[stage]
    record = folder / (stage + "-time.json")
    check(not record.exists() and not (folder / name).exists(), "no overwrite")
    start = monotonic_ns()
    subprocess.run([sys.executable, "-B", HERE / module, action], check=True)
    end = monotonic_ns()
    costs = resource.getrusage(resource.RUSAGE_CHILDREN)
    write(
        record,
        dict(
            product=name,
            digest=sha(folder / name),
            wall_ns=end - start,
            cpu_seconds=costs.ru_utime + costs.ru_stime,
            host=platform.machine(),
            peak_bytes=costs.ru_maxrss * (1 if sys.platform == "darwin" else 1024),
            system=platform.system(),
            python=sys.version.split()[0],
        ),
    )
    verify(folder, stage)
    print(stage, (end - start) / 1e9)


if __name__ == "__main__":
    run(sys.argv[1])
