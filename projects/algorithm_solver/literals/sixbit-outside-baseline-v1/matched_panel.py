#!/usr/bin/env python3
"""Run both engines per corpus in alternating order on the frozen W2 panel."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import time

from flow_model import check_witness
from run_original import solve as solve_original
from run_scip import a08, solve as solve_scip

PANEL = Path(__file__).resolve().parent.parent / "capacity-hybrid-certificate-v1"
ARM = "r3_baseline_plus_gated_tree"
THREAD_LIMITS = dict.fromkeys(("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS",
                              "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS"), "1")


def load(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_rank(programs):
    sys.path.insert(0, str(PANEL))
    import verify_independent as verifier
    letters = {ch: i for i, ch in enumerate(sorted(set("".join(programs))))}
    blocks = verifier.compute_forced_blocks_w2(programs)
    ranks = []
    for modulus, base in ((1_000_000_007, 2), (998_244_353, 3)):
        rows = []
        for block in blocks:
            row = [0] * len(letters)
            coefficient = 1
            for ch in block:
                row[letters[ch]] = (row[letters[ch]] + coefficient) % modulus
                coefficient = coefficient * base % modulus
            rows.append(row)
        ranks.append(len(verifier.rref_rows(rows, modulus)))
    return max(ranks)


def own(case, programs, out, seconds):
    out.mkdir()
    job = {"corpus_id": case, "programs": programs, "arm": ARM, "wall_limit_s": max(.01, seconds - .35),
           "mem_mib": 4096, "rule_path": str(PANEL / "frozen_gating_rule.json")}
    checkpoint = out / "checkpoint.json"
    timed_out = False
    started = time.monotonic()
    try:
        child = subprocess.run([sys.executable, "-B", str(Path(__file__).with_name("bits_worker.py")), "--worker"],
                               input=json.dumps(job), text=True, capture_output=True, timeout=seconds,
                               env=os.environ | THREAD_LIMITS | {"W2_CHECKPOINT": str(checkpoint.resolve())}, check=False)
        wall = time.monotonic() - started
        (out / "worker.log").write_text(child.stderr)
        exit_code = child.returncode
        result = json.loads(child.stdout) if exit_code == 0 and child.stdout else {}
    except subprocess.TimeoutExpired as error:
        wall = time.monotonic() - started
        (out / "worker.log").write_bytes((error.stdout or b"") + (error.stderr or b""))
        timed_out, exit_code, result = True, None, {}
    if not result and checkpoint.is_file():
        result = load(checkpoint)
        result["checkpoint_retained"] = True
    result.update(end_to_end_seconds=wall, timed_out=timed_out, exit=exit_code)
    if not result.get("certified_interval"):
        (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
        return result
    if checkpoint.is_file():
        result["cpu_affinity"] = load(checkpoint)["cpu_affinity"]
    start_check = time.monotonic()
    sys.path.insert(0, str(PANEL))
    import verify_independent as verifier
    dictionary = result.get("dictionary")
    result["checked_dictionary"] = bool(dictionary) and check_witness(programs, dictionary, len(dictionary))
    certificate = result.get("certificate")
    result["checked_lower_bound"] = independent_rank(programs)
    if certificate:
        try:
            verdict = verifier.verify_certificate(programs, certificate, enforce_caps=True)
            result["checked_lower_bound"] = max(result["checked_lower_bound"], int(verdict["certified_lower_bound"]))
        except ValueError as error:
            result["checker_issue"] = str(error)
    result["verification_seconds"] = time.monotonic() - start_check
    (out / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    outside = parser.add_mutually_exclusive_group(required=True)
    outside.add_argument("--original", type=Path)
    outside.add_argument("--scip", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--seconds", type=float, default=60)
    workload = parser.add_mutually_exclusive_group()
    workload.add_argument("--a08", action="store_true")
    workload.add_argument("--fresh", type=Path)
    parser.add_argument("--only")
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--shard", type=int, default=0)
    options = parser.parse_args()
    options.out.mkdir()
    files = [PANEL / "instances-hard.json", PANEL / "instances-ordinary.json"]
    decision_index = PANEL / "evidence-release-v1/per-budget-evidence-index.json"
    decisions = load(decision_index)["per_budget_index"][ARM]
    corpora = {case: entry["programs"] for path in files
               for case, entry in load(path)["corpora"].items()}
    assert len(decisions) == 225 and len(corpora) == 73
    if options.fresh:
        panel = load(options.fresh)
        corpora = {case: entry["programs"] for case, entry in panel["corpora"].items()}
        decisions = panel["decisions"]
        files = [options.fresh]
    if options.a08:
        corpora = {"A08": a08(PANEL.parent)}
        decisions = [{"corpus_id": "A08", "budget_k": k, "decision_id": f"A08@{k}"} for k in (70, 71, 72)]
    if options.only:
        corpora = {options.only: corpora[options.only]}
        decisions = [row for row in decisions if row["corpus_id"] == options.only]
    if not 0 <= options.shard < options.shards:
        parser.error("--shard must be in [0, --shards)")
    ordered = {case: i for i, case in enumerate(corpora)}
    corpora = {case: programs for case, programs in corpora.items() if ordered[case] % options.shards == options.shard}
    decisions = [row for row in decisions if row["corpus_id"] in corpora]
    if not hasattr(os, "sched_getaffinity") or len(os.sched_getaffinity(0)) != 1:
        parser.error("pin both contenders to one logical CPU with taskset")
    config = {"mode": "original" if options.original else "scip-exact", "arm": ARM,
              "hardware": platform.uname()._asdict(), "python": sys.version,
              "cpu_affinity": sorted(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else None,
              "shard": options.shard, "shards": options.shards, "seconds": options.seconds, "memory_mib": 4096, "corpora": len(corpora),
              "decisions": decisions, "inputs": {p.name: sha(p) for p in [*files, decision_index]},
              "binary_sha256": sha(options.original or options.scip)}
    (options.out / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    with (options.out / "runs.jsonl").open("w") as rows:
        for case, programs in corpora.items():
            directory = options.out / case
            directory.mkdir()
            run = {"bits": lambda: own(case, programs, directory / "bits", options.seconds),
                   "outside": lambda: (solve_original if options.original else solve_scip)(
                       options.original or options.scip, programs, directory / "outside", options.seconds)}
            rank = ordered[case]
            bits_first = ((rank % options.shards) + (rank // options.shards)) % 2 == 0
            order = ["bits", "outside"] if bits_first else ["outside", "bits"]
            results = {engine: run[engine]() for engine in order}
            # The pinned inputs and generator reproduce the large matrix byte for byte.
            if options.scip:
                (directory / "outside/model.mps").unlink()
            record = {"case": case, "order": order, **results}
            rows.write(json.dumps(record) + "\n")
            rows.flush()
            print(case, {engine: {k: results[engine].get(k) for k in
                                  ("wall_seconds", "timed_out", "exit", "checked_lower_bound",
                                   "reported_lower_bound", "dictionary_checked", "checked_dictionary")}
                         for engine in order}, flush=True)


if __name__ == "__main__":
    main()
