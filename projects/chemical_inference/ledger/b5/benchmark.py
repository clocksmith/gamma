#!/usr/bin/env python3
"""Independent Study B5 development benchmark. Freeze, then run the same manifest."""

import argparse
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import resource
import statistics
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
B1 = HERE.parent / "b1"
sys.path.insert(0, str(B1))
import exact_ising

SIZES = (48, 64, 96)
INSTANCES = tuple(range(1, 6))
MAGNITUDES = (0.5, 1.2)
TRIALS = 256
FAMILY_ALPHA = 0.05
MISS_LIMIT = 0.001
SEED_DOMAIN = "gamma/chemical-inference/B5/C/v1"
LATENCY_REPEATS = 3
CAMPAIGN_SECONDS = 460
CALL_SECONDS = 25
G3_OLD_MAX = 10.7
G3_THRESHOLD = 10.0
ENV = {
    **os.environ, "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
    "CUDA_VISIBLE_DEVICES": "", "HIP_VISIBLE_DEVICES": "", "ROCR_VISIBLE_DEVICES": "",
}


@dataclass(frozen=True)
class Instance:
    n: int
    index: int
    fields: tuple
    edges: tuple
    optimum: int
    witnesses: tuple
    legacy_ground_seconds: float

    def payload(self, seeds):
        lines = [f"{self.n} {len(self.edges)}", " ".join(map(str, self.fields))]
        lines.extend(f"{i} {j} {j_ij}" for i, j, j_ij in self.edges)
        lines.extend(map(str, seeds))
        return ("\n".join(lines) + "\n").encode("ascii")

    def score(self, spins):
        return sum(h * s for h, s in zip(self.fields, spins, strict=True)) + sum(
            coupling * spins[i] * spins[j] for i, j, coupling in self.edges
        )


def sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    return sha(path.read_bytes())


def dump(value):
    return json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n"


def milli(value):
    scaled = Decimal(str(value)) * 1000
    if scaled != scaled.to_integral_value():
        raise ValueError(f"coefficient or reference is not in exact milli-units: {value}")
    return int(scaled)


def spins_from_mask(mask, n):
    if not 0 <= mask < 1 << n:
        raise ValueError(f"witness mask outside {n} spins")
    return tuple(1 if mask >> i & 1 else -1 for i in range(n))


def mask_from_spins(spins):
    return sum(1 << i for i, spin in enumerate(spins) if spin == 1)


def references(path):
    found = {}
    for line in path.read_text().splitlines():
        row = json.loads(line)
        n, index = row["n"], row["seed"]
        if (
            row["job"] != "ground" or n not in SIZES or index not in INSTANCES
            or tuple(row["magnitudes"]) != MAGNITUDES
        ):
            continue
        if (n, index) in found:
            raise ValueError(f"duplicate B1 ground record: {(n, index)}")
        edges, fields = exact_ising.instance(n, index, *MAGNITUDES)
        masks = tuple(sorted(map(int, row["ground_states"])))
        optimum = milli(row["log_weight"])
        instance = Instance(
            n, index, tuple(map(milli, fields)),
            tuple((i, j, milli(coupling)) for i, j, coupling in edges),
            optimum, masks, row["ground_seconds"],
        )
        observed = [instance.score(spins_from_mask(mask, n)) for mask in masks]
        if (
            not masks or len(set(masks)) != len(masks) or len(masks) != row["ground_count"]
            or any(score != optimum for score in observed)
            or milli(row["energy"]) != -optimum or milli(row["bound"]) < optimum
        ):
            raise ValueError(f"B1 witness or objective mismatch: {(n, index)}")
        found[n, index] = instance
    return [found[n, index] for n in SIZES for index in INSTANCES]


def seeds_for(instance, purpose, count, repeat=0):
    return [
        int.from_bytes(
            hashlib.sha256(
                f"{SEED_DOMAIN}/{purpose}/{instance.n}/{instance.index}/{repeat}/{trial}".encode("ascii")
            ).digest()[:8], "big",
        )
        for trial in range(count)
    ]


def lower_success(hits, total, alpha):
    """One-sided exact binomial (Clopper-Pearson) lower endpoint."""
    if hits == 0:
        return 0.0
    if hits == total:
        return alpha ** (1 / total)
    lo, hi = 0.0, hits / total
    for _ in range(53):
        p = (lo + hi) / 2
        tail = math.fsum(
            math.comb(total, k) * p**k * (1 - p)**(total - k)
            for k in range(hits, total + 1)
        )
        if tail < alpha:
            lo = p
        else:
            hi = p
    return lo


def restarts(p, miss=MISS_LIMIT):
    if p == 1:
        return 1
    if p == 0:
        return None
    return max(1, math.ceil(math.log(miss) / math.log1p(-p)))


def assignment_lines(stdout, n, count):
    lines = stdout.splitlines()
    if len(lines) != count:
        raise ValueError(f"expected {count} assignment lines, got {len(lines)}")
    for line in lines:
        fields = line.split()
        if len(fields) != n or any(field not in (b"+1", b"1", b"-1") for field in fields):
            raise ValueError("expected one n-spin assignment of +1/-1 per seed")
        yield tuple(map(int, fields))


def cpu_seconds():
    return sum(
        usage.ru_utime + usage.ru_stime
        for usage in (resource.getrusage(resource.RUSAGE_SELF), resource.getrusage(resource.RUSAGE_CHILDREN))
    )


def invoke(command, instance, seeds, deadline):
    cpu_start, started = cpu_seconds(), time.perf_counter()
    payload = instance.payload(seeds)
    available = deadline - time.perf_counter()
    if available <= 0:
        raise TimeoutError("campaign deadline reached")
    process = subprocess.run(
        command, input=payload, capture_output=True, env=ENV, check=True,
        timeout=min(CALL_SECONDS, available),
    )
    observed = []
    best_score, best_spins = -math.inf, ()
    for spins in assignment_lines(process.stdout, instance.n, len(seeds)):
        score = instance.score(spins)
        mask = mask_from_spins(spins)
        if score > instance.optimum or (score == instance.optimum and mask not in instance.witnesses):
            raise ValueError(f"assignment contradicts B1: n={instance.n} seed={instance.index} score={score} mask={mask}")
        observed.append((score, mask))
        if score > best_score:
            best_score, best_spins = score, spins
    answer = " ".join(map(str, best_spins)).encode("ascii") + b"\n"
    wall = time.perf_counter() - started
    cpu = cpu_seconds() - cpu_start
    return observed, {
        "wall_seconds": wall, "cpu_seconds": cpu, "input_bytes": len(payload),
        "solver_output_bytes": len(process.stdout), "answer_bytes": len(answer),
    }


def exact_worker():
    """B1 ground-only path from run_ground, with its existing order, bounds and search."""
    data = iter(map(int, sys.stdin.buffer.read().split()))
    n, m = next(data), next(data)
    fields = [next(data) / 1000 for _ in range(n)]
    edges = [(next(data), next(data), next(data) / 1000) for _ in range(m)]
    next(data)  # One placeholder seed, to match the measured solver interface.
    if next(data, None) is not None:
        raise ValueError("B1 control takes exactly one placeholder seed")
    clock = exact_ising.timer(CALL_SECONDS)
    model = exact_ising.Model(n, edges, fields)
    inbox, sent, constant = model.bounds(exact_ising.Z_BOUND, clock)
    best, states, _, _ = model.search(inbox, sent, constant, -10**9, clock)
    if model.weight(states[0]) != best:
        raise ValueError("B1 internal score mismatch")
    print(*spins_from_mask(model.state(states[0]), n))


def manifest(source, expected_sha, executable, cases):
    if file_sha(source) != expected_sha:
        raise ValueError("solver source SHA-256 disagrees with the independent handoff")
    all_seeds = [seed for case in cases for seed in seeds_for(case, "evaluation", TRIALS)]
    if len(set(all_seeds)) != len(all_seeds) or set(all_seeds) & set(INSTANCES):
        raise ValueError("evaluation seed collision")
    return {
        "scope": "shared-checkout development only",
        "source_sha256": expected_sha, "executable_sha256": file_sha(executable),
        "harness_sha256": file_sha(Path(__file__)), "tests_sha256": file_sha(HERE / "test_benchmark.py"),
        "b1_generator_sha256": file_sha(B1 / "exact_ising.py"),
        "b1_records_sha256": file_sha(B1 / "b1.jsonl"),
        "host": platform.node(), "machine": platform.machine(), "python": platform.python_version(),
        "build": "g++ -std=c++17 -O3", "trials_per_instance": TRIALS, "seed_domain": SEED_DOMAIN,
        "evaluation_seeds_sha256": sha(" ".join(map(str, all_seeds)).encode("ascii")),
        "seed_derivation": "First unsigned 64 bits, big endian, of SHA-256(domain/purpose/n/index/repeat/trial).",
        "family": "15 fixed B1 instances; Bonferroni across all 15 even if the optional sizes time out",
        "family_alpha": FAMILY_ALPHA, "per_instance_alpha": FAMILY_ALPHA / len(cases),
        "miss_target_per_instance": MISS_LIMIT, "additional_miss_target_all_five": MISS_LIMIT / len(INSTANCES),
        "criterion": "Maximum integer score equals verified B1 reference; all ties recognized by score and validated witnesses.",
        "cost": (
            "Wall and parent plus child CPU. Timer covers serialization of ready graph and seeds, spawn/setup, "
            "all input and output, every restart and independent score, and selection/encoding of best spin vector. "
            "Offline known-answer/instance-generation preparation, build and report output are excluded."
        ),
        "latency_repeats": LATENCY_REPEATS,
        "projection": (
            "Measured worst of three fresh batched runs at the confidence-based restart count if <=256. "
            "Also charge the largest observed singleton cost times the restart count as a separate launch-per-restart projection. "
            "No timing experiment substitutes for the 256 evaluation trial outcomes."
        ),
        "budget": {"campaign_wall_seconds": CAMPAIGN_SECONDS, "single_call_wall_seconds": CALL_SECONDS},
        "legacy_g3": {"best_factor": G3_OLD_MAX, "threshold": G3_THRESHOLD, "read_regime": "one read per instance"},
        "references": [
            {
                "n": case.n, "instance": case.index, "payload_sha256": sha(case.payload([])),
                "optimum_milli": case.optimum, "witness_masks": list(map(str, case.witnesses)),
                "legacy_ground_seconds": case.legacy_ground_seconds,
            }
            for case in cases
        ],
    }


def evaluate(executable, case, deadline):
    command = [str(executable)]
    seeds = seeds_for(case, "evaluation", TRIALS)
    observed, evaluation = invoke(command, case, seeds, deadline)
    hits = sum(score == case.optimum for score, _ in observed)
    point = hits / TRIALS
    lower = lower_success(hits, TRIALS, FAMILY_ALPHA / (len(SIZES) * len(INSTANCES)))
    count = restarts(lower)
    count_family = restarts(lower, MISS_LIMIT / len(INSTANCES))
    singleton = []
    replay_indices = (0, TRIALS // 2, TRIALS - 1)
    for index in replay_indices:
        check, cost = invoke(command, case, [seeds[index]], deadline)
        if check != [observed[index]]:
            raise ValueError("solver output depends on batch position or process state")
        singleton.append(cost)
    reordered = [*reversed(replay_indices), replay_indices[1]]
    check, _ = invoke(command, case, [seeds[index] for index in reordered], deadline)
    if check != [observed[index] for index in reordered]:
        raise ValueError("solver output changed after reordering or repeating seeds")
    batched = []
    if count is not None and count <= TRIALS:
        for repeat in range(LATENCY_REPEATS):
            timing_seeds = seeds_for(case, "timing", count, repeat)
            if set(timing_seeds) & set(seeds):
                raise ValueError("timing seeds overlap evaluation")
            trial, cost = invoke(command, case, timing_seeds, deadline)
            batched.append({**cost, "found_ground": any(score == case.optimum for score, _ in trial)})
    out = {
        "evaluation": evaluation, "hits": hits, "point_success": point, "lower_success_simultaneous": lower,
        "gap_histogram_milli": dict(sorted(Counter(case.optimum - score for score, _ in observed).items())),
        "evaluation_spin_masks": [str(mask) for _, mask in observed],
        "point_restarts": restarts(point), "conservative_restarts": count,
        "joint_five_conservative_restarts_per_instance": count_family,
        "seed_reset_challenge": {"singleton_indices": replay_indices, "reordered_and_repeated_indices": reordered},
        "fresh_singleton_repeats": singleton, "confidence_count_batch_repeats": batched,
    }
    for kind in ("wall_seconds", "cpu_seconds"):
        samples = [row[kind] for row in batched]
        single_max = max(row[kind] for row in singleton)
        out[kind] = {
            "evaluation_batch_amortized_per_trial": evaluation[kind] / TRIALS,
            "point_restart_cost_amortized": evaluation[kind] / TRIALS * restarts(point) if hits else None,
            "confidence_batch_at_count_median": statistics.median(samples) if samples else None,
            "confidence_batch_at_count_max": max(samples) if samples else None,
            "confidence_count_fresh_launch_max_estimate": single_max * count if count is not None else None,
        }
    return out


def baseline(case, deadline):
    command = [sys.executable, "-B", str(Path(__file__).resolve()), "_exact"]
    measured = []
    for _ in range(LATENCY_REPEATS):
        result, cost = invoke(command, case, [0], deadline)
        if result[0][0] != case.optimum:
            raise ValueError("same-host exact control failed to reproduce the B1 optimum")
        measured.append(cost)
    return measured


def run(executable, cases, frozen):
    started, cpu_start = time.perf_counter(), cpu_seconds()
    deadline = started + CAMPAIGN_SECONDS
    report = {"freeze": frozen, "freeze_sha256": sha(dump(frozen).encode()), "sizes": {}}
    for n in SIZES:
        rows = []
        report["sizes"][n] = {"rows": rows, "complete": False}
        try:
            for case in (case for case in cases if case.n == n):
                print(f"B5 evaluating n={n} B1 instance={case.index}", file=sys.stderr, flush=True)
                result = evaluate(executable, case, deadline)
                rows.append({"instance": case.index, **result})
            if n == 48:
                for row, case in zip(rows, cases[:len(INSTANCES)], strict=True):
                    row["same_host_b1_ground_only_repeats"] = baseline(case, deadline)
                    wall = row["wall_seconds"]
                    wall["same_host_b1_ground_only_min"] = min(
                        sample["wall_seconds"] for sample in row["same_host_b1_ground_only_repeats"]
                    )
                    batch = wall["confidence_batch_at_count_max"]
                    if batch is not None:
                        wall["speedup_over_same_host_b1_conservative_observed_ratio"] = (
                            wall["same_host_b1_ground_only_min"] / batch
                        )
                        wall["legacy_g3_factor_upper_using_best_old_factor"] = (
                            G3_OLD_MAX * batch / case.legacy_ground_seconds
                        )
            report["sizes"][n]["complete"] = True
        except (TimeoutError, subprocess.TimeoutExpired) as error:
            report["sizes"][n]["incomplete_reason"] = str(error)
            break
    report["campaign_wall_seconds"] = time.perf_counter() - started
    report["campaign_cpu_seconds"] = cpu_seconds() - cpu_start
    return report


def main():
    if sys.argv[1:] == ["_exact"]:
        exact_worker()
        return
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("freeze", "run"))
    parser.add_argument("--solver-source", type=Path, required=True)
    parser.add_argument("--source-sha256", required=True)
    parser.add_argument("--executable", type=Path, required=True)
    parser.add_argument("--frozen", type=Path)
    args = parser.parse_args()
    cases = references(B1 / "b1.jsonl")
    executable = args.executable.resolve(strict=True)
    frozen = manifest(args.solver_source, args.source_sha256, executable, cases)
    if args.mode == "freeze":
        print(dump(frozen), end="")
        return
    if args.frozen is None or args.frozen.read_text() != dump(frozen):
        parser.error("run requires a matching frozen manifest")
    print(dump(run(executable, cases, frozen)), end="")


if __name__ == "__main__":
    main()
