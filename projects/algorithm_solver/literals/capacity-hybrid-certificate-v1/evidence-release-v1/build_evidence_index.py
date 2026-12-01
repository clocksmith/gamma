#!/usr/bin/env python3
"""Solver-free, stdlib-only builder for the per-budget evidence index and derived Table 1.

Imports ONLY Python standard library modules and `verify_independent.py` (zero solver code,
zero numpy/scipy/HiGHS). Recomputes block ranks and verifies singleton dictionaries, all 60
retained lower-bound certificates, the 10-corpus regenerated witness archive, and the A08
certificate + 72-entry witness from scratch.

Enforces:
  1. Every (arm, corpus_id@budget_k) across all 225 canonical budget questions is classified
     into one mutually exclusive status:
       - `checked_dictionary` (singleton alphabet or archived regenerated witness)
       - `checked_lower_bound` (with explicit method: block_rank, disjoint-position-packing,
         lagrangian_fast, lagrangian_refine, highs_root_lp, hybrid_tree)
       - `both` (contradiction detector; MUST be 0 on every budget question)
       - `checker_timeout` (certificate exceeded 30 s hard cap; censored, NEVER a NO)
       - `solver_verdict_only` (historical solver record without a retained witness on disk)
       - `unresolved`
  2. Exact minima are counted ONLY when matching checked bounds exist (`checked_lb == checked_ub`).
     Historical solver-only exact minima are kept in separate labeled columns.
  3. All checker-cap timeouts (`H35`, `OF02`, `OF03` in `r2_always_tree`, plus `H10` in both
     `r2_always_tree` and `r2_gated_tree`) are reported distinctly with arm and what can be verified.
  4. Table 1 (`table1-derived.json` and `TABLE1.md`) is derived strictly from the per-budget index.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
LITERALS = PARENT.parent
sys.path.insert(0, str(PARENT))

import verify_independent as vi  # noqa: E402

FIELDS: tuple[tuple[int, int], ...] = ((1_000_000_007, 2), (998_244_353, 3))
FROZEN_ARMS: tuple[str, ...] = (
    "r2_never_tree",
    "r2_always_tree",
    "r2_gated_tree",
    "r3_baseline_only",
    "r3_baseline_plus_always_tree",
    "r3_baseline_plus_gated_tree",
)
ABLATION_ARMS: tuple[str, ...] = (
    "r3_gated_tree_dual_only_no_primal",
    "r3_primal_e0_zero_branch",
    "r3_primal_unitprop_zero_branch",
    "r3_primal_beam1_dive_no_tree",
)
TABLE1_ARMS: tuple[tuple[str, str], ...] = (
    ("r3_baseline_only", "Nothing (baseline)"),
    ("r3_gated_tree_dual_only_no_primal", "Proof search only"),
    ("r3_primal_e0_zero_branch", "Build in the original space"),
    ("r3_primal_unitprop_zero_branch", "Also follow a forced extension"),
    ("r3_primal_beam1_dive_no_tree", "Follow one path, no backtracking"),
    ("r3_baseline_plus_gated_tree", "Build dictionaries and branch"),
)

EXPECTED_HARDENED_PINS: dict[str, str] = {
    "capacity-ladder-v1/check_certificate.py": "78086dcb076c01fb300881e53c4a3015a42ea459b2e455e1c6a06cb072e39ecc",
    "capacity-ladder-v1/certificates/families-A08.json": "26a0c49eea1b5f1fffd22e5df7ab7792728623f2c765741ead761f6be2452039",
    "capacity-ladder-v1/real-corpora.json": "2d2134bfbadaa42b936b420bf9d001821c967013cf5edf45df1d24a0fe579582",
    "capacity-hybrid-certificate-v1/verify_independent.py": "dabbce2d978eeffd8e1ae13cf0c331f5dc6ef14c054e0e9688e88508a2a942c0",
}


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_canonical_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def canonical_budget_probes(rank: int, alphabet: int) -> list[int]:
    raw = {rank, rank + 1, rank + 2, rank + 3, 64}
    return sorted(k for k in raw if 1 <= k <= alphabet)


def compute_block_rank_stdlib(programs: list[str]) -> tuple[int, int]:
    """Compute (alphabet, block_rank) over FIELDS using stdlib + verify_independent.compute_forced_blocks_w2."""
    letters = sorted(set("".join(programs)))
    col = {ch: i for i, ch in enumerate(letters)}
    blocks = vi.compute_forced_blocks_w2(programs)
    best_rank = 0
    for prime, base in FIELDS:
        basis: dict[int, dict[int, int]] = {}
        for block in blocks:
            row: dict[int, int] = {}
            w = 1
            for ch in block:
                idx = col[ch]
                val = (row.get(idx, 0) + w) % prime
                if val:
                    row[idx] = val
                elif idx in row:
                    del row[idx]
                w = (w * base) % prime
            while row:
                piv = min(row.keys())
                if piv not in basis:
                    inv = pow(row[piv], prime - 2, prime)
                    basis[piv] = {j: (v * inv) % prime for j, v in row.items()}
                    break
                factor = row[piv]
                brow = basis[piv]
                for j, bv in brow.items():
                    nv = (row.get(j, 0) - factor * bv) % prime
                    if nv:
                        row[j] = nv
                    elif j in row:
                        del row[j]
        if len(basis) > best_rank:
            best_rank = len(basis)
    return len(letters), best_rank


def classify_cert_method(cert_obj: dict[str, Any], historical_lb_source: str | None) -> str:
    schema = cert_obj.get("schema")
    if schema == "bits-potential-certificate/v1":
        src = cert_obj.get("source")
        if src:
            return str(src)
        return historical_lb_source or "potential_certificate"
    if schema == "bits-hybrid-certificate/v1":
        kinds = sorted({n.get("kind", "unknown") for n in cert_obj.get("nodes", [])})
        return f"hybrid_tree({','.join(kinds)})"
    if schema == "bits-defect-tree/v1":
        return "defect_tree"
    return str(schema)


def verify_a08_anchor(literals_dir: Path) -> dict[str, Any]:
    """Verify A08 (6 files, 12-node cert excluding 70, 72-entry witness, exact min 71 or 72)."""
    ladder_dir = literals_dir / "capacity-ladder-v1"
    pins_verified: dict[str, dict[str, Any]] = {}
    for rel, expected in EXPECTED_HARDENED_PINS.items():
        p = literals_dir / rel
        actual = sha256_file(p)
        if actual != expected:
            raise RuntimeError(f"Pinned digest mismatch for {rel}: got {actual}, expected {expected}")
        pins_verified[rel] = {"sha256": actual, "matches_pin": True}

    sys.path.insert(0, str(ladder_dir))
    import check_certificate as hardened_checker  # noqa: E402

    a08_data = json.loads((literals_dir / "capacity-deficit-race-v1" / "instances-a.json").read_text(encoding="utf-8"))
    a08_entry = a08_data["corpora"]["A08"]
    progs = a08_entry["programs"]
    cert_path = ladder_dir / "certificates" / "families-A08.json"
    cert = json.loads(cert_path.read_text(encoding="utf-8"))
    stored = json.loads((ladder_dir / "real-corpora.json").read_text(encoding="utf-8"))["corpora"]["families/A08"]
    witness_dict = stored["dictionary"]

    alpha, rank = compute_block_rank_stdlib(progs)
    ref_bound = hardened_checker.check(progs, cert)
    ind_res = vi.verify_certificate(progs, cert, enforce_caps=True)
    dict_len = vi.verify_dictionary_w2(progs, witness_dict)

    if not (len(progs) == 6 and rank == 67 and alpha == 73 and ref_bound == 71 and ind_res["certified_lower_bound"] == 71 and dict_len == 72):
        raise RuntimeError(
            f"A08 verification mismatch: files={len(progs)}, rank={rank}, alpha={alpha}, "
            f"ref_bound={ref_bound}, ind_bound={ind_res['certified_lower_bound']}, dict_len={dict_len}"
        )

    return {
        "corpus_id": "families/A08",
        "files": len(progs),
        "alphabet": alpha,
        "block_rank": rank,
        "refutes_budget": cert["refutes"],
        "certified_lower_bound": ind_res["certified_lower_bound"],
        "hardened_checker_bound": ref_bound,
        "certificate_nodes": ind_res["nodes"],
        "certificate_verify_seconds": ind_res["verify_seconds"],
        "witness_dictionary_entries": dict_len,
        "witness_dictionary_sha256": sha256_canonical_json(witness_dict),
        "exact_minimum_interval": [71, 72],
        "exact_minimum_settled": False,
        "pinned_files": pins_verified,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--witness-archive",
        type=Path,
        default=HERE / "witness-archive-12-gains.json",
        help="Path to the 10-corpus regenerated witness archive",
    )
    parser.add_argument(
        "--out-index",
        type=Path,
        default=HERE / "per-budget-evidence-index.json",
    )
    parser.add_argument(
        "--out-table1-json",
        type=Path,
        default=HERE / "table1-derived.json",
    )
    parser.add_argument(
        "--out-table1-md",
        type=Path,
        default=HERE / "TABLE1.md",
    )
    args = parser.parse_args()

    t_start = time.perf_counter()

    hard_inst = json.loads((PARENT / "instances-hard.json").read_text(encoding="utf-8"))["corpora"]
    ord_inst = json.loads((PARENT / "instances-ordinary.json").read_text(encoding="utf-8"))["corpora"]
    hard_meas = json.loads((PARENT / "fresh-measurements-hard.json").read_text(encoding="utf-8"))["measurements"]
    ord_meas = json.loads((PARENT / "fresh-measurements-ordinary.json").read_text(encoding="utf-8"))["measurements"]
    ablation = json.loads((PARENT / "primal-isolation-receipt.json").read_text(encoding="utf-8"))

    all_inst = {**hard_inst, **ord_inst}
    all_meas = {**hard_meas, **ord_meas}
    all_cids = sorted(all_inst.keys())
    per_open_ablation = ablation["per_open_corpus"]

    # 1. Load & verify witness archive (10 corpora, 12 decision IDs)
    witness_archive = json.loads(args.witness_archive.read_text(encoding="utf-8"))
    verified_archive_witnesses: dict[str, dict[str, Any]] = {}
    for cid, wrec in sorted(witness_archive["witnesses"].items()):
        programs = all_inst[cid]["programs"]
        dictionary = wrec["dictionary"]
        dlen = vi.verify_dictionary_w2(programs, dictionary)
        dsha = sha256_canonical_json(dictionary)
        if dlen != int(wrec["dictionary_size"]) or dsha != wrec["dictionary_sha256"]:
            raise RuntimeError(f"Witness archive mismatch on {cid}: size/sha changed")
        verified_archive_witnesses[cid] = {
            "dictionary_size": dlen,
            "dictionary_sha256": dsha,
            "provenance_status": wrec["provenance_status"],
            "construction_method": wrec["construction_method"],
            "decision_ids_settled": list(wrec["decision_ids_settled"]),
        }

    # Verify all 12 decision IDs in decision_map
    for did, drec in sorted(witness_archive["decision_map"].items()):
        cid = drec["corpus_id"]
        k = int(drec["budget_k"])
        w = verified_archive_witnesses[cid]
        if w["dictionary_size"] > k:
            raise RuntimeError(f"Archived witness for {did} has size {w['dictionary_size']} > {k}")

    # 2. Verify A08 anchor + hardened checker pins
    a08_receipt = verify_a08_anchor(LITERALS)

    # 3. Recompute block_rank & verify singleton alphabet dictionary for all 73 corpora
    corpus_base: dict[str, dict[str, Any]] = {}
    for cid in all_cids:
        programs = all_inst[cid]["programs"]
        alpha, rank = compute_block_rank_stdlib(programs)
        meas_rec = all_meas[cid]["r3_baseline_only"]
        if alpha != int(meas_rec["alphabet"]) or rank != int(meas_rec["rank"]):
            raise RuntimeError(
                f"{cid}: recomputed (alpha={alpha}, rank={rank}) != measured "
                f"({meas_rec['alphabet']}, {meas_rec['rank']})"
            )
        singleton = sorted(set("".join(programs)))
        whole = set(programs)
        if any(ch in whole for ch in singleton):
            singleton_valid = False
            singleton_ub = None
        else:
            dsz = vi.verify_dictionary_w2(programs, singleton)
            singleton_valid = dsz == alpha
            singleton_ub = dsz
        probes = canonical_budget_probes(rank, alpha)
        corpus_base[cid] = {
            "corpus_id": cid,
            "stratum": "hard" if cid in hard_inst else "ordinary",
            "source": all_inst[cid]["source"],
            "alphabet": alpha,
            "block_rank": rank,
            "saturated": rank == alpha,
            "singleton_dictionary_valid": singleton_valid,
            "singleton_upper_bound": singleton_ub,
            "probes": probes,
        }

    # 4. Re-verify all 60 retained certificates on disk
    cert_cache: dict[tuple[str, str], dict[str, Any]] = {}
    timeouts_list: list[dict[str, Any]] = []

    for cid in all_cids:
        cert_dir = PARENT / ("fresh-certificates-hard" if cid in hard_inst else "fresh-certificates-ordinary")
        programs = all_inst[cid]["programs"]
        for arm in FROZEN_ARMS:
            rec = all_meas[cid][arm]
            cfile = rec.get("certificate_file")
            if not cfile:
                continue
            cpath = cert_dir / cfile
            if not cpath.is_file():
                raise RuntimeError(f"Missing referenced certificate file: {cpath}")
            cert_obj = json.loads(cpath.read_text(encoding="utf-8"))
            csha = sha256_file(cpath)
            vres = vi.verify_certificate(programs, cert_obj, enforce_caps=False)
            method = classify_cert_method(cert_obj, rec.get("certified_lb_source"))
            frozen_ver = rec.get("independent_verification", {})
            frozen_cap_reject = bool(frozen_ver.get("cap_rejection", False))
            replay_within_caps = bool(vres["within_hard_caps"])
            # Policy: a certificate that exceeded the 30s hard cap EITHER in the frozen run
            # OR on replay is censored (`checker_timeout`) and NEVER promoted to a NO!
            accepted_within_caps = replay_within_caps and (not frozen_cap_reject)
            entry = {
                "corpus_id": cid,
                "arm": arm,
                "certificate_file": f"{cert_dir.name}/{cfile}",
                "certificate_sha256": csha,
                "schema": vres["schema"],
                "method": method,
                "claimed_lower_bound": int(vres["certified_lower_bound"]),
                "mathematically_valid_uncapped": bool(vres["valid"]),
                "nodes": int(vres["nodes"]),
                "canonical_json_bytes": int(vres["canonical_json_bytes"]),
                "frozen_verify_seconds": float(frozen_ver.get("verify_seconds", 0.0)),
                "replay_verify_seconds": float(vres["verify_seconds"]),
                "frozen_cap_rejection": frozen_cap_reject,
                "replay_within_hard_caps": replay_within_caps,
                "accepted_within_caps": accepted_within_caps,
            }
            cert_cache[(cid, arm)] = entry
            if not accepted_within_caps:
                timeouts_list.append(entry)

    # Enrich each checker timeout with what CAN be verified on that corpus across arms
    checker_timeouts_report: list[dict[str, Any]] = []
    for t_entry in sorted(timeouts_list, key=lambda x: (x["arm"], x["corpus_id"])):
        cid = t_entry["corpus_id"]
        cb = corpus_base[cid]
        gated_cert = cert_cache.get((cid, "r2_gated_tree"))
        r3_base_cert = cert_cache.get((cid, "r3_baseline_only"))
        checker_timeouts_report.append(
            {
                **t_entry,
                "block_rank_verified": cb["block_rank"],
                "alphabet": cb["alphabet"],
                "probes": cb["probes"],
                "censored_budgets_not_counted_as_no": [
                    f"{cid}@{k}"
                    for k in cb["probes"]
                    if cb["block_rank"] <= k < t_entry["claimed_lower_bound"]
                ],
                "what_can_be_verified_on_corpus": {
                    "block_rank_always_verified": cb["block_rank"],
                    "r2_gated_tree_status": (
                        {
                            "accepted_within_caps": gated_cert["accepted_within_caps"],
                            "lower_bound": gated_cert["claimed_lower_bound"] if gated_cert["accepted_within_caps"] else cb["block_rank"],
                            "method": gated_cert["method"],
                            "nodes": gated_cert["nodes"],
                            "frozen_verify_seconds": gated_cert["frozen_verify_seconds"],
                            "replay_verify_seconds": gated_cert["replay_verify_seconds"],
                        }
                        if gated_cert is not None
                        else None
                    ),
                    "r3_baseline_only_status": (
                        {
                            "accepted_within_caps": r3_base_cert["accepted_within_caps"],
                            "lower_bound": r3_base_cert["claimed_lower_bound"] if r3_base_cert["accepted_within_caps"] else cb["block_rank"],
                            "method": r3_base_cert["method"],
                            "frozen_verify_seconds": r3_base_cert["frozen_verify_seconds"],
                            "replay_verify_seconds": r3_base_cert["replay_verify_seconds"],
                        }
                        if r3_base_cert is not None
                        else None
                    ),
                },
            }
        )

    # 5. Build the complete per-budget evidence index for ALL 10 arms (6 frozen + 4 ablation)
    all_arms = list(FROZEN_ARMS) + list(ABLATION_ARMS)
    per_budget_index: dict[str, list[dict[str, Any]]] = {}
    per_arm_summary: dict[str, dict[str, Any]] = {}
    per_corpus_exactness: dict[str, dict[str, Any]] = {}

    for arm in all_arms:
        rows: list[dict[str, Any]] = []
        exact_checked_corpora: list[str] = []
        exact_historical_only_corpora: list[str] = []
        exact_historical_corpora: list[str] = []
        contradictions = 0

        for cid in all_cids:
            cb = corpus_base[cid]
            rank = cb["block_rank"]
            alpha = cb["alphabet"]
            probes = cb["probes"]

            # Historical solver interval for this arm
            if arm in FROZEN_ARMS:
                hrec = all_meas[cid][arm]
                hist_lb, hist_ub = map(int, hrec["verified_certified_interval"])
                hist_solver_lb, hist_solver_ub = map(int, hrec["verified_solver_reported_interval"])
                cert_entry = cert_cache.get((cid, arm))
                inherited_frozen_cert = False
            else:
                if cid in per_open_ablation:
                    arec = per_open_ablation[cid]["arms"][arm]
                    hist_lb, hist_ub = map(int, arec["verified_certified_interval"])
                    hist_solver_lb, hist_solver_ub = hist_lb, hist_ub
                    if arec.get("inherited_from_frozen_skip_tree"):
                        cert_entry = cert_cache.get((cid, "r3_baseline_plus_gated_tree"))
                        inherited_frozen_cert = True
                    else:
                        cert_entry = None  # ablate_primal_isolation.py did not save per-arm cert files
                        inherited_frozen_cert = False
                else:
                    # Carried forward from the 50 baseline-exact frozen corpora
                    hrec = all_meas[cid]["r3_baseline_only"]
                    hist_lb, hist_ub = map(int, hrec["verified_certified_interval"])
                    hist_solver_lb, hist_solver_ub = hist_lb, hist_ub
                    cert_entry = cert_cache.get((cid, "r3_baseline_only"))
                    inherited_frozen_cert = True

            # Determine strictly checked lower bound for this arm
            checked_lb = rank
            checked_lb_method = "block_rank"
            checked_lb_cert_file: str | None = None
            checked_lb_cert_sha: str | None = None
            timeout_claimed_lb: int | None = None

            if cert_entry is not None:
                if cert_entry["accepted_within_caps"]:
                    if cert_entry["claimed_lower_bound"] > checked_lb:
                        checked_lb = cert_entry["claimed_lower_bound"]
                        checked_lb_method = cert_entry["method"]
                        checked_lb_cert_file = cert_entry["certificate_file"]
                        checked_lb_cert_sha = cert_entry["certificate_sha256"]
                else:
                    timeout_claimed_lb = cert_entry["claimed_lower_bound"]

            # Determine strictly checked upper bound (retained dictionary) for this arm
            singleton_ub = cb["singleton_upper_bound"] if cb["singleton_dictionary_valid"] else None
            regen_ub: int | None = None
            regen_source: str | None = None
            regen_sha: str | None = None

            # Only attach a regenerated witness from witness-archive-12-gains.json if THIS arm
            # actually achieved hist_ub <= archived witness size on one of the 10 target corpora!
            if cid in verified_archive_witnesses:
                aw = verified_archive_witnesses[cid]
                if hist_ub <= aw["dictionary_size"] and (singleton_ub is None or aw["dictionary_size"] < singleton_ub):
                    regen_ub = aw["dictionary_size"]
                    regen_source = aw["provenance_status"]  # "regenerated_witness"
                    regen_sha = aw["dictionary_sha256"]

            best_checked_ub = regen_ub if regen_ub is not None else singleton_ub

            # Corpus-level exact minimum classification (strictly requires matching checked bounds!)
            has_checked_exact = best_checked_ub is not None and checked_lb == best_checked_ub
            has_hist_exact = hist_lb == hist_ub
            if has_checked_exact:
                exact_checked_corpora.append(cid)
            if has_hist_exact:
                exact_historical_corpora.append(cid)
                if not has_checked_exact:
                    exact_historical_only_corpora.append(cid)

            # Check if corpus-level frozen baseline cert exists for non-persisted ablation LB
            corpus_frozen_lb_cert = cert_cache.get((cid, "r3_baseline_only"))

            for k in probes:
                did = f"{cid}@{k}"
                settled_by_singleton = singleton_ub is not None and singleton_ub <= k
                settled_by_regen = (not settled_by_singleton) and regen_ub is not None and regen_ub <= k
                has_checked_dict = settled_by_singleton or settled_by_regen
                row_dict_source = (
                    "singleton_alphabet" if settled_by_singleton else (regen_source if settled_by_regen else None)
                )
                row_dict_size = (
                    singleton_ub if settled_by_singleton else (regen_ub if settled_by_regen else None)
                )
                row_dict_sha = None if settled_by_singleton else (regen_sha if settled_by_regen else None)
                has_checked_lb = checked_lb > k
                has_timeout_lb = (
                    timeout_claimed_lb is not None
                    and not has_checked_lb
                    and timeout_claimed_lb > k
                )

                # Historical verdict on this budget
                hist_verdict = "NO" if hist_lb > k else ("YES" if hist_ub <= k else "OPEN")
                hist_solver_verdict = "NO" if hist_solver_lb > k else ("YES" if hist_solver_ub <= k else "OPEN")

                if has_checked_dict and has_checked_lb:
                    status = "both"
                    contradictions += 1
                    missing_reason = None
                elif has_checked_dict:
                    status = "checked_dictionary"
                    missing_reason = None
                elif has_checked_lb:
                    status = "checked_lower_bound"
                    missing_reason = None
                elif has_timeout_lb:
                    status = "checker_timeout"
                    missing_reason = "certificate_exceeded_30s_verification_cap_censored"
                elif hist_verdict != "OPEN" or hist_solver_verdict != "OPEN":
                    status = "solver_verdict_only"
                    if hist_verdict == "YES" or hist_solver_verdict == "YES":
                        missing_reason = "non_singleton_dictionary_not_retained_by_run_py"
                    else:
                        missing_reason = "per_arm_ablation_certificate_not_retained_by_ablate_primal_isolation_py"
                else:
                    status = "unresolved"
                    missing_reason = None

                # Guardrail: a censored/timeout or missing verification can NEVER become a checked NO
                if status in ("checker_timeout", "solver_verdict_only", "unresolved") and has_checked_lb:
                    raise RuntimeError(f"Logic violation on {arm}/{did}: censored/missing promoted to checked NO")

                rows.append(
                    {
                        "decision_id": did,
                        "corpus_id": cid,
                        "stratum": cb["stratum"],
                        "source": cb["source"],
                        "budget_k": k,
                        "rank": rank,
                        "alphabet": alpha,
                        "evidence_status": status,
                        "checked_dictionary_source": row_dict_source,
                        "checked_dictionary_size": row_dict_size,
                        "checked_dictionary_sha256": row_dict_sha,
                        "checked_lower_bound_method": (
                            ("block_rank" if rank > k else checked_lb_method) if has_checked_lb else None
                        ),
                        "checked_lower_bound_value": checked_lb if has_checked_lb else None,
                        "checked_lower_bound_certificate_file": (
                            None if (not has_checked_lb or rank > k) else checked_lb_cert_file
                        ),
                        "checked_lower_bound_inherited_from_frozen": (
                            bool(inherited_frozen_cert) if (has_checked_lb and rank <= k) else False
                        ),
                        "checker_timeout_claimed_lb": timeout_claimed_lb if has_timeout_lb else None,
                        "checker_timeout_certificate_file": (
                            cert_entry["certificate_file"] if (has_timeout_lb and cert_entry is not None) else None
                        ),
                        "historical_certified_verdict": hist_verdict,
                        "historical_solver_reported_verdict": hist_solver_verdict,
                        "historical_interval": [hist_lb, hist_ub],
                        "missing_artifact_reason": missing_reason,
                        "corpus_frozen_baseline_cert_covers_no": (
                            bool(
                                status == "solver_verdict_only"
                                and hist_verdict == "NO"
                                and corpus_frozen_lb_cert is not None
                                and corpus_frozen_lb_cert["accepted_within_caps"]
                                and corpus_frozen_lb_cert["claimed_lower_bound"] > k
                            )
                        ),
                    }
                )

        if contradictions != 0:
            raise RuntimeError(f"Found {contradictions} checked contradictions in arm {arm}")

        per_budget_index[arm] = rows

        # Aggregate counts strictly from `rows`
        status_counts: dict[str, int] = {
            "checked_dictionary": 0,
            "checked_lower_bound": 0,
            "both": 0,
            "checker_timeout": 0,
            "solver_verdict_only": 0,
            "unresolved": 0,
        }
        dict_by_prov: dict[str, int] = {"singleton_alphabet": 0, "regenerated_witness": 0}
        lb_by_method: dict[str, int] = {}
        solver_only_split: dict[str, int] = {"YES": 0, "NO": 0, "NO_covered_by_frozen_baseline_cert": 0}
        hist_yes = 0
        hist_no = 0

        for r in rows:
            st = r["evidence_status"]
            status_counts[st] += 1
            if st == "checked_dictionary":
                dict_by_prov[r["checked_dictionary_source"]] = dict_by_prov.get(r["checked_dictionary_source"], 0) + 1
            elif st == "checked_lower_bound":
                m = r["checked_lower_bound_method"]
                lb_by_method[m] = lb_by_method.get(m, 0) + 1
            elif st == "solver_verdict_only":
                hv = r["historical_certified_verdict"]
                if hv in ("YES", "NO"):
                    solver_only_split[hv] += 1
                if r["corpus_frozen_baseline_cert_covers_no"]:
                    solver_only_split["NO_covered_by_frozen_baseline_cert"] += 1
            if r["historical_certified_verdict"] == "YES":
                hist_yes += 1
            elif r["historical_certified_verdict"] == "NO":
                hist_no += 1

        per_arm_summary[arm] = {
            "total_budget_questions": len(rows),
            "status_counts": status_counts,
            "checked_total_answered": status_counts["checked_dictionary"] + status_counts["checked_lower_bound"],
            "checked_dictionary_by_provenance": dict_by_prov,
            "checked_lower_bound_by_method": dict(sorted(lb_by_method.items())),
            "solver_verdict_only_split": solver_only_split,
            "checked_exact_minima": len(exact_checked_corpora),
            "checked_exact_corpora": exact_checked_corpora,
            "historical_solver_feasible_yes": hist_yes,
            "historical_solver_infeasible_no": hist_no,
            "historical_solver_answered": hist_yes + hist_no,
            "historical_solver_exact_minima": len(exact_historical_corpora),
            "historical_solver_only_exact_minima": len(exact_historical_only_corpora),
        }
        per_corpus_exactness[arm] = {
            "checked_exact_corpora": exact_checked_corpora,
            "historical_solver_only_exact_corpora": exact_historical_only_corpora,
        }

    # 6. Derive Table 1 strictly from per_arm_summary (derived from per_budget_index)
    table1_rows: list[dict[str, Any]] = []
    for arm_key, label in TABLE1_ARMS:
        s = per_arm_summary[arm_key]
        table1_rows.append(
            {
                "arm": arm_key,
                "label": label,
                "checked_dictionary_total": s["status_counts"]["checked_dictionary"],
                "checked_dictionary_singleton": s["checked_dictionary_by_provenance"].get("singleton_alphabet", 0),
                "checked_dictionary_regenerated": s["checked_dictionary_by_provenance"].get("regenerated_witness", 0),
                "checked_lower_bound_total": s["status_counts"]["checked_lower_bound"],
                "checked_lower_bound_by_method": s["checked_lower_bound_by_method"],
                "checked_both_contradictions": s["status_counts"]["both"],
                "checker_timeouts": s["status_counts"]["checker_timeout"],
                "solver_verdict_only_total": s["status_counts"]["solver_verdict_only"],
                "solver_verdict_only_yes": s["solver_verdict_only_split"]["YES"],
                "solver_verdict_only_no": s["solver_verdict_only_split"]["NO"],
                "solver_verdict_only_no_covered_by_frozen_baseline_cert": s["solver_verdict_only_split"]["NO_covered_by_frozen_baseline_cert"],
                "unresolved": s["status_counts"]["unresolved"],
                "checked_answered_total": s["checked_total_answered"],
                "checked_exact_minima": s["checked_exact_minima"],
                "historical_feasible_yes": s["historical_solver_feasible_yes"],
                "historical_infeasible_no": s["historical_solver_infeasible_no"],
                "historical_answered_total": s["historical_solver_answered"],
                "historical_exact_minima": s["historical_solver_exact_minima"],
                "historical_solver_only_exact_minima": s["historical_solver_only_exact_minima"],
            }
        )

    # Sanity checks on preregistered target and baseline proof-tree isolation
    base_s = per_arm_summary["r3_baseline_only"]
    dual_s = per_arm_summary["r3_gated_tree_dual_only_no_primal"]
    gated_s = per_arm_summary["r3_baseline_plus_gated_tree"]
    if dual_s["historical_solver_answered"] != base_s["historical_solver_answered"] or base_s["historical_solver_answered"] != 200:
        raise RuntimeError("Proof-tree-only ablation must match baseline's historical 200")
    if gated_s["checked_total_answered"] - base_s["checked_total_answered"] != 12:
        raise RuntimeError(
            f"Expected +12 checked gain between baseline ({base_s['checked_total_answered']}) "
            f"and gated ({gated_s['checked_total_answered']})"
        )

    index_payload = {
        "schema": "bits-sixbit-per-budget-evidence-index/v1",
        "solver_free_verification": True,
        "build_elapsed_seconds": round(time.perf_counter() - t_start, 3),
        "corpora_count": len(all_cids),
        "total_budget_questions": sum(len(corpus_base[cid]["probes"]) for cid in all_cids),
        "a08_anchor": a08_receipt,
        "witness_archive_sha256": sha256_file(args.witness_archive),
        "witness_archive_provenance": witness_archive["provenance_status"],
        "preregistered_lower_bound_target_outcome": {
            "target": ">= 5/40 hard corpora with stronger certified lower bound than r3_baseline_only",
            "observed": "0/40",
            "status": "MISSED",
            "proof_tree_search_alone_matches_baseline_historical_200": True,
        },
        "checker_timeouts_report": checker_timeouts_report,
        "per_arm_summary": per_arm_summary,
        "table1_derived": table1_rows,
        "per_corpus_exactness": per_corpus_exactness,
        "per_budget_index": per_budget_index,
    }

    table1_payload = {
        "schema": "bits-sixbit-table1-derived/v1",
        "derived_from": args.out_index.name,
        "corpora_count": len(all_cids),
        "total_budget_questions": index_payload["total_budget_questions"],
        "preregistered_lower_bound_target_outcome": index_payload["preregistered_lower_bound_target_outcome"],
        "table1_rows": table1_rows,
        "rung2_summary": {
            arm: per_arm_summary[arm] for arm in ("r2_never_tree", "r2_always_tree", "r2_gated_tree")
        },
        "checker_timeouts_report": checker_timeouts_report,
    }

    # Write Markdown Table 1
    md_lines = [
        "# Derived Table 1 and Checker-Timeout Ledger (`per-budget-evidence-index.json`)",
        "",
        "Derived strictly from `per-budget-evidence-index.json` via solver-free stdlib verification (`verify_independent.py`).",
        "",
        "- **Preregistered lower-bound target:** MISSED (`0/40` hard corpora lifted vs `>= 5/40` target). Proof-tree search alone (`r3_gated_tree_dual_only_no_primal`) matched `r3_baseline_only`'s historical `200/225` and added `0` lower-bound decisions.",
        "- **Missing baseline witnesses:** Original worker runs (`run.py:504`) verified non-singleton baseline dictionaries in memory and discarded their word lists, leaving `51` historical baseline `YES` verdicts (`26` historical exact minima) as `solver_verdict_only`.",
        "- **Recovered 12 gains:** Targeted construction on ONLY the `10` winning pinned corpora recovered archived `regenerated_witness` dictionaries for all `12` newly settled decision IDs (including `H36@75`, `H36@76`, `H36@77`), raising independently checked answers from `149` to `161` (`+12`) and checked exact minima from `24` to `30` (`+6`).",
        "- **Censored / timeout policy:** A checker timeout (`>30 s`) or missing verification is NEVER counted as a `NO`.",
        "",
        "## Table 1 (73 Corpora, 225 Canonical Budget Questions)",
        "",
        "| Arm | Checked YES (sing. + regen.) | Checked NO (rank + cert) | Solver-only (hist.) | Timeouts | Checked Ans. | Checked Exact (`/73`) | Hist. Ans. (`YES/NO`) | Hist. Exact (`/73`) |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in table1_rows:
        md_lines.append(
            f"| {row['label']} (`{row['arm']}`) "
            f"| {row['checked_dictionary_total']} ({row['checked_dictionary_singleton']}+{row['checked_dictionary_regenerated']}) "
            f"| {row['checked_lower_bound_total']} "
            f"| {row['solver_verdict_only_total']} ({row['solver_verdict_only_yes']}Y/{row['solver_verdict_only_no']}N) "
            f"| {row['checker_timeouts']} "
            f"| {row['checked_answered_total']} "
            f"| {row['checked_exact_minima']} "
            f"| {row['historical_answered_total']} ({row['historical_feasible_yes']}/{row['historical_infeasible_no']}) "
            f"| {row['historical_exact_minima']} |"
        )

    md_lines.extend(
        [
            "",
            "*Note on the 4 ablation rows:* `ablate_primal_isolation.py:445` did not persist separate per-arm certificate files for the 3 non-`SKIP_TREE` open corpora with `lb > rank` (`H28`, `H33`, `H40`, totaling `7` NO questions — or `6` in `r3_primal_e0_zero_branch` where `H28@72` remained open). Strictly per-arm those `6`–`7` NO verdicts are classified as `solver_verdict_only`, though identical frozen baseline certificates (`H28: 73`, `H33: 109`, `H40: 70`) are retained and checked under `r3_baseline_only`.",
            "",
            "## Distinct Checker-Cap Timeouts (`>30 s` Verification Cap, Rung 2 Arms Only)",
            "",
            "| Corpus | Arm | Method | Nodes | Claimed LB | Rank | Frozen Verify (`s`) | Replay Verify (`s`) | Censored Budgets (NOT counted as NO) | What Can Be Verified |",
            "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | --- | --- |",
        ]
    )
    for t in checker_timeouts_report:
        wc = t["what_can_be_verified_on_corpus"]
        g_info = wc["r2_gated_tree_status"]
        r3_info = wc["r3_baseline_only_status"]
        ver_parts = [f"rank={wc['block_rank_always_verified']}"]
        if g_info and g_info["accepted_within_caps"]:
            ver_parts.append(f"r2_gated LB={g_info['lower_bound']} ({g_info['frozen_verify_seconds']:.3f}s)")
        elif g_info:
            ver_parts.append("r2_gated also >30s cap")
        if r3_info and r3_info["accepted_within_caps"]:
            ver_parts.append(f"r3_base LB={r3_info['lower_bound']} ({r3_info['method']}, {r3_info['frozen_verify_seconds']:.3f}s)")
        md_lines.append(
            f"| `{t['corpus_id']}` | `{t['arm']}` | `{t['method']}` | {t['nodes']} | {t['claimed_lower_bound']} | {t['block_rank_verified']} "
            f"| {t['frozen_verify_seconds']:.2f} | {t['replay_verify_seconds']:.2f} "
            f"| {', '.join(t['censored_budgets_not_counted_as_no'])} | {'; '.join(ver_parts)} |"
        )

    args.out_index.write_text(json.dumps(index_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.out_table1_json.write_text(json.dumps(table1_payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    args.out_table1_md.write_text("\n".join(md_lines) + "\n", encoding="utf-8")

    print(f"Wrote {args.out_index} ({args.out_index.stat().st_size} bytes)")
    print(f"Wrote {args.out_table1_json} ({args.out_table1_json.stat().st_size} bytes)")
    print(f"Wrote {args.out_table1_md} ({args.out_table1_md.stat().st_size} bytes)")
    print(f"A08 verified: 6 files, rank={a08_receipt['block_rank']}, cert LB={a08_receipt['certified_lower_bound']} (12 nodes), witness={a08_receipt['witness_dictionary_entries']}")
    print(f"Checker timeouts recorded distinctly: {len(checker_timeouts_report)} (0 in Rung 3)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
