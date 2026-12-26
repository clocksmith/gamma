"""Run serial bounded workers and aggregate only a complete, frozen tuning grid."""
import argparse
import json
import os
from pathlib import Path
import platform
import resource
import signal
import subprocess
import sys
import time

from contract import FROZEN, HERE, NEURAL, SPEC, decision, digest, inputs, require


def manifest(kind, exe):
    files = ["contract.py", "screen.py", "learn.cpp", kind + ".py"]
    return dict(frozen=FROZEN, sources={n: digest((HERE / n).read_bytes()) for n in files},
                builder=digest(exe.read_bytes()), python=platform.python_version(),
                arch=platform.machine(), system=platform.system(),
                corpus=SPEC["corpus"]["splits"], device="cpu", threads=2)


def worker(args):
    start = time.monotonic()
    train, tune = inputs(args.corpus)
    if args.kind == "neural":
        import neural
        rows = [neural.run(NEURAL[args.index], train, tune, args.builder)]
    else:
        import classical
        rows = classical.run(train, tune, args.builder)
    rss = sum(resource.getrusage(who).ru_maxrss for who in
              (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN))
    rss *= 1 if sys.platform == "darwin" else 1024
    elapsed = time.monotonic() - start
    require(rss <= SPEC["limits"]["peakRssBytes"] and elapsed <= 600, "resource cap")
    with args.output.open("x") as out:
        json.dump(dict(rows=rows, seconds=elapsed, peakRssUpperBytes=rss), out)


def bounded(args, index):
    # Each worker runs at most one child at a time. Bound the whole pipeline
    # (including PTQ and tuning) by one training window, even for classical.
    dest = args.output / f"{args.kind}-{index}.json"
    tmp = dest.with_suffix(".partial")
    require(not dest.exists() and not tmp.exists(), "use an empty output location")
    info = manifest(args.kind, args.builder)
    print(args.kind, index, flush=True)
    env = dict(os.environ, OMP_NUM_THREADS="2", MKL_NUM_THREADS="2",
               OPENBLAS_NUM_THREADS="1", VECLIB_MAXIMUM_THREADS="2")
    cmd = [sys.executable, __file__, args.kind, str(tmp), "--index", str(index),
           "--corpus", str(args.corpus), "--builder", str(args.builder)]
    start = time.monotonic()
    proc = subprocess.Popen(cmd, env=env, start_new_session=True)
    try:
        while proc.poll() is None:
            require(time.monotonic() - start < 600, "time cap")
            if sys.platform == "linux":
                # Check live RSS for this worker and its external tool, too.
                root = Path(f"/proc/{proc.pid}")
                try:
                    children = (root / f"task/{proc.pid}/children").read_text().split()
                    pages = sum(int(Path(f"/proc/{p}/statm").read_text().split()[1])
                                for p in [proc.pid, *children])
                    require(pages * os.sysconf("SC_PAGE_SIZE") <= 2**31, "RSS cap")
                except (FileNotFoundError, ProcessLookupError):
                    pass
            time.sleep(0.1)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    require(proc.returncode == 0, "worker failed")
    require(info == manifest(args.kind, args.builder), "source drift")
    result = json.loads(tmp.read_text())
    print(dest.name, result["seconds"], result["peakRssUpperBytes"], flush=True)
    dest.write_text(json.dumps(dict(**info, **result), sort_keys=True) + "\n")
    tmp.unlink()


def report(directory):
    rows = []
    runs = []
    for kind, count in (("neural", len(NEURAL)), ("classical", 1)):
        for i in range(count):
            data = json.loads((directory / f"{kind}-{i}.json").read_text())
            group = data.pop("rows")
            require(data == dict(manifest(kind, HERE / "learn"), seconds=data["seconds"],
                                 peakRssUpperBytes=data["peakRssUpperBytes"]), "manifest")
            require(0 < data["seconds"] <= 600 and 0 < data["peakRssUpperBytes"] <= 2**31,
                    "limits")
            if kind == "neural":
                require(len(group) == 1 and tuple(group[0]["config"]) == NEURAL[i]
                        and group[0]["updates"] == 15628, "model run")
            rows.extend(group)
            runs.append(dict(kind=kind, index=i, **data))
    print(json.dumps(dict(runs=runs, rows=rows, decision=decision(rows)), sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kind", choices=("neural", "classical", "report", "verify"))
    parser.add_argument("output", type=Path, nargs="?")
    parser.add_argument("--corpus", type=Path, default=HERE / SPEC["corpus"]["path"])
    parser.add_argument("--builder", type=Path, default=HERE / "learn")
    parser.add_argument("--index", type=int, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.kind == "verify":
        print("train and tune bytes", *map(len, inputs(args.corpus)))
    elif args.kind == "report":
        report(args.output)
    elif args.index is not None:
        worker(args)
    else:
        args.output.mkdir(parents=True, exist_ok=True)
        for index in range(len(NEURAL) if args.kind == "neural" else 1):
            bounded(args, index)
