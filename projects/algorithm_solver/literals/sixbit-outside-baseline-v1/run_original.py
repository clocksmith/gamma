#!/usr/bin/env python3
"""Run the archived Canzar C++ engine through a raw-file W2 adapter."""
import json
from pathlib import Path
import re
import resource
import subprocess
import time

from flow_model import check_witness
from run_scip import digest

MEMORY_BYTES = 4096 * 1024**2


def cap_memory():
    resource.setrlimit(resource.RLIMIT_AS, (MEMORY_BYTES, MEMORY_BYTES))


def solve(binary, programs, trial, seconds):
    started = time.monotonic()
    trial.mkdir(parents=True, exist_ok=False)
    paths = []
    for i, program in enumerate(programs):
        path = trial / f"input-{i}"
        path.write_bytes(program.encode("utf-8"))
        paths.append(path.name)
    prep = time.monotonic() - started
    code, timed_out = None, False
    log = trial / "original.log"
    with log.open("wb") as output:
        try:
            code = subprocess.run([str(binary.resolve()), *paths], cwd=trial, stdout=output,
                                  stderr=subprocess.STDOUT, timeout=max(.001, seconds - prep),
                                  preexec_fn=cap_memory, check=False).returncode
        except subprocess.TimeoutExpired:
            timed_out = True
    wall = time.monotonic() - started
    text = log.read_text(errors="replace")
    scores = re.findall(r"^SCORE (\S+)$", text, re.MULTILINE)
    score = int(scores[-1]) if scores and scores[-1].isdigit() and code == 0 else None
    candidates = re.findall(r"^INCUMBENT_BEGIN (\d+)\n((?:ENTRY [0-9a-f]+\n)*)INCUMBENT_END$", text, re.MULTILINE)
    final = re.search(r"^SCORE (\d+)\n((?:ENTRY [0-9a-f]+\n)*)", text, re.MULTILINE)
    if final:
        candidates.append(final.groups())
    dictionary = None
    for count, rows in sorted(candidates, key=lambda item: int(item[0])):
        try:
            selected = [bytes.fromhex(word).decode() for word in re.findall(r"^ENTRY ([0-9a-f]+)$", rows, re.MULTILINE)]
        except UnicodeDecodeError:
            continue
        if int(count) == len(selected) and check_witness(programs, selected, len(selected)):
            dictionary = selected
            break
    receipt = {"wall_seconds": wall, "preparation_seconds": prep, "exit": code, "timed_out": timed_out,
               "reported_lower_bound": score, "checked_lower_bound": None, "dictionary": dictionary,
               "resource_failure": "memory" if "std::bad_alloc" in text else None,
               "input_sha256": [digest(program.encode()) for program in programs], "log_sha256": digest(log.read_bytes())}
    (trial / "result.json").write_text(json.dumps(receipt, indent=2) + "\n")
    return receipt
