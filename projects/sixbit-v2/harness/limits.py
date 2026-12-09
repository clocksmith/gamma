"""One resource wrapper for every arm: same core pinning, wall limit and memory enforcement.

Every solve and every check runs as
    systemd-run --user --scope -q -p MemoryMax=<M> -p MemorySwapMax=0 \
        timeout -s KILL <T> taskset -c <core> /usr/bin/time -f '%M %e %U %S' <cmd...>
so memory is enforced by a cgroup v2 limit on resident memory (not RLIMIT_AS, which treats
virtual reservations differently across runtimes), the wall limit by SIGKILL, and peak RSS
by GNU time. The arm's own time flags are set to the same limit, so each solver can stop cleanly
and flush its proof before the outer SIGKILL lands.
"""
from __future__ import annotations

import os
import shlex
import subprocess
import time
from pathlib import Path

TIME_FMT = "@@time %M %e %U %S"


def run_limited(cmd, *, core: int, wall_s: float, mem_bytes: int, cwd=None, stdout_path=None, env=None,
                grace_s: float = 5.0):
    """Run cmd under the shared limits. Returns a dict with exit, wall, peak RSS and limit flags."""
    mem = f"{mem_bytes // (1024 * 1024)}M"
    outer = ["systemd-run", "--user", "--scope", "-q", "-p", f"MemoryMax={mem}", "-p", "MemorySwapMax=0",
             "timeout", "-s", "KILL", f"{wall_s + grace_s:.1f}",
             "taskset", "-c", str(core), "/usr/bin/time", "-f", TIME_FMT, *map(str, cmd)]
    t0 = time.perf_counter()
    out = open(stdout_path, "w") if stdout_path else subprocess.PIPE
    try:
        p = subprocess.run(outer, cwd=cwd, stdout=out, stderr=subprocess.PIPE, text=True,
                           env={**os.environ, **(env or {})})
    finally:
        if stdout_path:
            out.close()
    wall = time.perf_counter() - t0
    peak_kb, user_s, sys_s = None, None, None
    err_lines = []
    for line in (p.stderr or "").splitlines():
        if line.startswith("@@time "):
            f = line.split()
            peak_kb, user_s, sys_s = int(f[1]), float(f[3]), float(f[4])
        else:
            err_lines.append(line)
    killed = p.returncode in (137, -9) or p.returncode == 124
    return {
        "cmd": " ".join(shlex.quote(str(c)) for c in cmd),
        "exit": p.returncode,
        "wall_s": round(wall, 3),
        "over_wall": wall > wall_s,
        "killed": killed,
        "peak_rss_bytes": peak_kb * 1024 if peak_kb is not None else None,
        "user_s": user_s,
        "sys_s": sys_s,
        "stdout": None if stdout_path else p.stdout,
        "stderr_tail": err_lines[-5:],
    }
