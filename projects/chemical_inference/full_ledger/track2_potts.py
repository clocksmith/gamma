"""CPU reference and full-ledger cost sensitivity for categorical Potts Gibbs."""

import argparse
import json
import math
import random
import struct
from dataclasses import asdict, dataclass
from itertools import product

from .track1_scaling import (
    Cost, GPU_USD_PER_HOUR, GPU_WALL_WATTS, READ_CAP, RT_KCAL, canonical_payload,
    chemical_attempt, gpu_attempt, speedups,
)


def _softmax(logits):
    maximum = max(logits)
    if not math.isfinite(maximum):
        raise ValueError("at least one finite log weight is required")
    weights = tuple(math.exp(value - maximum) for value in logits)
    partition = math.fsum(weights)
    return tuple(weight / partition for weight in weights)


def ligand_binding(energies, doses, rt, concentration_ceiling, standard=1.0):
    """Return occupied-state probabilities and the probability of occupation.

    Doses, ceiling and standard concentration share a common unit. The zero
    energy refers to the unoccupied state and cannot be shifted for free.
    """
    if (not energies or len(energies) != len(doses) or rt <= 0 or standard <= 0
            or concentration_ceiling <= 0 or any(not math.isfinite(e) for e in energies)
            or any(not math.isfinite(dose) or dose < 0 for dose in doses)):
        raise ValueError("invalid binding inputs")
    total = math.fsum(doses)
    if total <= 0 or (total > concentration_ceiling and not math.isclose(
        total, concentration_ceiling, rel_tol=1e-12,
    )):
        raise ValueError("doses must use a positive total within the concentration ceiling")
    logits = tuple(
        math.log(dose) - math.log(standard) - energy / rt if dose else -math.inf
        for energy, dose in zip(energies, doses)
    )
    return _softmax(logits), math.fsum(_softmax((0.0, *logits))[1:])


def fp16(value):
    return struct.unpack("<e", struct.pack("<e", value))[0]


@dataclass(frozen=True)
class CodebookCase:
    """Tiny explicit pair Hamiltonian; edge axes follow the stored orientation."""

    unary: tuple
    edges: tuple

    @property
    def k(self):
        return len(self.unary[0])

    def conditional_energies(self, state, site):
        energies = list(self.unary[site])
        for left, right, table in self.edges:
            if site == left:
                other = state[right]
                for label in range(self.k):
                    energies[label] += table[label][other]
            elif site == right:
                row = table[state[left]]
                for label, coupling in enumerate(row):
                    energies[label] += coupling
        return energies

    def energy(self, state):
        if len(state) != len(self.unary) or any(
            type(label) is not int or not 0 <= label < self.k for label in state
        ):
            raise ValueError("invalid state")
        return math.fsum(
            [row[label] for row, label in zip(self.unary, state)]
            + [table[state[left]][state[right]] for left, right, table in self.edges]
        )


def gibbs_probability(case, state, site, temperature):
    if not math.isfinite(temperature) or temperature <= 0:
        raise ValueError("temperature must be positive and finite")
    energies = case.conditional_energies(state, site)
    minimum = min(energies)
    return _softmax(tuple(-(energy - minimum) / temperature for energy in energies))


def categorical_draw(probabilities, uniform):
    if not 0 <= uniform < 1:
        raise ValueError("uniform draw must lie in [0, 1)")
    cumulative = 0.0
    last_nonzero = None
    for label, probability in enumerate(probabilities):
        if probability > 0:
            last_nonzero = label
        cumulative += probability
        if uniform < cumulative:
            return label
    if last_nonzero is None:
        raise ValueError("distribution has no positive mass")
    return last_nonzero


def fixture(k):
    """Four coupled blocks with a transparent, unique optimum for replay."""
    target = tuple((11 + 37 * site) % k for site in range(4))
    unary = tuple(
        tuple(fp16(0 if label == goal else 0.75 + (label % 7) / 16)
              for label in range(k))
        for goal in target
    )
    edges = []
    for left, right in ((0, 1), (0, 3), (1, 2), (2, 3)):
        table = tuple(
            tuple(
                fp16(0 if (a - target[left]) % k == (b - target[right]) % k
                     else 0.25 + ((3 * a + 5 * b + right) % 11) / 32)
                for b in range(k)
            )
            for a in range(k)
        )
        edges.append((left, right, table))
    return CodebookCase(unary, tuple(edges)), target


def fixture_replay(k, draws=24, seed=60):
    case, target = fixture(k)
    rng = random.Random(seed)
    state = [rng.randrange(k) for _ in case.unary]
    candidates = []
    for sweep in range(8 + draws):
        for site in range(len(state)):
            probabilities = gibbs_probability(case, state, site, temperature=0.125)
            state[site] = categorical_draw(probabilities, rng.random())
        if sweep >= 8:
            candidates.append(tuple(state))
    verified = {candidate for candidate in candidates if case.energy(candidate) <= 0.5}
    return {
        "instance": f"four-block-fixture-k{k}",
        "target_id": ":".join(map(str, target)),
        "target_energy": case.energy(target),
        "candidates_checked": len(candidates),
        "candidates_passing": sum(case.energy(candidate) <= 0.5 for candidate in candidates),
        "unique_verified": len(verified),
        "unique_candidate_count": len(set(candidates)),
    }


@dataclass(frozen=True)
class KernelWork:
    coupling_bytes: int
    neighbor_state_bytes: int
    prng_and_label_bytes: int
    energy_adds: int
    exponentials: int
    partition_adds: int
    cdf_scan_adds: int
    comparisons_and_scaling: int
    prng_integer_ops: int

    @property
    def scalar_ops(self):
        return (self.energy_adds + self.partition_adds + self.cdf_scan_adds
                + self.comparisons_and_scaling + self.prng_integer_ops)


def kernel_work(k, degree, pair_model="dense"):
    if k < 2 or k & (k - 1) or degree < 1:
        raise ValueError("kernel requires power-of-two K and positive degree")
    if pair_model not in ("dense", "equality"):
        raise ValueError("invalid pair model")
    # A scalar equality coupling only changes the energy of the active
    # neighbor's label. All K labels still have a unary, exp and CDF entry.
    terms = degree * k if pair_model == "dense" else degree
    # One cooperative block update. Inclusive CDF, work-efficient tree scan
    # and a distinct partition reduction; fused implementations can reuse it.
    return KernelWork(
        coupling_bytes=2 * (k + terms),
        neighbor_state_bytes=2 * degree,
        prng_and_label_bytes=10,
        energy_adds=terms,
        exponentials=k,
        partition_adds=k - 1,
        cdf_scan_adds=2 * k - 2,
        comparisons_and_scaling=3 * k + 1,
        prng_integer_ops=12,
    )


def categorical_gpu(n, k, degree=4, target_hit=0.02, sweeps=128,
                    targets_per_launch=128, resident=False, cached_fraction=0.75,
                    pair_model="dense"):
    if (n < 1 or not 1 <= degree < n or n * degree % 2 or not 0 < target_hit < 1
            or sweeps < 1 or targets_per_launch < 1 or not 0 <= cached_fraction <= 1):
        raise ValueError("invalid GPU workload")
    work = kernel_work(k, degree, pair_model)
    starts = math.ceil(math.log(0.001) / math.log1p(-target_hit))
    updates = n * sweeps * starts * targets_per_launch
    # Host stages one symmetric orientation per pair. Transposed GPU lookup
    # can use a second orientation prepared on device, charged here.
    pair_entries = (n * degree // 2) * (k * k if pair_model == "dense" else 1)
    table_bytes = 2 * (n * k + pair_entries)
    transpose_s = 0.0
    if pair_model == "dense" and not resident:
        transpose_s = 2 * pair_entries * 2 * targets_per_launch / 1.6e12
    staging_s = 0.0 if resident else table_bytes * targets_per_launch / 24e9
    mem_s = updates * (
        work.coupling_bytes * ((1 - cached_fraction) / 1.6e12 + cached_fraction / 10e12)
        + (work.neighbor_state_bytes + work.prng_and_label_bytes) / 10e12
    )
    alu_s = updates * work.scalar_ops / 20e12
    exp_s = updates * work.exponentials / 0.8e12
    # Model persistent colored sweeps across independent starts. Charge
    # final on-device scoring/reduction before exactly one host-side check.
    colors = degree + 1
    synchronization_s = sweeps * colors * 0.4e-6
    final_scoring_s = starts * targets_per_launch * (n + n * degree // 2) * 2 / 1.6e12
    seconds = (15e-6 + transpose_s + synchronization_s
               + max(mem_s, alu_s, exp_s) + final_scoring_s)
    mean_staging_s = staging_s / targets_per_launch
    staging = Cost(mean_staging_s * GPU_USD_PER_HOUR / 3600 + 2e-10,
                   mean_staging_s * GPU_WALL_WATTS + 6e-7)
    costs = gpu_attempt(
        n, seconds, targets_per_launch, (1 - target_hit) ** starts, staging,
    )
    return costs, {
        "pair_model": pair_model,
        "per_site_work": asdict(work),
        "FP16_table_bytes_per_task": table_bytes,
        "effective_HBM_bytes_per_second": 1.6e12,
        "cached_fraction": cached_fraction,
        "kernel_seconds_per_launch": seconds,
        "staging_seconds_per_launch": staging_s,
        "resident": resident,
        "targets_per_launch": targets_per_launch,
        "sweeps_per_start": sweeps,
        "starts_per_task": starts,
        "target_hit_assumed_per_independent_start": target_hit,
    }


def categorical_chemical(n, k, target_hit=0.02, degree=4, reuse=15,
                         leakage=1e-5, reads=32, route_limit=1_000_000,
                         dosing_cv=0.02, disorder_kcal=0.15, retained_labels=False,
                         anneal_s=900, ceiling=1.0, pair_model="dense",
                         free_pair_controls=False):
    if (not 0 <= target_hit <= 1 or dosing_cv < 0 or disorder_kcal < 0
            or anneal_s < 0 or ceiling <= 0 or n < 1 or k < 2):
        raise ValueError("invalid chemical scenario")
    if pair_model not in ("dense", "equality"):
        raise ValueError("invalid pair model")
    # Use equal total dose for each K. The dimensionless ceiling is expressed
    # relative to a fixed standard concentration across both cases.
    doses = (ceiling / k,) * k
    energies = (-RT_KCAL * math.log(10.0),) * k
    _probabilities, occupancy = ligand_binding(energies, doses, RT_KCAL, ceiling)
    vacancy_factor = 1.0 if retained_labels else occupancy ** n
    disorder_factor = math.exp(
        -n * ((disorder_kcal / RT_KCAL) ** 2 + math.log1p(dosing_cv ** 2)) / 2
    )
    # A refresh toward a designated label needs an encounter with that
    # species. Total encounter hazard is fixed; rare-label hazard is 1/K.
    # This is a scenario for productive refresh, never an output count.
    total_encounter_rate = 0.1 * ceiling
    productive_refresh = -math.expm1(-total_encounter_rate * anneal_s / k)
    prefilter = target_hit * vacancy_factor * disorder_factor * productive_refresh
    routed_tasks = min(route_limit, READ_CAP // reads)
    pair_controls = (n * degree // 2) * (k * k if pair_model == "dense" else 1)
    costs, precision = chemical_attempt(
        n, k, prefilter, reads, reuse, leakage, anneal_s, 0.05, routed_tasks,
        extra_channels=0 if free_pair_controls else pair_controls,
    )
    return costs, {
        "routed_tasks": routed_tasks,
        "concentration_ceiling_in_standard_units": ceiling,
        "concentration_per_species": ceiling / k,
        "equal_affinity_site_occupation": occupancy,
        "vacancy_survival_factor": vacancy_factor,
        "retained_labels_assumed": retained_labels,
        "disorder_kcal": disorder_kcal,
        "dosing_cv": dosing_cv,
        "disorder_factor": disorder_factor,
        "productive_refresh_factor": productive_refresh,
        "anneal_seconds": anneal_s,
        "prefilter_pass_probability": prefilter,
        "read_precision": precision,
        "leakage": leakage,
        "pair_control_channels": pair_controls,
        "free_pair_controls_assumed": free_pair_controls,
    }


def potts_row(k, n=64, target_hit=0.02, reuse=15, leakage=1e-5,
              route_limit=1_000_000, disorder_kcal=0.15, retained_labels=False,
              resident=False, anneal_s=900, pair_model="dense", free_pair_controls=False):
    digital, kernel = categorical_gpu(n, k, target_hit=target_hit, resident=resident,
                                     pair_model=pair_model)
    chemistry, physics = categorical_chemical(
        n, k, target_hit=target_hit, reuse=reuse, leakage=leakage,
        route_limit=route_limit, disorder_kcal=disorder_kcal,
        retained_labels=retained_labels, anneal_s=anneal_s, pair_model=pair_model,
        free_pair_controls=free_pair_controls,
    )
    return {
        "n": n,
        "k": k,
        "kernel": kernel,
        "physics": physics,
        "chemical": chemistry.report(),
        "digital_gpu": digital.report(),
        "chemical_advantage_vs_gpu": speedups(digital, chemistry),
        "canonical_payload": canonical_payload(
            f"modeled-{pair_model}-codebook-n{n}-k{k}", "independent Potts energy threshold",
            "assumed-unique-qualifying-codeword-vector", chemistry, digital,
        ),
    }


def audit(sweep=False):
    ks = (64, 256)
    sizes = (64, 96, 128)
    rows = {
        "default": [potts_row(k, n) for n, k in product(sizes, ks)],
        "reference_replay": [fixture_replay(k) for k in ks],
    }
    if sweep:
        rows["sweep"] = [
            potts_row(k, n, target_hit=hit, reuse=25, leakage=1e-6,
                      route_limit=routes, retained_labels=retained,
                      resident=resident, disorder_kcal=disorder, pair_model=pair_model)
            for n, k, pair_model, hit, routes, retained, resident, disorder in product(
                sizes, ks, ("dense", "equality"), (0.002, 0.02, 0.2), (1_000_000, READ_CAP),
                (False, True), (False, True), (0.0, 0.15),
            )
        ]
        rows["free_dense_pair_control_upper_bound"] = [
            potts_row(k, n, target_hit=hit, reuse=25, leakage=1e-6,
                      route_limit=READ_CAP, retained_labels=True, disorder_kcal=0,
                      free_pair_controls=True)
            for n, k, hit in product(sizes, ks, (0.002, 0.02, 0.2))
        ]
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sweep", action="store_true", help="include favorable and stress scenarios")
    args = parser.parse_args()
    print(json.dumps(audit(args.sweep), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
