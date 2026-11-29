#!/usr/bin/env python3
"""HiGHS Flow LP + Flow MILP baseline module, strictly enforcing Obligation O5.

Two-interval evidence separation:
  - Certified lower bound (`certified_lower_bound`): ONLY from the root Flow LP dual
    (`scipy.optimize.linprog(..., method="highs")`), converted to exact finite integer
    potentials and checked by Lemma 2 (`bits-potential-certificate/v1`).
  - Certified upper bound (`dictionary`): ONLY from an integral LP or MILP solution whose
    dictionary is legally pruned and independently replayed on all forced blocks.
  - Solver-reported lower bound (`solver_reported_lower_bound`): scalar
    `ceil(mip_dual_bound - 1e-6)` from `scipy.optimize.milp` (or `budget + 1` on a solver
    `INFEASIBLE` decision run). NEVER advances `certified_lower_bound`.
"""
from __future__ import annotations

import math
import time
from typing import Any

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, milp
from scipy.sparse import coo_matrix, vstack

from baseline_common import (
    dictionary_spells_blocks,
    lemma2_bound_from_potentials,
    prune_dictionary,
)


def _build_flow_matrices(pre: dict[str, Any]):
    blocks = pre["blocks"]
    arc_meta = pre["arc_meta"]  # (bi, i, j, tid)
    num_t = pre["num_tokens"]
    num_a = pre["num_arcs"]

    offsets: list[int] = []
    nodes = 0
    for b in blocks:
        offsets.append(nodes)
        nodes += len(b) + 1

    r_eq: list[int] = []
    c_eq: list[int] = []
    v_eq: list[float] = []
    b_eq = np.zeros(nodes, dtype=np.float64)
    for bi, b in enumerate(blocks):
        b_eq[offsets[bi]] = 1.0
        b_eq[offsets[bi] + len(b)] = -1.0
    for a_idx, (bi, i, j, _tid) in enumerate(arc_meta):
        r_eq.append(offsets[bi] + i)
        r_eq.append(offsets[bi] + j)
        c_eq.append(num_t + a_idx)
        c_eq.append(num_t + a_idx)
        v_eq.append(1.0)
        v_eq.append(-1.0)
    A_eq = coo_matrix((v_eq, (r_eq, c_eq)), shape=(nodes, num_t + num_a)).tocsr()

    r_ub = np.repeat(np.arange(num_a, dtype=np.int32), 2)
    c_ub = np.empty(2 * num_a, dtype=np.int32)
    c_ub[0::2] = num_t + np.arange(num_a, dtype=np.int32)
    c_ub[1::2] = [tid for _, _, _, tid in arc_meta]
    v_ub = np.tile(np.array([1.0, -1.0], dtype=np.float64), num_a)
    A_ub = coo_matrix((v_ub, (r_ub, c_ub)), shape=(num_a, num_t + num_a)).tocsr()
    b_ub = np.zeros(num_a, dtype=np.float64)
    cost = np.r_[np.ones(num_t, dtype=np.float64), np.zeros(num_a, dtype=np.float64)]
    return offsets, A_eq, b_eq, A_ub, b_ub, cost


def run_highs_root_lp(pre: dict[str, Any], *, time_budget_s: float = 15.0) -> dict[str, Any]:
    """Solve the root Flow LP via HiGHS and extract exact integer potentials certified by Lemma 2."""
    t0 = time.perf_counter()
    blocks = pre["blocks"]
    block_dags = pre["block_dags"]
    id_to_tok = pre["id_to_tok"]
    num_t = pre["num_tokens"]

    if pre["num_arcs"] == 0:
        return {
            "status": "empty",
            "certified_lower_bound": 0,
            "certificate": None,
            "dictionary": None,
            "lp_objective": None,
            "elapsed_seconds": round(time.perf_counter() - t0, 6),
        }

    offsets, A_eq, b_eq, A_ub, b_ub, cost = _build_flow_matrices(pre)
    rem = time_budget_s - (time.perf_counter() - t0)
    if rem <= 0.05:
        return {
            "status": "setup-timeout",
            "certified_lower_bound": 0,
            "certificate": None,
            "dictionary": None,
            "lp_objective": None,
            "elapsed_seconds": round(time.perf_counter() - t0, 6),
        }

    lp_res = linprog(
        cost,
        A_ub=A_ub,
        b_ub=b_ub,
        A_eq=A_eq,
        b_eq=b_eq,
        bounds=(0.0, 1.0),
        method="highs",
        options={"time_limit": rem},
    )

    best_lb = 0
    best_sparse: dict[str, list[int]] = {}
    if lp_res.status == 0 and lp_res.eqlin is not None and lp_res.eqlin.marginals is not None:
        y = lp_res.eqlin.marginals
        pots_float = [[-float(y[offsets[bi] + p]) for p in range(len(b) + 1)] for bi, b in enumerate(blocks)]
        # Try several integer scales (exact integer rounding -> exact Lemma 2 sorted-charge bound)
        for scale in (1, 12, 420, 10_080, 1_000_000):
            pots_int = [[int(round(val * scale)) for val in row] for row in pots_float]
            lb_s, _pi, sparse_s = lemma2_bound_from_potentials(blocks, block_dags, num_t, pots_int)
            if lb_s > best_lb:
                best_lb = lb_s
                best_sparse = sparse_s

    primal_dict: list[str] | None = None
    if lp_res.status == 0 and lp_res.x is not None:
        chosen = [id_to_tok[tid] for tid in range(num_t) if lp_res.x[tid] > 0.5]
        if chosen and dictionary_spells_blocks(blocks, chosen):
            primal_dict = prune_dictionary(blocks, chosen)

    cert = None
    if best_lb > 0:
        cert = {
            "schema": "bits-potential-certificate/v1",
            "rule": "W2",
            "source": "highs-root-lp-dual",
            "refutes": best_lb - 1,
            "lowerBound": best_lb,
            "potentials": best_sparse,
        }

    return {
        "status": "optimal" if lp_res.status == 0 else f"status_{lp_res.status}",
        "certified_lower_bound": best_lb,
        "certificate": cert,
        "dictionary": primal_dict,
        "lp_objective": None if lp_res.fun is None else round(float(lp_res.fun), 6),
        "elapsed_seconds": round(time.perf_counter() - t0, 6),
    }


def run_highs_mip(
    pre: dict[str, Any],
    *,
    time_budget_s: float = 30.0,
    upper_bound_cutoff: int | None = None,
) -> dict[str, Any]:
    """Run HiGHS Flow MILP under strict O5 separation:
      - feasible dictionary -> replayed -> certified upper bound;
      - scalar `mip_dual_bound` -> solver-reported lower bound ONLY (NEVER certified!).
    """
    t0 = time.perf_counter()
    blocks = pre["blocks"]
    id_to_tok = pre["id_to_tok"]
    num_t = pre["num_tokens"]
    num_a = pre["num_arcs"]

    if num_a == 0:
        return {
            "status": "empty",
            "solver_reported_lower_bound": None,
            "mip_dual_bound_raw": None,
            "mip_node_count": 0,
            "dictionary": None,
            "elapsed_seconds": round(time.perf_counter() - t0, 6),
        }

    _offsets, A_eq, b_eq, A_ub, b_ub, cost = _build_flow_matrices(pre)
    rem = time_budget_s - (time.perf_counter() - t0)
    if rem <= 0.05:
        return {
            "status": "setup-timeout",
            "solver_reported_lower_bound": None,
            "mip_dual_bound_raw": None,
            "mip_node_count": 0,
            "dictionary": None,
            "elapsed_seconds": round(time.perf_counter() - t0, 6),
        }

    constraints_list = [
        LinearConstraint(vstack([A_eq, A_ub]).tocsr(), np.r_[b_eq, np.full(num_a, -np.inf)], np.r_[b_eq, b_ub])
    ]
    if upper_bound_cutoff is not None:
        # Optional decision-mode constraint: sum x_t <= upper_bound_cutoff
        cut_row = coo_matrix(
            (np.ones(num_t, dtype=np.float64), (np.zeros(num_t, dtype=np.int32), np.arange(num_t, dtype=np.int32))),
            shape=(1, num_t + num_a),
        ).tocsr()
        constraints_list.append(LinearConstraint(cut_row, -np.inf, float(upper_bound_cutoff)))

    integrality = np.r_[np.ones(num_t, dtype=np.uint8), np.zeros(num_a, dtype=np.uint8)]
    res = milp(
        cost,
        constraints=constraints_list,
        integrality=integrality,
        bounds=Bounds(0.0, 1.0),
        options={"time_limit": rem},
    )

    primal_dict: list[str] | None = None
    if res.x is not None:
        chosen = [id_to_tok[tid] for tid in range(num_t) if res.x[tid] > 0.5]
        if chosen and dictionary_spells_blocks(blocks, chosen):
            primal_dict = prune_dictionary(blocks, chosen)

    solver_lb: int | None = None
    raw_dual = None if res.mip_dual_bound is None else float(res.mip_dual_bound)
    if upper_bound_cutoff is not None and res.status == 2:
        # Solver reported INFEASIBLE for sum x_t <= upper_bound_cutoff -> solver-reported LB only!
        solver_lb = int(upper_bound_cutoff) + 1
    elif raw_dual is not None and math.isfinite(raw_dual) and raw_dual > 0.0:
        solver_lb = int(math.ceil(raw_dual - 1e-6))

    status_map = {0: "optimal", 1: "time_or_node_limit", 2: "infeasible", 3: "unbounded"}
    return {
        "status": status_map.get(int(res.status), f"status_{res.status}"),
        "solver_reported_lower_bound": solver_lb,
        "mip_dual_bound_raw": raw_dual,
        "mip_gap": None if res.mip_gap is None else float(res.mip_gap),
        "mip_node_count": None if res.mip_node_count is None else int(res.mip_node_count),
        "dictionary": primal_dict,
        "elapsed_seconds": round(time.perf_counter() - t0, 6),
    }
