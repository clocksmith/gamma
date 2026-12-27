"""CPU-only sensitivity ledger for a sealed categorical redox sampler.

The default rows use a synthetic delivery contract. All unsourced pricing,
circuit, noise and yield parameters are assumptions, not physical evidence.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from itertools import product
import argparse
import json
import math

E_CHARGE_C = 1.602176634e-19
THERMAL_V = 0.0257
J_PER_KWH = 3_600_000
SECONDS_PER_HOUR = 3600


def exclusive_probabilities(logits: tuple[float, ...]) -> tuple[float, tuple[float, ...]]:
    """P(exactly one) and its conditional categorical law for independent sites."""
    if not logits or not all(map(math.isfinite, logits)):
        raise ValueError("need finite logits")
    peak = max(logits)
    weights = [math.exp(logit - peak) for logit in logits]
    weight_sum = math.fsum(weights)
    log_p_one = peak + math.log(weight_sum) - math.fsum(
        max(logit, 0) + math.log1p(math.exp(-abs(logit))) for logit in logits
    )
    return math.exp(log_p_one), tuple(weight / weight_sum for weight in weights)


def uniform_one_hot_probability(k: int) -> float:
    """Best independent-site one-hot probability for a uniform categorical law."""
    if k < 2:
        raise ValueError("need at least two categories")
    return math.exp((k - 1) * math.log1p(-1 / k))


def delivery_probability(draws: int, target_count: int, per_target: float) -> float:
    """Coupon-collection probability for an exact target set, with other outcomes."""
    if not (draws >= 0 and target_count > 0 and 0 <= per_target * target_count <= 1):
        raise ValueError("invalid delivery workload")
    mass = [1.0] + [0.0] * target_count
    for draw in range(1, draws + 1):
        for j in range(min(draw, target_count), 0, -1):
            mass[j] = (
                mass[j] * (1 - (target_count - j) * per_target)
                + mass[j - 1] * (target_count - j + 1) * per_target
            )
        mass[0] *= 1 - target_count * per_target
    return min(1.0, mass[-1])


def verified_unique(candidates: list[int], targets: frozenset[int]) -> frozenset[int]:
    """Exact silicon predicate for the synthetic target-ID fixture."""
    return frozenset(z for z in candidates if z in targets)


@dataclass(frozen=True)
class Workload:
    k: int
    updates: int = 96
    draws: int = 8192
    targets: int = 4
    total_target_mass: float = 0.0008
    fp16_features: int = 32
    silicon_checks_per_second: float = 100e6
    system_abort: float = 0.001

    def __post_init__(self) -> None:
        if not (
            self.k >= 2 and self.updates >= 1 and self.draws >= 1
            and self.targets >= 1 and 0 <= self.total_target_mass <= 1
            and self.fp16_features > 0 and self.silicon_checks_per_second > 0
            and 0 <= self.system_abort < 1
        ):
            raise ValueError("invalid workload")


@dataclass(frozen=True)
class Redox:
    gap_nm: float = 50
    diffusion_m2_s: float = 7e-10
    cavities: int = 4096
    readout_hz: float = 180_000
    parallel_readout_channels: int = 4096
    tia_w: float = 0.100
    whole_chip_cap_w: float | None = None
    adc_j_per_conversion: float = 2e-12
    dac_j_per_update: float = 3e-12
    routing_j_per_cavity: float = 5e-12
    logit_j_per_flop: float = 1e-12
    digital_s_per_round: float = 0.5e-6
    control_w: float = 0.05
    wall_efficiency: float = 0.85
    mol: int = 100
    electron_transfer_m_s: float = 0.1
    adsorption_retardation: float = 1.0
    read_frames: int = 1
    event_fano: float = 1.0
    input_noise_a_sqrt_hz: float = 5e-15
    residual_drift_v: float = 0.001
    drift_v_per_cycle: float = 1e-8
    calibration_interval: int = 1000
    fouling_per_cycle: float = 1e-6
    electrode_area_um2: float = 1.0
    double_layer_f_m2: float = 0.2
    drive_v: float = 0.2
    logits_range_thermal: float = 12
    dac_bits: int = 8
    fab_prep_j: float = 1e3
    fab_prep_usd: float = 100
    reuse: int = 1_000_000
    calibration_j: float = 1e-5
    calibration_s: float = 10e-6
    calibration_usd: float = 0
    verification_j_per_candidate: float = 10e-12
    output_j_per_candidate: float = 20e-12
    operations_usd_per_hr: float = 0.1
    electricity_usd_per_kwh: float = 0.10
    reset_s: float = 1e-6
    exclusive_coupler: bool = True
    target_mass_retention: float = 1.0

    def __post_init__(self) -> None:
        if not (
            self.gap_nm > 0 and self.diffusion_m2_s > 0 and self.cavities > 0
            and self.readout_hz > 0 and 0 < self.parallel_readout_channels <= self.cavities
            and 0 <= self.tia_w <= 0.1 and self.mol > 0 and self.reuse > 0
            and 0 < self.wall_efficiency <= 1 and self.read_frames > 0
            and self.electron_transfer_m_s > 0 and self.adsorption_retardation >= 1
            and self.calibration_interval > 0 and self.dac_bits > 0
            and self.electrode_area_um2 > 0 and self.double_layer_f_m2 > 0
            and 0 <= self.target_mass_retention <= 1
            and (self.whole_chip_cap_w is None or self.whole_chip_cap_w > self.control_w)
        ):
            raise ValueError("invalid redox configuration")
        nonnegative = (
            self.adc_j_per_conversion, self.dac_j_per_update, self.routing_j_per_cavity,
            self.logit_j_per_flop, self.digital_s_per_round, self.control_w, self.event_fano,
            self.input_noise_a_sqrt_hz, self.residual_drift_v, self.drift_v_per_cycle,
            self.fouling_per_cycle, self.drive_v, self.logits_range_thermal, self.fab_prep_j,
            self.fab_prep_usd, self.calibration_j, self.calibration_s, self.calibration_usd, self.reset_s,
            self.verification_j_per_candidate, self.output_j_per_candidate,
            self.operations_usd_per_hr, self.electricity_usd_per_kwh,
        )
        if any(not math.isfinite(x) or x < 0 for x in nonnegative):
            raise ValueError("invalid cost, latency or error term")


@dataclass(frozen=True)
class GPU:
    name: str = "H100 SXM"
    hbm_bytes_per_s: float = 3.35e12
    dense_fp16_flops_per_s: float = 989e12
    hbm_efficiency: float = 0.65
    tensor_efficiency: float = 0.35
    categorical_lanes_per_s: float = 250e9
    launch_s_per_update: float = 0.25e-6
    wall_w: float = 800
    usd_per_hour_excluding_electricity: float = 2.0
    electricity_usd_per_kwh: float = 0.10
    init_s: float = 5e-6
    verification_s_per_candidate: float = 1 / 800e6
    result_metadata_bytes: int = 16


B200 = GPU(name="B200 sensitivity", hbm_bytes_per_s=8e12,
           dense_fp16_flops_per_s=2.25e15, wall_w=1200,
           usd_per_hour_excluding_electricity=3.0)


def _ledger(joules: dict[str, float], dollars: dict[str, float], seconds: float,
            workload: Workload, retained_mass: float) -> dict:
    per_target = workload.total_target_mass * retained_mass / workload.targets
    p_deliver = delivery_probability(workload.draws, workload.targets, per_target)
    p_retry = 1 - (1 - workload.system_abort) * p_deliver
    denom = workload.targets * (1 - workload.system_abort) * p_deliver
    return {
        "terms_j": joules, "terms_usd": dollars, "seconds_per_attempt": seconds,
        "candidates_checked": workload.draws, "required_unique": workload.targets,
        "conditional_expected_unique": workload.targets if p_deliver else None,
        "expected_delivered_unique": denom, "p_retry": p_retry,
        "j_per_verified": math.fsum(joules.values()) / denom if denom else None,
        "usd_per_verified": math.fsum(dollars.values()) / denom if denom else None,
        "verified_per_j": denom / math.fsum(joules.values()) if math.fsum(joules.values()) else None,
        "seconds_per_verified": seconds / denom if denom else None,
        "seconds_per_success": seconds / ((1 - workload.system_abort) * p_deliver)
        if p_deliver else None,
    }


def physics(config: Redox) -> dict:
    h = config.gap_nm * 1e-9
    tau = h**2 / (2 * config.diffusion_m2_s)
    # One electron per complete shuttle at one electrode; finite surface rate
    # and adsorption are separate, configurable penalties.
    cycle_s = 2 * (tau + h / config.electron_transfer_m_s) * config.adsorption_retardation
    dwell = config.read_frames / config.readout_hz
    log_survival = -config.fouling_per_cycle * (config.reuse - 1) / 2
    mobile_mol = config.mol * math.exp(log_survival)
    events = mobile_mol * dwell / cycle_s
    current = E_CHARGE_C * events / dwell
    event_cv = math.sqrt(config.event_fano / events) if events else math.inf
    # Occupancy variation is a separate optional noise interpretation. A fixed,
    # sealed inventory does not have open-reservoir Poisson exchange noise.
    occupancy_cv = 1 / math.sqrt(mobile_mol) if mobile_mol else math.inf
    tia_cv = config.input_noise_a_sqrt_hz / (math.sqrt(2 * dwell) * current) if current else math.inf
    stochastic_v = THERMAL_V * math.hypot(event_cv, tia_cv)
    voltage_span = THERMAL_V * config.logits_range_thermal
    lsb = voltage_span / (2**config.dac_bits - 1)
    drift = config.residual_drift_v + config.drift_v_per_cycle * (config.calibration_interval - 1)
    abs_error = lsb / 2 + drift
    capacitance = config.double_layer_f_m2 * config.electrode_area_um2 * 1e-12
    return {
        "diffusion_leg_s": tau, "redox_cycle_s": cycle_s, "dwell_s": dwell,
        "end_life_mobile_fraction": math.exp(-config.fouling_per_cycle * (config.reuse - 1)),
        "mid_life_mobile_molecules": mobile_mol, "count_event_cv": event_cv,
        "open_like_occupancy_cv": occupancy_cv, "tia_input_cv": tia_cv,
        "stochastic_logit_equivalent_v": stochastic_v, "dac_lsb_v": lsb,
        "max_drift_v": drift, "bounded_drift_quantization_tv": math.tanh(abs_error / (2 * THERMAL_V)),
        "single_electron_counter_voltage_v": E_CHARGE_C / capacitance,
        "counter_capacitance_for_one_thermal_step_f": E_CHARGE_C / THERMAL_V,
        "counter_electrons_per_thermal_step": THERMAL_V * capacitance / E_CHARGE_C,
        "one_hot_gap_v_for_1pct_overoccupancy_k64": THERMAL_V * math.log(63 * 99),
        "one_hot_gap_v_for_1pct_overoccupancy_k256": THERMAL_V * math.log(255 * 99),
        "single_electrode_current_a": current, "counted_electrons_per_dwell": events,
        "tia_per_channel_w_if_fully_parallel": config.tia_w / config.cavities,
    }


def redox_ledger(workload: Workload, config: Redox) -> dict:
    perf = physics(config)
    groups = config.cavities // workload.k
    if not groups:
        raise ValueError("a categorical bank needs K physical cavities")
    # One sizing scenario assumes uniform conditionals. Other logits can have
    # different one-hot yield. Perfect repacking after rejection is optimistic.
    accept = 1.0 if config.exclusive_coupler else uniform_one_hot_probability(workload.k)
    active = groups * workload.k
    rounds = math.ceil(workload.draws / groups) * workload.updates / accept
    slots = math.ceil(active / config.parallel_readout_channels)
    acquisition = slots * perf["dwell_s"]
    analog_conversions = active * config.read_frames
    conduction = config.drive_v * perf["single_electrode_current_a"] * acquisition * active
    capacitance = config.double_layer_f_m2 * config.electrode_area_um2 * 1e-12
    routing = active * (config.routing_j_per_cavity + capacitance * config.drive_v**2)
    digital_j = routing + active * (
        config.dac_j_per_update + 2 * workload.fp16_features * config.logit_j_per_flop
    )
    acquisition_j = config.tia_w * acquisition + analog_conversions * config.adc_j_per_conversion
    acquisition_w = config.control_w + (acquisition_j + conduction) / acquisition
    check_j = config.verification_j_per_candidate + config.output_j_per_candidate
    check_s = workload.draws / workload.silicon_checks_per_second
    digital_s = config.digital_s_per_round
    if config.whole_chip_cap_w is not None:
        if acquisition_w > config.whole_chip_cap_w:
            raise ValueError("analog acquisition exceeds the whole-chip cap")
        available_w = config.whole_chip_cap_w - config.control_w
        digital_s = max(digital_s, digital_j / available_w)
        check_s = max(check_s, workload.draws * check_j / available_w)
    seconds = rounds * (
        acquisition + digital_s + config.reset_s + config.calibration_s / config.calibration_interval
    ) + check_s
    digital_w = config.control_w + (digital_j / digital_s if digital_s else math.inf)
    check_w = config.control_w + workload.draws * check_j / check_s
    scale = 1 / config.wall_efficiency
    joules = {
        "fab_prep_amort": rounds * config.fab_prep_j / config.reuse,
        "cal": rounds * config.calibration_j / config.calibration_interval,
        "drive_anneal": scale * (config.control_w * seconds + rounds * (conduction + digital_j)),
        "enrich": 0.0,
        "readout": scale * (acquisition_j * rounds + workload.draws * config.output_j_per_candidate),
        "sil_check": scale * workload.draws * config.verification_j_per_candidate,
    }
    electricity = config.electricity_usd_per_kwh / J_PER_KWH
    dollars = {term: value * electricity for term, value in joules.items()}
    dollars["fab_prep_amort"] = rounds * config.fab_prep_usd / config.reuse
    dollars["cal"] += rounds * config.calibration_usd / config.calibration_interval
    dollars["drive_anneal"] += config.operations_usd_per_hr * seconds / SECONDS_PER_HOUR
    row = _ledger(joules, dollars, seconds, workload, config.target_mass_retention)
    chip_j = config.wall_efficiency * (
        joules["drive_anneal"] + joules["readout"] + joules["sil_check"]
    )
    return row | {
        "groups": groups, "categories": workload.k, "physical_rounds_per_attempt": rounds,
        "one_hot_acceptance": accept, "local_reset_s": config.reset_s, "physics": perf,
        "acquisition_chip_w": acquisition_w, "digital_chip_w": digital_w,
        "check_chip_w": check_w, "acquisition_s_per_round": acquisition,
        "digital_s_per_round": digital_s, "average_chip_w": chip_j / seconds,
        "nonfab_average_wall_w": (chip_j * scale + joules["cal"]) / seconds,
    }


def gpu_ledger(workload: Workload, config: GPU = GPU(), *, materialize_logits: bool = False) -> dict:
    # Matched dense projection: projections use tensor cores, categorical
    # transforms, reductions and RNG use ordinary GPU execution units.
    draw_updates = workload.draws * workload.updates
    fp16_projection_flops = 2 * draw_updates * workload.k * workload.fp16_features
    hbm = config.hbm_bytes_per_s * config.hbm_efficiency
    per_update_io = 2 * workload.fp16_features + 4  # FP16 activation and category index
    if materialize_logits:
        per_update_io += 4 * workload.k  # write plus reread FP16 logits
    # Shared projection weights are assumed resident and the batch is device resident.
    projection_s = fp16_projection_flops / (config.dense_fp16_flops_per_s * config.tensor_efficiency)
    io_s = draw_updates * per_update_io / hbm
    sampling_s = draw_updates * workload.k / config.categorical_lanes_per_s
    # Favorable overlap in the resident fused path, and stream ordering for the
    # separate-GEMM path. Once-per-update overhead models a persistent launch.
    compute_s = (max(projection_s, io_s) + sampling_s) if materialize_logits else max(
        projection_s, io_s, sampling_s
    )
    check_s = workload.draws * config.verification_s_per_candidate
    state_bytes = (workload.updates * (workload.k - 1).bit_length() + 7) // 8
    output_s = workload.draws * (state_bytes + config.result_metadata_bytes) / hbm
    drive_s = config.init_s + compute_s + workload.updates * config.launch_s_per_update
    seconds = drive_s + check_s + output_s
    joules = {"fab_prep_amort": 0.0, "cal": 0.0, "drive_anneal": drive_s * config.wall_w,
              "enrich": 0.0, "readout": output_s * config.wall_w,
              "sil_check": check_s * config.wall_w}
    # Device depreciation, host and utilization are included in the hypothetical
    # capacity-rate input, with electricity separated to expose the sensitivity.
    rate = config.usd_per_hour_excluding_electricity / SECONDS_PER_HOUR
    electricity = config.electricity_usd_per_kwh / J_PER_KWH
    dollars = {
        "fab_prep_amort": 0.0, "cal": 0.0, "enrich": 0.0,
        "drive_anneal": drive_s * rate + joules["drive_anneal"] * electricity,
        "readout": output_s * rate + joules["readout"] * electricity,
        "sil_check": check_s * rate + joules["sil_check"] * electricity,
    }
    row = _ledger(joules, dollars, seconds, workload, 1.0)
    return row | {"gpu": config.name, "materialize_logits": materialize_logits,
                  "projection_s": projection_s, "io_s": io_s, "sampling_s": sampling_s}


def reduction(gpu: dict, redox: dict, metric: str) -> float | None:
    if gpu[metric] is None or redox[metric] is None or redox[metric] <= 0:
        return None
    return gpu[metric] / redox[metric]


def tenfold_headroom(config: Redox, redox: dict, gpu: dict) -> dict:
    """Remaining fabrication allocation per module after all other paid terms."""
    rounds = redox["physical_rounds_per_attempt"]
    capacity = config.reuse / rounds
    expected = redox["expected_delivered_unique"]
    if gpu["j_per_verified"] is None or gpu["usd_per_verified"] is None:
        return {}
    nonfab_j = math.fsum(v for k, v in redox["terms_j"].items() if k != "fab_prep_amort")
    nonfab_usd = math.fsum(v for k, v in redox["terms_usd"].items() if k != "fab_prep_amort")
    energy_budget = gpu["j_per_verified"] * expected / 10
    acquisition = rounds * redox["acquisition_s_per_round"]
    tia_wall_j = config.tia_w * acquisition / config.wall_efficiency
    return {
        "max_fab_prep_j_per_module": (energy_budget - nonfab_j) * capacity,
        "max_fab_prep_usd_per_module": (
            gpu["usd_per_verified"] * expected / 10 - nonfab_usd
        ) * capacity,
        "max_tia_w_with_other_runtime_terms_and_free_fab": (
            (energy_budget - (nonfab_j - tia_wall_j)) * config.wall_efficiency / acquisition
        ),
        "max_nonfab_average_wall_w": energy_budget / redox["seconds_per_attempt"],
    }


def comparison(workload: Workload, redox_config: Redox, gpu_config: GPU = GPU(),
               *, materialize_logits: bool = False) -> dict:
    redox = redox_ledger(workload, redox_config)
    gpu = gpu_ledger(workload, gpu_config, materialize_logits=materialize_logits)
    return {
        "evidence": "CPU sensitivity model; exact-set delivery uses synthetic target masses",
        "workload": asdict(workload), "redox_config": asdict(redox_config),
        "gpu_config": asdict(gpu_config), "redox": redox, "gpu": gpu,
        "tenfold_headroom": tenfold_headroom(redox_config, redox, gpu),
        "gpu_over_redox": {
            metric: reduction(gpu, redox, metric)
            for metric in ("j_per_verified", "usd_per_verified", "seconds_per_verified")
        },
    }


def canonical_payload(label: str, row: dict) -> dict:
    """Adapt a model row to the 6C scorer without changing its accounting."""
    stages = {
        "C_fab_prep": "fab_prep_amort", "C_cal": "cal", "C_drive_anneal": "drive_anneal",
        "C_enrich": "enrich", "C_readout": "readout", "C_sil_check": "sil_check",
    }
    targets = [str(z) for z in range(row["workload"]["targets"])]

    def side(ledger: dict, cycle_reuse: int) -> dict:
        costs = {}
        for term, key in stages.items():
            # Apply the number of physical cycles to the cost basis while
            # keeping the stated reusable-module life in the scorer's divisor.
            basis = cycle_reuse if key == "fab_prep_amort" else 1
            costs[term] = {"usd": ledger["terms_usd"][key] * basis,
                           "wall_plug_j": ledger["terms_j"][key] * basis}
        return {"B_reuse": cycle_reuse, "M_cand": ledger["candidates_checked"],
                "p_retry": ledger["p_retry"], "ram_output_ids": targets, "costs": costs}

    return {
        "schema": "c_verified/v1",
        "contract": {"instance_id": f"synthetic-track3-k{row['workload']['k']}-{label}",
                     "verifier_id": "synthetic-exact-target-membership-v1",
                     "output_encoding": "canonical decimal fixture ID", "target_ids": targets},
        "chemical": side(row["redox"], row["redox_config"]["reuse"]), "gpu": side(row["gpu"], 1),
    }


def case_rows() -> dict[str, dict]:
    base = Redox()
    rows = {}
    for k, gap, mol, reuse in product((64, 256), (50, 100), (20, 100), (10_000, 1_000_000)):
        for label, overrides in (
            ("optimistic-exclusive", {"exclusive_coupler": True, "fouling_per_cycle": 0.0}),
            ("independent-stress", {
                "exclusive_coupler": False, "target_mass_retention": 0.5,
                "parallel_readout_channels": 256, "adsorption_retardation": 3.0,
                "read_frames": 4,
            }),
        ):
            config = replace(base, gap_nm=gap, mol=mol, reuse=reuse, **overrides)
            rows[f"{label}-k{k}-h{gap}-m{mol}-b{reuse}"] = comparison(Workload(k=k), config)
    fast_h100 = replace(GPU(), name="H100 low-wall-power/fast categorical sensitivity",
                        wall_w=500, categorical_lanes_per_s=1e12)
    for k in (64, 256):
        for label, gpu, materialize in (
            ("h100-fused", GPU(), False), ("h100-materialized", GPU(), True),
            ("b200-fused", B200, False), ("h100-fast", fast_h100, False),
        ):
            rows[f"comparator-{label}-k{k}"] = comparison(
                Workload(k=k), replace(base, fab_prep_j=0, fab_prep_usd=0, fouling_per_cycle=0),
                gpu, materialize_logits=materialize,
            )
        whole_chip = replace(base, whole_chip_cap_w=0.1, tia_w=0.04,
                             fab_prep_j=0, fab_prep_usd=0, fouling_per_cycle=0)
        rows[f"comparator-whole-chip-100mw-k{k}"] = comparison(Workload(k=k), whole_chip)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--indent", type=int, default=2)
    parser.add_argument("--canonical", metavar="CASE",
                        help="emit one case for the c_verified/v1 scorer")
    args = parser.parse_args()
    rows = case_rows()
    if args.canonical and args.canonical not in rows:
        parser.error(f"unknown case {args.canonical!r}")
    output = canonical_payload(args.canonical, rows[args.canonical]) if args.canonical else rows
    print(json.dumps(output, indent=args.indent, sort_keys=True, allow_nan=False))
