"""Serial Linux worker admission and accounting. Includes compiler children."""

import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

from grid import ROOT, require

CAP = 5400
RSS = 2**31


def usage(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        kids = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
        rss = int(stat[21]) * os.sysconf("SC_PAGE_SIZE")
        cpu = sum(map(int, stat[11:15])) / os.sysconf("SC_CLK_TCK")
        for child in kids:
            r, c = usage(int(child))
            rss += r
            cpu += c
        return rss, cpu
    except (FileNotFoundError, ProcessLookupError):
        return 0, 0


def now():
    t = os.times()
    return t.user + t.system + t.children_user + t.children_system


def limit():
    resource.setrlimit(resource.RLIMIT_AS, (RSS, RSS))


class Budget:
    def __init__(self, dest, prior):
        require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "pin + nice")
        require(
            all(
                os.environ.get(k) == "1"
                for k in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")
            ),
            "threads",
        )
        require(prior >= 0, "prior CPU")
        self.dest, self.prior = dest, prior
        self.log = dest / "usage.jsonl"
        require(not self.log.exists(), "fresh budget")

    def spent(self):
        return self.prior + now()

    def run(self, tag, args, src=None, dst=None, estimate=1):
        require(self.spent() + estimate < CAP - 5, "INCOMPLETE: CPU admission")
        start = time.monotonic()
        peak = 0
        err = self.dest / (tag + ".log")
        with (
            open(src or os.devnull, "rb") as inp,
            open(dst or os.devnull, "wb") as out,
            err.open("xb") as fp,
        ):
            p = subprocess.Popen(
                args, stdin=inp, stdout=out, stderr=fp, start_new_session=True, preexec_fn=limit
            )
            try:
                while True:
                    pid, status, ru = os.wait4(p.pid, os.WNOHANG)
                    if pid:
                        p.returncode = os.waitstatus_to_exitcode(status)
                        break
                    rss, cpu = usage(p.pid)
                    peak = max(peak, rss)
                    require(
                        peak <= RSS and time.monotonic() - start < 600 and self.spent() + cpu < CAP - 5,
                        "INCOMPLETE: worker limits " + tag,
                    )
                    time.sleep(0.04)
            finally:
                if p.returncode is None:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
        rec = dict(
            tag=tag,
            wall=time.monotonic() - start,
            cpu=ru.ru_utime + ru.ru_stime,
            peakRSS=max(peak, ru.ru_maxrss * 1024),
            cumulativeCPU=self.spent(),
            exit=p.returncode,
        )
        with self.log.open("a") as fp:
            print(json.dumps(rec), file=fp)
        require(p.returncode == 0, tag + " " + err.read_text()[-600:])
        require(rec["wall"] <= 600 and rec["peakRSS"] <= RSS and self.spent() < CAP, "INCOMPLETE: cap")
        return rec


def compile_all(budget):
    for key in ("tc", "x", "learn", "cluster"):
        c = key in ("tc", "x")
        budget.run(
            "build-" + key,
            [
                "gcc" if c else "g++",
                "-std=c11" if c else "-std=c++17",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pedantic",
                "-O3",
                "-ffp-contract=off",
                ROOT / (key + (".c" if c else ".cpp")),
                "-o",
                budget.dest / key,
            ],
            estimate=5,
        )
