"""Development audit for write-once, end-read inference on abstract bit states."""

from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import dataclass, fields, replace
import json
from math import comb, exp, expm1, isfinite, log, log1p
from operator import itemgetter
import random
from typing import Literal


Bits = tuple[int, ...]
Policy = Literal["ideal", "random", "biased"]
POLICIES: tuple[Policy, ...] = ("ideal", "random", "biased")

# Labeled (observed, latent) training examples. The evaluation inputs below
# do not contribute to these two fixed model weights.
TRAINING = (
    ("00011000", "00000000"),
    ("11100111", "11111111"),
    ("00111110", "00011111"),
    ("11000001", "11100000"),
    ("01000110", "00001111"),
    ("10111001", "11110000"),
    ("00101011", "00110011"),
    ("11010100", "11001100"),
)
CASES = (
    "000000110001111011111100",
    "010101010101010101010101",
    "001100110011001100110011",
    "111101100101100010000100",
)


@dataclass(frozen=True)
class Score:
    emission: int
    transition: int

    def whole(self, observed: Bits, candidate: Bits) -> int:
        """Digital verifier. The score covers the entire candidate."""
        return (
            self.emission * sum(x == y for x, y in zip(observed, candidate, strict=True))
            + self.transition * sum(a == b for a, b in zip(candidate, candidate[1:]))
        )

    def local(self, observed: Bits, state: list[int], site: int, value: int) -> int:
        neighbors = (site > 0 and state[site - 1] == value) + (
            site + 1 < len(state) and state[site + 1] == value
        )
        return self.emission * (observed[site] == value) + self.transition * neighbors


def fit_score() -> Score:
    """Quantize symmetric, Laplace-smoothed log odds from the fixed labels."""
    matches = repeats = sites = edges = 0
    for observed, latent in TRAINING:
        sites += len(latent)
        edges += len(latent) - 1
        matches += sum(x == y for x, y in zip(observed, latent, strict=True))
        repeats += sum(a == b for a, b in zip(latent, latent[1:]))
    return Score(
        round(2 * log((1 + matches) / (1 + sites - matches))),
        round(2 * log((1 + repeats) / (1 + edges - repeats))),
    )


def exact_map(score: Score, observed: Bits) -> tuple[int, Bits]:
    """Max-sum over the two last-bit states, with an exact backtrace."""
    if not observed:
        raise ValueError("observed state must be nonempty")
    values = [score.emission * (observed[0] == bit) for bit in (0, 1)]
    parents = []
    for value in observed[1:]:
        next_values = []
        predecessors = []
        for bit in (0, 1):
            from_zero = values[0] + score.transition * (bit == 0)
            from_one = values[1] + score.transition * (bit == 1)
            parent = int(from_one > from_zero)
            predecessors.append(parent)
            next_values.append((from_one if parent else from_zero) + score.emission * (value == bit))
        parents.append(predecessors)
        values = next_values
    last = int(values[1] > values[0])
    optimum = values[last]
    path = [last]
    for predecessors in reversed(parents):
        path.append(predecessors[path[-1]])
    return optimum, tuple(reversed(path))


@dataclass(frozen=True)
class Settings:
    families: int = 16
    children: int = 8
    updates: int = 96
    shared_updates: int = 48
    read_cap: int = 4
    beta: float = 1.0
    update_error: float = 0.02
    survival: float = 0.75
    selector_sd: float = 3.0
    read_error: float = 0.01

    def __post_init__(self) -> None:
        if min(self.families, self.children) < 1:
            raise ValueError("need at least one family and child")
        if not 0 <= self.shared_updates <= self.updates or self.read_cap < 0:
            raise ValueError("invalid update or read budget")
        if not all(isfinite(x) and x >= 0 for x in (self.beta, self.selector_sd)):
            raise ValueError("beta and selector noise must be finite and nonnegative")
        if not all(0 <= x <= 1 for x in (self.update_error, self.survival, self.read_error)):
            raise ValueError("probabilities must be in [0, 1]")


@dataclass(frozen=True)
class Endpoint:
    bits: Bits
    score: int
    family: int


@dataclass(frozen=True)
class Ledger:
    """Log actual abstract operations and traffic before assigning unit prices."""

    common_bits: int = 0
    write_bits: int = 0
    read_header_bits: int = 0
    read_records: int = 0
    read_payload_bits: int = 0
    founder_bits: int = 0
    founder_score_terms: int = 0
    clone_bits: int = 0
    local_updates: int = 0
    local_score_terms: int = 0
    survival_checks: int = 0
    selector_keys: int = 0
    selector_comparisons: int = 0
    random_draws_for_selection: int = 0
    decode_bits: int = 0
    verified_records: int = 0
    verifier_terms: int = 0
    verifier_comparisons: int = 0
    dp_terms: int = 0
    dp_comparisons: int = 0
    dp_backtrack_edges: int = 0

    @property
    def crossings(self) -> int:
        # Two common frames, one medium input, a terminal header, and read records.
        return 2 + (2 if self.write_bits else 0) + self.read_records

    @property
    def boundary_phases(self) -> int:
        # Read records can all be packed into one terminal exchange.
        return 2 + (2 if self.write_bits else 0)

    @property
    def bits(self) -> int:
        return self.common_bits + self.write_bits + self.read_header_bits + self.read_payload_bits


def advance(
    score: Score, observed: Bits, initial: Endpoint, steps: int, settings: Settings, rng: random.Random
) -> tuple[Endpoint, int]:
    state = list(initial.bits)
    energy = initial.score
    terms = 0
    for _ in range(steps):
        site = rng.randrange(len(state))
        zero = score.local(observed, state, site, 0)
        one = score.local(observed, state, site, 1)
        delta = settings.beta * (one - zero) if one != zero else 0.0
        odds = exp(-abs(delta))
        p_one = 1 / (1 + odds) if delta >= 0 else odds / (1 + odds)
        bit = int(rng.random() < p_one) ^ int(rng.random() < settings.update_error)
        energy += (bit - state[site]) * (one - zero)
        state[site] = bit
        terms += 2 * (1 + (site > 0) + (site + 1 < len(state)))
    return Endpoint(tuple(state), energy, initial.family), terms


def _pairs(count: int) -> int:
    return count * (count - 1) // 2


def collision_rates(endpoints: list[Endpoint]) -> tuple[float, float]:
    """Whole-state equality within and across families, weighted by pair count."""
    state_counts = Counter(e.bits for e in endpoints)
    family_counts = Counter(e.family for e in endpoints)
    sibling_states = Counter((e.family, e.bits) for e in endpoints)
    sibling_equal = sum(map(_pairs, sibling_states.values()))
    sibling_total = sum(map(_pairs, family_counts.values()))
    cross_equal = sum(map(_pairs, state_counts.values())) - sibling_equal
    cross_total = _pairs(len(endpoints)) - sibling_total
    return (
        sibling_equal / sibling_total if sibling_total else 0.0,
        cross_equal / cross_total if cross_total else 0.0,
    )


def grow(
    score: Score, observed: Bits, settings: Settings, rng: random.Random
) -> tuple[list[Endpoint], Ledger]:
    if not observed:
        raise ValueError("observed state must be nonempty")
    endpoints = []
    local_terms = 0
    n = len(observed)
    for family in range(settings.families):
        bits = tuple(rng.getrandbits(1) for _ in observed)
        founder = Endpoint(bits, score.whole(observed, bits), family)
        trunk, terms = advance(score, observed, founder, settings.shared_updates, settings, rng)
        local_terms += terms
        for _ in range(settings.children):
            child, terms = advance(
                score, observed, trunk, settings.updates - settings.shared_updates, settings, rng
            )
            endpoints.append(child)
            local_terms += terms
    ledger = Ledger(
        common_bits=2 * n + 1,
        write_bits=n,
        read_header_bits=max(1, min(len(endpoints), settings.read_cap).bit_length()),
        founder_bits=settings.families * n,
        founder_score_terms=settings.families * (2 * n - 1),
        clone_bits=len(endpoints) * n,
        local_updates=settings.families * settings.shared_updates
        + len(endpoints) * (settings.updates - settings.shared_updates),
        local_score_terms=local_terms,
        survival_checks=len(endpoints),
    )
    return endpoints, ledger


def select(
    survivors: list[Endpoint], settings: Settings, policy: Policy, rng: random.Random
) -> tuple[list[Endpoint], int, int, int]:
    """Select distinct slots. Repeated states still consume distinct records."""
    cap = min(settings.read_cap, len(survivors))
    if not cap:
        return [], 0, 0, 0
    remaining = list(range(len(survivors)))
    selected = []
    if policy == "random":
        for _ in range(cap):
            winner = rng.randrange(len(remaining))
            selected.append(survivors[remaining[winner]])
            remaining[winner] = remaining[-1]
            remaining.pop()
        return selected, 0, 0, cap
    keys = [
        (endpoint.score + (rng.gauss(0, settings.selector_sd) if policy == "biased" else 0), -index)
        for index, endpoint in enumerate(survivors)
    ]
    comparisons = 0
    for _ in range(cap):
        winner = max(range(len(remaining)), key=lambda index: keys[remaining[index]])
        selected.append(survivors[remaining[winner]])
        remaining[winner] = remaining[-1]
        remaining.pop()
        comparisons += len(remaining)
    return selected, len(keys), comparisons, 0


@dataclass(frozen=True)
class Readout:
    candidate: Bits | None
    best_score: int | None
    best_selected_score: int | None
    unique_selected: int
    ledger: Ledger


def readout(
    score: Score, observed: Bits, survivors: list[Endpoint], settings: Settings,
    policy: Policy, ledger: Ledger, selection_rng: random.Random, read_rng: random.Random,
) -> Readout:
    selected, keys, comparisons, random_draws = select(survivors, settings, policy, selection_rng)
    verified = {}
    for endpoint in selected:
        decoded = tuple(bit ^ int(read_rng.random() < settings.read_error) for bit in endpoint.bits)
        if decoded not in verified:
            verified[decoded] = score.whole(observed, decoded)
    candidate, best_score = max(verified.items(), key=itemgetter(1), default=(None, None))
    return Readout(
        candidate=candidate,
        best_score=best_score,
        best_selected_score=max((endpoint.score for endpoint in selected), default=None),
        unique_selected=len({endpoint.bits for endpoint in selected}),
        ledger=replace(
            ledger,
            read_records=len(selected),
            read_payload_bits=len(selected) * len(observed),
            selector_keys=keys,
            selector_comparisons=comparisons,
            random_draws_for_selection=random_draws,
            decode_bits=len(selected) * len(observed),
            verified_records=len(verified),
            verifier_terms=len(verified) * (2 * len(observed) - 1),
            verifier_comparisons=max(0, len(verified) - 1),
        ),
    )


def digital(score: Score, observed: Bits) -> tuple[int, Ledger]:
    optimum, path = exact_map(score, observed)
    verified = score.whole(observed, path)
    if verified != optimum:
        raise AssertionError("baseline path did not reproduce the DP optimum")
    n = len(observed)
    return verified, Ledger(
        common_bits=2 * n + 1,
        verified_records=1,
        verifier_terms=2 * n - 1,
        dp_terms=2 * n + 4 * (n - 1),
        dp_comparisons=2 * (n - 1) + 1,
        dp_backtrack_edges=n - 1,
    )


def random_hit(total: int, useful: int, cap: int) -> float:
    """Exact conditional hit probability for a uniform sample of surviving slots."""
    if not 0 <= useful <= total or cap < 0:
        raise ValueError("invalid population counts or cap")
    reads = min(total, cap)
    return (comb(total, reads) - comb(total - useful, reads)) / comb(total, reads)


def _at_least_one(probability: float, trials: int) -> float:
    if not trials:
        return 0.0
    if probability == 1:
        return 1.0
    return -expm1(trials * log1p(-probability))


def clone_ideal_hit(
    families: int, children: int, useful_chance: float, survival: float, cap: int
) -> float:
    """Independent founders, perfectly cloned endpoints, independent survival."""
    if min(families, children, cap) < 0 or not all(0 <= p <= 1 for p in (useful_chance, survival)):
        raise ValueError("invalid clone control")
    if cap == 0:
        return 0.0
    family_hit = useful_chance * _at_least_one(survival, children)
    return _at_least_one(family_hit, families)


def noisy_hit_upper(ideal_clean_hit: float, reads: int, bits: int, read_error: float) -> float:
    """Conditional success ceiling for selection before independent read flips."""
    if not 0 <= ideal_clean_hit <= 1 or not 0 <= read_error <= 1 or min(reads, bits) < 0:
        raise ValueError("invalid read error bound")
    return ideal_clean_hit + (1 - ideal_clean_hit) * _at_least_one(read_error, reads * bits)


def generation_budget(
    p_population: float, p_digital: float, digital_cost: float, fixed_population_cost: float
) -> float:
    """Strict generation-cost ceiling in the caller's single additive cost unit."""
    if not 0 <= p_population <= 1 or not 0 < p_digital <= 1:
        raise ValueError("invalid success probabilities")
    if not isfinite(digital_cost) or digital_cost <= 0:
        raise ValueError("digital cost must be finite and positive")
    if not isfinite(fixed_population_cost) or fixed_population_cost < 0:
        raise ValueError("fixed population cost must be finite and nonnegative")
    return (p_population / p_digital) * digital_cost - fixed_population_cost


def _add_ledger(sums: Counter, ledger: Ledger) -> None:
    sums.update({item.name: getattr(ledger, item.name) for item in fields(ledger)})
    sums.update(crossings=ledger.crossings, boundary_phases=ledger.boundary_phases, bits=ledger.bits)


def audit(settings: Settings, seeds: int, gap: int) -> dict:
    """Paired development instances and seeds. Oracle scoring is audit-only."""
    if seeds < 1 or gap < 0:
        raise ValueError("need positive seeds and a nonnegative gap")
    score = fit_score()
    stats = {policy: Counter() for policy in (*POLICIES, "digital")}
    ledgers = {policy: Counter() for policy in stats}
    population = Counter()
    cases = {}
    for case_index, case in enumerate(CASES):
        observed = tuple(map(int, case))
        optimum, baseline = digital(score, observed)
        case_hits = dict.fromkeys(stats, 0)
        threshold = optimum - gap
        for seed in range(seeds):
            trial = case_index * seeds + seed
            endpoints, work = grow(score, observed, settings, random.Random(5 * trial))
            survival_rng = random.Random(5 * trial + 1)
            survivors = [e for e in endpoints if survival_rng.random() < settings.survival]
            best_alive = max((e.score for e in survivors), default=None)
            ideal_clean_hit = int(
                settings.read_cap > 0 and best_alive is not None and best_alive >= threshold
            )
            sibling, cross = collision_rates(endpoints)
            population.update(
                endpoints=len(endpoints),
                useful_endpoints=sum(e.score >= threshold for e in endpoints),
                useful_families=len({e.family for e in endpoints if e.score >= threshold}),
                unique_endpoints=len({e.bits for e in endpoints}),
                surviving=len(survivors),
                surviving_unique=len({e.bits for e in survivors}),
                ideal_clean_hit=ideal_clean_hit,
                pre_survival_hit=int(any(e.score >= threshold for e in endpoints)),
                random_clean_hit=random_hit(
                    len(survivors), sum(e.score >= threshold for e in survivors), settings.read_cap
                ),
                noisy_hit_upper=noisy_hit_upper(
                    ideal_clean_hit, min(len(survivors), settings.read_cap),
                    len(observed), settings.read_error,
                ),
                sibling_collision=sibling,
                cross_family_collision=cross,
            )
            for policy in POLICIES:
                result = readout(
                    score, observed, survivors, settings, policy, work,
                    random.Random(5 * trial + 2), random.Random(5 * trial + 3),
                )
                selected_hit = (
                    result.best_selected_score is not None and result.best_selected_score >= threshold
                )
                verified_hit = result.best_score is not None and result.best_score >= threshold
                case_hits[policy] += int(verified_hit)
                stats[policy].update(
                    useful=int(verified_hit),
                    optimum=int(result.best_score == optimum),
                    returned=int(result.best_score is not None),
                    selected_useful=int(selected_hit),
                    decode_lost=int(selected_hit and not verified_hit),
                    decode_rescued=int(verified_hit and not selected_hit),
                    duplicate_reads=result.ledger.read_records - result.unique_selected,
                    regret_sum=0 if result.best_score is None else optimum - result.best_score,
                )
                _add_ledger(ledgers[policy], result.ledger)
            stats["digital"].update(useful=1, optimum=1, returned=1)
            case_hits["digital"] += 1
            _add_ledger(ledgers["digital"], baseline)
        cases[case] = {"optimum": optimum, "attempts": seeds, "useful": case_hits}
    attempts = seeds * len(CASES)
    rows = {}
    for policy, counts in stats.items():
        ledger = ledgers[policy]
        rows[policy] = {
            "counts": dict(counts),
            "mean_regret_when_returned": (
                counts["regret_sum"] / counts["returned"] if counts["returned"] else None
            ),
            "useful_per_crossing": counts["useful"] / ledger["crossings"],
            "useful_per_boundary_phase": counts["useful"] / ledger["boundary_phases"],
            "useful_per_bit": counts["useful"] / ledger["bits"],
            "ledger_mean": {key: total / attempts for key, total in ledger.items()},
        }
    return {
        "status": "shared-checkout development only",
        "attempts": attempts,
        "weights": {"emission": score.emission, "transition": score.transition},
        "cases": cases,
        "accepted_regret": gap,
        "settings": vars(settings),
        "population_mean": {key: value / attempts for key, value in population.items()},
        "rows": rows,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=32, help="paired seeds per input")
    parser.add_argument("--gap", type=int, default=0, help="maximum useful whole-score regret")
    parser.add_argument("--read-cap", type=int, default=4)
    parser.add_argument(
        "--control", choices=("standard", "neutral", "independent", "no-updates", "long", "clean"),
        default="standard",
    )
    args = parser.parse_args()
    controls = {
        "standard": {},
        "neutral": {"beta": 0.0},
        "independent": {"shared_updates": 0},
        "no-updates": {"updates": 0, "shared_updates": 0},
        "long": {"updates": 384, "shared_updates": 192},
        "clean": {"update_error": 0.0, "survival": 1.0, "selector_sd": 0.0, "read_error": 0.0},
    }
    settings = Settings(read_cap=args.read_cap, **controls[args.control])
    print(json.dumps(audit(settings, args.seeds, args.gap), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
