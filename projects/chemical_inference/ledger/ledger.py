#!/usr/bin/env python3
"""Candidate-task ledger for Chemical Inference (Gamma project, PICK #128).

    python3 ledger/ledger.py            write ledger/ledger.json and ledger/ledger.md
    python3 ledger/ledger.py --check    fail if the written results are out of date

Pure standard library. Every input is in parameters.json with a status and a
source. Nothing here is a measurement of chemistry: it is arithmetic on stated
numbers, most of them assumed or unverified, to show where a claim could or
could not survive.
"""
from __future__ import annotations

import itertools
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import funnel  # noqa: E402

STATUSES = ("exact", "measured", "reported", "secondary", "extrapolated", "assumed", "unverified")
YEAR_SECONDS = 365.25 * 24 * 3600


def load_parameters(path: Path = HERE / "parameters.json") -> dict:
    data = json.loads(path.read_text())
    for name, entry in data["parameters"].items():
        if entry.get("status") not in STATUSES:
            raise ValueError(f"{name}: status must be one of {STATUSES}")
        if not entry.get("source"):
            raise ValueError(f"{name}: a source is required")
        if "value" not in entry and not ("low" in entry and "high" in entry):
            raise ValueError(f"{name}: give value, or low and high")
    return data


def load_study(folder: Path = HERE / "b1") -> dict:
    """Study B1: an exact digital solver on random four-regular instances with fields, summarised by size."""
    rows = [json.loads(line) for line in (folder / "b1.jsonl").read_text().splitlines() if line.strip()]
    sizes = {}
    for n in sorted({row["n"] for row in rows}):
        ground = [row for row in rows if row["job"] == "ground" and row["n"] == n]
        sums = {(row["seed"], row["magnitudes"][1]): row for row in rows if row["job"] == "sum" and row["n"] == n and "log_z" in row}
        bits = [(sums[key]["log_z"] - g["log_weight"]) / math.log(2) - math.log2(g["ground_count"]) for g in ground if (key := (g["seed"], g["magnitudes"][1])) in sums]
        sampled = [row["sample_seconds"] for row in sums.values() if "sample_seconds" in row]
        sizes[n] = {
            "instances": len(ground), "proven": sum(1 for g in ground if "ground_count" in g),
            "ground_seconds": [min(g["ground_seconds"] for g in ground), max(g["ground_seconds"] for g in ground)],
            "prior_bits": [min(bits), max(bits)] if bits else None, "prior_bits_known": len(bits),
            "sampler_seconds_per_thousand": max(sampled) if sampled else None, "sampler_fits": len(sampled),
            "worst_seconds_by_range": {tuple(m): max(g["ground_seconds"] for g in ground if tuple(g["magnitudes"]) == tuple(m)) for m in sorted({tuple(g["magnitudes"]) for g in ground}, reverse=True)},
            "seconds_by_seed": {g["seed"]: g["ground_seconds"] for g in ground if g["magnitudes"][1] == 1.2},
        }
    # One selection pass on a programmed pool, where the whole sum fits. Couplings up to 1.2 only.
    pools = {n: [json.loads(line) for line in (folder / f"pool{n}.jsonl").read_text().splitlines() if line.strip()] for n in sizes if (folder / f"pool{n}.jsonl").exists()}
    return {"sizes": sizes, "pools": pools}


def load_bound_study(folder: Path = HERE / "b4") -> dict:
    """Study B4: a proven upper bound on one selection pass where the exact sum does not fit, by size.

    Each row's factor holds for any strength of pass, at the study's inputs: 1e9 reads, 6.02214076e15 replicas, 250 USD a run,
    0.1 USD a core-hour and ln(1000) reads an instance. Both of its branches scale with the reads an instance.
    """
    rows = [json.loads(line) for name in ("b4.jsonl", "b4_rest.jsonl") for line in (folder / name).read_text().splitlines() if line.strip()]
    sizes = {}
    for n in sorted({row["n"] for row in rows}):
        part = [row for row in rows if row["n"] == n]
        sizes[n] = {"instances": len(part), "factor_at_most_at_stated_miss_probability": max(row["factor_at_most_any_delta"] for row in part)}
    return {"sizes": sizes, "inputs": {"reads": 1e9, "replicas": 6.02214076e15, "usd_per_run": 250.0, "usd_per_core_hour": 0.1, "reads_per_instance": math.log(1000.0)}}


def load_sat_study(folder: Path = HERE / "b2") -> list[dict]:
    """Study B2: a complete 3-SAT solver on uniform random instances, one entry per cell of 30 to 80 variables."""
    rows = [json.loads(line) for line in (folder / "b2.jsonl").read_text().splitlines() if line.strip()]
    cells = []
    for n, ratio in sorted({(row["n"], row["ratio"]) for row in rows if row["n"] >= 30}):
        cell = [row for row in rows if (row["n"], row["ratio"]) == (n, ratio)]
        cells.append({
            "variables": n, "clauses_per_variable": ratio, "instances": len(cell), "decided": sum(row["satisfiable"] is not None for row in cell),
            "satisfiable": sum(bool(row["satisfiable"]) for row in cell), "worst_seconds": max(row["seconds"] for row in cell),
        })
    return cells


def pooled_crosstalk_limit(k2: float, low: float, high: float, steps: int = 400) -> dict:
    """Largest value of crosstalk times edges in the bath at which Model A still reaches a coupling of size `high`.

    PROTOCOL.md, Model A: a load x gives exp(2|J|) - 1 = K2 x / (1 + c + x)**2 with x at most 1, and the foreign load is
    c = crosstalk * (arm load in the bath). With filler the bath holds a load of 4 an edge. Without it, only the two loads
    each coupling needs, for couplings uniform between `low` and `high`; those grow with c, so the limit is searched for.
    """
    def needed(j: float) -> float:
        return math.expm1(2.0 * j)

    def load(j: float, c: float) -> float:
        eta, base = needed(j), 1.0 + c
        b = k2 - 2.0 * eta * base
        return 2.0 * eta * base * base / (b + math.sqrt(b * b - 4.0 * eta * eta * base * base))

    top = math.sqrt(k2 / needed(high)) - 2.0
    couplings = [low + (high - low) * (i + 0.5) / steps for i in range(steps)]
    loose = max(c / (2.0 * sum(load(j, c) for j in couplings) / steps) for c in (top * k / steps for k in range(1, steps + 1)))
    return {"largest_foreign_load": top, "with_filler": top / 4.0, "without_filler": loose}


def best_uniform_pass(replica_count: float, exposed: int, edges: int, reads: float, need: float) -> dict:
    """The single depletion pass that keeps the most bits against a uniformly random pool.

    Per-site survival s trades molecules, N * s**exposed, against enrichment, s**exposed / ((1 + s) / 2)**edges.
    """
    def bits(s: float) -> float:
        kept = s ** exposed
        return min(math.log2(replica_count * kept / need), math.log2(kept / ((1.0 + s) / 2.0) ** edges * (reads - need) / need))
    s = max((k / 10000.0 for k in range(1, 10000)), key=bits)
    return {"per_site_survival": s, "ground_yield": s ** exposed, "bits": bits(s)}


def ends(parameters: dict, name: str) -> tuple[float, float]:
    entry = parameters[name]
    return (entry["value"], entry["value"]) if "value" in entry else (entry["low"], entry["high"])


def span(function, *ranges: tuple[float, float]) -> list[float]:
    """Smallest and largest value of a monotone function over the range corners."""
    values = [function(*corner) for corner in itertools.product(*ranges)]
    return [min(values), max(values)]


def statuses(parameters: dict, *names: str) -> dict[str, str]:
    return {name: parameters[name]["status"] for name in names}


def build(data: dict) -> dict:
    p = data["parameters"]
    volume, concentration = p["tube_volume_litre"]["value"], p["scaffold_concentration_molar"]["value"]
    tube = funnel.replicas(concentration, volume)
    event_rate = span(lambda hz: tube * hz, ends(p, "chemical_event_rate_hz"))
    pod = p["pod_gpus"]["value"]
    need = math.log(1.0 / p["miss_probability"]["value"])
    reads = ends(p, "reads")

    # ---- raw rate: one tube against one pod, before any readout -----------------
    pod_measured = [pod / (p["gpu_spin_glass_ps_per_flip"]["value"] * 1e-12), pod * p["gpu_h100_flips_per_ns"]["value"] * 1e9]
    pod_extrapolated = span(lambda f: pod * f * 1e9, ends(p, "gpu_b200_flips_per_ns"))
    raw = {
        "tube_replicas": tube,
        "tube_events_per_second": event_rate,
        "pod_flips_per_second_measured_basis": pod_measured,
        "pod_flips_per_second_extrapolated": pod_extrapolated,
        "tube_over_pod_measured_basis": [event_rate[0] / pod_measured[1], event_rate[1] / pod_measured[0]],
        "tube_over_pod_extrapolated": [event_rate[0] / pod_extrapolated[1], event_rate[1] / pod_extrapolated[0]],
        "bits_if_every_replica_counted": math.log2(tube),
        "inputs": statuses(p, "tube_volume_litre", "scaffold_concentration_molar", "chemical_event_rate_hz", "gpu_spin_glass_ps_per_flip", "gpu_h100_flips_per_ns", "gpu_b200_flips_per_ns", "pod_gpus"),
    }
    budget = ("tube_volume_litre", "scaffold_concentration_molar", "miss_probability", "reads")
    pod_inputs = ("gpu_spin_glass_ps_per_flip", "gpu_h100_flips_per_ns", "pod_gpus")

    # ---- closure frontier: what one sealing-and-digestion pass can deliver ------
    sites, target_yield = p["closure_sites"]["value"], p["bench_target_yield"]["value"]
    recovery, wanted = p["circle_recovery"]["value"], p["bench_target_enrichment"]["value"]
    frontier = []
    for discrimination in (1e3, 1e4, 1e5, 1e6, 1e7):
        for leak in (1e-3, 1e-4, 1e-5, 1e-6, 1e-7):
            exposure = funnel.exposure_for_yield(sites, target_yield, recovery, leak)
            c = funnel.Closure(exposure, discrimination, circle_recovery=recovery, linear_leak=leak)
            target = c.survival(sites)
            mismatch, opened = c.survival(sites - 1, 1, 0), c.survival(sites - 1, 0, 1)
            target2, mismatch2 = c.survival(sites, digest_passes=2), c.survival(sites - 1, 1, 0, digest_passes=2)
            frontier.append({
                "discrimination": discrimination, "linear_leak": leak, "yield": target,
                "enrichment_vs_one_mismatch": target / mismatch,
                "enrichment_vs_one_open_site": target / opened,
                "second_digestion_only_vs_one_mismatch": target2 / mismatch2,
                "rechallenge_twice_vs_one_mismatch": (target / mismatch) ** 2,
                "rechallenge_twice_yield": target ** 2,
                "meets_proposed_threshold": target / mismatch >= wanted,
            })
    stated = ends(p, "ligase_discrimination")
    stated_corner = [row for row in frontier if row["discrimination"] <= stated[1]]
    closure = {
        "sites": sites, "target_yield": target_yield, "proposed_enrichment_threshold": wanted,
        "rows": frontier,
        "stated_discrimination": list(stated),
        "best_single_pass_at_stated_discrimination": max(row["enrichment_vs_one_mismatch"] for row in stated_corner),
        "smallest_discrimination_meeting_threshold": min((row["discrimination"] for row in frontier if row["meets_proposed_threshold"]), default=None),
        "largest_leak_meeting_threshold": max((row["linear_leak"] for row in frontier if row["meets_proposed_threshold"]), default=None),
        "inputs": statuses(p, "closure_sites", "bench_target_yield", "bench_target_enrichment", "circle_recovery", "ligase_discrimination", "linear_leak"),
    }

    # ---- row 1: frustrated Ising on the equilibrium scaffold ---------------------
    exposed, floor, edges = p["frustrated_target_exposed_sites"]["value"], p["yield_floor"]["value"], p["frustrated_example_edges"]["value"]
    miss = p["miss_probability"]["value"]
    cap = funnel.depletion_enrichment_cap(exposed, floor)
    # Against a pool of uniformly random states, where each edge is open with probability one half
    # and edges are treated as independent. A programmed pool is closer to the target, so this is
    # the end that favours chemistry.
    pool = floor / ((1.0 + 1.0 / cap) / 2.0) ** edges
    ising_bits = [funnel.resolvable_bits(tube, floor, pool, r, miss) for r in reads]
    flips = ends(p, "ising_flips_per_independent_sample")
    usable = [ising_bits[0]["bits"], ising_bits[1]["bits"]]
    molecule_bits = ising_bits[0]["molecule_bits"]
    tube_over_pod = raw["tube_over_pod_measured_basis"]

    # Decision arithmetic, every unsettled input at the end that favours chemistry.
    # The sequencing price is paired with read depth; reagents take their low end.
    reagents, sequencing = ends(p, "reagents_usd_per_run"), ends(p, "sequencing_usd_per_run")
    run_usd = {"shallow_reads": reagents[0] + sequencing[0], "deep_reads": reagents[0] + sequencing[1]}
    cpu, solver = ends(p, "cpu_core_hour_usd"), ends(p, "exact_solver_chimera_seconds")
    solver_usd = [solver[0] * cpu[0] / 3600.0, solver[1] * cpu[1] / 3600.0]
    win = 10.0
    study, bounds = load_study(), load_bound_study()
    if (reads[1], run_usd["deep_reads"], cpu[1]) != (bounds["inputs"]["reads"], bounds["inputs"]["usd_per_run"], bounds["inputs"]["usd_per_core_hour"]) or tube > bounds["inputs"]["replicas"] * 1.001:
        raise ValueError("study B4 was run at other inputs than this ledger's; its bound does not carry over")
    # One read an instance is the end that favours chemistry: every read solves a different instance and a missed one is run again.
    # The ledger's miss probability of 0.001 asks for ln(1000) = 6.9 expected reads an instance instead.
    read_out = reads[1]
    read_out_at_stated_miss = (reads[1] - need) / need
    best_pass = best_uniform_pass(tube, exposed, edges, reads[1], 1.0)
    k2, assumed_crosstalk = p["gated_case_cooperativity"]["value"], p["crosstalk_per_species"]["value"]
    oligo_usd_per_base = ends(p, "array_oligo_usd_per_base")
    matched, pooled_crosstalk = {}, []
    for n, size in study["sizes"].items():
        digital, species = size["ground_seconds"][1] * cpu[1] / 3600.0, 4 * n          # two species an edge, two edges a spin
        row = {
            "instances": size["instances"], "proven": size["proven"], "solver_seconds": size["ground_seconds"],
            "prior_bits": size["prior_bits"], "prior_bits_known": size["prior_bits_known"],
            "factor_one_instance_per_run": digital / run_usd["shallow_reads"],
            "factor_bound_from_read_count": digital / (run_usd["deep_reads"] / read_out),
            "factor_bound_from_read_count_at_stated_miss_probability": digital / (run_usd["deep_reads"] / read_out_at_stated_miss),
            "bridge_species_per_instance": species,
            "largest_usd_per_species_for_a_ten_fold_win": digital / win / species,
            "factor_bound_if_species_are_made_new": digital / (species * oligo_usd_per_base[0]),
        }
        if n in study["pools"]:
            factors = []
            for item in study["pools"][n]:
                # The file rounds the share to 0.01 bits. The yield and the solver's time are taken unrounded.
                kept = math.exp(-2.0 * item["best_delta"] * item["unsatisfied"])
                solved = min(reads[1] * 2.0 ** -item["bits_after"], tube * 2.0 ** -item["bits_before"] * kept)
                factors.append(size["seconds_by_seed"][item["seed"]] * cpu[1] / 3600.0 / (run_usd["deep_reads"] / solved))
            row["factor_one_pass_pooled"] = [min(factors), max(factors)]
            row["pooled_instances_known"] = len(factors)
            row["one_pass_instances_at_or_over_ten"] = sum(1 for factor in factors if factor >= win)
        if n in bounds["sizes"]:
            # Restated at one read an instance: both branches of the study's bound scale with the reads an instance.
            row["factor_one_pass_pooled_at_most"] = bounds["sizes"][n]["factor_at_most_at_stated_miss_probability"] * bounds["inputs"]["reads_per_instance"]
            row["pooled_instances_bounded"] = bounds["sizes"][n]["instances"]
        covered = row.get("pooled_instances_known", 0) + row.get("pooled_instances_bounded", 0)
        row["one_pass_instances_covered"] = covered
        if row["factor_bound_from_read_count"] < win:
            row["reading"] = "stops on read count alone"
        else:
            largest = max(row.get("factor_one_pass_pooled", [0.0, 0.0])[1], row.get("factor_one_pass_pooled_at_most", 0.0))
            if not covered:
                one_pass = "one pass: not computed"
            elif largest < win:
                one_pass = "one pass stops" + ("" if covered == size["instances"] else f" on the {covered} of {size['instances']} instances computed")
            else:
                one_pass = f"one pass reaches ten on {row.get('one_pass_instances_at_or_over_ten', 0)} of {covered} instances"
            copied = "stops if species are made new for each run, open if a made set is dosed again" if row["factor_bound_if_species_are_made_new"] < win else "open"
            row["reading"] = f"{one_pass}; {'copied survivors' if largest < win else 'one pass and copied survivors'}: {copied}"
            for (low, high), seconds in size["worst_seconds_by_range"].items():
                limit, bath_edges = pooled_crosstalk_limit(k2, low, high), 2 * n
                instances = win * run_usd["deep_reads"] / (seconds * cpu[1] / 3600.0)
                entry = {
                    "spins": n, "largest_magnitude": high, "worst_solver_seconds": seconds, "instances_a_ten_fold_win_needs_in_one_run": instances,
                    "within_read_count": instances <= read_out,
                    "instances_that_fit_at_assumed_crosstalk": {"filler": math.floor(limit["with_filler"] / (assumed_crosstalk * bath_edges)), "no_filler": math.floor(limit["without_filler"] / (assumed_crosstalk * bath_edges))},
                }
                if instances <= read_out:
                    entry["largest_crosstalk"] = {"filler": limit["with_filler"] / (instances * bath_edges), "no_filler": limit["without_filler"] / (instances * bath_edges)}
                pooled_crosstalk.append(entry)
        matched[str(n)] = row
    unstopped = [row for row in matched.values() if row["factor_bound_from_read_count"] >= win]
    search = {
        "measure": "USD for the ground state of one instance",
        "digital_baseline": f"exact solver, {p['exact_solver_chimera_nodes']['value']}-spin instances with fields, one core",
        "digital_usd_per_instance": solver_usd,
        "chemistry_usd_per_run": run_usd,
        "factor_one_instance_per_run": solver_usd[1] / run_usd["shallow_reads"],
        "core_years_per_instance_for_a_ten_fold_win_one_instance_per_run": win * run_usd["shallow_reads"] / cpu[1] / (YEAR_SECONDS / 3600.0),
        "survives_one_instance_per_run": solver_usd[1] / run_usd["shallow_reads"] >= win,
        "instances_one_run_can_read_out": read_out,
        "instances_one_run_can_read_out_at_stated_miss_probability": read_out_at_stated_miss,
        "reads_per_instance": "One read an instance: every read solves a different instance and a missed one is run again. That favours chemistry. The ledger's miss probability of 0.001 asks for 6.9 reads an instance and lowers every pooled bound by that factor.",
        "best_single_pass_on_a_uniform_pool": best_pass,
        "bits_a_uniform_pool_needs": 64,
        "matched_size": matched,
        "matched_size_baseline": "study B1 in b1/: plain Python on one core, random four-regular instances with fields, every ground state proven; wall times on a shared laptop, which bound the solver's own time from above",
        "survives_pooled": "stops on read count up to 32 spins; from 48 to 145 spins it stops if species are made new for each run and is open if a made set is dosed again; one selection pass alone stops from 64 to 145 spins and reaches ten on one instance at 48; larger sizes are not measured",
        "pooled_crosstalk": pooled_crosstalk,
        "pooled_crosstalk_assumption": "Each pooled instance is programmed by its own bridge species, four an edge, none shared between instances. Filler is the protocol's rule: inert arms hold the bath's load at four an edge. No filler counts only the loads the couplings need.",
        "pooled_programming": f"A pooled instance needs its own species, two an edge. Made new for each run, each no shorter than one base, at the lowest reported price of array synthesis ({sig(oligo_usd_per_base[0])} USD a base), the factor is at most {sig(max(row['factor_bound_if_species_are_made_new'] for row in unstopped))} at any pool size. Real species are tens of bases. A set made once and dosed again for each run costs a dose a species instead, and this ledger has no price for a dose: the column of largest USD a species is then the limit on a dose.",
        "survives_pooled_if_species_are_made_new": max(row["factor_bound_if_species_are_made_new"] for row in unstopped) >= win,
        "open_input": "The read-count bound prices programming at zero and lets survivors be copied for nothing. Against this baseline it does not stop a pooled run of 48 spins or more. What then decides: what a species costs to make or dose, cross-talk among the pooled species, and how fast a stronger digital solver is. Both tables assume each instance has its own species. No measured cross-talk and no price for a dose was looked for.",
        "inputs": statuses(p, "exact_baseline_study_instances", "gated_case_cooperativity", "crosstalk_per_species", "array_oligo_usd_per_base", "exact_solver_chimera_seconds", "exact_solver_chimera_nodes", "cpu_core_hour_usd", "reagents_usd_per_run", "sequencing_usd_per_run", "frustrated_target_exposed_sites", "frustrated_example_edges", "yield_floor", *budget),
    }
    gpu_usd = ends(p, "gpu_hour_usd")
    gpu_flips = [1.0 / (p["gpu_spin_glass_ps_per_flip"]["value"] * 1e-12), p["gpu_h100_flips_per_ns"]["value"] * 1e9]
    usd_per_flip = [gpu_usd[0] / 3600.0 / gpu_flips[1], gpu_usd[1] / 3600.0 / gpu_flips[0]]
    sample_usd = run_usd["deep_reads"] / reads[1]
    sampling = {
        "measure": "USD for one independent sample of the target law",
        "digital_baseline": "single-spin-flip Monte Carlo on one GPU, reported flip rates",
        "chemistry_usd_per_sample": sample_usd,
        "digital_usd_per_sample": [flips[0] * usd_per_flip[0], flips[1] * usd_per_flip[1]],
        "factor": flips[1] * usd_per_flip[1] / sample_usd,
        "flips_per_independent_sample_for_a_ten_fold_win": win * sample_usd / usd_per_flip[1],
        "survives": flips[1] * usd_per_flip[1] / sample_usd >= win,
        "chemistry_days_per_sample_at_the_win_threshold": [win * sample_usd / usd_per_flip[1] / hz / 86400.0 for hz in reversed(ends(p, "chemical_event_rate_hz"))],
        "chemistry_days_per_sample_if_every_site_flips_at_that_rate": {str(n): win * sample_usd / usd_per_flip[1] / ends(p, "chemical_event_rate_hz")[1] / 86400.0 / n for n in (64, 145)},
        "factor_against_exact_sampler": {str(n): size["sampler_seconds_per_thousand"] / 1000.0 * cpu[1] / 3600.0 / sample_usd for n, size in study["sizes"].items() if size["sampler_fits"]},
        "exact_sampler_fits": {str(n): [size["sampler_fits"], size["instances"]] for n, size in study["sizes"].items()},
        "open_input": "Counts every read as an independent sample of the right law. The flips a Monte Carlo sample needs are assumed. The exact sampler of study B1 fits in memory up to 96 spins; above that the row is open.",
        "inputs": statuses(p, "reads", "reagents_usd_per_run", "sequencing_usd_per_run", "ising_flips_per_independent_sample", "gpu_hour_usd", "gpu_spin_glass_ps_per_flip", "gpu_h100_flips_per_ns", "chemical_event_rate_hz", "cpu_core_hour_usd", "exact_baseline_study_instances"),
    }
    ising = {
        "task": "Sparse frustrated Ising, equilibrium scaffold, 64 spins",
        "selection": "per-site depletion; closure cannot work because the target itself has open sites",
        "target_exposed_sites": exposed,
        "edges": edges,
        "adjacent_enrichment_cap_at_yield_floor": cap,
        "pool_enrichment_at_yield_floor": pool,
        "target_yield_if_ten_fold_adjacent_enrichment": funnel.depletion_yield_at_enrichment(10.0, exposed),
        "closure_enrichment_for_frustrated_target": 1.0,
        "molecule_bits": molecule_bits,
        "usable_bits_by_read_depth": usable,
        "usable_bits_if_survivors_are_copied": molecule_bits,
        "pod_seconds_to_match_usable_bits": [funnel.digital_seconds(usable[0], flips[0], pod_measured[1]), funnel.digital_seconds(usable[1], flips[1], pod_measured[0])],
        "pod_seconds_to_match_every_surviving_replica": [funnel.digital_seconds(molecule_bits, flips[0], pod_measured[1]), funnel.digital_seconds(molecule_bits, flips[1], pod_measured[0])],
        "stronger_digital_methods": "Parallel tempering, exact branch-and-cut. Exact enumeration below about 30 spins.",
        "reading": f"The tube's raw rate is {pair(tube_over_pod)} pods. Against a random pool one depletion pass keeps {sig(usable[1])} bits at the assumed yield, {sig(best_pass['bits'])} at its best yield and one read an instance, and {sig(molecule_bits)} if survivors could be copied; a random pool of 64 spins needs 64. Only a programmed pool is worth pricing, and an exact solver finds the ground state outright: see Decision arithmetic.",
        "decision": {"ground_state_search": search, "sampling": sampling},
        "inputs": statuses(p, "frustrated_target_exposed_sites", "frustrated_example_edges", "yield_floor", "ising_flips_per_independent_sample", *budget, *pod_inputs),
    }

    # ---- row 2: zero-defect constraint problem with closure selection -----------
    csp_rows = []
    for variables in (30, 80):
        for discrimination, leak in itertools.product(ends(p, "ligase_discrimination"), ends(p, "linear_leak")):
            exposure = funnel.exposure_for_yield(variables, target_yield, recovery, leak)
            c = funnel.Closure(exposure, discrimination, circle_recovery=recovery, linear_leak=leak)
            enrichment = c.survival(variables) / c.survival(variables - 1, 1, 0)
            for r in reads:
                bits = funnel.resolvable_bits(tube, target_yield, enrichment, r, p["miss_probability"]["value"])
                csp_rows.append({"sites": variables, "discrimination": discrimination, "linear_leak": leak, "reads": r, "enrichment_vs_one_mismatch": enrichment, **bits})
    csp_bits = [min(row["bits"] for row in csp_rows), max(row["bits"] for row in csp_rows)]
    ops = ends(p, "csp_ops_per_candidate")
    sat_cells = [dict(cell, factor_bound_from_read_count=cell["worst_seconds"] * cpu[1] / 3600.0 / (run_usd["deep_reads"] / read_out)) for cell in load_sat_study()]
    sat_worst = max(cell["worst_seconds"] for cell in sat_cells)
    sat_needed = win * run_usd["deep_reads"] / read_out / (cpu[1] / 3600.0)
    sat_survives = any(cell["factor_bound_from_read_count"] >= win for cell in sat_cells)
    undecidable = sum(cell["instances"] - cell["satisfiable"] for cell in sat_cells)
    csp_decision = {
        "measure": "USD to decide one instance",
        "digital_baseline": "study B2 in b2/: a complete solver in plain Python on one core, uniform random 3-SAT at 3.5 and 4.26 clauses a variable, every instance decided",
        "core_seconds_per_instance_for_a_ten_fold_win_at_the_read_count_bound": sat_needed,
        "worst_solver_seconds": sat_worst,
        "cells": sat_cells,
        "instances_with_no_solution": [undecidable, sum(cell["instances"] for cell in sat_cells)],
        "survives": sat_survives,
        "reading": ("Open." if sat_survives else f"Stops on read count alone, with or without copying: the slowest instance took {sig(sat_worst)} s, {sig(sat_needed / sat_worst)} times under the {sig(sat_needed)} core-seconds a ten-fold win needs even if every read were the solution of a different instance.")
                   + f" The solver also proves that {undecidable} of the {sum(cell['instances'] for cell in sat_cells)} instances have no solution. A selection run that finds nothing proves nothing.",
        "limits": "One family, uniform random 3-SAT. A site is read as a variable; if a site is a clause the instances are smaller. Times of a few milliseconds from single runs.",
    }
    csp = {
        "task": "Zero-defect constraint problem on a scaffold, 30 to 80 sites, closure selection",
        "selection": "all-or-nothing closure, then digestion, then sequencing",
        "cases": csp_rows,
        "usable_bits": csp_bits,
        "pod_seconds_to_enumerate_usable_bits": [funnel.digital_seconds(csp_bits[0], ops[0], pod_measured[1]), funnel.digital_seconds(csp_bits[1], ops[1], pod_measured[0])],
        "stronger_digital_methods": "A complete solver decides 30 to 80 variable instances without enumerating (study B2).",
        "reading": "The funnel can work on paper against one-defect decoys, but a complete solver decides these instances in milliseconds, so the row stops: see Decision arithmetic.",
        "decision": csp_decision,
        "inputs": statuses(p, "sat_baseline_study_instances", "cpu_core_hour_usd", "reagents_usd_per_run", "sequencing_usd_per_run", "ligase_discrimination", "linear_leak", "circle_recovery", "csp_ops_per_candidate", "bench_target_yield", *budget, *pod_inputs),
    }

    # ---- row 3: concentration-programmed nucleation classifier ------------------
    anneal = p["evans_anneal_hours"]["value"] * 3600
    classifier = {
        "task": "Concentration-programmed nucleation classifier, 917 tile species",
        "selection": "growth of the winning structure; read by fluorescence or microscopy",
        "chemistry_seconds_per_classification": anneal,
        "digital_seconds_per_classification": p["inner_product_917_seconds"]["value"],
        "digital_advantage": anneal / p["inner_product_917_seconds"]["value"],
        "reading": "No room: one classification is a few inner products.",
        "inputs": statuses(p, "evans_anneal_hours", "evans_tiles", "inner_product_917_seconds"),
    }

    # ---- row 4: selection on an objective that chemistry evaluates natively -----
    diversity = ends(p, "library_diversity")
    per_round = ends(p, "selection_enrichment_per_round")
    native_rounds = []
    for rounds in (1, 2, 3):
        low = funnel.resolvable_bits(tube, target_yield, per_round[0] ** rounds, reads[0], miss)
        high = funnel.resolvable_bits(tube, target_yield, per_round[1] ** rounds, reads[1], miss)
        # Yield is charged once: survivors are copied back up between rounds. Without copying it compounds.
        uncopied = math.log2(tube * target_yield ** rounds / need)
        native_rounds.append({"rounds_with_amplification": rounds, "usable_bits": [low["bits"], high["bits"]], "molecule_bits": high["molecule_bits"], "molecule_bits_without_copying": uncopied})
    native_bits = [native_rounds[1]["usable_bits"][0], min(native_rounds[2]["usable_bits"][1], math.log2(diversity[1]))]

    def pod_seconds(per_state: tuple[float, float]) -> list[float]:
        return [funnel.digital_seconds(native_bits[0], per_state[0], pod), funnel.digital_seconds(native_bits[1], per_state[1], pod)]

    simulate, learned = pod_seconds(ends(p, "fep_gpu_seconds_per_state")), pod_seconds(ends(p, "learned_affinity_gpu_seconds_per_state"))
    chem_usd = [reagents[0] + sequencing[0], reagents[1] + sequencing[1]]
    native = {
        "task": "Selection from a 1e14 to 1e15 member switch library on a binding and folding free energy",
        "selection": "self-sealing or cleavage, digestion, amplification between rounds, sequencing",
        "library_bits": [math.log2(diversity[0]), math.log2(diversity[1])],
        "copies_per_sequence": [tube / diversity[1], tube / diversity[0]],
        "rounds": native_rounds,
        "usable_bits": native_bits,
        "pod_years_if_every_state_is_simulated": [s / YEAR_SECONDS for s in simulate],
        "pod_years_if_every_state_is_scored_by_a_learned_model": [s / YEAR_SECONDS for s in learned],
        "pod_usd_if_every_state_is_scored_by_a_learned_model": [learned[0] / 3600 * pod * gpu_usd[0], learned[1] / 3600 * pod * gpu_usd[1]],
        "chemistry_usd_per_run": chem_usd,
        "stronger_digital_methods": "Nobody scores every state. Generative and active-learning searches score a tiny fraction, and a learned model may or may not match the physical objective.",
        "reading": "Room on paper, and only here. The objective is fixed by physics instead of learned, the funnel numbers are unverified, and a matched digital baseline is not defined yet.",
        "copying": "Survivors are copied between rounds, so yield is charged once and enrichment multiplies. The low price pairs the low read depth with the low reagent price, the high price the high ones.",
        "inputs": statuses(p, "library_diversity", "selection_enrichment_per_round", "bench_target_yield", "fep_gpu_seconds_per_state", "learned_affinity_gpu_seconds_per_state", "gpu_hour_usd", "pod_gpus", "reagents_usd_per_run", "sequencing_usd_per_run", *budget),
    }

    ratio = p["sigma_per_mean_absolute_error"]["value"]
    adjusted, unadjusted = ends(p, "binding_energy_prediction_error_kcal"), ends(p, "binding_energy_prediction_error_raw_kcal")
    reported_difference = p["binding_energy_between_syntheses_kcal"]["value"]
    knowledge = {
        "note": "How well a DNA binding free energy is known, as a standard deviation in kcal/mol. From free strands in solution. Carrying it to a pocket on a scaffold is an extrapolation, so it can fail a design but cannot pass one.",
        "designed_from_sequence_sigma_kcal": [ratio * min(adjusted[0], unadjusted[0]), ratio * max(adjusted[1], unadjusted[1])],
        "designed_from_sequence_adjusted_sigma_kcal": [ratio * adjusted[0], ratio * adjusted[1]],
        "designed_from_sequence_raw_sigma_kcal": [ratio * unadjusted[0], ratio * unadjusted[1]],
        "measured_sigma_kcal": p["binding_energy_measurement_uncertainty_kcal"]["value"],
        "between_syntheses_as_reported_kcal": reported_difference,
        "between_syntheses_sigma_kcal": ratio * reported_difference,
        "one_synthesis_sigma_kcal": ratio * reported_difference / math.sqrt(2.0),
        "inputs": statuses(p, "binding_energy_prediction_error_kcal", "binding_energy_prediction_error_raw_kcal", "binding_energy_measurement_uncertainty_kcal", "binding_energy_between_syntheses_kcal", "sigma_per_mean_absolute_error"),
    }

    counts = {status: sum(1 for entry in p.values() if entry["status"] == status) for status in STATUSES}
    return {
        "schema": "gamma.chemical_inference.ledger/v1",
        "parameters_recorded": data["recorded"],
        "warning": "Arithmetic on stated numbers. No chemistry was measured. A status of assumed, extrapolated or unverified means the number may be wrong.",
        "parameter_status_counts": counts,
        "miss_probability": p["miss_probability"]["value"],
        "minimum_expected_count": need,
        "raw_rate": raw,
        "closure_frontier": closure,
        "binding_energy_knowledge": knowledge,
        "tasks": {"ising_equilibrium_scaffold": ising, "zero_defect_constraint_problem": csp, "nucleation_classifier": classifier, "native_free_energy_selection": native},
    }


def sig(value: float, digits: int = 3) -> str:
    if value is None:
        return "none"
    if isinstance(value, float) and math.isinf(value):
        return "unbounded"
    if value == 0:
        return "0"
    rounded = float(f"{value:.{digits - 1}e}")
    if 1e-3 <= abs(rounded) < 1e5:
        decimals = max(0, digits - 1 - math.floor(math.log10(abs(rounded))))
        text = f"{rounded:.{decimals}f}"
        return text.rstrip("0").rstrip(".") if "." in text else text
    mantissa, exponent = f"{rounded:.{digits - 1}e}".split("e")
    return f"{mantissa.rstrip('0').rstrip('.')}e{int(exponent)}"


def pair(values: list[float]) -> str:
    return sig(values[0]) if values[0] == values[1] else f"{sig(values[0])} to {sig(values[1])}"


def matched_lines(search: dict) -> list[str]:
    out = []
    for n, row in search["matched_size"].items():
        if row["prior_bits"]:
            share = pair(row["prior_bits"]) + ("" if row["prior_bits_known"] == row["instances"] else f" ({row['prior_bits_known']} known)")
        else:
            share = "unknown"
        cells = []
        if "factor_one_pass_pooled" in row:
            cells.append(pair(row["factor_one_pass_pooled"]) + (f" ({row['pooled_instances_known']} exact)" if "factor_one_pass_pooled_at_most" in row else ""))
        if "factor_one_pass_pooled_at_most" in row:
            cells.append(f"at most {sig(row['factor_one_pass_pooled_at_most'])} ({row['pooled_instances_bounded']} bounded)")
        pooled = "; ".join(cells) if cells else "not computed"
        out.append(f"| {n} | {row['proven']} of {row['instances']} | {pair(row['solver_seconds'])} | {share} | {sig(row['factor_one_instance_per_run'])} | {sig(row['factor_bound_from_read_count'])} | {pooled} | {row['bridge_species_per_instance']} | {sig(row['largest_usd_per_species_for_a_ten_fold_win'])} | {sig(row['factor_bound_if_species_are_made_new'])} | {row['reading']} |")
    return out


def crosstalk_lines(search: dict) -> list[str]:
    out = []
    for row in search["pooled_crosstalk"]:
        fits = row["instances_that_fit_at_assumed_crosstalk"]
        if row["within_read_count"]:
            limit = f"{sig(row['largest_crosstalk']['filler'])} | {sig(row['largest_crosstalk']['no_filler'])}"
        else:
            limit = "no win possible: over the read count | no win possible"
        out.append(f"| {row['spins']} | {row['largest_magnitude']} | {sig(row['worst_solver_seconds'])} | {sig(row['instances_a_ten_fold_win_needs_in_one_run'])} | {limit} | {fits['filler']} | {fits['no_filler']} |")
    return out


def decision_lines(ising: dict, csp: dict) -> list[str]:
    search, sampling, constraint = ising["decision"]["ground_state_search"], ising["decision"]["sampling"], csp["decision"]
    usd = search["chemistry_usd_per_run"]
    return [
        "## Decision arithmetic",
        "",
        "Every unsettled input sits at the end of its range that favours chemistry. A candidate survives at a factor of ten or more. Nothing here is a gate result. Pooled bounds are taken at one read an instance, not at the ledger's miss probability.",
        "",
        "### Frustrated Ising, ground-state search",
        "",
        f"- Digital baseline: {search['digital_baseline']}, {pair(search['digital_usd_per_instance'])} USD an instance (reported times, assumed core price).",
        f"- Chemistry: {sig(usd['shallow_reads'])} USD a run with shallow reads, {sig(usd['deep_reads'])} with deep reads (unverified prices).",
        f"- One instance per run: factor {sig(search['factor_one_instance_per_run'])}. A ten-fold win would need an exact solver to take {sig(search['core_years_per_instance_for_a_ten_fold_win_one_instance_per_run'])} core-years an instance.",
        "",
        f"Measured baseline at matched size ({search['matched_size_baseline']}). One run reads out at most {sig(search['instances_one_run_can_read_out'])} instances, so the bound is what a pooled run would reach if every read were the ground state of a different instance.",
        f"{search['reads_per_instance']}",
        "",
        "| Spins | Instances proven | Solver seconds | -log2 p*(G) | One instance a run | Bound from read count | One pass, pooled | Species an instance | Largest USD a species | Bound if species are made new | Reading |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
        *matched_lines(search),
        "",
        "- One pass, pooled: removing a fraction per open edge is the same as raising every coupling, so its effect on a programmed pool is exact. The pass is the best found on a grid, with programming and cross-talk priced at zero. The range is over the instances of a size, each against its own solver time. Instances with couplings up to 1.2.",
        "- Bounded: where the whole sum does not fit, study B4 sums exact weights over part of the states, which bounds the ground state's share from above. The bound holds for any strength of pass; the true factor is no higher.",
        "- Bound if species are made new: the solver's cost over the cost of an instance's own species, two an edge, at one base each and the lowest reported array price. It holds at any pool size, with or without copying.",
        "- Largest USD a species: what a species may cost, to make or to dose, before a ten-fold win is out of reach at any pool size.",
        f"- A uniformly random pool would need {search['bits_a_uniform_pool_needs']} bits at 64 spins. At one read an instance the best single pass keeps {sig(search['best_single_pass_on_a_uniform_pool']['bits'])} (per-site survival {sig(search['best_single_pass_on_a_uniform_pool']['per_site_survival'])}, yield {sig(search['best_single_pass_on_a_uniform_pool']['ground_yield'])}).",
        f"- {search['open_input']}",
        "",
        "Cross-talk a pooled run could tolerate, in Model A, at the sizes read count does not stop. Arithmetic on a model; nothing was measured.",
        "",
        "| Spins | Largest coupling | Worst solver seconds | Instances a ten-fold win needs in one run | Largest cross-talk, filler | Largest cross-talk, no filler | Instances that fit at the assumed cross-talk, filler | No filler |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
        *crosstalk_lines(search),
        "",
        f"- {search['pooled_crosstalk_assumption']}",
        f"- {search['pooled_programming']}",
        "",
        "### Frustrated Ising, sampling",
        "",
        f"- Chemistry: {sig(sampling['chemistry_usd_per_sample'])} USD a sample. Digital: {pair(sampling['digital_usd_per_sample'])} USD a sample ({sampling['digital_baseline']}).",
        f"- Factor {sig(sampling['factor'])}. A ten-fold win would need a digital sample to cost {sig(sampling['flips_per_independent_sample_for_a_ten_fold_win'])} flips.",
        f"- A molecule flips no faster than the digital chain it is compared with. At that many flips it needs {pair(sampling['chemistry_days_per_sample_at_the_win_threshold'])} days for one independent sample if it makes one flip at a time at the stated rate. If every site flips at that rate it needs " + " and ".join(f"{sig(days)} days at {n} spins" for n, days in sampling["chemistry_days_per_sample_if_every_site_flips_at_that_rate"].items()) + ". Both are before any kinetic price.",
        "- Against the exact sampler of study B1: " + ", ".join(f"factor {sig(value)} at {n} spins ({sampling['exact_sampler_fits'][n][0]} of {sampling['exact_sampler_fits'][n][1]} fit)" for n, value in sampling["factor_against_exact_sampler"].items() if int(n) >= 64) + ".",
        f"- {sampling['open_input']}",
        "",
        "### Zero-defect constraint problem",
        "",
        f"- Digital baseline: {constraint['digital_baseline']}.",
        "",
        "| Variables | Clauses a variable | Instances decided | Satisfiable | Worst seconds | Bound from read count |",
        "| --- | --- | --- | --- | --- | --- |",
        *[f"| {cell['variables']} | {cell['clauses_per_variable']} | {cell['decided']} of {cell['instances']} | {cell['satisfiable']} | {sig(cell['worst_seconds'])} | {sig(cell['factor_bound_from_read_count'])} |" for cell in constraint["cells"]],
        "",
        f"- {constraint['reading']}",
        f"- {constraint['limits']}",
        "",
    ]


def render(result: dict) -> str:
    raw, closure, tasks = result["raw_rate"], result["closure_frontier"], result["tasks"]
    ising, csp, classifier, native = (tasks[name] for name in ("ising_equilibrium_scaffold", "zero_defect_constraint_problem", "nucleation_classifier", "native_free_energy_selection"))
    counts = result["parameter_status_counts"]
    lines = [
        "# Candidate-task ledger",
        "",
        "Generated by `ledger.py` from `parameters.json`. Do not edit by hand.",
        "",
        f"**{result['warning']}**",
        "",
        "Inputs by status: " + ", ".join(f"{counts[s]} {s}" for s in STATUSES if counts[s]) + ".",
        "",
        "## Raw rate, before any readout",
        "",
        "One 10 mL tube at 1 uM against one 10,000-GPU pod.",
        "",
        "| Quantity | Value |",
        "| --- | --- |",
        f"| Replicas in the tube | {sig(raw['tube_replicas'])} |",
        f"| Tube events per second | {pair(raw['tube_events_per_second'])} |",
        f"| Pod spin flips per second, from reported single-GPU rates | {pair(raw['pod_flips_per_second_measured_basis'])} |",
        f"| Pod spin flips per second, extrapolated to newer GPUs | {pair(raw['pod_flips_per_second_extrapolated'])} |",
        f"| Tube over pod, reported basis | {pair(raw['tube_over_pod_measured_basis'])} |",
        f"| Tube over pod, extrapolated basis | {pair(raw['tube_over_pod_extrapolated'])} |",
        f"| Bits if every replica were a readable restart | {sig(raw['bits_if_every_replica_counted'])} |",
        "",
        "## One sealing-and-digestion pass",
        "",
        f"Target with {closure['sites']} matched sites, yield held at {sig(closure['target_yield'])}. Enrichment is the odds ratio against a decoy with one mismatched site.",
        "",
        "| Sealing discrimination | Digestion leak | One pass | Second digestion only | Re-challenged twice | Yield after two |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in closure["rows"]:
        if row["linear_leak"] in (1e-3, 1e-5, 1e-7):
            lines.append(f"| {sig(row['discrimination'])} | {sig(row['linear_leak'])} | {sig(row['enrichment_vs_one_mismatch'])} | {sig(row['second_digestion_only_vs_one_mismatch'])} | {sig(row['rechallenge_twice_vs_one_mismatch'])} | {sig(row['rechallenge_twice_yield'])} |")
    lines += [
        "",
        f"- The relayed discussion proposed a pass threshold of {sig(closure['proposed_enrichment_threshold'])} in one pass at this yield. With the sealing discrimination it stated ({pair(closure['stated_discrimination'])}) the best single pass here is {sig(closure['best_single_pass_at_stated_discrimination'])}.",
        f"- In this grid the threshold needs discrimination of at least {sig(closure['smallest_discrimination_meeting_threshold'])} and a digestion leak of at most {sig(closure['largest_leak_meeting_threshold'])}.",
        "- A second digestion alone only removes unclosed molecules. A decoy sealed by mistake is a covalent circle and survives again.",
        "- Enrichment multiplies across passes only when the decoy is challenged again, and the yield multiplies too.",
        "",
        "## How well a binding energy is known",
        "",
        result["binding_energy_knowledge"]["note"],
        "",
        "| Route to the number | Standard deviation, kcal/mol |",
        "| --- | --- |",
        f"| Designed from sequence, best to standard published model | {pair(result['binding_energy_knowledge']['designed_from_sequence_sigma_kcal'])} |",
        f"| Measured, one construct at a time | {sig(result['binding_energy_knowledge']['measured_sigma_kcal'])} |",
        f"| Same sequence, a second synthesis | {sig(result['binding_energy_knowledge']['between_syntheses_sigma_kcal'])} |",
        "",
        f"- Designed from sequence: mean absolute errors as reported, times 1.25, which assumes Gaussian errors. The range spans the errors as published ({pair(result['binding_energy_knowledge']['designed_from_sequence_raw_sigma_kcal'])}) and the ones adjusted for errors in differences ({pair(result['binding_energy_knowledge']['designed_from_sequence_adjusted_sigma_kcal'])}).",
        "- Measured: a mean of bootstrapped standard errors, used as reported with no conversion.",
        f"- Second synthesis: reported as {sig(result['binding_energy_knowledge']['between_syntheses_as_reported_kcal'])} \"on average\" with no statistic named. Read as a mean absolute difference between two preparations it gives the figure above for the difference and {sig(result['binding_energy_knowledge']['one_synthesis_sigma_kcal'])} for one synthesis.",
        "- Gate G1 noise compares a design's tolerance with the low end of the first row.",
        "",
        "## Tasks",
        "",
        "| Task | Usable bits | Digital time for the same count | Reading |",
        "| --- | --- | --- | --- |",
        f"| {ising['task']} | {pair(ising['usable_bits_by_read_depth'])} | {pair(ising['pod_seconds_to_match_usable_bits'])} s on one pod | {ising['reading']} |",
        f"| {csp['task']} | {pair(csp['usable_bits'])} | {pair(csp['pod_seconds_to_enumerate_usable_bits'])} s on one pod by enumeration | {csp['reading']} |",
        f"| {classifier['task']} | not a search | {sig(classifier['digital_seconds_per_classification'])} s against {sig(classifier['chemistry_seconds_per_classification'])} s | {classifier['reading']} |",
        f"| {native['task']} | {pair(native['usable_bits'])} | {pair(native['pod_years_if_every_state_is_scored_by_a_learned_model'])} pod-years if a learned model scores every state; {pair(native['pod_years_if_every_state_is_simulated'])} if each is simulated | {native['reading']} |",
        "",
        "### Frustrated Ising detail",
        "",
        f"- The ground state itself has {ising['target_exposed_sites']} open sites out of {ising['edges']} edges. Holding its yield at exp(-2) caps enrichment between neighbouring defect counts at {sig(ising['adjacent_enrichment_cap_at_yield_floor'], 4)}.",
        f"- Against a pool of uniformly random states that is {sig(ising['pool_enrichment_at_yield_floor'])}-fold in one pass. A programmed pool sits closer to the target, so this is the end that favours chemistry.",
        f"- Usable bits are then {pair(ising['usable_bits_by_read_depth'])} by read depth. If survivors could be copied and selected again the limit is the molecules, {sig(ising['usable_bits_if_survivors_are_copied'])} bits.",
        f"- A ten-fold enrichment between neighbouring defect counts would leave {sig(ising['target_yield_if_ten_fold_adjacent_enrichment'])} of the ground-state molecules.",
        f"- Closure selection gives enrichment {sig(ising['closure_enrichment_for_frustrated_target'])}: nothing closes.",
        f"- Even if every surviving replica could be read ({sig(ising['molecule_bits'])} bits), one pod repeats that many independent samples in {pair(ising['pod_seconds_to_match_every_surviving_replica'])} s.",
        f"- {ising['stronger_digital_methods']}",
        "",
        "### Native free-energy selection detail",
        "",
        f"- Library: {pair(native['library_bits'])} bits, {pair(native['copies_per_sequence'])} copies of each sequence in the tube.",
    ]
    for row in native["rounds"]:
        lines.append(f"- {row['rounds_with_amplification']} round(s): {pair(row['usable_bits'])} usable bits (molecules allow {sig(row['molecule_bits'])}, or {sig(row['molecule_bits_without_copying'])} without copying).")
    lines += [
        f"- {native['copying']}",
        f"- Chemistry per run: {pair(native['chemistry_usd_per_run'])} USD (unverified). A pod scoring every state with a learned model: {pair(native['pod_usd_if_every_state_is_scored_by_a_learned_model'])} USD.",
        f"- {native['stronger_digital_methods']}",
        "",
        *decision_lines(ising, csp),
    ]
    return "\n".join(lines)


def current_json(written: str, result: dict) -> bool:
    """Compare the canonical report across libm implementations.

    On Orin and Mars only these derived quantities differ, by up to two
    binary64 steps after powers and exponentials. Keep the serialized form,
    inputs, decisions and all other fields exact. Never round a gate input.
    """
    try:
        saved = json.loads(written)
    except ValueError:
        return False
    if json.dumps(saved, indent=2, sort_keys=True) + "\n" != written:
        return False

    def same(old, new, path=()):
        if type(old) is not type(new):
            return False
        if isinstance(new, dict):
            return old.keys() == new.keys() and all(
                same(old[key], value, path + (key,)) for key, value in new.items()
            )
        if isinstance(new, list):
            return len(old) == len(new) and all(same(a, b, path) for a, b in zip(old, new))
        if isinstance(new, float) and old != new and (
            path == ("tasks", "ising_equilibrium_scaffold", "pod_seconds_to_match_every_surviving_replica")
            or (path[:2] == ("closure_frontier", "rows") and path[2:] in {
                ("enrichment_vs_one_mismatch",), ("rechallenge_twice_vs_one_mismatch",),
                ("second_digestion_only_vs_one_mismatch",),
            })
        ):
            return (math.isfinite(old) and math.isfinite(new)
                    and math.nextafter(new, old, steps=2) == old)
        return old == new

    return same(saved, result)


def main(argv: list[str]) -> int:
    result = build(load_parameters())
    outputs = {HERE / "ledger.json": json.dumps(result, indent=2, sort_keys=True) + "\n", HERE / "ledger.md": render(result)}
    if "--check" in argv:
        stale = []
        for path, text in outputs.items():
            written = path.read_text() if path.exists() else ""
            if written != text and not (path.suffix == ".json" and current_json(written, result)):
                stale.append(str(path))
        if stale:
            print("out of date: " + ", ".join(stale))
            return 1
        print("ledger results are current")
        return 0
    for path, text in outputs.items():
        path.write_text(text)
        print(f"wrote {path.relative_to(HERE.parent)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
