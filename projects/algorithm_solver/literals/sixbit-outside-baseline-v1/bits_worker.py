#!/usr/bin/env python3
"""Run the frozen BITS worker with inherited affinity and retained interim evidence."""
import hashlib
from pathlib import Path
import sys

BASE = Path(__file__).resolve().parent.parent / "capacity-hybrid-certificate-v1/run.py"
FROZEN_SHA256 = "0c166d30c536bdcb131f0a46234a3c8f32fe27db392afa63974d492ed4b3b1b9"
SNAPSHOT = '''    def emit_checkpoint():
        result = {"certificate": best_cert, "dictionary": best_dict, "rank": r,
                  "certified_interval": [cert_lb, cert_ub],
                  "solver_reported_interval": [solver_lb, cert_ub],
                  "certified_lb_source": cert_lb_source,
                  "cpu_affinity": sorted(os.sched_getaffinity(0)),
                  "solver_elapsed_seconds": time.perf_counter() - t_wall0}
        destination = Path(os.environ["W2_CHECKPOINT"])
        temporary = destination.with_suffix(".tmp")
        temporary.write_text(json.dumps(result) + "\\n")
        temporary.replace(destination)
    emit_checkpoint()

'''


def patch(source, old, new):
    if source.count(old) != 1:
        raise ValueError(f"Frozen BITS patch anchor moved: {old!r}")
    return source.replace(old, new)


if __name__ == "__main__":
    raw = BASE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != FROZEN_SHA256:
        raise SystemExit("The BITS worker source differs from the pinned revision")
    source = raw.decode()
    source = patch(source, "os.sched_setaffinity(0, {0})",
                   "os.sched_setaffinity(0, {min(os.sched_getaffinity(0))})")
    source = patch(source, "    diag_seconds = 0.0\n", SNAPSHOT + "    diag_seconds = 0.0\n")
    source = patch(source, "            solver_lb_source = source\n\n    def adopt_solver_lb",
                   "            solver_lb_source = source\n        emit_checkpoint()\n\n    def adopt_solver_lb")
    source = patch(source, "            solver_lb_source = source\n\n    def adopt_dict",
                   "            solver_lb_source = source\n            emit_checkpoint()\n\n    def adopt_dict")
    source = patch(source, "                    cert_ub = len(pruned)\n",
                   "                    cert_ub = len(pruned)\n                    emit_checkpoint()\n")
    sys.argv[0] = str(BASE)
    exec(compile(source, str(BASE), "exec"), {"__file__": str(BASE), "__name__": "__main__"})
