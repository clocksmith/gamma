"""Second-order costing sensitivities for banked dynamic-comparator redox.

These scenarios price a synthetic exact-set contract through the canonical
scorer. Every hardware assumption, including fabrication/lifetime and analog
fidelity, is exercised separately from the arithmetic screen.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, replace
from itertools import product
from statistics import NormalDist
import argparse
import json
import math

from projects.chemical_inference.full_ledger.scorer import score_comparison
from projects.chemical_inference.full_ledger.track3_redox import (
    E_CHARGE_C, GPU, J_PER_KWH, Workload, canonical_payload, delivery_probability, gpu_ledger,
    uniform_one_hot_probability,
)


K_B_J_K = 1.380649e-23
SIZES = (64, 80, 96, 128, 160, 192, 256, 384, 512, 768, 1024)
LABELS = (16, 32, 64, 128, 256, 512, 1024)
GPU_DENSITY_185 = replace(GPU(), usd_per_hour_excluding_electricity=800 / 185 - 0.08)


@dataclass(frozen=True)
class Bank:
    dies: int = 256
    cavities_per_die: int = 4096
    board_w: float = 40.0
    board_usd_h: float = 0.20
    die_runtime_w: float = 0.02
    die_chip_cap_w: float = 0.1
    wall_efficiency: float = 0.85
    link_bytes_s: float = 16e9
    stream_logits: bool = False
    gap_nm: float = 50
    diffusion: float = 7e-10
    electron_transfer_m_s: float = 0.1
    molecules: int = 100
    frame_hz: float = 180_000
    frames: int = 1
    dynamic_comparator_j: float = 5e-15
    integrate_reset_j: float = 1e-12
    static_integrator_w_per_die: float = 0.0
    input_cap_f: float = 2e-15
    effective_source_ohm: float = 100e6
    input_offset_v_rms: float = 0.0005
    residual_drift_v: float = 0.001
    signal_fraction: float = 0.2
    calibrated_target_retention: float = 1.0
    exclusive_coupler: bool = True
    dac_and_routing_j: float = 8e-12
    logit_j_per_flop: float = 1e-12
    calibration_j: float = 10e-6
    calibration_s: float = 10e-6
    calibration_cycles: int = 1000
    clock_reset_s: float = 1e-6
    thermal_k: float = 298.15
    irreversible_loss_per_cycle: float = 0.0
    max_inventory_loss: float = 0.10
    max_lifetime_cycles: int = 100_000_000_000
    die_fab_usd: float = 100
    die_fab_j: float = 1000
    verification_j: float = 10e-12
    verification_hz: float = 100e6
    electricity_usd_kwh: float = 0.10

    def __post_init__(self):
        positive = (self.dies, self.cavities_per_die, self.wall_efficiency, self.link_bytes_s,
                    self.gap_nm, self.diffusion, self.electron_transfer_m_s, self.molecules,
                    self.frame_hz, self.frames, self.input_cap_f, self.effective_source_ohm,
                    self.max_lifetime_cycles, self.calibration_cycles, self.thermal_k,
                    self.verification_hz)
        if any(not math.isfinite(x) or x <= 0 for x in positive):
            raise ValueError("hardware dimensions, timing and rates must be positive")
        if not (0 < self.max_inventory_loss < 1 and self.wall_efficiency <= 1
                and 0 <= self.calibrated_target_retention <= 1 and 0 <= self.signal_fraction <= 1):
            raise ValueError("invalid loss, supply efficiency, retention or signal fraction")
        fields = (self.board_w, self.board_usd_h, self.die_runtime_w, self.die_chip_cap_w,
                  self.dynamic_comparator_j, self.integrate_reset_j, self.static_integrator_w_per_die,
                  self.input_offset_v_rms, self.residual_drift_v, self.dac_and_routing_j,
                  self.logit_j_per_flop, self.calibration_j, self.calibration_s, self.clock_reset_s,
                  self.irreversible_loss_per_cycle, self.die_fab_usd, self.die_fab_j,
                  self.verification_j, self.electricity_usd_kwh)
        if any(not math.isfinite(x) or x < 0 for x in fields):
            raise ValueError("power, noise and cost terms must be finite and nonnegative")
        if self.die_chip_cap_w <= self.die_runtime_w + self.static_integrator_w_per_die:
            raise ValueError("chip cap leaves zero dynamic budget")


def receiver(bank: Bank, k: int, max_array_error: float = 0.001) -> dict:
    if k < 2 or not 0 < max_array_error < 0.5:
        raise ValueError("invalid receiver error budget")
    lifetime = bank.max_lifetime_cycles
    if bank.irreversible_loss_per_cycle:
        loss_limit = -math.log1p(-bank.max_inventory_loss) / bank.irreversible_loss_per_cycle
        lifetime = min(lifetime, max(1, math.floor(loss_limit) + 1))
    inventory = math.exp(-bank.irreversible_loss_per_cycle * (lifetime - 1))
    gap = bank.gap_nm * 1e-9
    tau = gap**2 / (2 * bank.diffusion)
    period = 2 * (tau + gap / bank.electron_transfer_m_s)
    dwell = bank.frames / bank.frame_hz
    tau_rc = bank.input_cap_f * bank.effective_source_ohm
    rc_response = -math.expm1(-dwell / tau_rc)
    count = inventory * bank.molecules * dwell / period
    delivered_signal_e = bank.signal_fraction * count * rc_response
    k_tc_e = math.sqrt(K_B_J_K * bank.thermal_k * bank.input_cap_f) / E_CHARGE_C
    offset_e = bank.input_offset_v_rms * bank.input_cap_f / E_CHARGE_C
    drift_e = bank.residual_drift_v * bank.input_cap_f / E_CHARGE_C
    sigma_e = math.sqrt(count + k_tc_e**2 + offset_e**2)
    # A single centered threshold has half the high-low signal swing.
    margin_sigma = (delivered_signal_e / 2 - drift_e) / sigma_e
    required = -NormalDist().inv_cdf(max_array_error / k)
    return {
        "dwell_s": dwell, "shuttle_leg_s": tau, "complete_cycle_s": period,
        "effective_lifetime_cycles": lifetime, "end_life_inventory_fraction": inventory,
        "limit_loss_hazard_at_requested_lifetime": -math.log1p(-bank.max_inventory_loss)
        / max(1, bank.max_lifetime_cycles - 1),
        "rc_tau_s": tau_rc, "rc_response_fraction": rc_response, "mean_transfer_events": count,
        "contrast_e": delivered_signal_e, "ktc_e_rms": k_tc_e, "offset_e_rms": offset_e,
        "drift_equivalent_e": drift_e, "sigma_margin": margin_sigma,
        "required_sigma_margin": required, "passes_illustrative_gaussian_receiver_budget":
            margin_sigma >= required,
    }


def minimum_receiver_frames(bank: Bank, k: int, limit: int = 4096) -> int | None:
    """First frame count passing the stated Gaussian sensitivity, if in range."""
    if limit < 1:
        raise ValueError("frame limit must be positive")
    def passes(n):
        return receiver(replace(bank, frames=n), k)["passes_illustrative_gaussian_receiver_budget"]
    if not passes(limit):
        return None
    low, high = 1, limit
    while low < high:
        mid = (low+high) // 2
        if passes(mid):
            high = mid
        else:
            low = mid + 1
    return low


def cost_density(joules: float, dollars: float, seconds: float) -> float:
    """Wall watts divided by the fully loaded capacity rate in USD/hour."""
    if not all(math.isfinite(x) and x > 0 for x in (joules, dollars, seconds)):
        raise ValueError("positive finite costs and time required")
    return (joules / seconds) / (dollars * 3600 / seconds)


def densities_and_identity(chemical: dict, gpu: dict) -> dict:
    def density(arm):
        return cost_density(math.fsum(arm["terms_j"].values()),
                            math.fsum(arm["terms_usd"].values()), arm["seconds_per_attempt"])
    return {"chemical_w_per_usd_h": density(chemical), "gpu_w_per_usd_h": density(gpu),
            "density_ratio": density(chemical) / density(gpu)}


def model(work: Workload, bank: Bank, gpu_spec: GPU = GPU()) -> dict:
    front = receiver(bank, work.k)
    groups = bank.cavities_per_die // work.k
    if groups == 0:
        raise ValueError("bank contains no full K-way site")
    local_accept = 1 if bank.exclusive_coupler else uniform_one_hot_probability(work.k)
    active_die_rounds = math.ceil(work.draws / groups) * work.updates / local_accept
    bank_waves_per_update = math.ceil(work.draws / (groups * bank.dies))
    phase_count = bank_waves_per_update * work.updates / local_accept
    powered_dies = min(bank.dies, math.ceil(work.draws / groups))
    channels = active_die_rounds * bank.cavities_per_die
    integrate_j = (bank.integrate_reset_j + bank.dynamic_comparator_j) * bank.frames
    dynamic_drive_j = bank.dac_and_routing_j + 2 * work.fp16_features * bank.logit_j_per_flop
    available_w = bank.die_chip_cap_w - bank.die_runtime_w - bank.static_integrator_w_per_die
    # Separate phases include peak phase-average checks at the per-die cap.
    integrate_s = max(front["dwell_s"], integrate_j * bank.cavities_per_die / available_w)
    drive_s = dynamic_drive_j * bank.cavities_per_die / available_w
    thermal_s = integrate_s + drive_s + bank.clock_reset_s + bank.calibration_s / bank.calibration_cycles
    kernel_s = phase_count * thermal_s
    logit_bytes = channels if bank.stream_logits else 0
    state_bytes = (work.updates * (work.k - 1).bit_length() + 7) // 8
    output_bytes = work.draws * (state_bytes + 16)
    route_s = logit_bytes / bank.link_bytes_s
    output_s = output_bytes / bank.link_bytes_s
    silicon_s = work.draws / bank.verification_hz
    seconds = max(route_s, kernel_s) + output_s + silicon_s
    life = front["effective_lifetime_cycles"]
    chip_wall = 1 / bank.wall_efficiency
    joules = {
        "fab_prep_amort": active_die_rounds * bank.die_fab_j / life,
        "cal": active_die_rounds * bank.calibration_j / bank.calibration_cycles,
        "drive_anneal": bank.board_w * seconds + chip_wall * (
            powered_dies * bank.die_runtime_w * seconds + channels * dynamic_drive_j
        ),
        "enrich": 0.0,
        "readout": chip_wall * (channels * integrate_j + bank.static_integrator_w_per_die *
                               powered_dies * seconds),
        "sil_check": chip_wall * bank.verification_j * work.draws,
    }
    electricity = bank.electricity_usd_kwh / J_PER_KWH
    dollars = {key: v * electricity for key, v in joules.items()}
    dollars["fab_prep_amort"] = active_die_rounds * bank.die_fab_usd / life
    dollars["drive_anneal"] += bank.board_usd_h * seconds / 3600
    delivery = (1 - work.system_abort) * delivery_probability(
        work.draws, work.targets, work.total_target_mass * bank.calibrated_target_retention / work.targets,
    )
    chem = {"terms_j": joules, "terms_usd": dollars, "p_retry": 1 - delivery,
            "candidates_checked": work.draws, "seconds_per_attempt": seconds}
    gpu = gpu_ledger(work, gpu_spec)
    adapted = canonical_payload("banked-dynamic-comparator", {
        "workload": asdict(work), "redox": chem, "gpu": gpu, "redox_config": {"reuse": life},
    })
    verdict = score_comparison(adapted)
    identity = densities_and_identity(chem, gpu)
    ratios = verdict["gpu_over_chemical"]
    if ratios["wall_plug_j"] and ratios["usd"]:
        ratio = ratios["usd"] / ratios["wall_plug_j"]
        if not math.isclose(ratio, identity["density_ratio"], rel_tol=1e-12):
            raise ArithmeticError("cost-density identity failed")
        identity["observed_eta_usd_over_eta_j"] = ratio
    break_even = {}
    for unit, f in (("usd", bank.die_fab_usd), ("wall_plug_j", bank.die_fab_j)):
        selected = dollars if unit == "usd" else joules
        target_cost = verdict["gpu"]["C_verified"][unit] * work.targets * delivery / 10
        fixed = math.fsum(v for key, v in selected.items() if key != "fab_prep_amort")
        break_even[unit] = {
            "allowed_fab_prep_per_die": (target_cost - fixed) * life / active_die_rounds,
            "actual_fab_prep_per_die": f,
        }
    gpu_usd_target = verdict["gpu"]["C_verified"]["usd"] * work.targets * delivery / 10
    board_usd_charged = bank.board_usd_h * seconds / 3600
    nonboard_usd = math.fsum(dollars.values()) - board_usd_charged
    return {"n": work.updates, "k": work.k, "contract": adapted, "score": verdict,
            "receiver": front, "cost_density": identity, "fabrication_headroom_at_10x": break_even,
            "physical_die_rounds": active_die_rounds, "seconds_per_attempt": seconds,
            "packed_bank_waves_per_update": bank_waves_per_update, "powered_dies": powered_dies,
            "drive_phase_s": drive_s, "local_one_hot_acceptance": local_accept, "link_s": route_s,
            "raw_board_bytes_s_at_one_byte_per_conversion":
                bank.dies * bank.cavities_per_die * bank.frame_hz,
            "board_usd_h_headroom_at_10x": (gpu_usd_target - nonboard_usd) * 3600 / seconds,
            "output_bytes": output_bytes, "evidence": "sensitivity only; synthetic target mass"}


def bank_scenarios() -> dict[str, Bank]:
    base = Bank()
    return {
        "proposed_optimistic": base,
        "proposed_free_fab": replace(base, die_fab_usd=0, die_fab_j=0),
        "lifetime_1e9_host_50w": replace(base, max_lifetime_cycles=1_000_000_000, board_w=50),
        "routing_streamed": replace(base, stream_logits=True),
        "noise_and_exclusion_stress": replace(
            base, gap_nm=100, molecules=20, frames=8, exclusive_coupler=False,
            static_integrator_w_per_die=0.025, calibrated_target_retention=0.5,
            irreversible_loss_per_cycle=1e-9, stream_logits=True,
        ),
        "single_die": replace(base, dies=1),
        "receiver_sized_k1024": replace(base, frames=minimum_receiver_frames(base, 1024)),
    }


def integer_crossovers(k: int, bank: Bank, gpu_spec: GPU = GPU()) -> dict:
    """Solve the stage-wise affine model for every integer N at fixed K.

    With fixed candidate count, K, and hardware, only byte packing produces
    nonlinearity in N. Each residue class modulo eight is affine per side
    and unit. Throughput, p_retry and quality are still model assumptions.
    """
    anchors = [(model(Workload(k=k, updates=r), bank, gpu_spec),
                model(Workload(k=k, updates=r+8), bank, gpu_spec)) for r in range(1, 9)]
    results = {}
    for unit in ("usd", "wall_plug_j"):
        first = []
        limits = []
        for r, (row0, row8) in enumerate(anchors, start=1):
            g0 = row0["score"]["gpu"]["C_verified"][unit]
            c0 = row0["score"]["chemical"]["C_verified"][unit]
            if g0 is None or c0 is None:
                continue
            dg = row8["score"]["gpu"]["C_verified"][unit] - g0
            dc = row8["score"]["chemical"]["C_verified"][unit] - c0
            limits.append(max(g0/c0, dg/dc if dc > 0 else math.inf))
            if g0 >= 10*c0:
                first.append(r)
            elif dg > 10*dc:
                index = math.ceil((10*c0-g0)/(dg-10*dc))
                first.append(r+8*index)
        bound = max(limits, default=0.0)
        results[unit] = {"first_integer_n": min(first, default=None),
                         "supremum_ratio": bound if math.isfinite(bound) else None}
    return results


def check_grid(sizes=SIZES, labels=LABELS, gpu_spec: GPU = GPU(), *, exact: bool = False) -> dict:
    ans = {}
    for name, bank in bank_scenarios().items():
        rows = [model(Workload(k=k, updates=n), bank, gpu_spec) for n, k in product(sizes, labels)]
        first = {}
        for k in labels:
            by_size = sorted((x for x in rows if x["k"] == k), key=lambda row: row["n"])
            first[str(k)] = {unit: next((x["n"] for x in by_size
                                       if unit in x["score"]["passing_units"]), None)
                             for unit in ("usd", "wall_plug_j")}
        ans[name] = {
            "bank": asdict(bank), "rows": rows, "first_n_on_this_grid": first,
            "receiver_budget_pass_rows": sum(x["receiver"]["passes_illustrative_gaussian_receiver_budget"]
                                             for x in rows),
        }
        if exact:
            ans[name]["integer_n_crossover"] = {str(k): integer_crossovers(k, bank, gpu_spec)
                                                  for k in labels}
    return ans


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sizes", nargs="+", type=int, default=SIZES)
    parser.add_argument("--labels", nargs="+", type=int, default=LABELS)
    parser.add_argument("--gpu-density-185", action="store_true", help="GPU hourly-price sensitivity")
    parser.add_argument("--exact", action="store_true", help="solve for all positive integer N at fixed K")
    args = parser.parse_args()
    spec = GPU_DENSITY_185 if args.gpu_density_185 else GPU()
    print(json.dumps(check_grid(args.sizes, args.labels, spec, exact=args.exact), indent=2, sort_keys=True,
                     allow_nan=False))
