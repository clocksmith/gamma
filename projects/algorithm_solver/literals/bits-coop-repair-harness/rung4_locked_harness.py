#!/usr/bin/env python3
"""Rung 4 locked 3-branch forked evaluation harness (fail-closed until Rung 3 wins).

Compares three branches forked from the identical trained pair under an IDENTICAL total
task stream, wire-bit budget, and executable verifier-call budget:
  - Branch 1 (`fixed_vocab`): vocabulary frozen; every recurring operation paid in full.
  - Branch 2 (`public_shorthand_in_context`): mints ordinary shorthands using public symbols
    in context (charging definition + acknowledgment + dud definitions + verifier calls).
  - Branch 3 (`direct_token_meaning_revision`): revises token meanings directly (charging
    every proposal, acknowledgment, dud definition, and verifier call).

Claim gate:
  1. Reassignment stays LOCKED OFF (`Rung4LockedError`) unless a verified Rung 3 win receipt
     proving a beat over the strongest non-oracle fixed baseline is explicitly supplied.
  2. Even once unlocked, Branch 3 earns Rung 4 ONLY if it solves strictly MORE unfamiliar
     tasks than BOTH Branch 1 (`fixed_vocab`) AND Branch 2 (`public_shorthand_in_context`)
     within the identical total wire-bit and verifier-call budget.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Sequence


class Rung4LockedError(RuntimeError):
    """Raised when Rung 4 reassignment is attempted without a verified Rung 3 win receipt."""


@dataclass(frozen=True)
class Rung3GateReceipt:
    """Explicit prerequisite proof required to unlock Rung 4 reassignment."""
    rung3_verified_win: bool
    winning_arm: str
    reference_baseline: str
    fresh_sealed_holdout_delta: float


@dataclass(frozen=True)
class Rung4Budget:
    total_wire_bits: int
    total_verifier_calls: int


@dataclass(frozen=True)
class Rung4TaskItem:
    task_id: str
    op_family: str
    base_wire_bits: int
    public_shorthand_def_bits: int
    public_shorthand_use_bits: int
    direct_proposal_bits: int
    direct_ack_bits: int
    direct_use_bits: int
    dud_proposal_before_sync: bool = False


def evaluate_rung4_three_branches(
    stream: Sequence[Rung4TaskItem],
    budget: Rung4Budget,
    *,
    rung3_receipt: Rung3GateReceipt | None,
    allow_reassignment: bool = False,
) -> dict[str, Any]:
    """Run the 3-branch forked comparison under identical wire-bit + verifier-call budget."""
    if not allow_reassignment:
        raise Rung4LockedError("Rung 4 reassignment is LOCKED OFF until a Rung 3 fixed-channel win is verified")
    if rung3_receipt is None or not rung3_receipt.rung3_verified_win or rung3_receipt.fresh_sealed_holdout_delta <= 0:
        raise Rung4LockedError(
            "Rung 4 requires a verified positive Rung 3 win receipt on fresh sealed families"
        )

    def _run_branch(mode: str) -> dict[str, Any]:
        wire_used = 0
        ver_used = 0
        solved = 0
        dud_defs_paid = 0
        minted_ops: set[str] = set()
        seen_counts: dict[str, int] = {}

        for item in stream:
            seen_counts[item.op_family] = seen_counts.get(item.op_family, 0) + 1
            op = item.op_family

            step_wire = 0
            step_ver = 1  # Every task solution costs 1 verifier call

            if mode == "fixed_vocab":
                step_wire = item.base_wire_bits
            elif mode == "public_shorthand_in_context":
                if op in minted_ops:
                    step_wire = item.public_shorthand_use_bits
                elif seen_counts[op] == 2:
                    # Spot recurring op on 2nd occurrence -> mint ordinary public shorthand
                    if item.dud_proposal_before_sync:
                        # Pay dud definition + wasted verifier check before valid shorthand
                        step_wire += item.public_shorthand_def_bits
                        step_ver += 1
                        dud_defs_paid += 1
                    step_wire += item.public_shorthand_def_bits + item.public_shorthand_use_bits
                    minted_ops.add(op)
                else:
                    step_wire = item.base_wire_bits
            elif mode == "direct_token_meaning_revision":
                if op in minted_ops:
                    step_wire = item.direct_use_bits
                elif seen_counts[op] == 2:
                    # Spot recurring op -> propose token meaning revision + ack
                    if item.dud_proposal_before_sync:
                        step_wire += item.direct_proposal_bits + item.direct_ack_bits
                        step_ver += 1
                        dud_defs_paid += 1
                    step_wire += item.direct_proposal_bits + item.direct_ack_bits + item.direct_use_bits
                    minted_ops.add(op)
                else:
                    step_wire = item.base_wire_bits
            else:
                raise ValueError(f"Unknown branch mode: {mode}")

            if wire_used + step_wire > budget.total_wire_bits or ver_used + step_ver > budget.total_verifier_calls:
                break

            wire_used += step_wire
            ver_used += step_ver
            solved += 1

        return {
            "branch": mode,
            "tasks_solved": solved,
            "total_stream_tasks": len(stream),
            "wire_bits_used": wire_used,
            "wire_bits_budget": budget.total_wire_bits,
            "verifier_calls_used": ver_used,
            "verifier_calls_budget": budget.total_verifier_calls,
            "minted_shorthands": len(minted_ops),
            "dud_definitions_paid": dud_defs_paid,
        }

    b1 = _run_branch("fixed_vocab")
    b2 = _run_branch("public_shorthand_in_context")
    b3 = _run_branch("direct_token_meaning_revision")

    beats_fixed = b3["tasks_solved"] > b1["tasks_solved"]
    beats_public = b3["tasks_solved"] > b2["tasks_solved"]
    return {
        "rung3_gate": {
            "winning_arm": rung3_receipt.winning_arm,
            "reference_baseline": rung3_receipt.reference_baseline,
            "fresh_sealed_holdout_delta": rung3_receipt.fresh_sealed_holdout_delta,
        },
        "branches": {
            "fixed_vocab": b1,
            "public_shorthand_in_context": b2,
            "direct_token_meaning_revision": b3,
        },
        "beats_fixed_vocab": beats_fixed,
        "beats_public_shorthand": beats_public,
        "rung4_claim_earned": bool(beats_fixed and beats_public),
    }
