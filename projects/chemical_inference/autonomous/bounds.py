"""Independent token-verification and communication-cost controls.

Each cycle starts at a fixed target context. A verifier accepts a contiguous
draft prefix and may emit one target correction on a miss or one target bonus
at a leaf. These terminal events are disjoint. The caller truncates the draft
at EOS or an output cap and uses terminal credit rates to account for any
suppressed target tokens. For a mixture of contexts or realized trees, average
token counts and costs before comparing their ratios.

More ticks or persistent state help only if they improve useful target-prefix
coverage or reduce a charged cost. Repeated paths add zero coverage, and new
deep paths are weighted by the chance of reaching their parents. With draft
depth D, even full coverage yields at most D + 1 tokens per cycle. Internal
activity can grow while the verified yield at the boundary stays flat.
"""

from __future__ import annotations

from collections.abc import Callable, Hashable, Iterable
from dataclasses import dataclass
from math import fsum, isfinite
from typing import TypeVar


Token = TypeVar("Token", bound=Hashable)


def _probability(value: float) -> float:
    if not 0.0 <= value <= 1.0:
        raise ValueError("probability must be in [0, 1]")
    return value


@dataclass(frozen=True)
class VerificationYield:
    """Prefix survival at depths one and up, plus probability of reaching a leaf."""

    survival: tuple[float, ...]
    leaf_probability: float

    @property
    def miss_probability(self) -> float:
        return 1.0 - self.leaf_probability

    @property
    def expected_accepted(self) -> float:
        return fsum(self.survival)

    def expected_verified(self, *, fallback: float = 1.0, bonus: float = 1.0) -> float:
        """Return accepted draft tokens plus conditionally available target tokens.

        ``fallback`` is the probability of crediting a correction given a miss.
        ``bonus`` is the probability of crediting a bonus given a leaf. With
        both enabled, every cycle credits exactly one target-produced token
        in addition to the accepted draft prefix.
        """
        return fsum((
            self.expected_accepted,
            self.miss_probability * _probability(fallback),
            self.leaf_probability * _probability(bonus),
        ))


def chain_yield(conditional_acceptance: Iterable[float]) -> VerificationYield:
    """Multiply P(accept i | all previous accepted) to get survival at i.

    This chain rule also applies to nonstationary acceptance and requires no
    independence assumption. An empty draft reaches the depth-zero leaf.
    """
    survival = []
    mass = 1.0
    for acceptance in conditional_acceptance:
        mass *= _probability(acceptance)
        survival.append(mass)
    return VerificationYield(tuple(survival), mass)


def tree_yield(
    paths: Iterable[tuple[Token, ...]],
    target_probability: Callable[[tuple[Token, ...], Token], float],
) -> VerificationYield:
    """Match one target continuation against the union of candidate prefixes.

    Each path is relative to the fixed context. The callback supplies
    P_target(token | context, prefix) for candidate edges at reachable nodes.
    Remaining probability at a node with children is miss mass. A leaf is a
    node without children, including the root of an empty tree. A listed path
    that is also a prefix of another path does not introduce an early stop.
    Fix the candidate tree before target draws, conditional on the context.
    A greedy target is the special case with one probability-one token at
    each prefix. For sampling, a correction uses the conditional target law
    on uncovered tokens and a bonus uses the target law at the reached leaf.
    """
    children: dict[tuple[Token, ...], dict[Token, None]] = {}
    deepest = 0
    for path in paths:
        deepest = max(deepest, len(path))
        prefix: tuple[Token, ...] = ()
        for token in path:
            children.setdefault(prefix, {})[token] = None
            prefix += (token,)

    survival = [[] for _ in range(deepest)]
    leaves = []
    pending: list[tuple[tuple[Token, ...], float]] = [((), 1.0)]
    while pending:
        prefix, mass = pending.pop()
        edges = children.get(prefix)
        if not edges:
            leaves.append(mass)
            continue
        probabilities = {
            token: _probability(target_probability(prefix, token)) for token in edges
        }
        if fsum(probabilities.values()) > 1.0:
            raise ValueError("candidate sibling probabilities exceed 1")
        for token, probability in probabilities.items():
            child_mass = mass * probability
            if child_mass:
                survival[len(prefix)].append(child_mass)
                pending.append((prefix + (token,), child_mass))
    return VerificationYield(tuple(map(fsum, survival)), min(1.0, fsum(leaves)))


@dataclass(frozen=True, kw_only=True)
class CycleCost:
    """Expected cost per cycle in one common additive unit.

    Charge all boundary traffic, including duplicate proposals actually sent,
    state transfers, and emitted tokens. Verification covers target work even
    when no draft is used. Correction includes rollback or resynchronization.
    Put the cost of yielding a bonus in ``bonus`` if it is incremental. Charge
    each operation once. Event-specific entries are probability-weighted before
    they are passed in. Use explicit zeros for categories with zero cost.
    """

    draft: float
    boundary_in: float
    boundary_out: float
    verification: float
    correction: float
    bonus: float

    def __post_init__(self) -> None:
        for cost in (self.draft, self.boundary_in, self.boundary_out,
                     self.verification, self.correction, self.bonus):
            if not isfinite(cost) or cost < 0:
                raise ValueError("costs must be finite and nonnegative")

    @property
    def overhead(self) -> float:
        """All charged costs other than drafting."""
        return fsum((self.boundary_in, self.boundary_out, self.verification,
                     self.correction, self.bonus))

    @property
    def total(self) -> float:
        return fsum((self.draft, self.boundary_in, self.boundary_out,
                     self.verification, self.correction, self.bonus))


@dataclass(frozen=True, kw_only=True)
class VerifiedCycle:
    expected_tokens: float
    cost: CycleCost

    def __post_init__(self) -> None:
        if not isfinite(self.expected_tokens) or self.expected_tokens <= 0:
            raise ValueError("each compared cycle must yield positive expected tokens")

    @property
    def cost_per_token(self) -> float:
        return self.cost.total / self.expected_tokens


@dataclass(frozen=True)
class BreakEvenBudget:
    """Signed draft-cost ceilings per challenger cycle, with fixed overhead."""

    vs_digital: float
    vs_baseline: float
    actual_draft: float

    @property
    def max_draft_cost(self) -> float:
        return min(self.vs_digital, self.vs_baseline)

    @property
    def slack(self) -> float:
        """Positive beats both rivals, zero ties the stronger, negative loses."""
        return self.max_draft_cost - self.actual_draft


def break_even_budget(
    *, challenger: VerifiedCycle, digital: VerifiedCycle, baseline: VerifiedCycle
) -> BreakEvenBudget:
    """Calculate E[tokens_challenger] * rival unit cost - challenger overhead.

    Compare equal target semantics and a matched workload and parameter cap.
    For a communication budget use, for example, boundary bytes throughout.
    Account for other constrained resources in separate units and enforce each
    constraint separately. The ratio applies to repeated cycles with comparable
    long-run averages, without assuming uniform yield or equal cycle lengths.
    A negative ceiling means zero draft cost still exceeds that rival's cost
    per token. A zero-cost rival can be tied at zero cost.
    """
    tokens = challenger.expected_tokens
    overhead = challenger.cost.overhead
    return BreakEvenBudget(
        vs_digital=tokens * digital.cost_per_token - overhead,
        vs_baseline=tokens * baseline.cost_per_token - overhead,
        actual_draft=challenger.cost.draft,
    )
