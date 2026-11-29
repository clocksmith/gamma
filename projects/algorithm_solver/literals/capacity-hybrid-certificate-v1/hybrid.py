#!/usr/bin/env python3
"""Budgeted defect-tree + Lagrangian dual leaf hybrid certificate solver (`bits-hybrid-certificate/v1`).

Implements Lemma 1 (budgeted tree with single root budget T [O2]), Lemma 2 (exact integer
potentials with sorted-charge check S_T < Pi), and Lemma 3 (sound leaves L0 at spare=0,
L1 at spare=1 with verified uncoverable occurrence, and Lg anywhere [O1/O4]).

Shares `preprocess_corpus` and `run_lagrangian_dual` with `baseline_common.py`, and
`build_shared_defect_context` with `subspace_diagnostic.py`.

Enforces the hard proof caps (5,000 nodes; 2,000,000 canonical JSON bytes) during proof
generation under the corpus clock.
"""
from __future__ import annotations

import json
import time
from typing import Any

import numpy as np

from baseline_common import (
    dictionary_spells_blocks,
    lemma2_bound_from_potentials,
    preprocess_corpus,
    prune_dictionary,
    run_lagrangian_dual,
)
from subspace_diagnostic import (
    _best_stuck_occurrence,
    _space_stuck_mask,
    build_shared_defect_context,
    canonical_extend,
)

HARD_CAP_NODES = 5_000
HARD_CAP_JSON_BYTES = 2_000_000


def _precompute_tok_phis(pre: dict[str, Any], ctx: dict[str, Any]) -> list[tuple[int, ...]]:
    """Compute phi(t) in F_p^d for every eligible token t in pre['id_to_tok']."""
    prime = ctx["prime"]
    base = ctx["base"]
    d = ctx["nullity"]
    phi_char = ctx["phi_char"]
    fragments = ctx["fragments"]
    zero = (0,) * d
    out: list[tuple[int, ...]] = []
    for tok in pre["id_to_tok"]:
        if len(tok) == 1:
            out.append(phi_char[tok])
        elif tok in fragments:
            out.append(fragments[tok])
        else:
            # Multi-char token touching only non-free chars has phi == 0
            acc = [0] * d
            w = 1
            for ch in tok:
                pc = phi_char[ch]
                if pc != zero:
                    for idx in range(d):
                        if pc[idx]:
                            acc[idx] = (acc[idx] + w * pc[idx]) % prime
                w = (w * base) % prime
            out.append(tuple(acc))
    return out


def _tids_in_space(
    tok_phi_matrix: np.ndarray,
    space: tuple[tuple[int, tuple[int, ...]], ...],
    prime: int,
) -> set[int]:
    if not space:
        inside = ~tok_phi_matrix.any(axis=1)
        return set(int(i) for i in np.nonzero(inside)[0])
    residual = tok_phi_matrix.copy()
    for pivot, row in space:
        residual = (residual - residual[:, pivot : pivot + 1] * np.array(row, dtype=np.int64)) % prime
    inside = ~residual.any(axis=1)
    return set(int(i) for i in np.nonzero(inside)[0])


def _compact_reachable(raw_nodes: list[dict[str, Any]], root_idx: int) -> list[dict[str, Any]]:
    """Reachable subgraph compaction so root is index 0 and unused speculative nodes are dropped."""
    remap: dict[int, int] = {}
    ordered: list[dict[str, Any]] = []

    def dfs(old_idx: int) -> int:
        if old_idx in remap:
            return remap[old_idx]
        new_idx = len(ordered)
        remap[old_idx] = new_idx
        node = dict(raw_nodes[old_idx])
        ordered.append(node)
        if node.get("kind") == "branch":
            node["children"] = [dfs(ch) for ch in node["children"]]
        return new_idx

    dfs(root_idx)
    return ordered


def solve_hybrid_certificate(
    programs: list[str],
    *,
    pre: dict[str, Any] | None = None,
    ctx: dict[str, Any] | None = None,
    global_dual_lb: int = 0,
    global_dual_pots: dict[str, list[int]] | None = None,
    start_level: int = 0,
    max_level: int = 3,
    max_depth: int = 2,
    q_max: int = 64,
    leaf_dual_s: float = 2.0,
    time_budget_s: float = 25.0,
    level0_only: bool = False,
    pure_tree_only: bool = False,
    unsound_count_leaf_mode: bool = False,
) -> dict[str, Any]:
    """Climb J = start_level .. max_level with single root budget T = r + J.

    Parameters:
      - `level0_only`: only attempt J = 0 (1-node stuck certificate, no branching).
      - `pure_tree_only`: disable L0 / L1 / Lg dual leaves (pure defect tree under caps).
      - `unsound_count_leaf_mode`: ONLY for audit_hybrid.py positive control! Implements the
        known-UNSOUND reading 'E(Phi) plus at most k entries outside it' (max charge sum
        over outside entries capped by k). MUST NEVER be True in real runs.
    """
    t0 = time.perf_counter()
    deadline = t0 + time_budget_s

    if pre is None:
        pre = preprocess_corpus(programs)
    if ctx is None:
        ctx = build_shared_defect_context(programs)

    r = int(ctx["rank"])
    alpha = int(ctx["alphabet"])
    d = int(ctx["nullity"])

    result: dict[str, Any] = {
        "rank": r,
        "alphabet": alpha,
        "nullity": d,
        "certified_lower_bound": r,
        "certificate": None,
        "certificate_nodes": 0,
        "certificate_bytes": 0,
        "leaf_kinds_used": [],
        "dictionary": None,
        "cap_exceeded": False,
        "stopped_reason": None,
        "elapsed_seconds": 0.0,
        "audit_leaves": [],
    }

    if ctx["saturated"] or ctx["fragment_limit_hit"]:
        result["stopped_reason"] = "saturated" if ctx["saturated"] else "fragment_limit_hit"
        result["elapsed_seconds"] = round(time.perf_counter() - t0, 6)
        return result

    prime = int(ctx["prime"])
    base = int(ctx["base"])
    kernel = ctx["kernel"]
    letters = ctx["letters"]
    free_blocks = ctx["free_blocks"]
    occ_at = ctx["occurrence_at"]

    tok_phis = _precompute_tok_phis(pre, ctx)
    tok_phi_matrix = np.array(tok_phis, dtype=np.int64).reshape(len(tok_phis), d)
    space_tids_cache: dict[tuple[tuple[int, tuple[int, ...]], ...], set[int]] = {}

    def get_space_tids(sp: tuple[tuple[int, tuple[int, ...]], ...]) -> set[int]:
        if sp not in space_tids_cache:
            space_tids_cache[sp] = _tids_in_space(tok_phi_matrix, sp, prime)
        return space_tids_cache[sp]

    best_dict: list[str] | None = None
    best_ub = alpha if pre["all_singletons_eligible"] else pre["num_tokens"]

    def offer_dict(cand: list[str] | None) -> None:
        nonlocal best_dict, best_ub
        if not cand:
            return
        if len(cand) < best_ub and dictionary_spells_blocks(pre["blocks"], cand):
            pruned = prune_dictionary(pre["blocks"], cand)
            if len(pruned) < best_ub:
                best_ub = len(pruned)
                best_dict = pruned

    eff_max_level = 0 if level0_only else max_level
    eff_start = max(0, start_level)

    for j in range(eff_start, eff_max_level + 1):
        if time.perf_counter() >= deadline:
            result["stopped_reason"] = f"level {j}: time budget reached"
            break
        budget_t = r + j
        if best_dict is not None and len(best_dict) <= budget_t:
            result["stopped_reason"] = f"level {j}: feasible dictionary of size {len(best_dict)} <= {budget_t}"
            break

        # Build certificate DAG for budget T = r + j
        raw_nodes: list[dict[str, Any]] = []
        memo: dict[tuple[tuple[tuple[int, tuple[int, ...]], ...], int], int | None] = {}
        feasible_hit = [False]
        aborted_reason = [None]
        level_audit_leaves: list[dict[str, Any]] = []

        def add_node(node: dict[str, Any]) -> int | None:
            if len(raw_nodes) >= HARD_CAP_NODES:
                aborted_reason[0] = "node_cap_exceeded"
                return None
            idx = len(raw_nodes)
            raw_nodes.append(node)
            return idx

        def prove_node(
            space: tuple[tuple[int, tuple[int, ...]], ...],
            spare: int,
            depth: int,
        ) -> int | None:
            if feasible_hit[0] or aborted_reason[0] is not None:
                return None
            if time.perf_counter() >= deadline:
                aborted_reason[0] = "time_limit"
                return None
            key = (space, spare)
            if key in memo:
                return memo[key]

            space_rows = [list(row) for _, row in space]
            stuck_mask = _space_stuck_mask(ctx, space)

            # Fast Lg closure if global dual already refutes budget_t
            if not pure_tree_only and global_dual_pots is not None and global_dual_lb > budget_t:
                idx = add_node({"kind": "Lg", "space": space_rows, "spare": spare, "potentials": global_dual_pots})
                memo[key] = idx
                return idx

            # --- Unsound positive-control branch (ONLY when explicitly enabled by audit_hybrid.py!) ---
            if unsound_count_leaf_mode and spare >= 1 and not pure_tree_only:
                # Tempting UNSOUND claim: "at most `spare` entries outside E(space)"
                # Under Lemma 2, if a dictionary could use at most `spare` entries outside E(space),
                # then max charge would be sum of `spare` largest outside charges + sum of `(T - spare)`
                # largest inside charges. That leaves out dictionaries with >= spare + 1 parallel entries
                # outside E(space) (such as s and ss) spanning only <= spare new dimensions!
                inside_tids = get_space_tids(space)
                rem = max(0.05, min(leaf_dual_s, deadline - time.perf_counter()))
                # Run Lagrangian on ALL E to get integer potentials, then apply the UNSOUND split sum!
                lag = run_lagrangian_dual(
                    pre,
                    allowed_tids=None,
                    target_refute_t=None,
                    time_budget_s=min(0.25, rem),
                    max_iters=60,
                    extract_primal=False,
                )
                pots = lag.get("potentials") or {}
                if pots:
                    blocks = pre["blocks"]
                    block_dags = pre["block_dags"]
                    charges = [0] * pre["num_tokens"]
                    total_pi = 0
                    for bi, adj in enumerate(block_dags):
                        b = blocks[bi]
                        pi = pots.get(b)
                        if pi is None:
                            continue
                        total_pi += pi[-1] - pi[0]
                        for i, edges in enumerate(adj):
                            pi_i = pi[i]
                            for _aid, jj, tid in edges:
                                diff = pi[jj] - pi_i
                                if diff > 0:
                                    charges[tid] += diff
                    in_pos = sorted((charges[t] for t in inside_tids if charges[t] > 0), reverse=True)
                    out_pos = sorted((charges[t] for t in range(pre["num_tokens"]) if t not in inside_tids and charges[t] > 0), reverse=True)
                    # Unsound cap: at most `spare` outside entries, rest inside!
                    unsound_max_sum = sum(out_pos[:spare]) + sum(in_pos[: max(0, budget_t - spare)])
                    if unsound_max_sum < total_pi:
                        level_audit_leaves.append({"kind": "UNSOUND_COUNT_CAP", "space": space_rows, "spare": spare, "T": budget_t})
                        idx = add_node({"kind": "UNSOUND_COUNT_CAP", "space": space_rows, "spare": spare, "potentials": pots})
                        memo[key] = idx
                        return idx

            # --- Case 1: spare == 0 ---
            if spare == 0:
                if stuck_mask:
                    o = (stuck_mask & -stuck_mask).bit_length() - 1
                    bi, pos = occ_at[o]
                    idx = add_node(
                        {
                            "kind": "stuck",
                            "space": space_rows,
                            "spare": 0,
                            "block": free_blocks[bi],
                            "position": pos,
                        }
                    )
                    memo[key] = idx
                    return idx
                if pure_tree_only:
                    memo[key] = None
                    return None
                # Try L0 leaf: P = E(space)
                rem = deadline - time.perf_counter()
                if rem <= 0.05:
                    aborted_reason[0] = "time_limit"
                    return None
                p_tids = get_space_tids(space)
                lag = run_lagrangian_dual(
                    pre,
                    allowed_tids=p_tids,
                    target_refute_t=budget_t,
                    time_budget_s=min(leaf_dual_s, rem),
                    extract_primal=True,
                )
                offer_dict(lag.get("dictionary"))
                if best_dict is not None and len(best_dict) <= budget_t:
                    feasible_hit[0] = True
                    return None
                if lag["unparseable"]:
                    level_audit_leaves.append({"kind": "L0", "space": space_rows, "spare": 0, "T": budget_t})
                    idx = add_node({"kind": "L0", "space": space_rows, "spare": 0, "potentials": None})
                    memo[key] = idx
                    return idx
                if lag["certified_lower_bound"] > budget_t:
                    level_audit_leaves.append({"kind": "L0", "space": space_rows, "spare": 0, "T": budget_t})
                    idx = add_node({"kind": "L0", "space": space_rows, "spare": 0, "potentials": lag["potentials"]})
                    memo[key] = idx
                    return idx
                memo[key] = None
                return None

            # --- Case 2: spare >= 1 ---
            if not stuck_mask:
                # No uncoverable occurrence at this space -> only Lg (checked above) is sound here
                memo[key] = None
                return None

            best_occ = _best_stuck_occurrence(ctx, space, stuck_mask, max_occurrences_checked=24, max_per_char=3)
            assert best_occ is not None
            o = best_occ["occ"]
            bi, pos = occ_at[o]
            child_spaces = best_occ["spaces"]
            q = len(child_spaces)

            # Decide whether to branch (depth < max_depth and q <= q_max) or try L1 leaf
            can_branch = (depth < max_depth) and (q <= q_max) and (not level0_only)
            # Special fast terminal-stuck check at spare == 1 even at depth == max_depth when q <= q_max
            # (PREREGISTRATION.md: "A terminal stuck check applies at spare 0, or at spare 1 when every
            # child, at most q_max of them, has an uncoverable occurrence.")
            if not can_branch and spare == 1 and q <= q_max and not level0_only:
                child_stucks: list[tuple[tuple[tuple[int, tuple[int, ...]], ...], int]] = []
                all_stuck = True
                for csp in child_spaces:
                    cst = _space_stuck_mask(ctx, csp)
                    if cst == 0:
                        all_stuck = False
                        break
                    child_stucks.append((csp, (cst & -cst).bit_length() - 1))
                if all_stuck and len(raw_nodes) + q + 1 <= HARD_CAP_NODES:
                    child_indices: list[int] = []
                    for csp, co in child_stucks:
                        cbi, cpos = occ_at[co]
                        cidx = add_node(
                            {
                                "kind": "stuck",
                                "space": [list(row) for _, row in csp],
                                "spare": 0,
                                "block": free_blocks[cbi],
                                "position": cpos,
                            }
                        )
                        if cidx is None:
                            return None
                        child_indices.append(cidx)
                    idx = add_node(
                        {
                            "kind": "branch",
                            "space": space_rows,
                            "spare": spare,
                            "block": free_blocks[bi],
                            "position": pos,
                            "children": child_indices,
                        }
                    )
                    memo[key] = idx
                    return idx

            if can_branch:
                child_indices = []
                all_ok = True
                for csp in child_spaces:
                    cidx = prove_node(csp, spare - 1, depth + 1)
                    if feasible_hit[0]:
                        return None
                    if cidx is None:
                        all_ok = False
                        break
                    child_indices.append(cidx)
                if all_ok:
                    idx = add_node(
                        {
                            "kind": "branch",
                            "space": space_rows,
                            "spare": spare,
                            "block": free_blocks[bi],
                            "position": pos,
                            "children": child_indices,
                        }
                    )
                    memo[key] = idx
                    return idx

            # Fallback to L1 leaf at spare == 1 (sound by Lemma 3: P = union_i E(space + <phi(e_i)>))
            if spare == 1 and not pure_tree_only and not feasible_hit[0] and aborted_reason[0] != "time_limit":
                rem = deadline - time.perf_counter()
                if rem > 0.05:
                    p_union: set[int] = set()
                    for csp in child_spaces:
                        p_union |= get_space_tids(csp)
                    lag = run_lagrangian_dual(
                        pre,
                        allowed_tids=p_union,
                        target_refute_t=budget_t,
                        time_budget_s=min(leaf_dual_s, rem),
                        extract_primal=True,
                    )
                    offer_dict(lag.get("dictionary"))
                    if best_dict is not None and len(best_dict) <= budget_t:
                        feasible_hit[0] = True
                        return None
                    if lag["unparseable"]:
                        aborted_reason[0] = None
                        level_audit_leaves.append({"kind": "L1", "space": space_rows, "spare": 1, "T": budget_t, "block": free_blocks[bi], "position": pos})
                        idx = add_node(
                            {
                                "kind": "L1",
                                "space": space_rows,
                                "spare": 1,
                                "block": free_blocks[bi],
                                "position": pos,
                                "potentials": None,
                            }
                        )
                        memo[key] = idx
                        return idx
                    if lag["certified_lower_bound"] > budget_t:
                        aborted_reason[0] = None
                        level_audit_leaves.append({"kind": "L1", "space": space_rows, "spare": 1, "T": budget_t, "block": free_blocks[bi], "position": pos})
                        idx = add_node(
                            {
                                "kind": "L1",
                                "space": space_rows,
                                "spare": 1,
                                "block": free_blocks[bi],
                                "position": pos,
                                "potentials": lag["potentials"],
                            }
                        )
                        memo[key] = idx
                        return idx

            memo[key] = None
            return None

        root_idx = prove_node((), j, 0)
        if feasible_hit[0]:
            result["stopped_reason"] = f"level {j}: feasible dictionary of size {len(best_dict)}"
            break
        if root_idx is None:
            result["stopped_reason"] = f"level {j}: {aborted_reason[0] or 'undecided'}"
            if aborted_reason[0] == "node_cap_exceeded":
                result["cap_exceeded"] = True
            break

        compacted = _compact_reachable(raw_nodes, root_idx)
        cert = {
            "schema": "bits-hybrid-certificate/v1",
            "rule": "W2",
            "prime": prime,
            "base": base,
            "letters": letters,
            "kernel": kernel,
            "refutes": budget_t,
            "lowerBound": budget_t + 1,
            "nodes": compacted,
        }
        raw_bytes = len(json.dumps(cert, separators=(",", ":")).encode("utf-8"))
        if len(compacted) > HARD_CAP_NODES or raw_bytes > HARD_CAP_JSON_BYTES:
            result["cap_exceeded"] = True
            result["stopped_reason"] = f"level {j}: certificate exceeded hard caps ({len(compacted)} nodes, {raw_bytes} bytes)"
            break

        result["certified_lower_bound"] = budget_t + 1
        result["certificate"] = cert
        result["certificate_nodes"] = len(compacted)
        result["certificate_bytes"] = raw_bytes
        result["leaf_kinds_used"] = sorted({nd["kind"] for nd in compacted if nd["kind"] != "branch"})
        result["audit_leaves"] = level_audit_leaves
    else:
        result["stopped_reason"] = f"completed up to max_level={eff_max_level}"

    result["dictionary"] = best_dict
    result["elapsed_seconds"] = round(time.perf_counter() - t0, 6)
    return result
