"""Independent scoring for the shared-checkout layout development screen."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import asdict, dataclass, is_dataclass
from hashlib import sha256
from importlib import import_module
import inspect
from itertools import combinations, product
import json
from math import comb, isclose, isfinite
from pathlib import Path
import platform
from random import Random
from statistics import mean, median
import sys
from time import perf_counter_ns, process_time_ns

ROWS, COLS = 8, 16
CELLS = ROWS * COLS
HOLES = {(3, 4): "small", (5, 8): "large"}
CONTROLS = ("blank", "filled", "neighbor", "copy", "local", "local_balanced", "train_analog")
METHODS = (*CONTROLS, "solve")
POLICY = {
    "useful_hidden_accuracy": 0.85,
    "useful_balanced_accuracy": 0.75,
    "relaxed_hidden_accuracy": 0.75,
    "relaxed_balanced_accuracy": 0.70,
    "minimum_solve_useful_rate": 0.50,
    "minimum_solve_useful_gain_over_each_cheap_arm": 0.10,
    "minimum_challenge_group_cases_with_both_labels": 10,
    "minimum_challenge_macro_pair_auc": 0.80,
    "minimum_challenge_top1_capture_of_useful_available": 0.90,
    "minimum_find_to_check_cpu_ratio": 10,
    "read_caps": [1, 2, 3, 4],
    "train_amortization_attempts": [1, 100, 10_000],
    "score_tie_abs_tolerance": 1e-9,
    "solve_timing_repeats": 3,
    "control_timing_repeats": 5,
    "check_timing_repeats": 9,
}
LOCAL_PREFIXES = (0, 2, 4, 8, 12)
CHALLENGE_SEED = 620261226


def dump(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)


def digest(value):
    return sha256(dump(value).encode()).hexdigest()


def canonical(value):
    """Stable fingerprint of fitted state across fresh Python processes."""
    if value is None or isinstance(value, (str, int, float)):
        return value
    if isinstance(value, bytes):
        return {"bytes": value.hex()}
    if is_dataclass(value):
        return {"type": type(value).__qualname__, "fields": canonical(asdict(value))}
    if isinstance(value, dict):
        pairs = [[canonical(key), canonical(item)] for key, item in value.items()]
        return {"mapping": sorted(pairs, key=lambda pair: dump(pair[0]))}
    if isinstance(value, (tuple, list)):
        return {type(value).__name__: [canonical(item) for item in value]}
    if isinstance(value, (set, frozenset)):
        return {type(value).__name__: sorted(map(canonical, value), key=dump)}
    if hasattr(value, "__dict__"):
        return {"type": type(value).__qualname__, "fields": canonical(vars(value))}
    raise TypeError(f"Cannot fingerprint fitted state of type {type(value).__name__}")


def full_layout(value):
    return isinstance(value, str) and len(value) == CELLS and set(value) <= {"0", "1"}


def masked(observed):
    if len(observed) != CELLS or set(observed) - {"0", "1", "?"}:
        raise ValueError("observed layout must be an 8x16 string of 0, 1 and ?")
    hidden = tuple(index for index, cell in enumerate(observed) if cell == "?")
    rows, cols = map(set, zip(*(divmod(index, COLS) for index in hidden))) if hidden else (set(), set())
    size = HOLES.get((len(rows), len(cols)))
    if not size or len(hidden) != len(rows) * len(cols):
        raise ValueError("expected one rectangular 3x4 or 5x8 mask")
    if max(rows) - min(rows) + 1 != len(rows) or max(cols) - min(cols) + 1 != len(cols):
        raise ValueError("mask rows and columns must be contiguous")
    return hidden, size


def write_hidden(observed, hidden, bits):
    completed = list(observed)
    for index, bit in zip(hidden, bits, strict=True):
        completed[index] = bit
    return "".join(completed)


def distance(left, right):
    row, col = divmod(left, COLS)
    other_row, other_col = divmod(right, COLS)
    return abs(row - other_row) + abs(col - other_col)


@dataclass(frozen=True)
class Mask:
    hidden: tuple
    size: str
    known: tuple
    near: tuple
    shifts: tuple
    known_bits: int

    @classmethod
    def from_observed(cls, observed):
        hidden, size = masked(observed)
        known = tuple(index for index in range(CELLS) if index not in hidden)
        near = tuple(tuple(sorted(known, key=lambda j: (distance(i, j), j))[:LOCAL_PREFIXES[-1]]) for i in hidden)
        shifts = []
        for dr, dc in product(range(-3, 4), range(-4, 5)):
            if (dr, dc) == (0, 0):
                continue
            pairs = tuple((i, (r + dr) * COLS + c + dc) for i in range(CELLS)
                          for r, c in [divmod(i, COLS)]
                          if 0 <= r + dr < ROWS and 0 <= c + dc < COLS)
            known_pairs = tuple((i, j) for i, j in pairs if i in known and j in known)
            sources = dict((i, j) for i, j in pairs if i in hidden and j in known)
            if known_pairs and sources:
                target_bits = sum(1 << (CELLS - 1 - i) for i, _ in known_pairs)
                shifts.append((abs(dr) + abs(dc), dr * COLS + dc, target_bits, len(known_pairs), sources))
        return cls(hidden, size, known, near, tuple(shifts),
                   sum(1 << (CELLS - 1 - index) for index in known))


def fit_controls(training, masks):
    local_models = {}
    for mask in masks:
        tables = []
        for index, context in zip(mask.hidden, mask.near, strict=True):
            table = [Counter() for _ in LOCAL_PREFIXES]
            for full in training:
                key = "".join(full[source] for source in context)
                for counts, length in zip(table, LOCAL_PREFIXES, strict=True):
                    counts[key[:length], full[index]] += 1
            tables.append(table)
        prior = sum(full[index] == "1" for full in training for index in mask.hidden)
        local_models[mask.hidden] = (tables, prior / (len(training) * len(mask.hidden)))
    return local_models, tuple((int(full, 2), full) for full in training)


def neighbor_bits(observed, mask):
    return tuple("1" if sum((1 if observed[j] == "1" else -1) * 2 ** -distance(i, j)
                            for j in near[:8]) > 0 else "0"
                 for i, near in zip(mask.hidden, mask.near, strict=True))


def control(name, observed, mask, trained):
    if name in ("blank", "filled"):
        return observed.replace("?", "1" if name == "filled" else "0")
    if name == "neighbor":
        bits = neighbor_bits(observed, mask)
    elif name == "copy":
        # Fit a translation on known-known pairs only. Back off to neighbors at uncovered sites.
        query = int(observed.replace("?", "0"), 2)
        def shift_error(shift):
            length, offset, target_bits, overlap, sources = shift
            translated = query << offset if offset >= 0 else query >> -offset
            mismatches = ((query ^ translated) & target_bits).bit_count()
            return (mismatches + 1) / (overlap + 2), -len(sources), length

        ranked = sorted(mask.shifts, key=shift_error)
        bits = tuple(next((observed[shift[-1][i]] for shift in ranked if i in shift[-1]), fallback)
                     for i, fallback in zip(mask.hidden, neighbor_bits(observed, mask), strict=True))
    elif name == "train_analog":
        query = int(observed.replace("?", "0"), 2)
        donors = sorted(trained[1], key=lambda item: ((item[0] ^ query) & mask.known_bits).bit_count())[:7]
        # Rank-weighted vote of the nearest training crops, ties in training order.
        bits = tuple("1" if sum((len(donors) - rank) * (1 if full[i] == "1" else -1)
                                for rank, (_, full) in enumerate(donors)) > 0 else "0"
                     for i in mask.hidden)
    elif name in ("local", "local_balanced"):
        tables, prior = trained[0][mask.hidden]
        cutoff = 0.5 if name == "local" else prior
        predicted = []
        for context, table in zip(mask.near, tables, strict=True):
            key = "".join(observed[source] for source in context)
            probability = prior
            for length, counts in zip(LOCAL_PREFIXES, table, strict=True):
                ones = counts[key[:length], "1"]
                zeros = counts[key[:length], "0"]
                probability = (ones + 4 * probability) / (ones + zeros + 4)
            predicted.append("1" if probability > cutoff else "0")
        bits = predicted
    else:
        raise ValueError(f"unknown control {name}")
    return write_hidden(observed, mask.hidden, bits)


def check(score, model, observed, candidate):
    """Deployment-shaped check: validate the input constraints and evaluate learned score."""
    formed = full_layout(candidate)
    kept = sum(wanted == actual for wanted, actual in zip(observed, candidate, strict=True)
               if wanted != "?") if formed else 0
    valid = formed and kept == CELLS - observed.count("?")
    value = score(model, candidate) if valid else None
    if valid and (value is None or not isfinite(value)):
        raise ValueError("nonfinite learned objective")
    return {"formed": formed, "observed_correct": kept, "valid": valid, "score": value}


def offline_score(checked, candidate, truth, mask):
    if not full_layout(truth):
        raise ValueError("evaluation truth is not a full binary layout")
    correct = Counter(truth[i] for i in mask.hidden if checked["formed"] and candidate[i] == truth[i])
    total = Counter(truth[i] for i in mask.hidden)
    accuracy = sum(correct.values()) / len(mask.hidden)
    balanced = mean(correct[bit] / total[bit] for bit in total)
    return {
        **checked,
        "hidden_correct": sum(correct.values()),
        "one_correct": correct["1"],
        "zero_correct": correct["0"],
        "hidden_accuracy": accuracy,
        "balanced_accuracy": balanced,
        "hidden_exact": accuracy == 1,
        "useful": checked["valid"] and accuracy >= POLICY["useful_hidden_accuracy"]
        and balanced >= POLICY["useful_balanced_accuracy"],
        "useful_relaxed": checked["valid"] and accuracy >= POLICY["relaxed_hidden_accuracy"]
        and balanced >= POLICY["relaxed_balanced_accuracy"],
    }


def timed(call, repeats):
    samples = []
    for _ in range(repeats):
        wall = perf_counter_ns()
        cpu = process_time_ns()
        result = call()
        samples.append((process_time_ns() - cpu, perf_counter_ns() - wall))
    cpu_ns, wall_ns = map(median, zip(*samples))
    return result, {"cpu_ns": cpu_ns, "wall_ns": wall_ns, "repeats": repeats}


def challenge_cases(mask, candidates, row_index):
    """Contrast actual arms and nearby mistakes generated without the answer key."""
    rng = Random(CHALLENGE_SEED + row_index)
    unique = dict.fromkeys(candidate for candidate in candidates if full_layout(candidate))
    for candidate in tuple(unique):
        flips = rng.sample(mask.hidden, 4)
        for count in (1, 4):
            changed = list(candidate)
            for index in flips[:count]:
                changed[index] = "0" if candidate[index] == "1" else "1"
            unique["".join(changed)] = None
    return tuple(unique)


def challenge_scores(scored):
    ranked = sorted((row for row in scored if row["valid"]), key=lambda row: -row["score"])
    useful = sum(row["useful"] for row in ranked)
    pairs = useful * (len(ranked) - useful)
    points = 0
    for left, right in combinations(ranked, 2):
        if left["useful"] == right["useful"]:
            continue
        if isclose(left["score"], right["score"], abs_tol=POLICY["score_tie_abs_tolerance"], rel_tol=0):
            points += 0.5
        else:
            points += left["useful"]
    caps = {}
    for cap in POLICY["read_caps"]:
        reads = min(cap, len(ranked))
        ties = [row for row in ranked if reads and isclose(
            row["score"], ranked[reads - 1]["score"],
            abs_tol=POLICY["score_tie_abs_tolerance"], rel_tol=0)]
        above_ties = reads - sum(row in ties for row in ranked[:reads])
        useful_ties = sum(row["useful"] for row in ties)
        tied_reads = reads - above_ties
        top_hit = any(row["useful"] for row in ranked[:above_ties])
        if tied_reads and not top_hit:
            top_hit = 1 - comb(len(ties) - useful_ties, tied_reads) / comb(len(ties), tied_reads)
        caps[str(cap)] = {
            "score_ranked_probability": top_hit,
            "random_without_replacement_probability": (
                1 - comb(len(ranked) - useful, reads) / comb(len(ranked), reads)),
        }
    return {"distinct_valid": len(ranked), "useful": useful, "pairs": pairs, "auc_points": points,
            "caps": caps}


def metrics(rows, name):
    arm = [row["arms"][name] for row in rows]
    positives = sum(row["hidden_ones"] for row in rows)
    hidden = sum(row["hidden"] for row in rows)
    negatives = hidden - positives
    correct_ones = sum(item["one_correct"] for item in arm)
    correct_zeros = sum(item["zero_correct"] for item in arm)
    known = CELLS * len(rows) - hidden
    n = len(rows)
    one_recall = correct_ones / positives if positives else None
    zero_recall = correct_zeros / negatives if negatives else None
    return {
        "hidden_accuracy": (correct_ones + correct_zeros) / hidden,
        "balanced_accuracy": mean(value for value in (one_recall, zero_recall) if value is not None),
        "case_mean_balanced_accuracy": mean(item["balanced_accuracy"] for item in arm),
        "one_recall": one_recall, "zero_recall": zero_recall,
        "hidden_exact": sum(item["hidden_exact"] for item in arm),
        "valid_exact": sum(item["hidden_exact"] and item["valid"] for item in arm),
        "well_formed": sum(item["formed"] for item in arm),
        "valid": sum(item["valid"] for item in arm),
        "observed_cell_accuracy": sum(item["observed_correct"] for item in arm) / known,
        "useful": sum(item["useful"] for item in arm),
        "useful_rate": sum(item["useful"] for item in arm) / n,
        "useful_relaxed": sum(item["useful_relaxed"] for item in arm),
        "mean_find_cpu_ns": mean(item["find"]["cpu_ns"] for item in arm),
        "median_find_cpu_ns": median(item["find"]["cpu_ns"] for item in arm),
        "mean_find_wall_ns": mean(item["find"]["wall_ns"] for item in arm),
        "mean_check_cpu_ns": mean(item["check"]["cpu_ns"] for item in arm),
        "median_check_cpu_ns": median(item["check"]["cpu_ns"] for item in arm),
        "mean_check_wall_ns": mean(item["check"]["wall_ns"] for item in arm),
    }


def verifier_summary(rows, key):
    assessments = [row[key] for row in rows]
    comparable = [item for item in assessments if item["pairs"]]
    available = sum(item["useful"] > 0 for item in assessments)
    cases = len(rows)
    pairs = sum(item["pairs"] for item in assessments)
    return {
        "with_useful_candidate": available,
        "with_both_labels": len(comparable),
        "pairs": pairs,
        "case_macro_auc": mean(item["auc_points"] / item["pairs"] for item in comparable) if comparable else None,
        "pooled_pair_auc": sum(item["auc_points"] for item in comparable) / pairs if pairs else None,
        "mean_distinct_valid": mean(item["distinct_valid"] for item in assessments),
        "oracle_useful_rate": available / cases,
        "caps": {str(cap): {
            "score_ranked_useful_rate": mean(item["caps"][str(cap)]["score_ranked_probability"]
                                            for item in assessments),
            "random_useful_rate": mean(item["caps"][str(cap)]["random_without_replacement_probability"]
                                       for item in assessments),
            "score_ranked_capture_when_useful_available": (
                sum(item["caps"][str(cap)]["score_ranked_probability"] for item in assessments) / available
                if available else None),
        } for cap in POLICY["read_caps"]},
    }


def objective_misses(rows):
    misses = [row for row in rows if row["arms"]["solve"]["valid"]
              and not row["arms"]["solve"]["hidden_exact"]]
    deltas = [row["arms"]["solve"]["score"] - row["offline_truth_objective_score"] for row in misses]
    tolerance = POLICY["score_tie_abs_tolerance"]
    return {
        "valid_nonexact_solve": len(misses),
        "solve_scores_above_offline_truth": sum(delta > tolerance for delta in deltas),
        "solve_ties_offline_truth": sum(abs(delta) <= tolerance for delta in deltas),
        "solve_scores_below_offline_truth": sum(delta < -tolerance for delta in deltas),
        "useful_solve_with_no_useful_cheap_candidate": sum(
            row["arms"]["solve"]["useful"] and not any(row["arms"][arm]["useful"] for arm in CONTROLS)
            for row in rows),
        "useless_solve_when_a_cheap_candidate_is_useful": sum(
            not row["arms"]["solve"]["useful"] and any(row["arms"][arm]["useful"] for arm in CONTROLS)
            for row in rows),
    }


def summarize(rows):
    groups = {"all": rows}
    for row in rows:
        for key in (row["size"], row["family"], row["family"] + "/" + row["size"]):
            groups.setdefault(key, []).append(row)
    return {
        key: {
            "cases": len(items),
            "hidden_cells": sum(row["hidden"] for row in items),
            "hidden_ones": sum(row["hidden_ones"] for row in items),
            "single_class_holes": sum(row["hidden_ones"] in (0, row["hidden"]) for row in items),
            "arms": {name: metrics(items, name) for name in METHODS},
            "verifier_on_actual_arms": verifier_summary(items, "actual"),
            "verifier_on_arms_and_perturbations": verifier_summary(items, "challenge"),
            "objective_misses": objective_misses(items),
        }
        for key, items in groups.items()
    }


def audit_exact(score, model, observed, mask, found):
    """Independent full-score enumeration on one small case per family."""
    if not found["valid"]:
        return {"candidates": 0, "objective_optimal": False}
    candidates = (write_hidden(observed, mask.hidden, bits)
                  for bits in product("01", repeat=len(mask.hidden)))
    optimum = max(score(model, candidate) for candidate in candidates)
    return {"candidates": 2 ** len(mask.hidden), "best_score": optimum,
            "objective_optimal": isclose(found["score"], optimum, rel_tol=0,
                                         abs_tol=POLICY["score_tie_abs_tolerance"])}


def row_pairs(row):
    return tuple(int(row[i:i + 2], 2) for i in range(COLS - 1))


def patch_score(full, weights, scale):
    rows = [row_pairs(full[i:i + COLS]) for i in range(0, CELLS, COLS)]
    return sum(weights[4 * a + b] for top, bottom in zip(rows, rows[1:])
               for a, b in zip(top, bottom, strict=True)) / scale


def audit_large(model_api, model, observed, found):
    """Maximize the learned patch objective independently with a row frontier."""
    previous = {}
    transitions = 0
    weights = model.patch_weights
    for start in range(0, CELLS, COLS):
        row = observed[start:start + COLS]
        free = tuple(index for index, bit in enumerate(row) if bit == "?")
        states = []
        for bits in product("01", repeat=len(free)):
            resolved = list(row)
            for index, bit in zip(free, bits, strict=True):
                resolved[index] = bit
            states.append(row_pairs("".join(resolved)))
        if not previous:
            previous = dict.fromkeys(states, 0)
            continue
        transitions += len(previous) * len(states)
        previous = {
            bottom: max(value + sum(weights[4 * a + b] for a, b in zip(top, bottom, strict=True))
                        for top, value in previous.items())
            for bottom in states
        }
    optimum = max(previous.values()) / model_api.SCORE_SCALE
    return {"row_transitions": transitions, "best_score": optimum,
            "objective_optimal": found["valid"] and isclose(
                found["score"], optimum, rel_tol=0, abs_tol=POLICY["score_tie_abs_tolerance"])}


def evaluate(evaluation, model_api, model, control_models, masks):
    rows, exact = [], {}
    for index, (family, observed, truth) in enumerate(evaluation):
        hidden, size = masked(observed)
        mask = masks[hidden]
        candidates, checked, arms = [], [], {}
        for name in METHODS:
            if name == "solve":
                candidate, find_time = timed(lambda: model_api.solve(model, observed),
                                             POLICY["solve_timing_repeats"])
            else:
                candidate, find_time = timed(lambda: control(name, observed, mask, control_models),
                                             POLICY["control_timing_repeats"])
            result, check_time = timed(lambda: check(model_api.score, model, observed, candidate),
                                       POLICY["check_timing_repeats"])
            candidates.append(candidate)
            checked.append(result)
            arms[name] = {"find": find_time, "check": check_time}
        work = None
        if hasattr(model_api, "solve_with_work"):
            counted, work = model_api.solve_with_work(model, observed)
            if counted != candidates[-1]:
                raise ValueError("counted solve disagrees with timed solve")
        weights = getattr(model, "patch_weights", None)
        scale = getattr(model_api, "SCORE_SCALE", None)
        group = size + "/" + family
        if group not in exact:
            if size == "small":
                exact[group] = audit_exact(model_api.score, model, observed, mask, checked[-1])
            elif weights is not None and scale is not None:
                exact[group] = audit_large(model_api, model, observed, checked[-1])
        if weights is not None and scale is not None:
            for candidate, result in zip(candidates, checked, strict=True):
                if result["valid"] and patch_score(candidate, weights, scale) != result["score"]:
                    raise ValueError("direct 2x2 reference disagrees with learned score API")
        challenge = challenge_cases(mask, candidates, index)
        challenge_checks = [check(model_api.score, model, observed, candidate) for candidate in challenge]

        # All generation, learned checks and independent optimization audits above see only observations.
        if not full_layout(truth) or not check(lambda *_: 0, None, observed, truth)["valid"]:
            raise ValueError(f"case {index} truth disagrees with observed cells")
        for name, candidate, result in zip(METHODS, candidates, checked, strict=True):
            arms[name].update(offline_score(result, candidate, truth, mask))
            arms[name]["hidden_bits"] = "".join(candidate[i] for i in hidden) if result["formed"] else None
        actual = {candidate: arms[name] for name, candidate in zip(METHODS, candidates, strict=True)
                  if arms[name]["valid"]}
        challenged = [offline_score(result, candidate, truth, mask)
                      for candidate, result in zip(challenge, challenge_checks, strict=True)]
        rows.append({
            "case": index, "family": family, "size": size, "hidden": len(hidden),
            "hidden_ones": sum(truth[i] == "1" for i in hidden), "arms": arms,
            "offline_truth_objective_score": model_api.score(model, truth),
            "solve_work": work, "actual": challenge_scores(actual.values()), "challenge": challenge_scores(challenged),
        })
    return rows, exact


def source_hashes():
    root = Path(__file__).resolve().parent
    return {name: sha256((root / name).read_bytes()).hexdigest() for name in (
        "layout_score.py", "test_layout_score.py", "layout_cases.py", "layout_model.py",
    )}


def freeze():
    sources = source_hashes()
    prefix = (__package__ + ".") if __package__ else ""
    case_api = import_module(prefix + "layout_cases")
    model_api = import_module(prefix + "layout_model")
    training = case_api.training()
    evaluation = case_api.evaluation()
    if not training or not all(map(full_layout, training)) or not evaluation:
        raise ValueError("expected nonempty binary training crops and evaluation cases")

    masks = {}
    by_size = {}
    for family, observed, _ in evaluation:
        hidden, size = masked(observed)
        if not family or by_size.setdefault(size, hidden) != hidden:
            raise ValueError("expected named families and one frozen mask per size")
        if hidden not in masks:
            masks[hidden] = Mask.from_observed(observed)
    if set(by_size) != set(HOLES.values()):
        raise ValueError("expected both mask sizes")

    data_hash = digest([training, evaluation])
    if hasattr(case_api, "digest") and case_api.digest() != data_hash:
        raise ValueError("case producer digest disagrees with scorer input digest")
    model, fit_time = timed(lambda: model_api.fit(list(training)), 1)
    trained, control_fit_time = timed(lambda: fit_controls(training, masks.values()), 1)
    objective = {
        "score_function": sha256(inspect.getsource(model_api.score).encode()).hexdigest(),
        "model_source": sources["layout_model.py"],
        "patch_weights": digest(model.patch_weights) if hasattr(model, "patch_weights") else None,
        "fitted_model": digest(canonical(model)),
    }
    manifest = {
        "status": "shared-checkout development only",
        "source_sha256": sources,
        "input_sha256": data_hash,
        "training_sha256": digest(training),
        "evaluation_sha256": digest(evaluation),
        "training_count": len(training),
        "evaluation_count": len(evaluation),
        "masks": by_size,
        "controls": CONTROLS,
        "fitted_controls_sha256": digest(canonical(trained)),
        "objective": objective,
        "objective_sha256": digest(objective),
        "policy": POLICY,
        "policy_sha256": digest(POLICY),
    }
    if source_hashes() != sources:
        raise ValueError("a frozen source file changed while building the manifest")
    return manifest, (training, evaluation, model_api, model, trained, masks), (fit_time, control_fit_time)


def input_audit(training, evaluation):
    """Offline audit only. Preserve original multiplicities in every arm."""
    train_set = set(training)
    crops = Counter((family, truth) for family, _, truth in evaluation)
    pair_counts = Counter()
    for family, observed, truth in evaluation:
        pair_counts[(family, truth, masked(observed)[1])] += 1
    balanced_pairs = all(pair_counts[(family, truth, "small")] == pair_counts[(family, truth, "large")]
                         for family, truth in crops)
    return {
        "train_duplicate_rows": len(training) - len(train_set),
        "evaluation_with_train_truth_overlap": sum(truth in train_set for _, _, truth in evaluation),
        "distinct_eval_family_truth_pairs": len(crops),
        "paired_mask_truth_multiplicities_match": balanced_pairs,
        "hidden_positives_are_non_space_occupancy": True,
    }


def work_summary(rows):
    scopes = {}
    for size in HOLES.values():
        counters = [row["solve_work"] for row in rows if row["size"] == size and row["solve_work"] is not None]
        if counters:
            scopes[size] = {
                "cases": len(counters),
                "counters_mean": {key: mean(row[key] for row in counters) for key in counters[0]},
            }
    return scopes


def headroom(summary, exact_audits):
    outcomes = {}
    for size in HOLES.values():
        group = summary[size]
        solved = group["arms"]["solve"]
        cheap = max(CONTROLS, key=lambda name: group["arms"][name]["useful_rate"])
        baseline = group["arms"][cheap]
        a = group["verifier_on_actual_arms"]
        auc = a["case_macro_auc"]
        capture = a["caps"]["1"]["score_ranked_capture_when_useful_available"]
        gain = solved["useful_rate"] - baseline["useful_rate"]
        time_ratio = solved["mean_find_cpu_ns"] / solved["mean_check_cpu_ns"]
        tests = {
            "solve_useful_often": solved["useful_rate"] >= POLICY["minimum_solve_useful_rate"],
            "solve_beats_best_cheap": gain >= POLICY["minimum_solve_useful_gain_over_each_cheap_arm"],
            "verifier_has_contrasts": a["with_both_labels"] >= POLICY["minimum_challenge_group_cases_with_both_labels"],
            "verifier_orders_usefulness": auc is not None and auc >= POLICY["minimum_challenge_macro_pair_auc"],
            "verifier_top1_captures_useful": capture is not None
            and capture >= POLICY["minimum_challenge_top1_capture_of_useful_available"],
            "find_materially_costlier_than_check": time_ratio >= POLICY["minimum_find_to_check_cpu_ratio"],
            "exact_audit_agrees": any(group.startswith(size + "/") for group in exact_audits)
            and all(item["objective_optimal"] for group, item in exact_audits.items()
                    if group.startswith(size + "/")),
        }
        outcomes[size] = {
            "decision": "continue digital headroom investigation" if all(tests.values()) else "stop this route",
            "screen_conditions": tests,
            "best_cheap_usefulness": cheap,
            "solve_useful_rate_gain": gain,
            "mean_find_to_check_cpu_ratio": time_ratio,
            "mean_find_to_check_wall_ratio": solved["mean_find_wall_ns"] / solved["mean_check_wall_ns"],
        }
    return outcomes


def cost_ledger(summary, outcomes, fit_times, training_size, model):
    fit, controls_fit = fit_times
    ledger = {
        "training": {
            "shared_binary_crop_payload_bits": training_size * CELLS,
            "learned_objective_fit": fit,
            "learned_objective_fit_work": getattr(model, "fit_work", None),
            "local_and_analog_control_fit_combined": controls_fit,
            "patch_weight_bits_if_signed_32_bit": len(getattr(model, "patch_weights", ())) * 32,
            "deployment_model_and_training_transfer_are_separate_from_request_payload": True,
        },
        "assumptions": [
            "Logical payloads only. Model residency, framing, coding, latency, power and monetary conversion are unmeasured.",
            "All arms see the same input. A colocated digital solver does not cross a separate interface.",
            "Fixed mask mode agreed in advance. Add one mode bit if both fixed masks share the interface.",
            "Full-layout reads permit an observed-cell check. Hidden-only reads rely on local reconstruction of known cells.",
            "Checking a completed layout charges format, observed-cell validity and one learned-objective score, without truth.",
            "Retries of deterministic arms on the same input reproduce their output. IID numbers are hypothetical accounting.",
            "Amortized training for a trained control uses the combined control fit, an upper bound for that arm.",
            "Every candidate paid the same trained verifier. The cost for plain controls also includes shared verifier fit.",
            "Any-useful among multiple candidates is an offline oracle bound. Returning the highest score has top-one yield.",
        ],
        "sizes": {},
    }
    for shape, size in HOLES.items():
        area = shape[0] * shape[1]
        write = CELLS - area
        group = summary[size]
        solved = group["arms"]["solve"]
        check_ns = solved["mean_check_cpu_ns"]
        arms = {}
        for name, arm in group["arms"].items():
            train_ns = fit["cpu_ns"] + (
                controls_fit["cpu_ns"] if name in ("local", "local_balanced", "train_analog") else 0)
            q = arm["useful_rate"]
            verified = arm["mean_find_cpu_ns"] + arm["mean_check_cpu_ns"]
            arms[name] = {
                "offline_useful_rate": q,
                "attempt_cpu_ns": verified,
                "iid_attempts_per_useful": 1 / q if q else None,
                "iid_retry_attempts_per_useful": 1 / q - 1 if q else None,
                "iid_full_layout_bits_per_useful_at_one_read": (write + CELLS) / q if q else None,
                "iid_cpu_ns_per_useful_including_amortized_training": {
                    str(n): (verified + train_ns / n) / q if q else None
                    for n in POLICY["train_amortization_attempts"]
                },
            }
        traffic = {str(r): {
            "write_once_known_bits": write,
            "write_once_bits_if_mask_bitmap_sent": write + CELLS,
            "full_candidate_read_bits": r * CELLS,
            "hidden_only_read_bits": r * area,
            "write_plus_full_reads_bits": write + r * CELLS,
            "write_plus_hidden_reads_bits": write + r * area,
            "record_crossings": 1 + r,
            "boundary_phases_if_batched": 2,
            "measured_full_checks_cpu_ns_linear_projection": r * check_ns,
        } for r in POLICY["read_caps"]}
        envelope = None
        if outcomes[size]["decision"] == "continue digital headroom investigation":
            digital = solved["mean_find_cpu_ns"] + check_ns
            comparison = group["verifier_on_actual_arms"]["caps"]
            empirical = comparison["1"]["score_ranked_useful_rate"]
            envelope = {}
            for r in POLICY["read_caps"]:
                residual_at_parity = digital - r * check_ns
                envelope[str(r)] = {
                    "observed_diagnostic_top_score_useful_rate": empirical,
                    "observed_diagnostic_any_useful_oracle_bound": comparison[str(r)]["score_ranked_useful_rate"],
                    "max_internal_selector_interface_cpu_ns_at_reliability_parity_exclusive": residual_at_parity,
                    "max_internal_selector_interface_cpu_ns_if_pool_yield_transfers_exclusive": (
                        digital * empirical / solved["useful_rate"] - r * check_ns),
                    "payload_bits_for_full_returns": traffic[str(r)]["write_plus_full_reads_bits"],
                }
        ledger["sizes"][size] = {
            "records_by_terminal_read_count": traffic,
            "one_read_cpu_and_retry_accounting": arms,
            "conditional_time_break_even_envelope": envelope,
        }
    return ledger


def deterministic_metrics(value):
    if isinstance(value, list):
        return [deterministic_metrics(item) for item in value]
    if isinstance(value, dict):
        return {key: deterministic_metrics(item) for key, item in value.items()
                if key not in ("find", "check") and not key.endswith(("_cpu_ns", "_wall_ns"))}
    return value


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("freeze")
    compare = sub.add_parser("score")
    compare.add_argument("--expect", required=True, help="SHA-256 of the previously frozen manifest")
    args = parser.parse_args()

    manifest, inputs, fit_times = freeze()
    frozen_hash = digest(manifest)
    if args.action == "freeze":
        print(json.dumps({"manifest_sha256": frozen_hash, "manifest": manifest}, indent=2, sort_keys=True))
        return 0
    if args.expect != frozen_hash:
        parser.error(f"freeze mismatch: expected {args.expect}, found {frozen_hash}")

    training, evaluation, model_api, model, trained, masks = inputs
    rows, exact = evaluate(evaluation, model_api, model, trained, masks)
    if source_hashes() != manifest["source_sha256"] or digest(canonical(model)) != manifest["objective"]["fitted_model"]:
        parser.error("source or fitted objective changed during scoring")
    if digest(canonical(trained)) != manifest["fitted_controls_sha256"]:
        parser.error("fitted controls changed during scoring")
    summary = summarize(rows)
    outcomes = headroom(summary, exact)
    audit = input_audit(training, evaluation)
    counters = work_summary(rows)
    print(json.dumps({
        "manifest_sha256": frozen_hash,
        "manifest": manifest,
        "deterministic_evidence_sha256": digest(deterministic_metrics([audit, exact, counters, summary, rows])),
        "runtime": {
            "python": sys.version.split()[0], "machine": platform.machine(),
            "status": "measured one-process CPU and wall time in nanoseconds",
            "timing": "per-case repeat median, then group mean/median. Independent replay may vary.",
            "check_work_per_valid_candidate": {"observed_coordinate_comparisons": "128 minus hole area",
                                                "full_objective_calls": 1},
        },
        "input_audit": audit,
        "independent_objective_audits": exact,
        "solver_work": counters,
        "summary": summary,
        "decision_by_mask_size": outcomes,
        "cost_ledger": cost_ledger(summary, outcomes, fit_times, len(training), model),
        "rows": rows,
    }, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
