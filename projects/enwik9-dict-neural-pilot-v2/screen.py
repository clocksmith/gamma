"""Serial S0 workers. The only corpus reader is mapping.inputs."""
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

from ledger import NEURAL, decision
from mapping import FROZEN, HERE, SPEC, digest, inputs, require

WORKERS = ["controls", *NEURAL]
SOURCES = ["freeze.json", "mapping.py", "ledger.py", "controls.py", "predictors.py",
           "learn.cpp", "screen.py", "test_pilot.py"]


def sources():
    return {name: digest((HERE/name).read_bytes()) for name in SOURCES}


def manifest():
    return dict(frozen=FROZEN, sources=sources(), builder=digest((HERE/"learn").read_bytes()),
                python=platform.python_version(), arch=platform.machine(), system=platform.system(),
                device="cpu", affinity=sorted(os.sched_getaffinity(0)), threads=2,
                corpus={s: SPEC["corpus"]["splits"][s] for s in ("train", "tune")},
                compiler=subprocess.check_output(["g++", "--version"], text=True).splitlines()[0])


def worker(kind, dest, corpus):
    start = time.monotonic()
    train, tune = inputs(corpus)
    if kind == "controls":
        import controls
        rows = controls.run(train, tune, HERE/"learn")
    else:
        import predictors
        rows = predictors.run(kind, train, tune, HERE/"learn")
    usage = [resource.getrusage(who) for who in (resource.RUSAGE_SELF, resource.RUSAGE_CHILDREN)]
    result = dict(rows=rows, seconds=time.monotonic()-start,
                  cpuSeconds=sum(u.ru_utime+u.ru_stime for u in usage),
                  peakRssUpperBytes=1024*sum(u.ru_maxrss for u in usage))
    with dest.open("x") as out:
        json.dump(result, out)


def check_run(run):
    require(0 < run["seconds"] <= 600 and 0 < run["peakRssUpperBytes"] <= 2**31,
            "worker cap exceeded")


def bounded(kind, directory, corpus, info):
    dest = directory / (kind + ".json")
    tmp = dest.with_suffix(".partial")
    require(not dest.exists() and not tmp.exists(), "require fresh worker output")
    require(info == manifest(), "input drift")
    env = dict(os.environ, OMP_NUM_THREADS="2", MKL_NUM_THREADS="2", OPENBLAS_NUM_THREADS="1",
               XZ_DEFAULTS="", XZ_OPT="")
    cmd = [sys.executable, __file__, "worker", str(tmp), "--kind", kind, "--corpus", str(corpus)]
    print("start", kind, flush=True)
    start = time.monotonic()
    proc = subprocess.Popen(cmd, env=env, start_new_session=True)
    try:
        while proc.poll() is None:
            require(time.monotonic()-start < 600, "worker wall cap")
            try:
                children = Path(f"/proc/{proc.pid}/task/{proc.pid}/children").read_text().split()
                pages = sum(int(Path(f"/proc/{pid}/statm").read_text().split()[1])
                            for pid in [proc.pid, *children])
                require(pages*os.sysconf("SC_PAGE_SIZE") <= 2**31, "live RSS cap")
            except (FileNotFoundError, ProcessLookupError):
                pass
            time.sleep(0.1)
    finally:
        if proc.poll() is None:
            os.killpg(proc.pid, signal.SIGKILL)
            proc.wait()
    require(proc.returncode == 0, "worker failed: " + kind)
    require(info == manifest(), "source drift")
    run = json.loads(tmp.read_text())
    check_run(run)
    tmp.rename(dest)
    print("finished", kind, run["seconds"], run["peakRssUpperBytes"], flush=True)


def audit(receipt):
    info = receipt["manifest"]
    require(info["frozen"] == FROZEN and info["sources"] == sources(), "contract drift")
    require(info["device"] == "cpu" and len(info["affinity"]) == info["threads"] == 2, "CPU")
    require(info["corpus"] == {k: SPEC["corpus"]["splits"][k] for k in ("train","tune")},
            "split identity")
    require(set(receipt["runs"]) == set(WORKERS), "worker coverage")
    for run in receipt["runs"].values():
        check_run(run)
    require(receipt["decision"] == decision(receipt["rows"]), "selection")
    return receipt["decision"]


def report(directory):
    info = json.loads((directory/"manifest.json").read_text())
    runs, rows = {}, []
    for k in WORKERS:
        run = json.loads((directory/(k+".json")).read_text())
        group = run.pop("rows")
        if k in NEURAL:
            require(len(group) == 1 and group[0]["config"] == [k], "neural worker")
        rows.extend(group)
        runs[k] = run
    receipt = dict(manifest=info, runs=runs, rows=rows, decision=decision(rows),
                   notes=["S0 estimates neural streams from masked float losses.",
                          "The 2% PTQ cushion and decoder source comparison are unverified.",
                          "C2 history uses a dictionary fitted on the same train halves."])
    audit(receipt)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify","run","report","audit","worker"))
    parser.add_argument("path", type=Path, nargs="?")
    parser.add_argument("--corpus", type=Path, default=HERE/SPEC["corpus"]["path"])
    parser.add_argument("--kind", choices=WORKERS, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.action == "verify":
        print("verified bytes", *map(len, inputs(args.corpus)))
        return
    if args.action == "audit":
        print(json.dumps(audit(json.loads(args.path.read_text())), indent=2))
        return
    if args.path is None:
        parser.error("output directory required")
    if args.action == "report":
        print(json.dumps(report(args.path), sort_keys=True, indent=2))
        return
    require(len(os.sched_getaffinity(0)) == 2, "pin two CPUs with taskset")
    if args.action == "worker":
        require(args.kind in WORKERS, "worker kind")
        worker(args.kind, args.path, args.corpus)
        return
    args.path.mkdir()
    info = manifest()
    (args.path/"manifest.json").write_text(json.dumps(info, sort_keys=True))
    for k in WORKERS:
        bounded(k, args.path, args.corpus, info)
    receipt = report(args.path)
    (args.path/"screen.json").write_text(json.dumps(receipt, sort_keys=True, indent=2)+"\n")
    print(json.dumps(receipt["decision"], indent=2))


if __name__ == "__main__":
    try:
        main()
    except Exception:
        print("INCOMPLETE", file=sys.stderr)
        raise
