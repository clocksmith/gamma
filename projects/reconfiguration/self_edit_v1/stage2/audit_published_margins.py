#!/usr/bin/env python3
"""Compute exact paired-outcome bounds from reported rounded margins."""

from __future__ import annotations

import json
from itertools import product
from typing import NamedTuple


class Margins(NamedTuple):
    """Counts for mutually exclusive correct, completed wrong, and capped answers."""

    n: int
    base_correct: int
    base_capped: int
    edited_capped: int
    gained: int
    lost: int

    @property
    def edited_correct(self) -> int:
        return self.base_correct + self.gained - self.lost

    @property
    def base_wrong(self) -> int:
        return self.n - self.base_correct - self.base_capped

    @property
    def edited_wrong(self) -> int:
        return self.n - self.edited_correct - self.edited_capped


def bounds(m: Margins) -> tuple[int, int]:
    """Sharp bounds on wrong-to-correct less correct-to-wrong among completed pairs."""
    x_low = max(0, m.gained - m.base_capped)
    x_high = min(m.gained, m.base_wrong)
    y_low = max(0, m.lost - m.edited_capped)
    y_high = min(m.lost, m.edited_wrong)
    if m.base_correct < m.lost or x_low > x_high or y_low > y_high:
        raise ValueError("Infeasible outcome margins")
    return x_low - y_high, x_high - y_low


def witness(m: Margins, completed_net: int) -> list[list[int]]:
    """Return one feasible table in correct, completed wrong, capped order."""
    lo, hi = bounds(m)
    if not lo <= completed_net <= hi:
        raise ValueError("Requested net lies outside the feasible range")
    x = max(
        0, m.gained - m.base_capped, completed_net + max(0, m.lost - m.edited_capped)
    )
    y = x - completed_net
    base_wrong_remaining = m.base_wrong - x
    edited_wrong_remaining = m.edited_wrong - y
    wrong_wrong = min(base_wrong_remaining, edited_wrong_remaining)
    wrong_capped = base_wrong_remaining - wrong_wrong
    capped_wrong = edited_wrong_remaining - wrong_wrong
    return [
        [m.base_correct - m.lost, y, m.lost - y],
        [x, wrong_wrong, wrong_capped],
        [
            m.gained - x,
            capped_wrong,
            m.base_capped - (m.gained - x) - capped_wrong,
        ],
    ]


def counts_for_percent(n: int, tenths_of_percent: int) -> list[int]:
    """Find counts rounding to the displayed tenth, using half-up rounding."""
    lo = n * (2 * tenths_of_percent - 1)
    hi = n * (2 * tenths_of_percent + 1)
    return [i for i in range(n + 1) if lo <= 2000 * i < hi]


def paper_audit() -> dict:
    # Fan et al., arXiv:2611.21885v2, Table 13 and Appendix E.9.
    n = 490 * 8
    base_correct = set(counts_for_percent(n, 572))
    base_capped = counts_for_percent(n, 336)
    sessions = {8: (638, 261, 439, 182), 2: (613, 288, 403, 246)}
    for edited_rate, _, gained, lost in sessions.values():
        base_correct.intersection_update(
            count - gained + lost for count in counts_for_percent(n, edited_rate)
        )

    audits = {}
    for session, (_, cap_rate, gained, lost) in sessions.items():
        cases = [
            Margins(n, correct, capped, edited_capped, gained, lost)
            for correct, capped, edited_capped in product(
                sorted(base_correct), base_capped, counts_for_percent(n, cap_rate)
            )
        ]
        low = min(bounds(case)[0] for case in cases)
        high = max(bounds(case)[1] for case in cases)
        net = gained - lost
        same_margins = next(
            case for case in cases if bounds(case)[0] <= 0 <= net <= bounds(case)[1]
        )
        audits[str(session)] = {
            "feasible_margin_combinations": len(cases),
            "net_correct": net,
            "net_completed_pair_correct_bounds": [low, high],
            "net_cap_boundary_correct_bounds": [net - high, net - low],
            "two_witnesses_with_identical_exact_margins": {
                "margins": same_margins._asdict(),
                "all_net_gain_across_cap_boundary": witness(same_margins, 0),
                "all_net_gain_in_completed_pairs": witness(same_margins, net),
            },
        }
    return {
        "source": "https://arxiv.org/html/2611.21885v2#A5.SS9",
        "assumptions": [
            "Correct, completed wrong and capped form a mutually exclusive partition.",
            "Printed percentages are rounded to the nearest tenth, with ties rounded up.",
            "Both second-protocol comparisons share the same base answers.",
        ],
        "base_correct_counts_consistent_with_both_sessions": sorted(base_correct),
        "matrix_order": ["correct", "completed_wrong", "capped"],
        "sessions": audits,
        "first_protocol_reported_breakdown": {
            "net_correct": 289 - 247,
            "net_cap_boundary_correct": 276 - 235,
            "net_completed_pair_correct_under_partition": (289 - 247) - (276 - 235),
        },
    }


if __name__ == "__main__":
    print(json.dumps(paper_audit(), indent=2, sort_keys=True))
