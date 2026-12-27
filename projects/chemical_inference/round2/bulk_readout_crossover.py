"""Matched bulk-histogram cost and conditional Potts scaling on one CPU."""

import argparse
import hashlib
import json
import math
import statistics
import time
from collections import defaultdict
from pathlib import Path

from ..checks import oracle
from ..full_ledger import scorer, track1_scaling, track2_potts
from ..sim import model_a
from . import gate_a_redox_sim as redox
from . import round2_scorer

SIZES = (128, 192, 256, 384, 512)
CASES = ("dev-triangle-frustrated", "dev-k33-noise", "dev-petersen-noise", "dev-cube4-noise")
ROOT = Path(__file__).resolve().parents[1]
TV_TOL = 0.05
KL_TOL = 0.05
ALPHA = 0.05
SMOOTH = 0.001
LEGACY_READ_USD = 2.75e-7
LEGACY_BUDGET_USD = 1.67e-9
ROUTED_TASKS = 1_000_000


def magnetization(n, distribution):
    if len(distribution) != 1 << n:
        raise ValueError("state distribution has the wrong size")
    bins = [[] for _ in range(n + 1)]
    for mask, probability in enumerate(distribution):
        bins[mask.bit_count()].append(probability)
    return tuple(math.fsum(bucket) for bucket in bins)


def neighboring_spill(distribution, error):
    if not 0 <= error <= 1 or len(distribution) < 2:
        raise ValueError("invalid bin spill")
    observed = [0.0] * len(distribution)
    for i, p in enumerate(distribution):
        observed[i] += (1 - error) * p
        neighbors = tuple(j for j in (i - 1, i + 1) if 0 <= j < len(distribution))
        for j in neighbors:
            observed[j] += error * p / len(neighbors)
    return tuple(observed)


def smooth(distribution):
    return tuple((1 - SMOOTH) * p + SMOOTH / len(distribution) for p in distribution)


def precision_budget(reference, raw, max_tv=TV_TOL, max_kl=KL_TOL, delta=ALPHA):
    """Sufficient iid event count for both TV and KL, including readout bias.

    Pay for terminal normalization with a fixed uniform pseudocount fraction.
    The TV bound uses a union over all subsets of bins and the KL bound lower
    bounds every observed bin using a simultaneous Hoeffding interval.
    """
    if len(reference) != len(raw) or not reference or not 0 < delta < 1:
        raise ValueError("invalid matched distribution or error probability")
    expected = smooth(raw)
    b = len(reference)
    tv_bias = redox.tv(reference, expected)
    kl_bias = redox.kl(reference, expected)
    if tv_bias >= max_tv or kl_bias >= max_kl:
        return {"mean_tv": tv_bias, "mean_kl_nats": kl_bias, "iid_events_sufficient": None}
    # Split failure allowance equally between the two concentration bounds.
    tv_budget = (max_tv - tv_bias) / (1 - SMOOTH)
    count_tv = (b * math.log(2) + math.log(2 / delta)) / (2 * tv_budget ** 2)

    def kl_upper(error):
        floor = SMOOTH / b
        return math.fsum(p * math.log(p / max(floor, q - (1 - SMOOTH) * error))
                         for p, q in zip(reference, expected) if p)

    low, high = 0.0, 1.0
    for _ in range(55):
        middle = (low + high) / 2
        if kl_upper(middle) > max_kl:
            high = middle
        else:
            low = middle
    count_kl = math.log(4 * b / delta) / (2 * low ** 2)
    return {"mean_tv": tv_bias, "mean_kl_nats": kl_bias,
            "iid_events_sufficient": math.ceil(max(count_tv, count_kl)),
            "tv_iid_bound": math.ceil(count_tv), "kl_iid_bound": math.ceil(count_kl)}


def histogram_costs(bins, chemical_seconds, chemical_attempts, digital_seconds):
    """Scenario prices per same single validated histogram delivered to RAM."""
    read = LEGACY_READ_USD + bins * 1e-8
    acquisition_j = 1e-5 + bins * 5e-8
    chemistry = {
        "usd": read + (1500 / 15 + 25 + 35 + 30 * chemical_seconds / 3600) / ROUTED_TASKS,
        "wall_plug_j": acquisition_j + (2e6 / 15 + 27000 + 150 * chemical_seconds) / ROUTED_TASKS,
        "latency": chemical_seconds + 1e-3,
        "bulk_boundary_reads": 1,
        "internal_cycles_or_pulses": chemical_attempts,
        "readout_usd": read,
    }
    gpu = {
        "usd": digital_seconds * track1_scaling.GPU_USD_PER_HOUR / 3600,
        "wall_plug_j": digital_seconds * track1_scaling.GPU_WALL_WATTS,
        "latency": digital_seconds,
    }
    return chemistry, gpu


def gpu_sampled_histogram(reference, exact_seconds):
    """Price GPU categorical draws and a single RAM histogram at matched error."""
    precision = precision_budget(reference, reference)
    samples = precision["iid_events_sufficient"]
    # Prepare the alias table from the exact bins and accumulate on device.
    # The transfer to the host is the same histogram as in the exact arm.
    draw_seconds = 15e-6 + len(reference) * 12 / 24e9 + samples * 24 / 1.6e12
    seconds = exact_seconds + draw_seconds
    return {
        "iid_draws_sufficient": samples,
        "usd": seconds * track1_scaling.GPU_USD_PER_HOUR / 3600,
        "wall_plug_j": seconds * track1_scaling.GPU_WALL_WATTS,
        "latency": seconds,
        "basis": "exact digital bins, alias draws, device histogram",
    }


def score_histogram(deliverable_id, physical, gpu):
    axes = {}
    evidence = {}
    for axis, unit in (("usd", "usd"), ("wall_plug_j", "wall_plug_j"), ("latency", "s")):
        axes[axis] = {
            "deliverable_id": deliverable_id,
            "definition": "input programming through one complete RAM histogram at matched TV/KL",
            "unit": unit,
            "direction": "lower",
            "chemical": physical[axis],
            "gpu": gpu[axis],
        }
        evidence[axis] = {
            "status": "modeled",
            "source": "6A boundary-readout sensitivity",
            "unverified_inputs": ["physical independent-event yield and routing",
                                "physical acquisition cost and wall power",
                                "GPU end-to-end execution"],
        }
    return round2_scorer.score_gate_b(deliverable_id, axes=axes, evidence=evidence)


def bulk_ising_row(name):
    path = ROOT / "cases" / "dev" / (name + ".json")
    source = path.read_bytes()
    case = json.loads(source)
    n = case["n"]
    reference = magnetization(n, model_a.normalise(model_a.target_logs(case)))
    independent = magnetization(n, oracle.Target(oracle.Instance(case)).p)
    disagreement = max(abs(a - b) for a, b in zip(reference, independent))
    if disagreement > 1e-12:
        raise ArithmeticError("exact histogram replays disagree")
    chemistry = model_a.normalise(model_a.log_weights(model_a.compile_case(case)))
    raw = neighboring_spill(magnetization(n, chemistry), error=0.01)
    budget = precision_budget(reference, raw)
    events = budget["iid_events_sufficient"]
    # Occupancy/bin labels travel in parallel if the aggregate read exists.
    # Assume 4 detected descendants per correlated parent, ICC=0.1.
    effective_count_factor = 1 + (4 - 1) * 0.1
    expense = 15e-6 + (
        (1 << n) * (n + len(case["edges"]) + 2) / 20e12
        + 2 * ((1 << n) * 8 + (n + 1) * 4) / 24e9
    )
    sampled_gpu = gpu_sampled_histogram(reference, expense)
    physical = None
    exact_gpu = None
    score = None
    sampler_score = None
    if events is not None:
        # Fixed internal anneal and a conditional event budget per route.
        # The detector and independently supported capacity are unmeasured.
        physical, exact_gpu = histogram_costs(n + 1, 900, 1, expense)
        score = score_histogram(name, physical, exact_gpu)
        sampler_score = score_histogram(name, physical, sampled_gpu)
    return {
        "instance_id": name, "n": n, "input_sha256": hashlib.sha256(source).hexdigest(),
        "bins": tuple(range(-n, n + 1, 2)), "reference": reference,
        "nominal_bulk_with_1pct_bin_spill": raw,
        "reference_crosscheck_max_abs_error": disagreement,
        "max_tv": TV_TOL, "max_kl_nats": KL_TOL, "minimum_confidence": 1 - ALPHA,
        **budget,
        "detected_events_after_correlation_allowance": (
            math.ceil(events * effective_count_factor) if events else None
        ),
        "hypothetical_histogram_values_per_read": n + 1,
        "gpu_direct_enumeration_comparator": exact_gpu,
        "gpu_sampling_comparator": sampled_gpu,
        "gate_b_against_gpu_sampling": sampler_score,
        "chemical": physical, "gate_b": score,
    }


def bulk_codebook_rows():
    weights, heads, provenance = redox.fitted_heads(1)
    rows = []
    for head in heads[:2]:
        reference = redox.fp16_softmax(head.reference_logits)
        transformed_weights = redox.optical_weights(weights)
        optical = tuple(math.fsum(c * w for c, w in zip(row, transformed_weights))
                        for row in head.patch_counts)
        exact_seconds = 15e-6 + head.k / 0.8e12
        sampled_gpu = gpu_sampled_histogram(reference, exact_seconds)
        for hz in (1000, 20000, 500000):
            observation = redox.solve_pulse(optical, hz, lot_seed=19)
            raw = observation["conditional_distribution"]
            # Allocate half the failure budget to random photon count.
            budget = precision_budget(reference, raw, delta=ALPHA / 2)
            events = budget["iid_events_sufficient"]
            mean = math.fsum(observation["means"])
            physical = None
            gpu = None
            score = None
            if events:
                # Chernoff lower-tail margin for an aggregate Poisson count.
                detached = math.log(1 / (ALPHA / 2))
                required_mean = events + detached + math.sqrt(detached * (2 * events + detached))
                pulses = math.ceil(required_mean / mean)
                physical, gpu = histogram_costs(head.k, pulses / hz, pulses, exact_seconds)
                score = score_histogram(f"{head.example_id}/k{head.k}/{hz}", physical, gpu)
            rows.append({
                "instance_id": head.example_id, "k": head.k, "hz": hz,
                "mean_detected_events_per_pulse": mean,
                "histogram_values_per_acquisition": head.k,
                "histogram_payload_bits_over_one_token_id": 16 * head.k / math.log2(head.k),
                "independently_verified_task_outputs_per_histogram": 1,
                "per_state_readout_reference": round2_scorer.score_readout(
                    LEGACY_READ_USD, LEGACY_BUDGET_USD, 1
                ),
                "max_tv": TV_TOL, "max_kl_nats": KL_TOL,
                **budget, "chemical": physical, "gpu_direct_softmax_comparator": gpu,
                "gpu_sampling_comparator": sampled_gpu,
                "gate_b": score,
            })
    return {"weights_sha256": provenance["patch_weights_sha256"], "rows": rows}


def zero_unary_verified(case):
    """Exact bypass for nonnegative Potts costs with one unary zero per site."""
    out = []
    for i in range(case.n):
        row = case.unary[i * case.k:(i + 1) * case.k]
        if any(value < 0 for value in row) or row.count(0) != 1:
            raise ValueError("fixture lacks a unique zero in each unary row")
        out.append(row.index(0))
    if case.cost(out) != 0:
        raise ValueError("unary-zero candidate does not pass the shared verifier")
    return tuple(out)


def _linear_fit(points):
    x = statistics.mean(a for a, _ in points)
    y = statistics.mean(b for _, b in points)
    slope = math.fsum((a - x) * (b - y) for a, b in points) / math.fsum(
        (a - x) ** 2 for a, _ in points
    )
    return y - slope * x, slope


def _logistic(v):
    if v < 0:
        odds = math.exp(v)
        return odds / (1 + odds)
    return 1 / (1 + math.exp(-v))


def _odds(p):
    return math.log(p) - math.log1p(-p)


def read_gpu_rows(path):
    """Read 6B's JSON Lines benchmark without executing CUDA."""
    with path.open(encoding="utf-8") as stream:
        rows = [json.loads(line) for line in stream if line.strip()]
    return [row for row in rows if row.get("record") != "run"]


def normalize_6b_groups(rows):
    grouped = defaultdict(lambda: defaultdict(list))
    for row in rows:
        n, k = row["n"], row["k"]
        family = row["family"]
        if family not in ("planted-dense", "planted-scalar-equality"):
            # Match the physical surrogate explicitly before adding a family.
            raise ValueError(f"no matched chemical scenario for {family}")
        starts, hits = row["independent_starts"], row["verified_hits"]
        elapsed = row["including_cpu_verification_seconds"]
        if (k not in (64, 256) or n < 8 or starts < 1 or not 0 <= hits <= starts
                or not math.isfinite(elapsed) or elapsed <= 0
                or row["unique_proven_target_energy"] != 0):
            raise ValueError("GPU row does not match the pinned Potts audit contract")
        group = (family, k, row["replicas"], row["sweeps"], row["temperature_energy_units"])
        grouped[group][n].append(row)
    return grouped


def summarize_anchors(by_size):
    points = []
    for n, cases in sorted(by_size.items()):
        trials = sum(row["independent_starts"] for row in cases)
        hits = sum(row["verified_hits"] for row in cases)
        # Smoothing is for a finite regression predictor. Preserve measured
        # zero and one rates and the per-case range in the emitted evidence.
        points.append({
            "n": n,
            "starts": trials,
            "hits": hits,
            "point_hit_probability": hits / trials,
            "smoothing_for_fit": (hits + 0.5) / (trials + 1),
            "per_case_hit_range": (
                min(row["verified_hits"] / row["independent_starts"] for row in cases),
                max(row["verified_hits"] / row["independent_starts"] for row in cases),
            ),
            "median_full_seconds_per_start": statistics.median(
                row["including_cpu_verification_seconds"] / row["independent_starts"]
                for row in cases
            ),
            "case_sha256": sorted({row["case_sha256"] for row in cases}),
        })
    return points


def chemical_search(n, k, family, favorable=False):
    """Use the frozen categorical funnel on the same one-target contract.

    The ideal chemistry hit mass is a sensitivity proxy carried from Round 1.
    It is independent of the GPU restart fit and lacks measured matching.
    """
    return track2_potts.categorical_chemical(
        n, k, target_hit=0.02, reuse=25 if favorable else 15,
        leakage=1e-6 if favorable else 1e-5,
        route_limit=track1_scaling.READ_CAP if favorable else ROUTED_TASKS,
        disorder_kcal=0 if favorable else 0.15, retained_labels=favorable,
        pair_model="dense" if family == "planted-dense" else "equality",
    )


def _search_costs(chemistry, gpu_s, gpu_hourly_usd, wall_w):
    report = chemistry.report()
    # GPU service uses multiple observed, CPU-verified starts in the replay;
    # the per-start charge times the attempt budget excludes replay compilation.
    gpu_costs = {
        "usd": gpu_s * gpu_hourly_usd / 3600 / 0.999,
        "wall_plug_j": gpu_s * wall_w / 0.999,
    }
    ratios = {}
    for unit, name in (("usd", "usd_per_verified"), ("wall_plug_j", "joules_per_verified")):
        ratios[unit] = gpu_costs[unit] / report[name] if report[name] else 0.0
    return report, gpu_costs, ratios


def priced_bypass(n, k, chemistry_report):
    # Conservative CPU proxy. The actual control is independently verified
    # on 6B's instances by bypass_replay. Scale only work required by that
    # verifier, not the full dense energy-table footprint.
    scan_s = n * k * 30e-9
    check = track1_scaling.check_cost(n, 1)
    cpu = {
        "usd": scan_s * track1_scaling.CPU_USD_PER_HOUR / 3600 + check.usd,
        "wall_plug_j": scan_s * 20 + check.joules,
    }
    ratios = {}
    for unit, name in (("usd", "usd_per_verified"), ("wall_plug_j", "joules_per_verified")):
        ratios[unit] = cpu[unit] / chemistry_report[name] if chemistry_report[name] else 0.0
    return {
        "digital_cpu": cpu, "digital_over_chemistry": ratios,
        "screen": scorer.evaluate_gate(ratios),
        "evidence": "modeled CPU cost for an exact fixture-specific algorithm",
    }


def crossover(rows, gpu_hourly_usd=0.60, wall_w=40.0):
    """Power-law time and alternate rate tails with measured 6B anchors."""
    if min(gpu_hourly_usd, wall_w) <= 0:
        raise ValueError("GPU price and assumed wall power must be positive")
    groups = []
    for (family, k, replicas, sweeps, temperature), cases in normalize_6b_groups(rows).items():
        anchors = summarize_anchors(cases)
        identity = {"family": family, "k": k, "replicas": replicas, "sweeps": sweeps,
                    "temperature": temperature}
        if len(anchors) < 2:
            groups.append({"group": identity, "anchors": anchors,
                           "no_fit_reason": "need matched observations at two sizes"})
            continue
        timing_intercept, timing_slope = _linear_fit([
            (math.log(p["n"]), math.log(p["median_full_seconds_per_start"])) for p in anchors
        ])
        curves = []
        for transform in (math.log, float):
            fit_intercept, fit_slope = _linear_fit([
                (transform(p["n"]), _odds(p["smoothing_for_fit"])) for p in anchors
            ])
            for n in SIZES:
                predicted_elapsed = math.exp(timing_intercept + timing_slope * math.log(n))
                log_odds = fit_intercept + fit_slope * transform(n)
                p = _logistic(log_odds)
                # Beyond this floor, list an unresolved large restart burden
                # instead of producing platform-dependent huge restart counts.
                starts = None if p < 1e-15 else (
                    1 if p == 1 else math.ceil(math.log(0.001) / math.log1p(-p))
                )
                for favorable in (False, True):
                    chemistry, physics = chemical_search(n, k, family, favorable)
                    if starts is None:
                        chem, gpu = chemistry.report(), None
                        ratios = {"usd": None, "wall_plug_j": None}
                    else:
                        chem, gpu, ratios = _search_costs(
                            chemistry, predicted_elapsed * starts, gpu_hourly_usd, wall_w,
                        )
                    curves.append({
                        "n": n,
                        "fitted_rate_tail": "power odds" if transform is math.log else "exponential odds",
                        "favorable_chemistry": favorable,
                        "gpu_seconds_per_paid_start_fit": predicted_elapsed,
                        "gpu_start_hit_fit": p,
                        "gpu_start_count_at_0_001_miss": starts,
                        "chemical_physics": physics, "chemical": chem, "gpu_gibbs": gpu,
                        "gpu_gibbs_over_chemical": ratios,
                        "numerical_screen_vs_gibbs": scorer.evaluate_gate(ratios),
                        "evidence_qualified": False,
                        "exact_unary_zero_alternative": priced_bypass(n, k, chem),
                    })
        curves.sort(key=lambda row: (row["fitted_rate_tail"], row["favorable_chemistry"], row["n"]))
        crossings = []
        for tail in ("exponential odds", "power odds"):
            for favorable in (False, True):
                series = [r for r in curves if r["fitted_rate_tail"] == tail
                          and r["favorable_chemistry"] == favorable]
                crossings.append({
                    "fitted_rate_tail": tail, "favorable_chemistry": favorable,
                    "first_tested_n_at_1x": {
                        unit: next((r["n"] for r in series
                                    if (r["gpu_gibbs_over_chemical"][unit] or 0) >= 1), None)
                        for unit in ("usd", "wall_plug_j")
                    },
                    "first_tested_n_at_10x_on_any_axis": next(
                        (r["n"] for r in series
                         if r["numerical_screen_vs_gibbs"]["meets_10x_any_unit"]), None
                    ),
                })
        groups.append({"group": identity, "anchors": anchors, "model_rows": curves,
                       "first_on_grid_crossings": crossings})
    chemistry_curves = []
    for family in ("planted-dense", "planted-scalar-equality"):
        for k in (64, 256):
            for n in SIZES:
                for favorable in (False, True):
                    chemistry, physics = chemical_search(n, k, family, favorable)
                    report = chemistry.report()
                    chemistry_curves.append({
                        "family": family, "n": n, "k": k, "favorable": favorable,
                        "chemistry": report, "physics": physics,
                        "exact_unary_zero_alternative": priced_bypass(n, k, report),
                    })
    return {
        "status": "conditional fits with empirical timing/hit inputs" if groups else "awaiting matched GPU input",
        "n_grid": SIZES, "modeled_gpu_hourly_usd": gpu_hourly_usd,
        "modeled_gpu_wall_watts": wall_w, "groups": groups,
        "staged_chemical_curves": chemistry_curves,
        "wall_plug_is_assumed": True, "strongest_fixture_alternative": "verified unary-zero bypass",
    }


def bypass_replay():
    """Measure the stronger fixture-specific control on CPU, no CUDA imports."""
    from . import gpu_potts_measure as measured

    rows = []
    for n, k, dense in ((96, 64, False), (128, 256, False), (96, 64, True)):
        case = measured.instance(n, k, 7, dense)
        started = time.perf_counter()
        first = zero_unary_verified(case)
        for _ in range(31):
            out = zero_unary_verified(case)
        seconds = (time.perf_counter() - started) / 32
        if out != first or out != case.planted:
            raise ArithmeticError("exact fixture shortcut did not return the verified planted target")
        rows.append({"n": n, "k": k, "dense": dense, "case_sha256": case.digest(),
                     "average_host_seconds_with_check": seconds, "repeats": 32})
    return rows


def audit(gpu_rows=(), gpu_hourly_usd=0.60, wall_w=40):
    return {
        "bulk_magnetization": [bulk_ising_row(name) for name in CASES],
        "bulk_codebook": bulk_codebook_rows(),
        "crossover": crossover(gpu_rows, gpu_hourly_usd, wall_w),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--gpu-measurements", type=Path, action="append", default=[])
    parser.add_argument("--modeled-gpu-usd-per-hour", type=float, default=0.60)
    parser.add_argument("--modeled-wall-w", type=float, default=40)
    parser.add_argument("--bypass-replay", action="store_true")
    args = parser.parse_args()
    source_hashes = {}
    rows = []
    for path in args.gpu_measurements:
        source_hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        rows.extend(read_gpu_rows(path))
    result = audit(rows, args.modeled_gpu_usd_per_hour, args.modeled_wall_w)
    result["gpu_measurement_sha256"] = source_hashes
    if args.bypass_replay:
        result["exact_planted_bypass_replay"] = bypass_replay()
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
