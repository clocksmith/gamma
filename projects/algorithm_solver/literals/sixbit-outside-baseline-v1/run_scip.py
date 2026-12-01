#!/usr/bin/env python3
"""Run SCIP exact mode with a per-process end-to-end wall cap."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import time

from flow_model import check_witness, export_mps


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def solve(binary, programs, trial, seconds, budget=None, memory_mib=4096):
    trial.mkdir(parents=True, exist_ok=False)
    lp = trial / "model.mps"
    started = time.monotonic()
    words, edges = export_mps(programs, lp, budget)
    construction = time.monotonic() - started
    log = trial / "scip.log"
    commands = ["set exact enable TRUE", "set parallel maxnthreads 1",
                f"set limits memory {memory_mib}", f"set limits time {max(.001, seconds - construction - .4):.3f}",
                "read model.mps", "optimize",
                "write solution output.sol", "quit"]
    args = [str(binary.resolve())]
    for command in commands:
        args.extend(["-c", command])
    timed_out = False
    exit_code = None
    with log.open("wb") as log_file:
        if seconds > construction:
            try:
                exit_code = subprocess.run(args, cwd=trial, stdout=log_file, stderr=subprocess.STDOUT,
                                           timeout=seconds - construction, check=False).returncode
            except subprocess.TimeoutExpired:
                timed_out = True
        else:
            timed_out = True
    wall = time.monotonic() - started
    text = log.read_text(errors="replace")
    status_lines = re.findall(r"^SCIP Status\s*:\s*(.*)$", text, re.MULTILINE)
    status = status_lines[-1] if status_lines else None
    sol = trial / "output.sol"
    selected = []
    if sol.exists():
        for index, value in re.findall(r"^y(\d+)\s+(\S+)", sol.read_text(), re.MULTILINE):
            if float(value) > .5:
                selected.append(words[int(index)])
    checked = bool(selected) and check_witness(programs, selected, len(words) if budget is None else budget)
    receipt = {
        "budget": budget, "seconds_limit": seconds, "memory_mib": memory_mib, "model_seconds": construction, "wall_seconds": wall,
        "timed_out": timed_out or "time limit reached" in (status or ""), "exit": exit_code, "scip_status": status,
        "exact_enabled": "exact/enable = TRUE" in text, "entries": len(words), "arcs": edges,
        "input_sha256": [digest(program.encode("utf-8")) for program in programs],
        "mps_sha256": digest(lp.read_bytes()), "scip_log_sha256": digest(log.read_bytes()),
        "dictionary_checked": checked, "dictionary": selected if checked else None,
        "external_lower_bound_check": None,
    }
    (trial / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt


def a08(literals):
    source = literals / "capacity-deficit-race-v1" / "instances-a.json"
    entries = json.loads(source.read_bytes())
    entries = entries.get("corpora", entries)
    return entries["A08"]["programs"] if isinstance(entries, dict) else next(
        entry["programs"] for entry in entries if (entry.get("corpusId") or entry.get("id")) == "A08"
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scip", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--memory-mib", type=int, default=4096)
    parser.add_argument("--budgets", type=int, nargs="+", default=[70, 71, 72])
    options = parser.parse_args()
    programs = a08(Path(__file__).resolve().parent.parent)
    for budget in options.budgets:
        r = solve(options.scip, programs, options.out / str(budget), options.seconds, budget, options.memory_mib)
        print(json.dumps({k: v for k, v in r.items() if k != "dictionary"}), flush=True)
