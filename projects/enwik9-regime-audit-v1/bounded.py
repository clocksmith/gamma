"""Single-core workers. Charge process-tree CPU across both stages."""
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import time

from labels import ROOT, digest, require


def files(*names):
    return {n: digest((ROOT/n).read_bytes()) for n in names}


def proc(pid):
    try:
        stat = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
        kids = Path(f"/proc/{pid}/task/{pid}/children").read_text().split()
        rss = int(stat[21]) * os.sysconf("SC_PAGE_SIZE")
        cpu = sum(map(int, stat[11:15])) / os.sysconf("SC_CLK_TCK")
        for child in kids:
            a, b = proc(int(child))
            rss += a
            cpu += b
        return rss, cpu
    except (FileNotFoundError, ProcessLookupError):
        return 0, 0


def now():
    t = os.times()
    return t.user+t.system+t.children_user+t.children_system


class Budget:
    def __init__(self, dest, previous=0):
        require(len(os.sched_getaffinity(0)) == 1 and os.nice(0) >= 15, "pin + nice")
        for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS"):
            require(os.environ.get(name) == "1", "threads")
        self.base = previous
        self.dest = dest
        self.log = dest / "usage.jsonl"
        require(not self.log.exists(), "fresh output required")

    def spent(self):
        return self.base + now()

    def run(self, tag, args, stdin=None, stdout=None, wall=600, estimate=1):
        require(self.spent()+estimate < 1798, "insufficient CPU budget")
        start = time.monotonic()
        before = now()
        peak = 0
        err = self.dest / (tag + ".log")
        with open(stdin or os.devnull, "rb") as src, open(stdout or os.devnull, "wb") as dst, \
                err.open("xb") as log:
            p = subprocess.Popen(args, stdin=src, stdout=dst, stderr=log, start_new_session=True)
            try:
                while p.poll() is None:
                    rss, cpu = proc(p.pid)
                    peak = max(peak, rss)
                    require(peak <= 2**31, "RSS cap")
                    require(time.monotonic()-start < wall, "wall cap")
                    require(self.spent()+cpu < 1798, "CPU cap")
                    time.sleep(0.05)
            finally:
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                    p.wait()
        rec = dict(tag=tag, wall=time.monotonic()-start, cpu=now()-before,
                   sampledRSS=peak, cumulativeCPU=self.spent(), exit=p.returncode,
                   childPeakToDate=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss*1024)
        with self.log.open("a") as out:
            print(json.dumps(rec), file=out)
        require(p.returncode == 0, tag + ": " + err.read_text()[-500:])
        require(rec["wall"] <= wall and rec["childPeakToDate"] <= 2**31
                and self.spent() < 1800, "resource cap")
        return rec
