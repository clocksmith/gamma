"""Independent checks on round-two GPU logs, electrochemical limits and bulk readout."""
from __future__ import annotations

from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import argparse
import json
import math

from projects.chemical_inference.full_ledger.challenge_tracks12 import verify_file


def cottrell_budget(gap_nm: float, diffusion_m2_s: float, dwell_s: float,
                    inventory: int) -> dict:
    """Planar semi-infinite transient contrasted with finite sealed inventory."""
    if not (gap_nm > 0 and diffusion_m2_s > 0 and dwell_s > 0 and inventory > 0):
        raise ValueError("need positive geometry, times and inventory")
    gap = gap_nm * 1e-9
    count_ratio = 2 * math.sqrt(diffusion_m2_s * dwell_s / math.pi) / gap
    return {
        "shuttle_leg_s": gap**2 / (2*diffusion_m2_s),
        "semi_infinite_crosses_inventory_s": math.pi*gap**2/(4*diffusion_m2_s),
        "semi_infinite_transferred_per_inventory": count_ratio,
        "semi_infinite_electrons": inventory*count_ratio,
        "sealed_one_pass_electrons_upper": inventory,
        "requires_replenishment_or_regeneration": count_ratio > 1,
    }


def rc_integrated_gain(dwell_s: float, tau_s: float) -> tuple[float, float]:
    """Endpoint gain and mean gain over a first-order step from zero."""
    if not (dwell_s > 0 and tau_s > 0):
        raise ValueError("positive step and time constant required")
    x = dwell_s/tau_s
    attained = -math.expm1(-x)
    if x < 1e-4:
        mean = x * (0.5 - x/6 + x*x/24)
    else:
        mean = 1 - attained/x
    return attained, mean


def normalize(weights: tuple[float, ...]) -> tuple[float, ...]:
    total = math.fsum(weights)
    if total <= 0 or any(w < 0 or not math.isfinite(w) for w in weights):
        raise ValueError("need nonnegative finite mass")
    return tuple(w/total for w in weights)


def softmax(logits: tuple[float, ...]) -> tuple[float, ...]:
    top = max(logits)
    return normalize(tuple(math.exp(x-top) for x in logits))


def tv(p, q) -> float:
    if len(p) != len(q):
        raise ValueError("need identical bins")
    return math.fsum(abs(a-b) for a,b in zip(p,q))/2


def electrode_logit_variation(logits: tuple[float, ...], offsets_v: tuple[float, ...],
                              transfer_coefficients: tuple[float, ...], thermal_v: float,
                              common_overpotential_v: float) -> dict:
    """Forward-only fixed-current law with per-branch slopes and offsets."""
    if not (len(logits) == len(offsets_v) == len(transfer_coefficients) and logits
            and thermal_v > 0 and all(0 < x <= 1 for x in transfer_coefficients)):
        raise ValueError("invalid branch geometry")
    reference_alpha = 0.5
    drive = tuple(x*thermal_v/reference_alpha for x in logits)
    ideal = softmax(logits)
    alphas = transfer_coefficients
    actual = softmax(tuple(a*(v+o-common_overpotential_v)/thermal_v
                          for a,v,o in zip(alphas, drive, offsets_v)))
    dl = tuple(a*(v+o-common_overpotential_v)/thermal_v-x
               for a,v,o,x in zip(alphas, drive, offsets_v, logits))
    return {"ideal": ideal, "perturbed": actual, "tv": tv(ideal, actual),
            "tv_uniform_upper": math.tanh((max(dl)-min(dl))/4)}


def bulk_identifiability() -> dict:
    """Two histograms with the same bulk first and second moments."""
    bins = (-2, -1, 0, 1, 2)
    a = (1/8, 0, 3/4, 0, 1/8)
    b = (0, 1/2, 0, 1/2, 0)
    return {"bins": bins, "a": a, "b": b, "tv": tv(a,b),
            "moments_a": tuple(sum(z**j*p for z,p in zip(bins,a)) for j in (1,2)),
            "moments_b": tuple(sum(z**j*p for z,p in zip(bins,b)) for j in (1,2))}


def iid_tv_count(bins: int, tolerance: float, failure: float) -> int:
    """Sufficient iid budget from the union over all bin subsets."""
    if not (bins >= 2 and 0 < tolerance < 1 and 0 < failure < 1):
        raise ValueError("invalid precision contract")
    log_subsets = bins*math.log(2) + math.log1p(-(2.0**(1-bins)))
    return math.ceil((log_subsets - math.log(failure))/(2*tolerance**2))


def correlated_count(observations: int, cluster_size: int, icc: float) -> float:
    """Effective count by variance for equal exchangeable clusters."""
    if not (observations >= 0 and cluster_size >= 1 and 0 <= icc <= 1):
        raise ValueError("invalid correlation setting")
    return observations/(1+(cluster_size-1)*icc)


def extrapolate_two_points(low_n: int, low_cost: float, high_n: int, high_cost: float,
                           n: int, curvature: float = 0.0) -> float:
    """Costs with indistinguishable two-point fits and varied log curvature."""
    if not (0 < low_n < high_n and n > 0 and 0 < low_cost and 0 < high_cost):
        raise ValueError("invalid positive timing anchors")
    share = (n-low_n)/(high_n-low_n)
    log_cost = math.log(low_cost) + share*math.log(high_cost/low_cost)
    return math.exp(log_cost + curvature*(n-low_n)*(n-high_n))


def independent_interval(hits: int, trials: int) -> tuple[float, float]:
    """Wilson interval via score roots, with exact degenerate endpoints."""
    if not 0 <= hits <= trials or trials == 0:
        raise ValueError("need nonempty sequence of attempts")
    z2 = 1.959963984540054**2
    a = trials+z2
    b = -2*hits-z2
    c = hits**2/trials
    spread = math.sqrt(b*b-4*a*c)
    return (0.0 if hits == 0 else (-b-spread)/(2*a),
            1.0 if hits == trials else (-b+spread)/(2*a))


def replay_gpu_log(data: bytes) -> dict:
    lines = [json.loads(x) for x in data.splitlines() if x.strip()]
    if not lines or lines[0].get("record") != "run":
        raise ValueError("missing GPU run header")
    grouped = defaultdict(list)
    keyset = set()
    for row in lines[1:]:
        identity = (row["n"], row["k"], row["family"], row["sampler"], row["case_seed"])
        sha = row["case_sha256"]
        if identity in keyset or len(sha) != 64:
            raise ValueError("repeated instance/sampler row or invalid fixture hash")
        keyset.add(identity)
        hit_sweeps = row["first_hit_sweeps"]
        hits, trials = row["verified_hits"], row["independent_starts"]
        if not (len(hit_sweeps) == hits and
                all(0 < h <= row["sweeps"] for h in hit_sweeps) and 0 <= hits <= trials):
            raise ValueError("invalid verified hit history")
        if row["verified_unique_targets"] > hits or row["cuda_event_s"] <= 0:
            raise ValueError("invalid verified cardinality or measured runtime")
        grouped[identity[:-1]].append({
            "fixed_instance_seed": identity[-1], "hits": hits, "trials": trials,
            "wilson_95": independent_interval(hits,trials),
            "first_hit_sweep_counts": dict(Counter(hit_sweeps)),
            "kernel_s": row["cuda_event_s"],
        })
    summary = []
    for identity, fixed in sorted(grouped.items()):
        hits = sum(x["hits"] for x in fixed)
        trials = sum(x["trials"] for x in fixed)
        summary.append({"shape": identity, "fixed_cases": fixed, "hits": hits, "trials": trials,
                        "pooled_interval_descriptive_only": independent_interval(hits,trials)})
    return {"sha256": sha256(data).hexdigest(), "rows": len(keyset), "groups": summary}


def replay_gate_a_report(data: bytes) -> dict:
    """Independently reproduce conditional fidelity from each supplied distribution."""
    report = json.loads(data)
    rows = report["rows"]
    counts = Counter()
    for row in rows:
        p = row["fp16_reference_distribution"]
        q = row["expected_forward_event_distribution"]
        divergence = math.fsum(a*math.log(a/b) for a,b in zip(p,q) if a)
        distance = tv(p,q)
        if not all(math.isclose(a,b,rel_tol=1e-10,abs_tol=1e-12) for a,b in (
            (math.fsum(p),1), (math.fsum(q),1),
            (divergence,row["kl_fp16_to_expected"]), (distance,row["tv_fp16_to_expected"]),
        )):
            raise ValueError("6A forward-distribution values do not reproduce")
        in_fidelity = distance <= 0.05 and divergence <= 0.05
        compliant = not row["exceeds_cell_voltage_limit"]
        counts.update(rows=1, conditional_fidelity=in_fidelity, compliant_fidelity=in_fidelity and compliant,
                      voltage_breaches=not compliant, negative_net=bool(row["negative_net_channels"]))
    return dict(counts)


def replay_bulk_report(data: bytes) -> dict:
    """Check the bulk TV budget and independently recount projected crossings."""
    report = json.loads(data)
    histograms = []
    for row in report["bulk_magnetization"]:
        p = row["reference"]
        raw = row["nominal_bulk_with_1pct_bin_spill"]
        expected = [(1-0.001)*q+0.001/len(p) for q in raw]
        bias = tv(p,expected)
        if not math.isclose(bias,row["mean_tv"],rel_tol=1e-10,abs_tol=1e-12):
            raise ValueError("6A bulk bias does not reproduce")
        tolerance = (row["max_tv"]-bias)/(1-0.001)
        lower = iid_tv_count(len(p),tolerance,1-row["minimum_confidence"])
        if row["iid_events_sufficient"] < lower:
            raise ValueError("reported event budget too small for the declared TV bound")
        histograms.append({"case": row["instance_id"], "bias_tv": bias,
                           "independent_tv_iid_count": lower,
                           "reported_tv_plus_kl_count": row["iid_events_sufficient"]})
    curves = Counter()
    for group in report["crossover"]["groups"]:
        for row in group["model_rows"]:
            gpu = row["gpu_gibbs_over_chemical"]
            check = any(r is not None and r >= 10 for r in gpu.values())
            bypass = row["exact_unary_zero_alternative"]["digital_over_chemistry"]
            strongest = any(r is not None and r >= 10 for r in bypass.values())
            if check != row["numerical_screen_vs_gibbs"]["meets_10x_any_unit"]:
                raise ValueError("6A Gibbs crossover flag disagrees with priced ratios")
            curves.update(rows=1,favorable_gibbs_crossing=check and row["favorable_chemistry"],
                          default_gibbs_crossing=check and not row["favorable_chemistry"],
                          exact_bypass_crossing=strongest)
    return {"histograms": histograms, "crossover_counts": dict(curves)}


def sensitivity() -> dict:
    cottrell = [cottrell_budget(g,7e-10,0.5/f,100) | {"gap_nm":g,"hz":f}
                for g in (50,100) for f in (1e3,30e3,180e3)]
    rc = [{"hz": f, "gain": rc_integrated_gain(0.5/f,2e-6)}
          for f in (1e3,30e3,180e3)]
    logits = tuple(8*i/63-4 for i in range(64))
    offsets = tuple(0.002*(-1)**i for i in range(64))
    alphas = tuple(0.5+0.025*(-1)**i for i in range(64))
    return {
        "cottrell": cottrell, "rc": rc, "bulk_identifiability": bulk_identifiability(),
        "bulk_counts_iid": {str(b): iid_tv_count(b,0.02,0.05) for b in (7,9,64,256)},
        "cluster_64_observations_10000": {str(x): correlated_count(10000,64,x)
                                          for x in (0,0.01,0.05,0.25,1)},
        "slope_spread": {str(v): electrode_logit_variation(logits,offsets,alphas,0.0257,v)
                         for v in (0,0.1,0.3)},
        "two_anchor_cost_at_n256": {str(c): extrapolate_two_points(96,0.35,128,0.47,256,c)
                                    for c in (-0.0001,-0.00005,0,0.00005,0.0001)},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-sha", action="append", nargs=2, default=[], metavar=("PATH","SHA256"))
    parser.add_argument("--gpu-log", action="append", nargs=2, default=[], metavar=("PATH","SHA256"))
    parser.add_argument("--gate-a-log", action="append", nargs=2, default=[], metavar=("PATH","SHA256"))
    parser.add_argument("--bulk-log", action="append", nargs=2, default=[], metavar=("PATH","SHA256"))
    args = parser.parse_args()
    verified = {path: sha256(verify_file(Path(path),digest)).hexdigest() for path,digest in args.check_sha}
    logs = {path: replay_gpu_log(verify_file(Path(path),digest)) for path,digest in args.gpu_log}
    gate = {path: replay_gate_a_report(verify_file(Path(path),digest)) for path,digest in args.gate_a_log}
    bulk = {path: replay_bulk_report(verify_file(Path(path),digest)) for path,digest in args.bulk_log}
    print(json.dumps({"verified_sha256": verified, "independent_stress": sensitivity(),
                      "gpu_replay": logs, "gate_a_replay": gate, "bulk_replay": bulk},
                     indent=2, sort_keys=True, allow_nan=False))
