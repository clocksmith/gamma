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

STATUSES = ("exact", "reported", "secondary", "extrapolated", "assumed", "unverified")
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
    pooled_needed = {depth: win * usd / solver_usd[1] for depth, usd in run_usd.items()}
    search = {
        "measure": "USD for the ground state of one instance",
        "digital_baseline": f"exact solver, {p['exact_solver_chimera_nodes']['value']}-spin instances with fields, one core",
        "digital_usd_per_instance": solver_usd,
        "chemistry_usd_per_run": run_usd,
        "factor_one_instance_per_run": solver_usd[1] / run_usd["shallow_reads"],
        "core_years_per_instance_for_a_ten_fold_win_one_instance_per_run": win * run_usd["shallow_reads"] / cpu[1] / (YEAR_SECONDS / 3600.0),
        "instances_one_run_must_solve_for_a_ten_fold_win": pooled_needed,
        "largest_prior_bits_per_instance_for_a_ten_fold_win": {
            "shallow_reads": usable[0] - math.log2(pooled_needed["shallow_reads"]),
            "deep_reads": usable[1] - math.log2(pooled_needed["deep_reads"]),
            "deep_reads_if_survivors_are_copied": molecule_bits - math.log2(pooled_needed["deep_reads"]),
        },
        "survives_one_instance_per_run": solver_usd[1] / run_usd["shallow_reads"] >= win,
        "survives_pooled": "open",
        "open_input": "With many instances pooled in one tube the row turns on the ground state's share of the programmed pool at the size compared, which is not in this ledger. Programming each pooled instance is priced at zero here.",
        "inputs": statuses(p, "exact_solver_chimera_seconds", "exact_solver_chimera_nodes", "cpu_core_hour_usd", "reagents_usd_per_run", "sequencing_usd_per_run", "frustrated_target_exposed_sites", "frustrated_example_edges", "yield_floor", *budget),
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
        "open_input": "Counts every read as an independent sample of the right law. The flips a digital sample needs are assumed; an exact sampler would bound them.",
        "inputs": statuses(p, "reads", "reagents_usd_per_run", "sequencing_usd_per_run", "ising_flips_per_independent_sample", "gpu_hour_usd", "gpu_spin_glass_ps_per_flip", "gpu_h100_flips_per_ns"),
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
        "reading": f"The tube's raw rate is {pair(tube_over_pod)} pods. One depletion pass enriches the ground state {sig(pool)}-fold over a random pool, so readout keeps at most {sig(usable[1])} bits, or {sig(molecule_bits)} if survivors could be copied and selected again. An exact solver finds the ground state outright, so the row is decided under Decision arithmetic.",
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
    csp = {
        "task": "Zero-defect constraint problem on a scaffold, 30 to 80 sites, closure selection",
        "selection": "all-or-nothing closure, then digestion, then sequencing",
        "cases": csp_rows,
        "usable_bits": csp_bits,
        "pod_seconds_to_enumerate_usable_bits": [funnel.digital_seconds(csp_bits[0], ops[0], pod_measured[1]), funnel.digital_seconds(csp_bits[1], ops[1], pod_measured[0])],
        "stronger_digital_methods": "Conflict-driven SAT solvers decide 30 to 80 variable instances without enumerating.",
        "reading": "The funnel can work on paper, but only against one-defect decoys as well as the sealing step discriminates, and a digital solver has a shortcut the chemistry lacks.",
        "inputs": statuses(p, "ligase_discrimination", "linear_leak", "circle_recovery", "csp_ops_per_candidate", "bench_target_yield", *budget, *pod_inputs),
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


def decision_lines(ising: dict) -> list[str]:
    search, sampling = ising["decision"]["ground_state_search"], ising["decision"]["sampling"]
    usd, bits = search["chemistry_usd_per_run"], search["largest_prior_bits_per_instance_for_a_ten_fold_win"]
    return [
        "## Decision arithmetic",
        "",
        "Every unsettled input sits at the end of its range that favours chemistry. A candidate survives at a factor of ten or more. Nothing here is a gate result.",
        "",
        "### Frustrated Ising, ground-state search",
        "",
        f"- Digital baseline: {search['digital_baseline']}, {pair(search['digital_usd_per_instance'])} USD an instance (reported times, assumed core price).",
        f"- Chemistry: {sig(usd['shallow_reads'])} USD a run with shallow reads, {sig(usd['deep_reads'])} with deep reads (unverified prices).",
        f"- One instance per run: factor {sig(search['factor_one_instance_per_run'])}. A ten-fold win would need an exact solver to take {sig(search['core_years_per_instance_for_a_ten_fold_win_one_instance_per_run'])} core-years an instance.",
        f"- Many instances pooled in one tube: a ten-fold win needs {sig(search['instances_one_run_must_solve_for_a_ten_fold_win']['deep_reads'])} instances solved in one run. That leaves {sig(bits['deep_reads'])} bits of prior for each, or {sig(bits['deep_reads_if_survivors_are_copied'])} if survivors are copied. Shallow reads leave {sig(bits['shallow_reads']) if bits['shallow_reads'] > 0 else 'none'}.",
        f"- {search['open_input']}",
        "",
        "### Frustrated Ising, sampling",
        "",
        f"- Chemistry: {sig(sampling['chemistry_usd_per_sample'])} USD a sample. Digital: {pair(sampling['digital_usd_per_sample'])} USD a sample ({sampling['digital_baseline']}).",
        f"- Factor {sig(sampling['factor'])}. A ten-fold win would need a digital sample to cost {sig(sampling['flips_per_independent_sample_for_a_ten_fold_win'])} flips.",
        f"- {sampling['open_input']}",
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
        *decision_lines(ising),
    ]
    return "\n".join(lines)


def main(argv: list[str]) -> int:
    result = build(load_parameters())
    outputs = {HERE / "ledger.json": json.dumps(result, indent=2, sort_keys=True) + "\n", HERE / "ledger.md": render(result)}
    if "--check" in argv:
        stale = [str(path) for path, text in outputs.items() if not path.exists() or path.read_text() != text]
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
