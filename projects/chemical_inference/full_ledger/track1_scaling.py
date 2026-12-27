"""CPU-only sensitivity audit for the pooled binary Ising ledger."""

import argparse
import json
import math
from dataclasses import asdict, dataclass
from itertools import product
from pathlib import Path

B5_REPORT = Path(__file__).resolve().parents[1] / "ledger/b5/report.json"
SIZES = (48, 64, 80, 96, 128)
READ_CAP = 1_000_000_000
CPU_USD_PER_HOUR = 0.10
GPU_USD_PER_HOUR = 3.0
GPU_WALL_WATTS = 850.0
RT_KCAL = 0.616
DEFAULT_DOSING_CV = math.sqrt(0.02)


@dataclass(frozen=True)
class Cost:
    usd: float
    joules: float

    def __post_init__(self):
        if any(not math.isfinite(value) or value < 0 for value in (self.usd, self.joules)):
            raise ValueError("costs must be finite and nonnegative")

    def scaled(self, factor):
        return Cost(self.usd * factor, self.joules * factor)


@dataclass(frozen=True)
class Attempt:
    """Costs for one routed task, averaged over paid attempts."""

    fab_prep: Cost
    reuse: int
    calibration: Cost
    drive_anneal: Cost
    enrich: Cost
    readout: Cost
    silicon_check: Cost
    candidates_checked: int
    delivery_probability: float
    batch_retry: float = 0.0

    def __post_init__(self):
        if self.reuse < 1 or self.candidates_checked < 0:
            raise ValueError("invalid reuse or candidate count")
        if not 0 <= self.delivery_probability <= 1 or not 0 <= self.batch_retry <= 1:
            raise ValueError("invalid probability")
        if self.candidates_checked == 0 and self.delivery_probability:
            raise ValueError("every delivery requires at least one checked candidate")

    @property
    def total(self):
        parts = (
            self.fab_prep.scaled(1 / self.reuse),
            self.calibration,
            self.drive_anneal,
            self.enrich,
            self.readout,
            self.silicon_check,
        )
        return Cost(
            math.fsum(part.usd for part in parts),
            math.fsum(part.joules for part in parts),
        )

    @property
    def output(self):
        # Both arms deliver at most one accepted state for each routed task.
        return self.delivery_probability * (1 - self.batch_retry)

    def report(self):
        total = self.total
        probability = self.output
        attempts = None
        if probability:
            attempts = 1 if probability == 1 else math.ceil(
                math.log(0.001) / math.log1p(-probability)
            )
        return {
            **asdict(self),
            "expected_unique_on_delivery": 1,
            "p_retry": 1 - probability,
            "attempts_for_0_001_miss_iid": attempts,
            "expected_unique_per_attempt": probability,
            "cost_per_attempt": asdict(total),
            "usd_per_verified": total.usd / probability if probability else None,
            "joules_per_verified": total.joules / probability if probability else None,
        }

    def scorer_side(self, target_id):
        stages = {
            "C_fab_prep": self.fab_prep,
            "C_cal": self.calibration,
            "C_drive_anneal": self.drive_anneal,
            "C_enrich": self.enrich,
            "C_readout": self.readout,
            "C_sil_check": self.silicon_check,
        }
        return {
            "B_reuse": self.reuse,
            "M_cand": self.candidates_checked,
            "p_retry": 1 - self.output,
            "ram_output_ids": [target_id],
            "costs": {name: {"usd": cost.usd, "wall_plug_j": cost.joules}
                      for name, cost in stages.items()},
        }


def canonical_payload(instance_id, verifier_id, target_id, chemical, gpu):
    return {
        "schema": "c_verified/v1",
        "contract": {
            "instance_id": instance_id,
            "verifier_id": verifier_id,
            "output_encoding": "canonical state ID",
            "target_ids": [target_id],
        },
        "chemical": chemical.scorer_side(target_id),
        "gpu": gpu.scorer_side(target_id),
    }


@dataclass(frozen=True)
class B5Point:
    seconds: float
    starts: float
    evidence: str


def b5_anchors(path=B5_REPORT):
    with path.open(encoding="utf-8") as source:
        report = json.load(source)
    anchors = {}
    for n in (48, 64, 96):
        rows = report["sizes"][str(n)]["rows"]
        timings = [row["wall_seconds"]["confidence_batch_at_count_max"] for row in rows]
        if n == 96:
            followup = next(
                row for row in report["post_evaluation_challenge"]["n96_hardest_batched"]
                if row["purpose"] == "challenge-batch-instance"
            )
            if followup["count"] != max(row["conservative_restarts"] for row in rows):
                raise ValueError("B5 follow-up uses a mismatched restart budget")
            timings.extend(run["wall_seconds"] for run in followup["runs"])
        anchors[n] = B5Point(
            max(t for t in timings if t is not None),
            max(row["conservative_restarts"] for row in rows),
            "B5 measured maximum, fixed instances",
        )
    return anchors


def b5_control(n, anchors):
    if n in anchors:
        return anchors[n]
    if n not in SIZES:
        raise ValueError("size outside the frozen grid")
    low, high = anchors[64], anchors[96]
    weight = (n - 64) / (96 - 64)
    return B5Point(
        low.seconds * (high.seconds / low.seconds) ** weight,
        math.ceil(low.starts * (high.starts / low.starts) ** weight),
        "B5 log-linear interpolation" if n < 96 else "B5 log-linear extrapolation",
    )


def g3_read_ceiling(seconds):
    return seconds * CPU_USD_PER_HOUR / 3600 * READ_CAP / 250


def hit_probability(per_candidate, count):
    """At least one passing candidate, with independent candidate draws."""
    if not 0 <= per_candidate <= 1 or count < 0:
        raise ValueError("invalid probability or draw count")
    if count == 0 or per_candidate == 1:
        return float(count > 0)
    return -math.expm1(count * math.log1p(-per_candidate))


def check_cost(n, count):
    # Dedicated checker equivalent: 0.10 USD/core-h, 20 wall W; setup + edges.
    seconds = count * (2e-6 + 2 * n * 5e-9)
    return Cost(seconds * CPU_USD_PER_HOUR / 3600, seconds * 20)


def chemical_attempt(n, k, prefilter, reads, reuse, leakage, anneal_s, batch_retry,
                     routed_tasks, extra_channels=0):
    """Charge every attempted read, including duplicates and leakage survivors."""
    if not 10 <= reuse <= 25 or not 1e-6 <= leakage <= 1e-4:
        raise ValueError("reuse or leakage outside the audit range")
    if not 0 <= prefilter <= 1 or anneal_s < 0 or extra_channels < 0:
        raise ValueError("invalid prefilter probability or anneal time")
    if reads < 1 or not 1 <= routed_tasks <= READ_CAP // reads:
        raise ValueError("task/read allocation exceeds the digital read cap")
    true_survival = 0.70 * prefilter
    false_survival = leakage * (1 - prefilter)
    # Ideal unbiased access to enough survivors for every routed objective.
    read_precision = true_survival / (true_survival + false_survival)
    channel_scale = n * k / 128
    channel_scale += extra_channels / 640
    # Marginal reagents/encoding/routing plus per-batch instrument costs.
    costs = Attempt(
        fab_prep=Cost(1500 * channel_scale / routed_tasks,
                      2.0e6 * channel_scale / routed_tasks),
        reuse=reuse,
        calibration=Cost(25 / routed_tasks + (n * k + extra_channels) * 1e-9,
                         18000 / routed_tasks + (n * k + extra_channels) * 1e-6),
        drive_anneal=Cost((15 + 30 * anneal_s / 3600) / routed_tasks,
                          150 * anneal_s / routed_tasks),
        enrich=Cost(35 / routed_tasks, 9000 / routed_tasks),
        readout=Cost(25 / routed_tasks + reads * 250 / READ_CAP,
                     54000 / routed_tasks + reads * 1e-5),
        silicon_check=check_cost(n, reads),
        candidates_checked=reads,
        delivery_probability=hit_probability(read_precision, reads),
        batch_retry=batch_retry,
    )
    return costs, read_precision


def binary_chemical(n, reuse=15, leakage=1e-5, dosing_cv=DEFAULT_DOSING_CV, reads=32,
                    route_limit=1_000_000, disorder_kcal=0.15, anneal_cap_s=900):
    """Explicit attenuation model; every physical input is a scenario."""
    if dosing_cv < 0 or disorder_kcal < 0 or anneal_cap_s < 0:
        raise ValueError("invalid disorder or time")
    prefilter_ideal = min(1.0, 1e-3 * 2 ** (-(n - 64) / 16))
    disorder_loss = math.exp(-n * ((disorder_kcal / RT_KCAL) ** 2
                                   + math.log1p(dosing_cv ** 2)) / 2)
    relaxation_s = 120 * 2 ** (max(n - 64, 0) / 12)
    anneal_s = min(4 * relaxation_s, anneal_cap_s)
    kinetic_completion = -math.expm1(-anneal_s / relaxation_s)
    prefilter = prefilter_ideal * disorder_loss * kinetic_completion
    routed_tasks = min(route_limit, READ_CAP // reads)
    costs, precision = chemical_attempt(
        n, 2, prefilter, reads, reuse, leakage, anneal_s, 0.05, routed_tasks,
    )
    return costs, {
        "routed_tasks": routed_tasks,
        "dosing_cv": dosing_cv,
        "dosing_relative_variance": dosing_cv ** 2,
        "leakage": leakage,
        "disorder_kcal": disorder_kcal,
        "disorder_factor": disorder_loss,
        "relaxation_seconds": relaxation_s,
        "anneal_seconds": anneal_s,
        "kinetic_completion": kinetic_completion,
        "prefilter_pass_probability": prefilter,
        "read_precision": precision,
    }


def gpu_attempt(n, seconds, tasks, miss, host_staging):
    """Price a modeled GPU launch group and an independently checked winner."""
    if tasks < 1 or seconds < 0:
        raise ValueError("invalid GPU batch")
    zero = Cost(0, 0)
    return Attempt(
        fab_prep=zero, reuse=1, calibration=host_staging,
        drive_anneal=Cost(seconds / tasks * GPU_USD_PER_HOUR / 3600,
                          seconds / tasks * GPU_WALL_WATTS),
        enrich=zero, readout=Cost(1e-10, 2e-7), silicon_check=check_cost(n, 1),
        candidates_checked=1, delivery_probability=1 - miss,
    )


def binary_gpu(n, starts, tasks=4096):
    """Optimistic effective multispin throughput for the weighted B5 workload."""
    if n < 1 or starts < 1 or tasks < 1:
        raise ValueError("invalid GPU workload")
    proposals = tasks * starts * 560 * n
    # Equivalent packed integer work incl. neighbor access, PRNG, and threshold.
    packed_ops = proposals * 48 / 16
    transfers = tasks * (16 * n + 16)
    seconds = 10e-6 + max(packed_ops / 15e12, transfers / 24e9)
    return gpu_attempt(n, seconds, tasks, 0.001, Cost(2e-10, 6e-7))


def b5_attempt(point):
    # B5's time already includes decoding/rereading and independent CPU score.
    # No wall meter was used; 20 W is priced as an explicit scenario.
    total = Cost(point.seconds * CPU_USD_PER_HOUR / 3600, point.seconds * 20)
    zero = Cost(0, 0)
    return Attempt(zero, 1, zero, total, zero, zero, zero, 1, 0.999)


def speedups(digital, chemical):
    if not chemical.output:
        return {"dollars": 0.0, "joules": 0.0}
    if not digital.output:
        return {"dollars": None, "joules": None}
    return {
        "dollars": (digital.total.usd / digital.output) / (chemical.total.usd / chemical.output),
        "joules": (digital.total.joules / digital.output) / (
            chemical.total.joules / chemical.output
        ),
    }


def scaling_row(n, anchors, reuse=15, leakage=1e-5, dosing_cv=DEFAULT_DOSING_CV, reads=32,
                route_limit=1_000_000, disorder_kcal=0.15, anneal_cap_s=900):
    point = b5_control(n, anchors)
    cpu = b5_attempt(point)
    gpu = binary_gpu(n, point.starts)
    chemistry, physics = binary_chemical(
        n, reuse, leakage, dosing_cv, reads, route_limit, disorder_kcal, anneal_cap_s,
    )
    return {
        "n": n,
        "k": 2,
        "b5_control": asdict(point),
        "g3_free_programming_one_read_ceiling": g3_read_ceiling(point.seconds),
        "48_to_64_only_ceiling_projection": g3_read_ceiling(
            anchors[48].seconds * (
                anchors[64].seconds / anchors[48].seconds
            ) ** ((n - 48) / 16)
        ),
        "physics": physics,
        "chemical": chemistry.report(),
        "digital_cpu": cpu.report(),
        "digital_gpu": gpu.report(),
        "chemical_advantage_vs_cpu": speedups(cpu, chemistry),
        "chemical_advantage_vs_gpu": speedups(gpu, chemistry),
        "canonical_payload": canonical_payload(
            f"modeled-binary-ising-n{n}", "integer energy threshold",
            "assumed-unique-qualifying-spin-vector", chemistry, gpu,
        ),
    }


def audit(sweep=False, cap_sweep=False):
    anchors = b5_anchors()
    rows = {"default": [scaling_row(n, anchors) for n in SIZES]}
    if sweep:
        rows["sweep"] = [
            scaling_row(n, anchors, reuse, leakage, dosing_cv)
            for n, reuse, leakage, dosing_cv in product(
                SIZES, (10, 15, 25), (1e-6, 1e-5, 1e-4), (0.02, DEFAULT_DOSING_CV)
            )
        ]
    if cap_sweep:
        rows["capacity_sweep"] = [
            scaling_row(n, anchors, reuse=25, leakage=1e-6,
                        reads=reads, route_limit=routes, disorder_kcal=0)
            for n, reads, routes in product((80, 96, 128), (1, 8, 32, 128),
                                            (1_000_000, READ_CAP))
        ]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sweep", action="store_true", help="include reuse, leakage and CV grid")
    parser.add_argument("--capacity-sweep", action="store_true",
                        help="include favorable route/read capacity scenarios")
    args = parser.parse_args()
    print(json.dumps(audit(args.sweep, args.capacity_sweep), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
