#!/usr/bin/env python3
"""Scorer for gates G1, G1 noise and G2 of Chemical Inference (PROTOCOL.md, Gates).

    python3 score/score.py --cases DIR --builder DIR --oracle DIR [--out DIR]

DIR/--cases holds case files. --builder holds seat 6A's results and --oracle seat
6B's, one file per case named <case id>.json. The scorer computes the target law
and the funnel closed forms itself, so each exact number is checked three ways.
It reads no simulator or oracle code. Standard library only.

A gate is PASS, FAIL or INCOMPLETE (a result file is missing). G1 noise is never
PASS: see the protocol.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "ledger"))
import funnel  # noqa: E402

ABSOLUTE = 1e-12          # exact marginals, entry by entry
TARGET_TV = 1e-10         # exact marginal against the target law
RESIDUAL = 1e-12          # detailed balance
PER_DRAW = 1e-9           # perturbed values, draw by draw
RELATIVE = 1e-9           # funnel and readout values
Z_LIMIT = 4.5             # spin means and edge correlations
SPACING_TAU = 3.0         # samples at least this many autocorrelation times apart (choice)
FAMILY_ALPHA = 0.001      # chi-square, divided by the number of stochastic cases
BINOMIAL_TAIL = 1e-6
MIN_EXPECTED_SURVIVORS = 400
SAMPLING_LIMITS = (0.05, 0.10)   # median and 95th percentile of total variation (choice)
SEARCH_LIMITS = (1.0, 3.3)       # median and 95th percentile of bits lost (choice)
GATED_BLANK_BITS = 7.0
DOWNHILL_STEP = 1e-12     # a single flip is downhill only if the log weight rises by more than this
DOSINGS = ("uncalibrated", "calibrated")


# ---------------------------------------------------------------- small numerics

def target_law(case: dict, coupling_scale: float = 1.0, field_sign: float = 1.0) -> list[float]:
    """p* over all states; bit i of the index is set when s_i = +1."""
    n = case["n"]
    logs = []
    for index in range(1 << n):
        s = [1 if index >> i & 1 else -1 for i in range(n)]
        logs.append(coupling_scale * sum(c * s[i] * s[j] for i, j, c in case["edges"]) + field_sign * sum(h * v for h, v in zip(case["fields"], s)))
    top = max(logs)
    weights = [math.exp(v - top) for v in logs]
    total = sum(weights)
    return [w / total for w in weights]


def ground_states(law: list[float]) -> list[int]:
    top = max(law)
    return [k for k, p in enumerate(law) if math.log(p) > math.log(top) - 1e-9]


def total_variation(p: list[float], q: list[float]) -> float:
    return 0.5 * sum(abs(a - b) for a, b in zip(p, q))


def close(a: float, b: float, relative: float = RELATIVE) -> bool:
    return a == b or abs(a - b) <= relative * max(abs(a), abs(b))


def same(x, y, tolerance: float = PER_DRAW) -> bool:
    """Two results agree: numbers to the tolerance, lists and dicts entry by entry, null only with null."""
    if x is None or y is None:
        return x is None and y is None
    if isinstance(x, dict) and isinstance(y, dict):
        return x.keys() == y.keys() and all(same(x[k], y[k], tolerance) for k in x)
    if isinstance(x, list) and isinstance(y, list):
        return len(x) == len(y) and all(same(a, b, tolerance) for a, b in zip(x, y))
    if isinstance(x, (int, float)) and isinstance(y, (int, float)):
        return abs(x - y) <= tolerance * max(1.0, abs(x), abs(y))
    return x == y


def quantile(values: list[float], q: float) -> float:
    """Nearest rank: the value at position ceil(q N) of the sorted list."""
    ordered = sorted(values)
    return ordered[max(0, math.ceil(q * len(ordered)) - 1)]


def upper_gamma(a: float, x: float) -> float:
    """Regularised upper incomplete gamma Q(a, x)."""
    if x <= 0:
        return 1.0
    log_front = -x + a * math.log(x) - math.lgamma(a)
    if x < a + 1:
        term = total = 1.0 / a
        k = a
        for _ in range(100000):
            k += 1
            term *= x / k
            total += term
            if abs(term) < abs(total) * 1e-16:
                break
        return max(0.0, 1.0 - total * math.exp(log_front))
    tiny = 1e-300
    b = x + 1 - a
    c = 1 / tiny
    d = 1 / b
    h = d
    for i in range(1, 100000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        delta = d * c
        h *= delta
        if abs(delta - 1) < 1e-16:
            break
    return min(1.0, h * math.exp(log_front))


def chi_square_p(statistic: float, freedom: int) -> float:
    return upper_gamma(freedom / 2, statistic / 2)


def binomial_two_sided(k: int, n: int, p: float) -> float:
    """Exact two-sided tail: twice the smaller of P(X <= k) and P(X >= k), capped at 1."""
    if p <= 0 or p >= 1:
        return 1.0 if k == (0 if p <= 0 else n) else 0.0

    def log_pmf(j: int) -> float:
        return math.lgamma(n + 1) - math.lgamma(j + 1) - math.lgamma(n - j + 1) + j * math.log(p) + (n - j) * math.log1p(-p)

    def tail(start: int, step: int) -> float:
        total, j = 0.0, start
        while 0 <= j <= n:
            term = math.exp(log_pmf(j))
            total += term
            past_mode = (j - n * p) * step > 0
            if past_mode and term < total * 1e-17:
                break
            j += step
        return min(1.0, total)

    return min(1.0, 2 * min(tail(k, -1), tail(k, 1)))


# ---------------------------------------------------------------- Model A

def state_test(counts: list[int], law: list[float], case: dict, alpha: float) -> dict:
    """Chi-square over all states (pooled to an expected count of five), spin means and edge correlations."""
    n, samples = case["n"], sum(counts)
    cells = [(law[k] * samples, counts[k]) for k in range(len(law)) if law[k] * samples >= 5]
    pooled = [(law[k] * samples, counts[k]) for k in range(len(law)) if law[k] * samples < 5]
    if pooled:
        expected, seen = sum(e for e, _ in pooled), sum(c for _, c in pooled)
        if expected >= 5 or not cells:
            cells.append((expected, seen))
        else:
            cells.sort()
            cells[0] = (cells[0][0] + expected, cells[0][1] + seen)
    statistic = sum((seen - expected) ** 2 / expected for expected, seen in cells if expected > 0)
    p_value = chi_square_p(statistic, max(1, len(cells) - 1))

    def worst(products: list[list[int]]) -> float:
        out = 0.0
        for signs in products:
            mean = sum(p * v for p, v in zip(law, signs))
            seen = sum(c * v for c, v in zip(counts, signs)) / samples
            error = math.sqrt(max(0.0, 1 - mean * mean) / samples)
            out = max(out, 0.0 if seen == mean else (math.inf if error == 0 else abs(seen - mean) / error))
        return out

    spin = [[1 if k >> i & 1 else -1 for k in range(1 << n)] for i in range(n)]
    z_spin = worst(spin)
    z_edge = worst([[a * b for a, b in zip(spin[i], spin[j])] for i, j, _ in case["edges"]])
    return {"chi_square_p": p_value, "cells": len(cells), "largest_spin_z": z_spin, "largest_edge_z": z_edge,
            "ok": p_value >= alpha and z_spin <= Z_LIMIT and z_edge <= Z_LIMIT}


def largest_passing(sigma: list[float], median: list[float], p95: list[float], limits: tuple[float, float]) -> float:
    best = 0.0
    for s, m, p in zip(sigma, median, p95):
        if m > limits[0] or p > limits[1]:
            break
        best = s
    return best


def is_deceptive(case: dict, law: list[float]) -> bool:
    """Every field non-zero, and no chain of strictly downhill single flips from the field-aligned state reaches a ground state.

    Downhill in energy is uphill in probability. A step counts only if the log weight rises by more than DOWNHILL_STEP.
    """
    if any(h == 0 for h in case["fields"]):
        return False
    ground = set(ground_states(law))
    start = sum(1 << i for i, h in enumerate(case["fields"]) if h > 0)
    logs = [math.log(p) for p in law]
    seen, stack = {start}, [start]
    while stack:
        state = stack.pop()
        if state in ground:
            return False
        for i in range(case["n"]):
            step = state ^ (1 << i)
            if step not in seen and logs[step] > logs[state] + DOWNHILL_STEP:
                seen.add(step)
                stack.append(step)
    return True


def is_gated(case: dict, law: list[float]) -> bool:
    """The protocol's gated cases. A deceptive case is reported, never gated."""
    ground = ground_states(law)
    blank = -math.log2(len(ground) / len(law) / sum(law[k] for k in ground))
    return (bool(case.get("perturbation")) and case["n"] >= 10 and all(h != 0 for h in case["fields"]) and len(ground) == 1
            and all(0.5 <= abs(c) <= 1.2 for _, _, c in case["edges"]) and case["K2"] == 100.0 and blank >= GATED_BLANK_BITS
            and not is_deceptive(case, law))


def score_ising(case: dict, builder: dict, oracle: dict, alpha: float) -> dict:
    law = target_law(case)
    problems: list[str] = []
    a, b = builder["exact_marginal"], oracle["exact_marginal"]
    if len(a) != len(law) or len(b) != len(law):
        return {"problems": ["a marginal has the wrong length"], "gated": False}
    worst_entry = max(abs(x - y) for x, y in zip(a, b))
    if worst_entry > ABSOLUTE:
        problems.append(f"exact marginals differ by {worst_entry:.3g}")
    for seat, marginal in (("builder", a), ("oracle", b)):
        distance = total_variation(marginal, law)
        if distance > TARGET_TV:
            problems.append(f"{seat} marginal is {distance:.3g} total variation from the target")
    out: dict = {"largest_marginal_difference": worst_entry}

    ground = ground_states(law)
    inside = set(ground)
    rest = [p for k, p in enumerate(law) if k not in inside]
    mine = {"ground_states": ground,
            "gap": math.log(law[ground[0]]) - math.log(max(rest)) if rest else None,
            "blank_bits_lost": -math.log2(len(ground) / len(law) / sum(law[k] for k in ground)),
            "coupling_ceiling": 0.5 * math.log(1 + case["K2"] / (2 + case["crosstalk"] * 4 * len(case["edges"])) ** 2)}
    for key, value in mine.items():
        for seat, result in (("builder", builder), ("oracle", oracle)):
            if not same(result.get(key), value):
                problems.append(f"{seat} {key} is {result.get(key)}, the scorer gets {value}")
    for key in ("effective_J", "effective_h"):
        if builder.get(key) is None or not same(builder.get(key), oracle.get(key)):
            problems.append(f"seats differ on {key}")

    if len(case["edges"]) <= 3:
        chains = [seat.get("chain") for seat in (builder, oracle)]
        if not all(chains):
            problems.append("a seat reported no microstate chain")
        else:
            for key in ("states", "transitions"):
                if chains[0][key] != chains[1][key]:
                    problems.append(f"chains differ in {key}: {chains[0][key]} against {chains[1][key]}")
            for seat, chain in zip(("builder", "oracle"), chains):
                if chain["unpaired"] != 0 or chain["communicating_classes"] != 1 or not chain["detailed_balance_residual"] < RESIDUAL or not chain["marginal_max_error"] < ABSOLUTE:
                    problems.append(f"{seat} chain: unpaired {chain['unpaired']}, classes {chain['communicating_classes']}, residual {chain['detailed_balance_residual']:.3g}")

    if case.get("stochastic"):
        run = builder.get("stochastic")
        if not run:
            problems.append("the builder reported no stochastic run")
        else:
            if sum(run["state_counts"]) != case["stochastic"]["samples"]:
                problems.append(f"state_counts add up to {sum(run['state_counts'])}, the case asks for {case['stochastic']['samples']} samples")
            if not run["sample_spacing_time"] >= SPACING_TAU * run["tau_time"] * (1 - 1e-12):
                problems.append(f"samples are {run['sample_spacing_time']:.4g} apart, under {SPACING_TAU:g} times tau ({run['tau_time']:.4g})")
            real = state_test(run["state_counts"], b, case, alpha)
            out["stochastic"] = real
            if not real["ok"]:
                problems.append(f"stochastic run does not match the oracle marginal (p {real['chi_square_p']:.3g}, spin z {real['largest_spin_z']:.2f}, edge z {real['largest_edge_z']:.2f})")
            controls = {"couplings_times_1.2": target_law(case, coupling_scale=1.2)}
            if any(h != 0 for h in case["fields"]):
                controls["field_signs_flipped"] = target_law(case, field_sign=-1.0)
            for name, wrong in controls.items():
                verdict = state_test(run["state_counts"], wrong, case, alpha)
                out[f"control_{name}_rejected"] = not verdict["ok"]
                if verdict["ok"]:
                    problems.append(f"control {name} was not rejected, so the stochastic test has no power on this case")

    gated = False
    out["deceptive"] = is_deceptive(case, law)
    if case.get("perturbation"):
        pa, pb = builder.get("perturbed"), oracle.get("perturbed")
        if not pa or not pb:
            problems.append("a seat reported no perturbed block")
        else:
            blocks = [(name, pa.get(name), pb.get(name)) for name in DOSINGS]
            for error in case["perturbation"]["calibration_error_kcal"]:
                key = next((k for k in pb.get("calibrated_with_error", {}) if float(k) == float(error)), None)
                key_a = next((k for k in pa.get("calibrated_with_error", {}) if float(k) == float(error)), None)
                blocks.append((f"calibrated_with_error {error}", pa.get("calibrated_with_error", {}).get(key_a), pb.get("calibrated_with_error", {}).get(key)))
            summary = {}
            if "couplings_out_of_reach" not in pa or not same(pa.get("couplings_out_of_reach"), pb.get("couplings_out_of_reach")):
                problems.append("calibrated: seats differ on couplings_out_of_reach")
            for name, block_a, block_b in blocks:
                if not block_a or not block_b:
                    problems.append(f"{name}: missing from a seat")
                    continue
                if name.startswith("calibrated_with_error") and ("couplings_out_of_reach" not in block_a or not same(block_a.get("couplings_out_of_reach"), block_b.get("couplings_out_of_reach"))):
                    problems.append(f"{name}: seats differ on couplings_out_of_reach")
                for measure in ("tv", "bits_lost"):
                    xs, ys = block_a[measure], block_b[measure]
                    if len(xs) != case["perturbation"]["draws"] or len(ys) != len(xs):
                        problems.append(f"{name} {measure}: wrong number of draws")
                    elif max(abs(x - y) for x, y in zip(xs, ys)) > PER_DRAW:
                        problems.append(f"{name} {measure}: seats differ by {max(abs(x - y) for x, y in zip(xs, ys)):.3g}")
                summary[name] = {"median_tv": quantile(block_b["tv"], 0.5), "p95_tv": quantile(block_b["tv"], 0.95),
                                 "median_bits_lost": quantile(block_b["bits_lost"], 0.5), "p95_bits_lost": quantile(block_b["bits_lost"], 0.95),
                                 "mode_share": sum(1 for v in block_b["mode_in_ground_states"] if v) / len(block_b["mode_in_ground_states"])}
            out["dosing"] = summary
            ta, tb = pa.get("tolerance"), pb.get("tolerance")
            if not ta or not tb:
                problems.append("a seat reported no tolerance sweep")
            else:
                for key in ("sigma", "median_tv", "p95_tv", "median_bits_lost", "p95_bits_lost", "mode_share"):
                    if len(ta[key]) != len(tb[key]) or any(abs(x - y) > PER_DRAW for x, y in zip(ta[key], tb[key])):
                        problems.append(f"tolerance {key}: seats differ")
                if tb["sigma"] != case["perturbation"]["sigma_grid"]:
                    problems.append("tolerance sweep does not follow the case's sigma grid")
                sampling = largest_passing(tb["sigma"], tb["median_tv"], tb["p95_tv"], SAMPLING_LIMITS)
                search = largest_passing(tb["sigma"], tb["median_bits_lost"], tb["p95_bits_lost"], SEARCH_LIMITS)
                for name, mine in (("sampling_tolerance", sampling), ("search_tolerance", search)):
                    for seat, block in (("builder", ta), ("oracle", tb)):
                        if block.get(name) != mine:
                            problems.append(f"{seat} {name} is {block.get(name)}, the sweep gives {mine}")
                out["sampling_tolerance"], out["search_tolerance"] = sampling, search
                gated = is_gated(case, law)
    out["gated"] = gated
    out["problems"] = problems
    return out


# ---------------------------------------------------------------- Model F

def funnel_reference(case: dict) -> dict:
    """Exact survival for each class and the target's odds enrichment, from ledger/funnel.py."""
    passes = case["passes"]
    survival = {}
    if case["operator"] == "closure":
        s = case["closure"]
        open_d = math.inf if s.get("open_discrimination") is None else s["open_discrimination"]
        closure = funnel.Closure(s["seal_exposure"], s["discrimination"], open_d, s["circle_recovery"], s["linear_leak"], s.get("closed_anyway", 0.0))
        for k in case["classes"]:
            survival[k["name"]] = closure.survival(k["matched"], k["mismatched"], k["open"], passes["digestions"]) ** passes["rechallenges"]
    else:
        if passes["digestions"] != 1:
            raise ValueError("depletion takes one digestion")
        s = case["depletion"]
        for k in case["classes"]:
            survival[k["name"]] = funnel.depletion_survival(k["mismatched"] + k["open"], s["per_site_survival"], s["base_recovery"]) ** passes["rechallenges"]
    others = [k for k in case["classes"] if k["name"] != "target"]
    pool = sum(k["prior"] * survival[k["name"]] for k in others) / sum(k["prior"] for k in others)
    return {"survival": survival, "odds_enrichment": math.inf if pool == 0 else survival["target"] / pool}


def by_name(result: dict) -> dict:
    classes = result["classes"]
    return classes if isinstance(classes, dict) else {k["name"]: k for k in classes}


def score_funnel(case: dict, builder: dict, oracle: dict) -> dict:
    reference = funnel_reference(case)
    problems: list[str] = []
    a, b = by_name(builder), by_name(oracle)
    tails = {}
    for name, exact in reference["survival"].items():
        for seat, block in (("builder", a), ("oracle", b)):
            value = block.get(name, {}).get("survival_exact")
            if value is None or not close(value, exact):
                problems.append(f"{seat} survival of {name} is {value}, the closed form gives {exact:.12g}")
        molecules, survivors = a.get(name, {}).get("molecules"), a.get(name, {}).get("survivors")
        if molecules is None or survivors is None:
            problems.append(f"builder simulated no molecules for {name}")
        elif molecules * exact >= MIN_EXPECTED_SURVIVORS:
            tails[name] = binomial_two_sided(survivors, molecules, exact)
            if tails[name] < BINOMIAL_TAIL:
                problems.append(f"builder simulation of {name}: {survivors} of {molecules} survived, tail {tails[name]:.3g}")
    expected = None if math.isinf(reference["odds_enrichment"]) else reference["odds_enrichment"]
    for seat, result in (("builder", builder), ("oracle", oracle)):
        value = result.get("odds_enrichment")
        if (value is None) != (expected is None) or (expected is not None and not close(value, expected)):
            problems.append(f"{seat} odds enrichment is {value}, the closed form gives {expected}")
    return {"problems": problems, "binomial_tails": tails, "simulated_classes_tested": len(tails)}


def score_readout(case: dict, builder: dict, oracle: dict) -> dict:
    problems: list[str] = []
    for variant in ("snapshot", "ideal_quench"):
        va, vb = builder.get(variant), oracle.get(variant)
        if not va or not vb:
            problems.append(f"{variant}: missing from a seat")
            continue
        for key in ("p_ground", "ground_survival", "ground_share_after", "expected_ground_survivors"):
            if not close(va[key], vb[key]):
                problems.append(f"{variant} {key}: {va[key]} against {vb[key]}")
        if [r["reads"] for r in va["reads"]] != case["reads"] or [r["reads"] for r in vb["reads"]] != case["reads"]:
            problems.append(f"{variant}: read depths do not follow the case")
            continue
        for ra, rb in zip(va["reads"], vb["reads"]):
            if not close(ra["expected_ground_reads"], rb["expected_ground_reads"]) or ra["found"] != rb["found"]:
                problems.append(f"{variant} at {ra['reads']} reads: seats differ")
    return {"problems": problems}


# ---------------------------------------------------------------- gates

def noise_gate(cases: dict, ledger: dict) -> dict:
    """Worst gated tolerance against the sourced spread of a design made from sequence."""
    knowledge = ledger["binding_energy_knowledge"]
    sourced = any(status in ("measured", "reported") for status in knowledge["inputs"].values())
    low_end = knowledge["designed_from_sequence_sigma_kcal"][0]
    gated = {name: c for name, c in cases.items() if c.get("gated") and "search_tolerance" in c}
    out = {"gated_cases": sorted(gated), "deceptive_cases": sorted(name for name, c in cases.items() if c.get("deceptive")),
           "designed_from_sequence_low_end_kcal": low_end,
           "measured_sigma_kcal": knowledge["measured_sigma_kcal"], "between_syntheses_sigma_kcal": knowledge["between_syntheses_sigma_kcal"]}
    for result in ("sampling", "search"):
        if not gated:
            out[result] = {"outcome": "INCOMPLETE", "worst_tolerance_kcal": None}
            continue
        worst = min(c[f"{result}_tolerance"] for c in gated.values())
        outcome = "measure first" if not sourced else ("fails uncalibrated" if worst < low_end else "not failed")
        out[result] = {"outcome": outcome, "worst_tolerance_kcal": worst,
                       "worst_case": min(gated, key=lambda name: gated[name][f"{result}_tolerance"])}
    return out


def score(case_dir: Path, builder_dir: Path, oracle_dir: Path, ledger_path: Path) -> dict:
    cases = {}
    for path in sorted(case_dir.glob("*.json")):
        case = json.loads(path.read_text())
        cases[case["id"]] = case
    stochastic = sum(1 for c in cases.values() if c["schema"].endswith(".case/v2") and c.get("stochastic"))
    alpha = FAMILY_ALPHA / max(1, stochastic)
    results: dict = {}
    for name, case in cases.items():
        kind = "ising" if case["schema"].endswith(".case/v2") else ("funnel" if case["schema"].endswith("funnel-case/v1") else "readout")
        files = [directory / f"{name}.json" for directory in (builder_dir, oracle_dir)]
        if not all(f.exists() for f in files):
            results[name] = {"kind": kind, "problems": ["missing result: " + ", ".join(f.parent.name + "/" + f.name for f in files if not f.exists())], "missing": True}
            continue
        builder, oracle = (json.loads(f.read_text()) for f in files)
        try:
            found = {"ising": lambda: score_ising(case, builder, oracle, alpha), "funnel": lambda: score_funnel(case, builder, oracle),
                     "readout": lambda: score_readout(case, builder, oracle)}[kind]()
        except (KeyError, TypeError, ValueError, IndexError) as error:
            found = {"problems": [f"result could not be read: {type(error).__name__}: {error}"]}
        results[name] = dict(found, kind=kind)

    def gate(kinds: tuple[str, ...]) -> str:
        chosen = [r for r in results.values() if r["kind"] in kinds]
        if not chosen or any(r.get("missing") for r in chosen):
            return "INCOMPLETE"
        return "FAIL" if any(r["problems"] for r in chosen) else "PASS"

    ledger = json.loads(ledger_path.read_text())
    return {"schema": "gamma.chemical_inference.score/v1", "cases": results,
            "gates": {"G1": gate(("ising",)), "G1_noise": noise_gate(results, ledger), "G2": gate(("funnel", "readout"))}}


def render(result: dict) -> str:
    gates, noise = result["gates"], result["gates"]["G1_noise"]
    lines = ["# Gate scores", "", "Generated by `score/score.py`. Do not edit by hand.", "",
             f"- **G1, exactness:** {gates['G1']}", f"- **G2, funnel:** {gates['G2']}"]
    for name in ("sampling", "search"):
        block = noise[name]
        worst = block["worst_tolerance_kcal"]
        tolerance = "none" if worst is None else (f"below the sweep's first value on {block['worst_case']}" if worst == 0 else f"{worst:g} kcal/mol on {block['worst_case']}")
        lines.append(f"- **G1 noise, {name}:** {block['outcome']}. Worst gated tolerance: {tolerance}. A design made from sequence has a spread of at least {noise['designed_from_sequence_low_end_kcal']:.2f}.")
    for name in noise["deceptive_cases"]:
        case = result["cases"][name]
        if "search_tolerance" in case:
            lines.append(f"- Deceptive, reported and not gated: {name}, sampling tolerance {case['sampling_tolerance']:g}, search tolerance {case['search_tolerance']:g} kcal/mol.")
        else:
            lines.append(f"- Deceptive, reported and not gated: {name}.")
    lines += ["", "| Case | Kind | Result |", "| --- | --- | --- |"]
    for name, case in result["cases"].items():
        lines.append(f"| {name} | {case['kind']} | {'ok' if not case['problems'] else '; '.join(case['problems'])} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Score gates G1, G1 noise and G2.")
    for name in ("--cases", "--builder", "--oracle"):
        parser.add_argument(name, type=Path, required=True)
    parser.add_argument("--ledger", type=Path, default=HERE.parent / "ledger" / "ledger.json")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    result = score(args.cases, args.builder, args.oracle, args.ledger)
    if args.out:
        args.out.mkdir(parents=True, exist_ok=True)
        (args.out / "score.json").write_text(json.dumps(result, indent=1) + "\n")
        (args.out / "score.md").write_text(render(result))
    print(render(result))
    return 0 if result["gates"]["G1"] == "PASS" and result["gates"]["G2"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
