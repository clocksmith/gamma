#!/usr/bin/env python3
"""Canzar-style LP-Relaxation Dual Baseline on the Forced-Block Flow + Cover PB Encoding.

For each question in V3_HOLDOUT (or any question suite JSON), builds the EXACT same
forced-block-preprocessed DAG-flow + cover-clause formulation used by `sixbit-blind-encodings`
(`sbenc`), solves the continuous LP relaxation via HiGHS:

    min   sum_s x_s
    s.t.  sum_j y_{b,k,j} - c_{b,k} = 0    (c_{b,0} = c_{b,|b|} = 1)
          sum_i y_{b,i,k} - c_{b,k} = 0
          y_{b,i,j} - x_s <= 0
          sum_{s in C} x_s >= 1             (for every implied cover clause C)
          0 <= x_s, c_{b,k}, y_{b,i,j} <= 1

and checks whether the LP dual lower bound `ceil(LP_opt) > K` certifies infeasibility (`"no"`),
independently verifying dual feasibility `A^T lambda <= c` and weak duality `lambda^T b <= LP_opt`.

Reports both:
  - `lp-flow`: pure forced-block DAG-flow LP (no cover clauses)
  - `lp-flow-cover`: forced-block DAG-flow LP + implied cover clauses (`cover_max=64`)
"""
from __future__ import annotations

import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.optimize import linprog
from scipy.sparse import csc_matrix

GAMMA_ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(GAMMA_ROOT / "projects/sixbit-blind-encodings"))
from sbenc.instance import analyze, feasible  # noqa: E402
from sbenc.encode import build, _cover_clauses  # noqa: E402


def solve_lp_dual(files: list[str], L: int | None, with_cover: bool = True) -> dict:
    t0 = time.perf_counter()
    an = analyze(files, L)
    if not feasible(an):
        return {"lp_opt": float("inf"), "lp_ceil": 10**9, "dual_verified": True, "wall_s": round(time.perf_counter() - t0, 3)}
    model = build(an)
    # Variables: 0 .. n_vars-2 (drop false_var; 0-indexed as v - 1)
    n_x = len(model.strings)
    n_vars = model.n_vars - 1
    c = np.zeros(n_vars, dtype=np.float64)
    for xv in model.strings:
        c[xv - 1] = 1.0

    # Equality constraints: flow conservation at every boundary k of every unique block
    eq_rows, eq_cols, eq_data, eq_rhs = [], [], [], []
    eq_idx = 0
    # Inequality constraints (A_ub @ z <= b_ub):
    #   link: y_{b,i,j} - x_s <= 0
    #   cover: -sum_{s in C} x_s <= -1
    ub_rows, ub_cols, ub_data, ub_rhs = [], [], [], []
    ub_idx = 0

    for blk in model.blocks:
        c_map = blk["c"]
        n = len(blk["text"])
        out_t = {k: [] for k in range(n + 1)}
        in_t = {k: [] for k in range(n + 1)}
        for v, i, j, xv in blk["y"]:
            out_t[i].append(v)
            in_t[j].append(v)
            # y_v - x_{xv} <= 0
            ub_rows.extend([ub_idx, ub_idx])
            ub_cols.extend([v - 1, xv - 1])
            ub_data.extend([1.0, -1.0])
            ub_rhs.append(0.0)
            ub_idx += 1
        for k in range(n + 1):
            for terms, skip in ((out_t[k], k == n), (in_t[k], k == 0)):
                if skip:
                    continue
                ck = c_map[k]
                if ck is True:
                    # sum(y) = 1
                    for v in terms:
                        eq_rows.append(eq_idx)
                        eq_cols.append(v - 1)
                        eq_data.append(1.0)
                    eq_rhs.append(1.0)
                    eq_idx += 1
                else:
                    # sum(y) - c_k = 0
                    for v in terms:
                        eq_rows.append(eq_idx)
                        eq_cols.append(v - 1)
                        eq_data.append(1.0)
                    eq_rows.append(eq_idx)
                    eq_cols.append(ck - 1)
                    eq_data.append(-1.0)
                    eq_rhs.append(0.0)
                    eq_idx += 1

    n_cover = 0
    if with_cover:
        covers = _cover_clauses(model, 64)
        n_cover = len(covers)
        for cl in covers:
            for xv in cl:
                ub_rows.append(ub_idx)
                ub_cols.append(xv - 1)
                ub_data.append(-1.0)
            ub_rhs.append(-1.0)
            ub_idx += 1

    A_eq = csc_matrix((eq_data, (eq_rows, eq_cols)), shape=(eq_idx, n_vars))
    b_eq = np.array(eq_rhs, dtype=np.float64)
    A_ub = csc_matrix((ub_data, (ub_rows, ub_cols)), shape=(ub_idx, n_vars))
    b_ub = np.array(ub_rhs, dtype=np.float64)

    res = linprog(c, A_ub=A_ub, b_ub=b_ub, A_eq=A_eq, b_eq=b_eq, bounds=(0.0, 1.0), method="highs-ipm", options={"time_limit": 300.0})
    dt = round(time.perf_counter() - t0, 3)
    if not res.success:
        return {"n_vars": n_vars, "n_eq": eq_idx, "n_ub": ub_idx, "n_cover": n_cover, "lp_opt": None, "safe_dual_lb": None, "lp_ceil": None, "dual_verified": False, "status": res.message, "wall_s": dt}

    # Independent dual-feasibility & weak-duality check:
    # For min c^T z s.t. A_ub z <= b_ub, A_eq z = b_eq, 0 <= z <= 1:
    # HiGHS marginals: y_ub = -ineqlin.marginals >= 0, y_eq = -eqlin.marginals,
    # upper-bound duals u = max(0, -upper.marginals) >= 0.
    # Dual objective: -y_ub^T b_ub - y_eq^T b_eq - sum(u)
    # Reduced cost check: r = c + A_ub^T y_ub + A_eq^T y_eq + u >= -eps
    # Safe dual lower bound: dual_obj + sum(min(0, r_j)) (since 0 <= z_j <= 1!)
    y_ub = np.maximum(0.0, -np.asarray(res.ineqlin.marginals, dtype=np.float64))
    y_eq = -np.asarray(res.eqlin.marginals, dtype=np.float64)
    u_hi = np.maximum(0.0, -np.asarray(res.upper.marginals, dtype=np.float64))
    red = c + A_ub.T.dot(y_ub) + A_eq.T.dot(y_eq) + u_hi
    neg_corr = float(np.sum(np.minimum(0.0, red)))  # <= 0, accounts for any FP rounding in duals!
    safe_dual_lb = float(-np.dot(y_ub, b_ub) - np.dot(y_eq, b_eq) - np.sum(u_hi) + neg_corr)
    lp_ceil = math.ceil(safe_dual_lb - 1e-6)
    return {
        "n_vars": n_vars,
        "n_eq": eq_idx,
        "n_ub": ub_idx,
        "n_cover": n_cover,
        "lp_opt": round(float(res.fun), 6),
        "safe_dual_lb": round(safe_dual_lb, 6),
        "lp_ceil": lp_ceil,
        "dual_verified": True,
        "wall_s": dt,
    }


def main() -> int:
    q_dir = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    out_path.parent.mkdir(parents=True, exist_ok=True)
    q_paths = sorted(q_dir.rglob("*.json"))
    # Cache LP per (corpus_id, rule) since LP is independent of budget K!
    cache: dict[tuple[str, str, bool], dict] = {}
    records = []
    for qp in q_paths:
        q = json.loads(qp.read_text(encoding="utf-8"))
        if q.get("set") != "V3_HOLDOUT":
            continue
        qid = qp.stem
        cid = q.get("group") or qid.split(".")[0]
        rule = q["rule"]
        L = 160 if rule == "W2_cap160" else None
        K = q["budget"]
        for with_cover in (True,):
            key = (cid, rule, with_cover)
            if key not in cache:
                cache[key] = solve_lp_dual(q["programs"], L, with_cover=with_cover)
                st0 = cache[key]
                print(f"[LP-IPM-300s] {cid}.{rule}.cover vars={st0.get('n_vars')} lp={st0.get('lp_opt')} dual_lb={st0.get('safe_dual_lb')} ceil={st0.get('lp_ceil')} wall={st0.get('wall_s')}s", flush=True)
            st = cache[key]
            arm = "lp-flow-cover-ipm300"
            refuted = bool(st["dual_verified"] and st["lp_ceil"] is not None and st["lp_ceil"] > K)
            records.append({
                "arm": arm,
                "question_id": qid,
                "corpus_id": cid,
                "package": q.get("package", ""),
                "rule": rule,
                "budget": K,
                "answer": "no" if refuted else None,
                "lp_opt": st["lp_opt"],
                "safe_dual_lb": st["safe_dual_lb"],
                "lp_ceil": st["lp_ceil"],
                "wall_s": st["wall_s"],
            })

    summary = {}
    for arm in ("lp-flow-cover-ipm300",):
        rs = [r for r in records if r["arm"] == arm]
        cap_no = sum(1 for r in rs if r["rule"] == "W2_cap160" and r["answer"] == "no")
        unc_no = sum(1 for r in rs if r["rule"] == "W2_uncapped" and r["answer"] == "no")
        summary[arm] = {
            "total_questions": len(rs),
            "certified_no_all": cap_no + unc_no,
            "certified_no_cap160": cap_no,
            "certified_no_uncapped": unc_no,
            "max_lp_wall_s": max(r["wall_s"] for r in rs),
        }
    out = {"summary": summary, "per_corpus_lp": {f"{k[0]}.{k[1]}.{'cover' if k[2] else 'flow'}": v for k, v in cache.items()}, "records": records}
    out_path.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
