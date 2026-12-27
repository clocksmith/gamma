"""Development simulation of shared-bath categorical redox readout."""

import argparse
import hashlib
import json
import math
import random
import struct
from dataclasses import asdict, dataclass, replace
from pathlib import Path

from ..autonomous import layout_cases, layout_model

ELECTRON_CHARGE_C = 1.602176634e-19
FREQUENCIES_HZ = (1000, 5000, 20000, 100000, 250000, 500000)
TRANSFER_COEFFICIENTS = (0.5, 1.0)
ROOT = Path(__file__).resolve().parents[1] / "autonomous"


@dataclass(frozen=True)
class Bath:
    thermal_v: float = 0.0257
    transfer_coefficient: float = 0.5
    capacitance_f: float = 0.4e-12
    drive_tau_s: float = 2e-6
    exchange_a: float = 4e-12
    total_current_a: float = 80e-9
    electrode_offset_sd_v: float = 0.002
    cottrell_start_s: float = 1e-6
    mass_rate_s_inv: float = 3e5
    surface_inventory_c: float = 2e-13
    bulk_to_surface_volume: float = 20.0
    bulk_refresh_s: float = 0.002
    photon_detection_per_electron: float = 2e-7
    duty: float = 0.5
    overpotential_limit_v: float = 0.8
    drive_bias_v: float = 0.25
    steps: int = 20
    warmup_pulses: int = 1

    def __post_init__(self):
        positive = (self.thermal_v, self.capacitance_f, self.drive_tau_s, self.exchange_a,
                    self.total_current_a, self.cottrell_start_s, self.surface_inventory_c,
                    self.bulk_to_surface_volume, self.bulk_refresh_s, self.overpotential_limit_v)
        if any(not math.isfinite(value) or value <= 0 for value in positive):
            raise ValueError("invalid bath parameter")
        nonnegative = (self.electrode_offset_sd_v, self.mass_rate_s_inv, self.drive_bias_v)
        if any(not math.isfinite(value) or value < 0 for value in nonnegative):
            raise ValueError("invalid drive or diffusion parameter")
        if not (0 < self.transfer_coefficient <= 1 and 0 < self.duty < 1
                and 0 < self.photon_detection_per_electron <= 1
                and self.steps >= 2 and self.warmup_pulses >= 0):
            raise ValueError("invalid pulse, transfer or detection parameter")

    @property
    def volts_per_nat(self):
        return self.thermal_v / self.transfer_coefficient


@dataclass(frozen=True)
class Codebook:
    example_id: str
    k: int
    patch_counts: tuple
    reference_logits: tuple
    truth: int


def _digest(obj):
    return hashlib.sha256(json.dumps(obj, separators=(",", ":")).encode()).hexdigest()


def _region_counts(layout, top, left, width):
    counts = [0] * 16
    for y in range(top - 1, top + 2):
        for x in range(left - 1, left + width):
            index = y * layout_model.COLS + x
            lower = index + layout_model.COLS
            code = int(layout[index:index + 2] + layout[lower:lower + 2], 2)
            counts[code] += 1
    return tuple(counts)


def layout_codebook(layout, k):
    """Enumerate all completions of a fixed two-row local region."""
    if k not in (64, 256):
        raise ValueError("expected a 64- or 256-way layout codebook")
    width = (k.bit_length() - 1) // 2
    top, left = 2, 6
    indices = tuple((top + y) * layout_model.COLS + left + x
                    for y in range(2) for x in range(width))
    truth = int("".join(layout[index] for index in indices), 2)
    feature_rows = []
    for label in range(k):
        candidate = list(layout)
        for index, bit in zip(indices, format(label, f"0{len(indices)}b")):
            candidate[index] = bit
        feature_rows.append(_region_counts("".join(candidate), top, left, width))
    return tuple(feature_rows), truth


def fitted_heads(max_cases_per_file=2):
    """Recreate an existing Gamma fit, retaining disjoint evaluation files."""
    if max_cases_per_file < 1:
        raise ValueError("at least one crop per file is required")
    training = layout_cases.training()
    fitted = layout_model.fit(training)
    weights = tuple(weight / layout_model.SCORE_SCALE for weight in fitted.patch_weights)
    heads = []
    for family, filenames in layout_cases.EVAL.items():
        for filename in filenames:
            crops = tuple(layout_cases.crops(filename))
            indices = sorted({len(crops) * i // max_cases_per_file
                              for i in range(max_cases_per_file)})
            for index in indices:
                for k in (64, 256):
                    counts, truth = layout_codebook(crops[index], k)
                    logits = tuple(math.fsum(c * w for c, w in zip(row, weights)) for row in counts)
                    heads.append(Codebook(f"{family}/{filename}/{index}", k, counts, logits, truth))
    files = (*layout_cases.TRAIN, *(name for names in layout_cases.EVAL.values() for name in names),
             "layout_cases.py", "layout_model.py")
    return weights, heads, {
        "model": "Gamma autonomous.layout_model.fit",
        "training_layouts": len(training),
        "train_files": layout_cases.TRAIN,
        "evaluation_files": layout_cases.EVAL,
        "file_sha256": {name: hashlib.sha256((ROOT / name).read_bytes()).hexdigest()
                        for name in files},
        "training_sha256": _digest(training),
        "patch_weights_int": fitted.patch_weights,
        "patch_weights_sha256": _digest(fitted.patch_weights),
        "score_scale": layout_model.SCORE_SCALE,
        "evaluation_case_ids": sorted({head.example_id for head in heads}),
        "codebook_sha256": _digest([(h.example_id, h.k, h.patch_counts, h.truth) for h in heads]),
    }


def optical_weights(weights, calibrated=True):
    """Encode centered signed weights as a difference of passive intensities."""
    midpoint = (min(weights) + max(weights)) / 2
    span = max(1e-12, max(abs(weight - midpoint) for weight in weights))
    decoded = []
    for weight in weights:
        normalized = (weight - midpoint) / span
        if calibrated:
            # Bounded transmissions encoded by inverse Beer–Lambert depths.
            plus, minus = 0.5 + 0.4 * normalized, 0.5 - 0.4 * normalized
            plus_depth, minus_depth = -math.log(plus), -math.log(minus)
            represented = (math.exp(-plus_depth) - math.exp(-minus_depth)) / 0.8
        else:
            # If depth itself is proportional to weight, intensity is nonlinear.
            plus_depth, minus_depth = max(-normalized, 0), max(normalized, 0)
            represented = math.exp(-plus_depth) - math.exp(-minus_depth)
        decoded.append(midpoint + span * represented)
    return tuple(decoded)


def normalize(weights):
    total = math.fsum(weights)
    return tuple(w / total for w in weights) if total else None


def fp16_softmax(logits):
    maximum = max(logits)
    shifted = tuple(v - maximum for v in logits)
    rounded = (struct.unpack("<e", struct.pack("<e", v))[0] for v in shifted)
    return normalize(tuple(math.exp(v) for v in rounded))


def kl(p, q):
    if q is None or any(a > 0 and b == 0 for a, b in zip(p, q)):
        return None
    return max(0.0, math.fsum(a * math.log(a / b) for a, b in zip(p, q) if a))


def tv(p, q):
    if q is None:
        return None
    return 0.5 * math.fsum(abs(a - b) for a, b in zip(p, q))


def solve_pulse(logits, hz, bath=Bath(), lot_seed=0):
    """Integrate surface depletion and shared-node charge using implicit steps.

    Rail voltage is the first-order solution of a driver RC. Each BV flux is
    first order in the relevant surface species. A scalar implicit bath solve
    closes total current, including the sum of the double-layer currents.
    """
    if not 2 <= len(logits) or any(not math.isfinite(value) for value in logits) or hz <= 0:
        raise ValueError("invalid logits or pulse frequency")
    k = len(logits)
    dt_on = bath.duty / (hz * bath.steps)
    dt_off = (1 - bath.duty) / (hz * bath.steps)
    rng = random.Random(lot_seed)
    offsets = tuple(rng.gauss(0, bath.electrode_offset_sd_v) for _ in logits)
    peak = max(logits)
    requested = tuple(bath.drive_bias_v + bath.volts_per_nat * (v - peak) for v in logits)
    limit = bath.overpotential_limit_v
    drive = tuple(min(limit, max(-limit, v)) for v in requested)
    clipped = sum(a != b for a, b in zip(drive, requested))
    rail = (0.0,) * k
    surface = (1.0,) * k
    bulk = 1.0
    potential = 0.0
    detected = [0.0] * k
    net_charge = [0.0] * k
    residual = 0.0
    forward_charge = 0.0
    max_current_error = 0.0
    peak_cell_voltage = 0.0
    bath_cap = k * bath.capacitance_f
    alpha = bath.transfer_coefficient / bath.thermal_v
    beta = (1 - bath.transfer_coefficient) / bath.thermal_v

    def step(target, applied, dt, elapsed, collect):
        nonlocal rail, surface, bulk, potential, residual, forward_charge, max_current_error
        nonlocal peak_cell_voltage
        relax = -math.expm1(-dt / bath.drive_tau_s)
        move = tuple(relax * (goal - old) for old, goal in zip(rail, target))
        rail = tuple(a + b for a, b in zip(rail, move))
        reference = potential + math.fsum(move) / k
        charge_ratio = dt / bath.surface_inventory_c
        mass_rate = bath.mass_rate_s_inv * math.sqrt(
            bath.cottrell_start_s / (elapsed + bath.cottrell_start_s)
        )
        mass_step = dt * mass_rate
        source = tuple(old + mass_step * bulk for old in surface)
        forward_scale = tuple(bath.exchange_a * math.exp(alpha * (v + o))
                              for v, o in zip(rail, offsets))
        reverse_scale = tuple(bath.exchange_a * math.exp(-beta * (v + o))
                              for v, o in zip(rail, offsets))

        def flux(v, keep=False):
            common_f = math.exp(-alpha * v)
            common_r = math.exp(beta * v)
            net = 0.0
            surfaces, currents, net_currents = [], [], []
            for available, f, r in zip(source, forward_scale, reverse_scale):
                f *= common_f
                r *= common_r
                population = (available + 2 * charge_ratio * r) / (
                    1 + mass_step + charge_ratio * (f + r)
                )
                current = population * f
                signed_current = current - (2 - population) * r
                net += signed_current
                if keep:
                    surfaces.append(population)
                    currents.append(current)
                    net_currents.append(signed_current)
            mismatch = bath_cap * (v - reference) / dt - net + applied
            return mismatch, surfaces, currents, net_currents

        low, high = reference - 0.8, reference + 0.8
        if flux(low)[0] > 0 or flux(high)[0] < 0:
            raise ArithmeticError("shared node voltage root is outside compliance model")
        for _ in range(27):
            middle = (low + high) / 2
            if flux(middle)[0] > 0:
                high = middle
            else:
                low = middle
        potential = (low + high) / 2
        peak_cell_voltage = max(peak_cell_voltage, max(abs(v - potential) for v in rail))
        mismatch, surface, currents, net_currents = flux(potential, keep=True)
        mean_surface = math.fsum(surface) / k
        bulk = (bulk + dt / bath.bulk_refresh_s
                + mass_step * mean_surface / bath.bulk_to_surface_volume) / (
                    1 + dt / bath.bulk_refresh_s + mass_step / bath.bulk_to_surface_volume
                )
        if collect:
            residual += mismatch * dt
            max_current_error = max(max_current_error, abs(mismatch))
            forward_charge += math.fsum(currents) * dt
            for i, current in enumerate(currents):
                detected[i] += current * dt * bath.photon_detection_per_electron / ELECTRON_CHARGE_C
                net_charge[i] += net_currents[i] * dt

    for pulse in range(bath.warmup_pulses + 1):
        for i in range(bath.steps):
            step(drive, bath.total_current_a, dt_on, (i + 1) * dt_on,
                 collect=pulse == bath.warmup_pulses)
        if pulse < bath.warmup_pulses:
            for i in range(bath.steps):
                step((0.0,) * k, 0.0, dt_off, (i + 1) * dt_off, collect=False)
    return {
        "means": tuple(detected),
        "conditional_distribution": normalize(detected),
        "p_detect": -math.expm1(-math.fsum(detected)),
        "forward_charge_c": forward_charge,
        "net_faradaic_charge_c": math.fsum(net_charge),
        "negative_net_channels": sum(q < 0 for q in net_charge),
        "net_current_distribution": normalize(net_charge) if min(net_charge) >= 0 else None,
        "charge_balance_residual_c": residual,
        "max_current_residual_a": max_current_error,
        "terminal_bath_v": potential,
        "peak_cell_voltage_v": peak_cell_voltage,
        "exceeds_cell_voltage_limit": peak_cell_voltage > limit,
        "terminal_bulk_fraction": bulk,
        "terminal_min_surface_fraction": min(surface),
        "clipped_drive_channels": clipped,
    }


def poisson(mean, rng):
    """Poisson from independent bounded-intensity pieces using Knuth draws."""
    if not math.isfinite(mean) or mean < 0:
        raise ValueError("invalid Poisson mean")
    pieces = max(1, math.ceil(mean / 25))
    threshold = math.exp(-mean / pieces)
    count = 0
    for _ in range(pieces):
        cumulative = rng.random()
        while cumulative > threshold:
            count += 1
            cumulative *= rng.random()
    return count


def categorical(weights, rng):
    threshold = rng.random() * math.fsum(weights)
    for index, weight in enumerate(weights):
        threshold -= weight
        if threshold < 0:
            return index
    return len(weights) - 1


def task_probability(distribution, head):
    """Probability of <=1 incorrect hidden layout cell."""
    return math.fsum(p for label, p in enumerate(distribution)
                     if (label ^ head.truth).bit_count() <= 1)


def compare(head, weights, hz, bath, lot_seed, draws, calibrated=True):
    p = fp16_softmax(head.reference_logits)
    w = optical_weights(weights, calibrated=calibrated)
    optical_logits = tuple(math.fsum(c * weight for c, weight in zip(row, w))
                           for row in head.patch_counts)
    result = solve_pulse(optical_logits, hz, bath, lot_seed)
    q = result.pop("conditional_distribution")
    net_distribution = result.pop("net_current_distribution")
    means = result.pop("means")
    rng = random.Random(1000003 * lot_seed + int(hz) + head.k)
    detected_counts = tuple(poisson(draws * mean, rng) for mean in means)
    histogram = normalize(detected_counts)
    digital_count = sum((categorical(p, rng) ^ head.truth).bit_count() <= 1
                        for _ in range(draws))
    redox_count = 0
    pulses_detected = 0
    for _ in range(draws):
        if rng.random() < result["p_detect"]:
            pulses_detected += 1
            redox_count += (categorical(q, rng) ^ head.truth).bit_count() <= 1
    return {
        "example_id": head.example_id, "k": head.k, "hz": hz, "lot_seed": lot_seed,
        "volts_per_nat": bath.volts_per_nat,
        "calibrated_differential_weights": calibrated,
        "kl_fp16_to_expected": kl(p, q),
        "tv_fp16_to_expected": tv(p, q),
        "fp16_reference_distribution": p,
        "expected_forward_event_distribution": q,
        "tv_fp16_to_net_charge_distribution": tv(p, net_distribution),
        "pooled_shot_histogram_tv": tv(p, histogram),
        "pooled_shot_histogram_kl": kl(p, histogram),
        "decoded_pulses": pulses_detected,
        "detected_events_for_histogram": sum(detected_counts),
        "pulses_priced": draws,
        "fp16_layout_pass_rate": task_probability(p, head),
        "chemical_conditional_layout_pass_rate": task_probability(q, head),
        "chemical_per_pulse_layout_pass_rate": result["p_detect"] * task_probability(q, head),
        "fp16_layout_pass_rate_sampled": digital_count / draws,
        "chemical_layout_pass_rate_sampled": redox_count / draws,
        **result,
    }


def audit(cases_per_file=2, draws=128):
    if draws < 1:
        raise ValueError("draw count must be positive")
    weights, heads, provenance = fitted_heads(cases_per_file)
    rows = [
        compare(head, weights, hz, Bath(transfer_coefficient=alpha), lot, draws)
        for head in heads for alpha in TRANSFER_COEFFICIENTS for hz in FREQUENCIES_HZ
        for lot in (19, 41)
    ]
    optical_ablation = [
        compare(head, weights, 1000, Bath(), 19, draws, calibrated=False) for head in heads
    ]
    return {"evidence": "CPU development simulation", "provenance": provenance,
            "bath_scenario": asdict(Bath()), "rows": rows, "passive_optical_ablation": optical_ablation}


def device_sensitivity(draws=128):
    """Follow up the fidelity failure with independent driver and supply changes."""
    weights, heads, provenance = fitted_heads(1)
    refined = replace(Bath(), steps=80)
    variants = {
        "baseline_20_steps": Bath(),
        "baseline_80_steps": refined,
        "faster_driver": replace(refined, drive_tau_s=0.1e-6),
        "higher_surface_inventory": replace(refined, surface_inventory_c=2e-11),
        "faster_and_higher_inventory": replace(
            refined, drive_tau_s=0.1e-6, surface_inventory_c=2e-11,
        ),
    }
    rows = [
        compare(head, weights, hz, bath, 19, draws) | {"variant": variant}
        for head in heads[:2] for hz in (1000, 20000, 500000)
        for variant, bath in variants.items()
    ]
    return {"evidence": "unpriced device and numerical sensitivity",
            "provenance": provenance, "variants": {k: asdict(v) for k, v in variants.items()},
            "rows": rows}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cases-per-file", type=int, default=2)
    parser.add_argument("--draws", type=int, default=128)
    parser.add_argument("--followup", action="store_true",
                        help="replay numerical convergence and device sensitivities")
    args = parser.parse_args()
    result = device_sensitivity(args.draws) if args.followup else audit(args.cases_per_file, args.draws)
    print(json.dumps(result, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
