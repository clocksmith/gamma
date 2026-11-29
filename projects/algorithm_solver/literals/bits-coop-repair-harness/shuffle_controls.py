#!/usr/bin/env python3
"""Dual shuffle controls for cooperative-repair evaluation (never silently drops collisions).

Implements BOTH required controls on identical rendered pre-message receiver views:
  1. `unconditional_within_context_permutation`:
     Uniform random permutation within every non-singleton identical-rendered-receiver-view
     stratum. Never drops or conditions on payload collisions. On balanced 4-way strata,
     an oracle sender-receiver pair achieves ~25.0% chance accuracy.
  2. `changed_payload_stress_test` (separately labeled):
     Computes a maximum-derangement permutation maximizing moved distinct payloads within
     each identical-rendered-receiver-view stratum (achieving the exact theoretical maximum
     `min(n, 2 * (n - max_freq))` changed payloads in every stratum, e.g. 2/4 on a 3:1
     collision `[A, A, A, B]`). NEVER drops collisions: explicitly reports coverage
     (`changed / non_singleton`), `unavoidable_same_payload_items`, whole-panel pass rate,
     changed-subset pass rate, and same-payload-subset pass rate.
"""
from __future__ import annotations

import random
from collections import Counter
from typing import Any, Sequence

from prompt_isolation import pre_message_prompt_hash


def _group_by_rendered_receiver_view(tasks: Sequence[Any]) -> dict[str, list[int]]:
    strata: dict[str, list[int]] = {}
    for idx, task in enumerate(tasks):
        h = pre_message_prompt_hash(task)
        strata.setdefault(h, []).append(idx)
    return strata


def _max_change_stratum_permutation(
    idxs: list[int],
    packets: Sequence[bytes | None],
    rng: random.Random,
) -> tuple[list[int], int, int]:
    """Return `(src_idxs_for_positions, changed_count, unavoidable_same_count)` achieving
    the exact theoretical maximum `min(n, 2 * (n - max_freq))` of payload-changing assignments.

    Never drops any item; output is always a valid bijection on `idxs`.
    """
    n = len(idxs)
    if n <= 1:
        return list(idxs), 0, n

    # Group indices by raw serialized payload (None treated as distinct sentinel)
    by_payload: dict[bytes | None, list[int]] = {}
    for idx in idxs:
        by_payload.setdefault(packets[idx], []).append(idx)
    for bucket in by_payload.values():
        rng.shuffle(bucket)

    # Order groups by descending frequency (random tie-break within equal frequencies)
    groups = list(by_payload.items())
    rng.shuffle(groups)
    groups.sort(key=lambda kv: len(kv[1]), reverse=True)

    ordered = [idx for _, bucket in groups for idx in bucket]
    max_freq = len(groups[0][1])

    # Cyclic shift by `shift = min(max_freq, n - max_freq)` achieves exact theoretical max:
    #   - If 2 * max_freq <= n: shift = max_freq -> ALL n positions receive a different payload.
    #   - If 2 * max_freq > n:  shift = n - max_freq -> exactly 2*(n - max_freq) change,
    #     and exactly 2*max_freq - n remain unavoidably identical.
    shift = min(max_freq, n - max_freq)
    if shift == 0:
        # All payloads in stratum are identical -> cyclic index shift still moves indices
        rotated = ordered[1:] + ordered[:1]
    else:
        rotated = ordered[shift:] + ordered[:shift]

    # Map back to original `idxs` order
    pos_to_src = {dst: src for dst, src in zip(ordered, rotated)}
    src_for_idxs = [pos_to_src[dst] for dst in idxs]

    changed = sum(1 for dst, src in zip(idxs, src_for_idxs) if packets[dst] != packets[src])
    theoretical_max = min(n, 2 * (n - max_freq))
    unavoidable = n - theoretical_max
    assert changed == theoretical_max, f"Expected {theoretical_max} changed, got {changed}"
    return src_for_idxs, changed, unavoidable


def unconditional_within_context_permutation(
    tasks: Sequence[Any],
    packets: Sequence[bytes | None],
    shuffle_seed: int,
) -> tuple[list[bytes | None], list[int], dict[str, Any]]:
    """Uniform within-context permutation across identical rendered pre-message receiver views.

    Does NOT drop collisions or condition on payload equality. Chance baseline on balanced
    4-way strata is exact 25.0%.
    """
    if len(tasks) != len(packets):
        raise ValueError("tasks and packets must have identical length")
    rng = random.Random(shuffle_seed)
    strata = _group_by_rendered_receiver_view(tasks)

    src_map = list(range(len(tasks)))
    singleton_items = 0
    non_singleton_items = 0
    index_moved = 0
    payload_changed = 0
    same_payload_items = 0

    for h in sorted(strata.keys()):
        idxs = strata[h]
        if len(idxs) <= 1:
            singleton_items += len(idxs)
            continue
        non_singleton_items += len(idxs)
        perm = list(idxs)
        rng.shuffle(perm)
        for dst, src in zip(idxs, perm):
            src_map[dst] = src
            if dst != src:
                index_moved += 1
            if packets[dst] != packets[src]:
                payload_changed += 1
            else:
                same_payload_items += 1

    shuffled_packets = [packets[src] for src in src_map]
    changed_mask = [
        (src_map[i] != i and packets[i] != packets[src_map[i]])
        for i in range(len(tasks))
    ]
    non_singleton_mask = [len(strata[pre_message_prompt_hash(tasks[i])]) > 1 for i in range(len(tasks))]

    audit = {
        "control_kind": "unconditional_within_context_permutation",
        "shuffle_seed": shuffle_seed,
        "total_items": len(tasks),
        "singleton_items": singleton_items,
        "non_singleton_items": non_singleton_items,
        "dropped_items": 0,
        "index_moved_items": index_moved,
        "payload_changed_items": payload_changed,
        "same_payload_items": same_payload_items,
        "payload_change_coverage": round(payload_changed / max(1, non_singleton_items), 4),
        "changed_mask": changed_mask,
        "non_singleton_mask": non_singleton_mask,
    }
    return shuffled_packets, src_map, audit


def changed_payload_stress_test(
    tasks: Sequence[Any],
    packets: Sequence[bytes | None],
    shuffle_seed: int,
) -> tuple[list[bytes | None], list[int], dict[str, Any]]:
    """Separately labeled changed-payload stress test (maximum derangement; zero drops).

    Maximizes changed payloads within every non-singleton identical-rendered-receiver-view
    stratum, explicitly accounting for unavoidable same-payload collisions (e.g., 2/4 on a
    3:1 collision `[A, A, A, B]`) without dropping a single item from the denominator.
    """
    if len(tasks) != len(packets):
        raise ValueError("tasks and packets must have identical length")
    rng = random.Random(shuffle_seed)
    strata = _group_by_rendered_receiver_view(tasks)

    src_map = list(range(len(tasks)))
    singleton_items = 0
    non_singleton_items = 0
    payload_changed = 0
    unavoidable_same_payload = 0
    collision_strata_count = 0

    for h in sorted(strata.keys()):
        idxs = strata[h]
        if len(idxs) <= 1:
            singleton_items += len(idxs)
            continue
        non_singleton_items += len(idxs)
        counts = Counter(packets[i] for i in idxs)
        if len(counts) < len(idxs):
            collision_strata_count += 1
        perm_srcs, chg, unav = _max_change_stratum_permutation(idxs, packets, rng)
        payload_changed += chg
        unavoidable_same_payload += unav
        for dst, src in zip(idxs, perm_srcs):
            src_map[dst] = src

    shuffled_packets = [packets[src] for src in src_map]
    changed_mask = [packets[i] != shuffled_packets[i] for i in range(len(tasks))]
    non_singleton_mask = [len(strata[pre_message_prompt_hash(tasks[i])]) > 1 for i in range(len(tasks))]

    audit = {
        "control_kind": "changed_payload_stress_test",
        "shuffle_seed": shuffle_seed,
        "total_items": len(tasks),
        "singleton_items": singleton_items,
        "non_singleton_items": non_singleton_items,
        "dropped_items": 0,
        "collision_strata_count": collision_strata_count,
        "payload_changed_items": payload_changed,
        "unavoidable_same_payload_items": unavoidable_same_payload,
        "coverage_changed_over_non_singleton": round(payload_changed / max(1, non_singleton_items), 4),
        "changed_mask": changed_mask,
        "non_singleton_mask": non_singleton_mask,
    }
    return shuffled_packets, src_map, audit


def summarize_shuffle_outcomes(
    rows: Sequence[dict[str, Any]],
    shuffle_audit: dict[str, Any],
) -> dict[str, Any]:
    """Report whole-panel effects AND changed-subset / same-payload-subset breakdowns together."""
    changed_mask = shuffle_audit["changed_mask"]
    non_singleton_mask = shuffle_audit["non_singleton_mask"]

    def _rate(subset: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(subset)
        p = sum(1 for r in subset if r["passed"])
        return {"passed": p, "total": n, "pass_rate": round(p / max(1, n), 4)}

    non_singleton_rows = [r for r, ns in zip(rows, non_singleton_mask) if ns]
    changed_rows = [r for r, ns, ch in zip(rows, non_singleton_mask, changed_mask) if ns and ch]
    same_rows = [r for r, ns, ch in zip(rows, non_singleton_mask, changed_mask) if ns and not ch]
    singleton_rows = [r for r, ns in zip(rows, non_singleton_mask) if not ns]

    summary = {k: v for k, v in shuffle_audit.items() if not k.endswith("_mask")}
    summary.update(
        {
            "whole_panel": _rate(list(rows)),
            "non_singleton_panel": _rate(non_singleton_rows),
            "changed_payload_subset": _rate(changed_rows),
            "same_payload_subset": _rate(same_rows),
            "singleton_subset": _rate(singleton_rows),
        }
    )
    return summary
