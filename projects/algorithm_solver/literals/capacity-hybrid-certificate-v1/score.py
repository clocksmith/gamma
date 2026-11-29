#!/usr/bin/env python3
"""Deterministic scorer for Rung 2 and Rung 3 CPU comparisons.

Rebuilds every metric strictly from `measurements.json` (plus optional re-verification of
retained certificates via `verify_independent.py`). Enforces:
  1. Primary Rung 3 score: budget questions conclusively settled with INDEPENDENTLY CHECKABLE
     evidence on the canonical per-corpus probe set `Q(i) = sorted({r, r+1, r+2, r+3, 64} cap [1, |Sigma|])`,
     plus exact certified minima (`certified_lb == certified_ub`; never counts `71..72` as exact!).
  2. Strict O5 two-interval separation: `certified` verdicts and `solver_reported` verdicts
     (which include uncertified HiGHS MIP dual bounds / INFEASIBLE statuses) are computed and
     printed in completely separate tables.
  3. Secondary score: stronger certified lower bounds on still-open cases (`certified_lb < certified_ub`
     in the baseline), reported separately from exact settled verdicts.
  4. Separate timing & certificate-cost scorecard: corpus wall time (including charged diagnostic
     time and proof generation) vs independent verification time (`verify_seconds`), certificate
     byte size, node count, and hard-cap compliance.
  5. Predeclared meaningful win margins and kill rules evaluated without post-hoc rewording.
"""
from __future__ import annotations

import argparse
import json
import math
import statistics
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import verify_independent as vi  # noqa: E402


def canonical_budget_probes(rank: int, alphabet: int) -> list[int]:
    """Deterministic per-corpus budget probe set Q(i) fixed mechanically from (r, |Sigma|) alone."""
    raw = {rank, rank + 1, rank + 2, rank + 3, 64}
    return sorted(k for k in raw if 1 <= k <= alphabet)


def settled_questions_for_interval(interval: list[int], probes: list[int]) -> tuple[int, int, int]:
    """Return (total_settled, settled_no, settled_yes) on `probes` for [lb, ub]."""
    lb, ub = int(interval[0]), int(interval[1])
    no_cnt = sum(1 for k in probes if lb > k)
    yes_cnt = sum(1 for k in probes if ub <= k)
    settled = sum(1 for k in probes if lb > k or ub <= k)
    return settled, no_cnt, yes_cnt


def _median_or_none(vals: list[float]) -> float | None:
    return None if not vals else round(float(statistics.median(vals)), 4)


def _p95_or_none(vals: list[float]) -> float | None:
    if not vals:
        return None
    s = sorted(vals)
    idx = min(len(s) - 1, math.ceil(0.95 * len(s)) - 1)
    return round(float(s[idx]), 4)


def score_measurements(
    bundle: dict[str, Any],
    *,
    instances: dict[str, Any] | None = None,
    cert_dir: Path | None = None,
    reverify_certs: bool = False,
) -> dict[str, Any]:
    arms: list[str] = list(bundle["arms"])
    meas: dict[str, dict[str, Any]] = bundle["measurements"]
    corpora_ids = sorted(meas.keys())

    contradictions: list[dict[str, Any]] = []
    per_arm: dict[str, dict[str, Any]] = {}
    corpus_probes: dict[str, list[int]] = {}
    corpus_meta: dict[str, dict[str, int]] = {}

    for cid in corpora_ids:
        first_rec = meas[cid][arms[0]]
        r = int(first_rec["rank"])
        alpha = int(first_rec["alphabet"])
        corpus_meta[cid] = {"rank": r, "alphabet": alpha, "nullity": alpha - r}
        corpus_probes[cid] = canonical_budget_probes(r, alpha)

    total_budget_questions = sum(len(corpus_probes[cid]) for cid in corpora_ids)

    for arm in arms:
        cert_settled = 0
        cert_settled_no = 0
        cert_settled_yes = 0
        cert_exact = 0
        solver_settled = 0
        solver_exact = 0
        wall_times: list[float] = []
        diag_times: list[float] = []
        tree_times: list[float] = []
        verify_times_nontrivial: list[float] = []
        cert_bytes_nontrivial: list[int] = []
        cert_nodes_nontrivial: list[int] = []
        cap_rejections = 0
        cpu_wall_violations = 0
        peak_rss_max = 0

        for cid in corpora_ids:
            rec = meas[cid][arm]
            probes = corpus_probes[cid]
            ci = list(rec["verified_certified_interval"])
            si = list(rec["verified_solver_reported_interval"])
            ver = rec.get("independent_verification", {})

            # Optional full re-verification from retained certificate files
            if reverify_certs and cert_dir is not None and instances is not None and rec.get("certificate_file"):
                cpath = cert_dir / rec["certificate_file"]
                progs = instances["corpora"][cid]["programs"]
                cert_obj = json.loads(cpath.read_text(encoding="utf-8"))
                vres = vi.verify_certificate(progs, cert_obj, enforce_caps=False)
                ver = dict(ver, verify_seconds=vres["verify_seconds"], within_hard_caps=vres["within_hard_caps"])
                if vres["within_hard_caps"]:
                    ci[0] = max(corpus_meta[cid]["rank"], int(vres["certified_lower_bound"]))
                else:
                    ci[0] = corpus_meta[cid]["rank"]

            if ci[0] > ci[1]:
                contradictions.append({"corpus": cid, "arm": arm, "certified_interval": ci})

            s_tot, s_no, s_yes = settled_questions_for_interval(ci, probes)
            cert_settled += s_tot
            cert_settled_no += s_no
            cert_settled_yes += s_yes
            if ci[0] == ci[1]:
                cert_exact += 1

            ss_tot, _, _ = settled_questions_for_interval(si, probes)
            solver_settled += ss_tot
            if si[0] == si[1]:
                solver_exact += 1

            wall_times.append(float(rec.get("wall_seconds", 0.0)))
            diag_times.append(float(rec.get("diagnostic_seconds", 0.0)))
            tree_times.append(float(rec.get("tree_seconds", 0.0)))
            peak_rss_max = max(peak_rss_max, int(rec.get("peak_rss_bytes", 0)))
            if float(rec.get("cpu_over_wall", 0.0)) > 1.05 and float(rec.get("wall_seconds", 0.0)) >= 1.0:
                cpu_wall_violations += 1
            if ver.get("cap_rejection"):
                cap_rejections += 1
            if rec.get("certificate_schema") in ("bits-hybrid-certificate/v1", "bits-defect-tree/v1"):
                verify_times_nontrivial.append(float(ver.get("verify_seconds", 0.0)))
                cert_bytes_nontrivial.append(int(rec.get("certificate_bytes", 0)))
                cert_nodes_nontrivial.append(int(rec.get("certificate_nodes", 0)))

        per_arm[arm] = {
            "corpora": len(corpora_ids),
            "total_budget_questions": total_budget_questions,
            "certified_settled_budget_questions": cert_settled,
            "certified_settled_no": cert_settled_no,
            "certified_settled_yes": cert_settled_yes,
            "certified_exact_minima": cert_exact,
            "solver_reported_settled_budget_questions": solver_settled,
            "solver_reported_exact_minima": solver_exact,
            "total_wall_seconds": round(sum(wall_times), 3),
            "median_wall_seconds": _median_or_none(wall_times),
            "total_diagnostic_seconds": round(sum(diag_times), 3),
            "total_tree_seconds": round(sum(tree_times), 3),
            "tree_certificates_emitted": len(verify_times_nontrivial),
            "verify_seconds_median": _median_or_none(verify_times_nontrivial),
            "verify_seconds_p95": _p95_or_none(verify_times_nontrivial),
            "verify_seconds_max": None if not verify_times_nontrivial else round(max(verify_times_nontrivial), 4),
            "cert_bytes_median": _median_or_none([float(x) for x in cert_bytes_nontrivial]),
            "cert_bytes_max": None if not cert_bytes_nontrivial else max(cert_bytes_nontrivial),
            "cert_nodes_median": _median_or_none([float(x) for x in cert_nodes_nontrivial]),
            "cert_nodes_max": None if not cert_nodes_nontrivial else max(cert_nodes_nontrivial),
            "cap_rejections": cap_rejections,
            "cpu_wall_ratio_violations": cpu_wall_violations,
            "peak_rss_max_mib": round(peak_rss_max / (1024 * 1024), 2),
        }

    # --- Secondary score & predeclared win-margin evaluation ---
    comparisons: dict[str, Any] = {}

    # Rung 2 comparison (if all 3 Rung 2 arms present)
    if all(a in per_arm for a in ("r2_never_tree", "r2_always_tree", "r2_gated_tree")):
        nev = per_arm["r2_never_tree"]
        alw = per_arm["r2_always_tree"]
        gat = per_arm["r2_gated_tree"]
        open_q_nev = total_budget_questions - nev["certified_settled_budget_questions"]
        alw_gain_q = alw["certified_settled_budget_questions"] - nev["certified_settled_budget_questions"]
        gat_gain_q = gat["certified_settled_budget_questions"] - nev["certified_settled_budget_questions"]
        open_lb_lifts_alw = 0
        open_lb_lifts_gat = 0
        for cid in corpora_ids:
            n_ci = meas[cid]["r2_never_tree"]["verified_certified_interval"]
            if n_ci[0] < n_ci[1]:
                if meas[cid]["r2_always_tree"]["verified_certified_interval"][0] > n_ci[0]:
                    open_lb_lifts_alw += 1
                if meas[cid]["r2_gated_tree"]["verified_certified_interval"][0] > n_ci[0]:
                    open_lb_lifts_gat += 1
        time_ratio = round(gat["total_wall_seconds"] / max(alw["total_wall_seconds"], 1e-6), 4)
        min_gain_bar = max(3, math.ceil(0.10 * open_q_nev)) if open_q_nev > 0 else 0
        comparisons["rung2"] = {
            "open_questions_under_never_tree": open_q_nev,
            "always_tree_gain_questions": alw_gain_q,
            "gated_tree_gain_questions": gat_gain_q,
            "always_tree_open_lb_lifts": open_lb_lifts_alw,
            "gated_tree_open_lb_lifts": open_lb_lifts_gat,
            "gated_over_always_wall_time_ratio": time_ratio,
            "predeclared_min_gain_bar_questions": min_gain_bar,
            "gated_meets_90pct_of_always_gain": (alw_gain_q == 0 or gat_gain_q >= math.ceil(0.90 * alw_gain_q)),
            "gated_beats_never_by_margin": (open_q_nev >= 5 and gat_gain_q >= min_gain_bar),
            "gated_saves_half_wall_time": time_ratio <= 0.50,
            "headroom_status": "SUFFICIENT" if open_q_nev >= 5 else "INSUFFICIENT_HEADROOM",
        }

    # Rung 3 comparison (if all 3 Rung 3 arms present)
    if all(a in per_arm for a in ("r3_baseline_only", "r3_baseline_plus_always_tree", "r3_baseline_plus_gated_tree")):
        base = per_arm["r3_baseline_only"]
        alw = per_arm["r3_baseline_plus_always_tree"]
        gat = per_arm["r3_baseline_plus_gated_tree"]
        open_q_base = total_budget_questions - base["certified_settled_budget_questions"]
        alw_delta_q = alw["certified_settled_budget_questions"] - base["certified_settled_budget_questions"]
        gat_delta_q = gat["certified_settled_budget_questions"] - base["certified_settled_budget_questions"]

        open_corpora_base = [
            cid for cid in corpora_ids
            if meas[cid]["r3_baseline_only"]["verified_certified_interval"][0]
            < meas[cid]["r3_baseline_only"]["verified_certified_interval"][1]
        ]
        open_lb_lifts_alw = 0
        open_lb_lifts_gat = 0
        open_shrink_alw = 0
        open_shrink_gat = 0
        for cid in open_corpora_base:
            b_ci = meas[cid]["r3_baseline_only"]["verified_certified_interval"]
            a_ci = meas[cid]["r3_baseline_plus_always_tree"]["verified_certified_interval"]
            g_ci = meas[cid]["r3_baseline_plus_gated_tree"]["verified_certified_interval"]
            if a_ci[0] > b_ci[0]:
                open_lb_lifts_alw += 1
            if g_ci[0] > b_ci[0]:
                open_lb_lifts_gat += 1
            open_shrink_alw += (b_ci[1] - b_ci[0]) - (a_ci[1] - a_ci[0])
            open_shrink_gat += (b_ci[1] - b_ci[0]) - (g_ci[1] - g_ci[0])

        predeclared_margin = max(3, math.ceil(0.20 * open_q_base)) if open_q_base > 0 else 0
        med_ver = gat["verify_seconds_median"]
        verify_ok = (med_ver is None) or (med_ver <= 2.0)
        comparisons["rung3"] = {
            "open_corpora_under_baseline_certified": len(open_corpora_base),
            "open_questions_under_baseline_certified": open_q_base,
            "predeclared_win_margin_questions": predeclared_margin,
            "always_tree_delta_certified_questions_vs_baseline": alw_delta_q,
            "gated_tree_delta_certified_questions_vs_baseline": gat_delta_q,
            "gated_vs_always_certified_questions_delta": gat["certified_settled_budget_questions"] - alw["certified_settled_budget_questions"],
            "gated_over_always_wall_time_ratio": round(gat["total_wall_seconds"] / max(alw["total_wall_seconds"], 1e-6), 4),
            "secondary_open_corpora_lb_lifts": {
                "baseline_plus_always_tree": open_lb_lifts_alw,
                "baseline_plus_gated_tree": open_lb_lifts_gat,
            },
            "secondary_open_interval_shrinkage_sum": {
                "baseline_plus_always_tree": open_shrink_alw,
                "baseline_plus_gated_tree": open_shrink_gat,
            },
            "solver_reported_separate_summary": {
                "baseline_only_solver_settled_q": base["solver_reported_settled_budget_questions"],
                "always_tree_solver_settled_q": alw["solver_reported_settled_budget_questions"],
                "gated_tree_solver_settled_q": gat["solver_reported_settled_budget_questions"],
            },
            "headroom_status": "SUFFICIENT" if open_q_base >= 5 else "INSUFFICIENT_HEADROOM",
            "gated_passes_predeclared_win_margin": (
                len(contradictions) == 0
                and open_q_base >= 5
                and gat_delta_q >= predeclared_margin
                and gat["certified_settled_budget_questions"] >= alw["certified_settled_budget_questions"]
                and verify_ok
            ),
        }

    return {
        "schema": "bits-rung23-scorecard/v1",
        "corpora": len(corpora_ids),
        "total_budget_questions": total_budget_questions,
        "contradictions_count": len(contradictions),
        "contradictions": contradictions,
        "per_arm": per_arm,
        "comparisons": comparisons,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--measurements", required=True, type=Path)
    parser.add_argument("--instances", type=Path, default=None)
    parser.add_argument("--cert-dir", type=Path, default=None)
    parser.add_argument("--reverify", action="store_true")
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()

    bundle = json.loads(args.measurements.read_text(encoding="utf-8"))
    inst = None if args.instances is None else json.loads(args.instances.read_text(encoding="utf-8"))
    res = score_measurements(bundle, instances=inst, cert_dir=args.cert_dir, reverify_certs=args.reverify)
    if args.output is not None:
        args.output.write_text(json.dumps(res, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(res, indent=2))
    return 1 if res["contradictions_count"] > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
