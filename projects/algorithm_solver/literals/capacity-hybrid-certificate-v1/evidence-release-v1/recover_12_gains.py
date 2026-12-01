#!/usr/bin/env python3
"""Targeted 10-corpus witness recovery for the 12 newly settled Rung 3 budget decisions.

Never reruns the 73-corpus solver campaign and never modifies any frozen file in
`SHA256SUMS-CODE` or `SHA256SUMS-CORPUS`.

Workflow:
  1. Audit all retained records (`fresh-measurements-{hard,ordinary}.json`,
     `primal-isolation-receipt.json`, `fresh-certificates-{hard,ordinary}/`) to check
     whether original worker dictionary word lists were retained on disk.
  2. Mechanically derive the exact set of newly settled budget decision IDs
     (`{corpus_id}@{budget_k}`) from `fresh-measurements-{hard,ordinary}.json` using
     `score.canonical_budget_probes(rank, alphabet)` and cross-check against
     `primal-isolation-receipt.json`.
  3. Target ONLY those 10 pinned corpora with branch-free subspace primal construction
     (matching `ablate_primal_isolation.py`: `E(0)` zero-branch, `q==1` unit propagation,
     and `beam=1` greedy dive; falling back to `hybrid.solve_hybrid_certificate` on a
     single corpus only if branch-free construction misses the target upper bound).
  4. Independently verify every recovered dictionary with `verify_independent.verify_dictionary_w2`,
     clearly tag every witness as `regenerated_witness`, pin all input hashes and source
     metadata, map every exact decision ID (including `H36@75`, `H36@76`, `H36@77`) to
     its witness, and write `witness-archive-12-gains.json`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
PARENT = HERE.parent
sys.path.insert(0, str(PARENT))

import baseline_common as bc  # noqa: E402
import hybrid  # noqa: E402
import score as sc  # noqa: E402
import subspace_diagnostic as sd  # noqa: E402
import verify_independent as vi  # noqa: E402


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_canonical_json(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def audit_retained_worker_records(parent: Path) -> dict[str, Any]:
    """Check all retained JSON artifacts in `capacity-hybrid-certificate-v1/` for dictionary word lists."""
    checked_files: list[str] = []
    dictionary_entries_found: list[str] = []

    for rel in (
        "fresh-measurements-hard.json",
        "fresh-measurements-ordinary.json",
        "primal-isolation-receipt.json",
        "fresh-scorecard-hard.json",
        "fresh-scorecard-ordinary.json",
        "fresh-scorecard-combined.json",
    ):
        p = parent / rel
        if p.is_file():
            checked_files.append(rel)
            obj = json.loads(p.read_text(encoding="utf-8"))
            if _contains_dictionary_list(obj):
                dictionary_entries_found.append(rel)

    cert_counts: dict[str, int] = {}
    for cert_sub in ("fresh-certificates-hard", "fresh-certificates-ordinary"):
        cdir = parent / cert_sub
        count = 0
        if cdir.is_dir():
            for cf in sorted(cdir.glob("*.json")):
                count += 1
                obj = json.loads(cf.read_text(encoding="utf-8"))
                if _contains_dictionary_list(obj):
                    dictionary_entries_found.append(f"{cert_sub}/{cf.name}")
        cert_counts[cert_sub] = count

    return {
        "checked_measurement_and_receipt_files": checked_files,
        "checked_certificate_file_counts": cert_counts,
        "original_worker_dictionaries_found": len(dictionary_entries_found),
        "files_containing_dictionary_lists": dictionary_entries_found,
        "audit_conclusion": (
            "Original worker dictionary word lists were NOT retained on disk. "
            "Both run.py (line 504) and ablate_primal_isolation.py (line 446) executed "
            "`dictionary = rec.pop('dictionary', None)`, verified legality and spelling in memory "
            "via verify_independent.verify_dictionary_w2, logged verified_upper_bound, and discarded "
            "the word lists. Retained fresh-certificates-* directories contain lower-bound certificates only."
            if not dictionary_entries_found
            else "Original dictionary lists found in retained artifacts."
        ),
    }


def _contains_dictionary_list(obj: Any) -> bool:
    if isinstance(obj, dict):
        if "dictionary" in obj and isinstance(obj["dictionary"], list) and obj["dictionary"]:
            return True
        return any(_contains_dictionary_list(v) for v in obj.values())
    if isinstance(obj, list):
        return any(_contains_dictionary_list(v) for v in obj)
    return False


def derive_gains_from_frozen_measurements(
    all_meas: dict[str, dict[str, Any]],
    ablation_receipt: dict[str, Any],
) -> dict[str, Any]:
    """Mechanically derive every budget question gained by Rung 3 gated hybrid over shared baseline."""
    gains: list[dict[str, Any]] = []
    losses: list[dict[str, Any]] = []
    always_tree_gains: list[str] = []
    beam1_gains: list[str] = []
    per_open_ablation = ablation_receipt.get("per_open_corpus", {})

    for cid in sorted(all_meas.keys()):
        base_rec = all_meas[cid]["r3_baseline_only"]
        gated_rec = all_meas[cid]["r3_baseline_plus_gated_tree"]
        always_rec = all_meas[cid]["r3_baseline_plus_always_tree"]
        rank = int(base_rec["rank"])
        alpha = int(base_rec["alphabet"])
        probes = sc.canonical_budget_probes(rank, alpha)

        b_lb, b_ub = map(int, base_rec["verified_certified_interval"])
        g_lb, g_ub = map(int, gated_rec["verified_certified_interval"])
        a_lb, a_ub = map(int, always_rec["verified_certified_interval"])

        if cid in per_open_ablation:
            beam_iv = per_open_ablation[cid]["arms"]["r3_primal_beam1_dive_no_tree"]["verified_certified_interval"]
            m_lb, m_ub = map(int, beam_iv)
        else:
            m_lb, m_ub = b_lb, b_ub

        for k in probes:
            did = f"{cid}@{k}"
            b_verdict = "NO" if b_lb > k else ("YES" if b_ub <= k else "OPEN")
            g_verdict = "NO" if g_lb > k else ("YES" if g_ub <= k else "OPEN")
            a_verdict = "NO" if a_lb > k else ("YES" if a_ub <= k else "OPEN")
            m_verdict = "NO" if m_lb > k else ("YES" if m_ub <= k else "OPEN")

            if b_verdict == "OPEN" and g_verdict != "OPEN":
                gains.append(
                    {
                        "decision_id": did,
                        "corpus_id": cid,
                        "budget_k": k,
                        "rank": rank,
                        "alphabet": alpha,
                        "probes": probes,
                        "historical_baseline_interval": [b_lb, b_ub],
                        "historical_gated_interval": [g_lb, g_ub],
                        "historical_baseline_verdict": b_verdict,
                        "historical_gated_verdict": g_verdict,
                    }
                )
            elif b_verdict != "OPEN" and g_verdict == "OPEN":
                losses.append({"decision_id": did, "corpus_id": cid, "budget_k": k})

            if b_verdict == "OPEN" and a_verdict != "OPEN":
                always_tree_gains.append(did)
            if b_verdict == "OPEN" and m_verdict != "OPEN":
                beam1_gains.append(did)

    gated_ids = [g["decision_id"] for g in gains]
    corpora = sorted({g["corpus_id"] for g in gains})
    if losses:
        raise RuntimeError(f"Unexpected baseline->gated losses: {losses}")
    if gated_ids != always_tree_gains:
        raise RuntimeError(f"Mismatch between gated ({gated_ids}) and always_tree ({always_tree_gains}) gains")
    if gated_ids != beam1_gains:
        raise RuntimeError(f"Mismatch between gated ({gated_ids}) and beam1 ablation ({beam1_gains}) gains")

    return {
        "reproducibly_derivable_from_original_bounds": True,
        "gain_decision_count": len(gains),
        "gain_corpora_count": len(corpora),
        "gain_corpora": corpora,
        "gain_decision_ids": gated_ids,
        "matches_r3_baseline_plus_always_tree": True,
        "matches_r3_primal_beam1_dive_no_tree": True,
        "gains": gains,
    }


def _construct_branch_free_witness(
    programs: list[str],
    target_ub: int,
    *,
    max_steps: int,
    unit_only: bool,
    primal_budget_s: float,
) -> dict[str, Any]:
    """Run targeted branch-free subspace primal construction (identical core to ablate_primal_isolation.py)."""
    t0 = time.perf_counter()
    pre = bc.preprocess_corpus(programs)
    ctx = sd.build_shared_defect_context(programs)
    if ctx["saturated"] or ctx["fragment_limit_hit"]:
        return {"found": False, "reason": "saturated_or_fragment_limit", "elapsed_seconds": time.perf_counter() - t0}

    d = int(pre["nullity"])
    space: tuple[tuple[int, tuple[int, ...]], ...] = ()
    stuck_mask = sd._space_stuck_mask(ctx, space)
    dive_trace: list[dict[str, Any]] = []

    for step_idx in range(max_steps):
        if stuck_mask == 0:
            break
        bo = sd._best_stuck_occurrence(ctx, space, stuck_mask, max_occurrences_checked=24, max_per_char=3)
        if bo is None or not bo["spaces"]:
            break
        q = len(bo["spaces"])
        if unit_only and q != 1:
            dive_trace.append({"step": step_idx, "q": q, "stopped": "non_unit_q"})
            break
        best_csp = None
        best_cnt = None
        best_mask = 0
        for csp in bo["spaces"]:
            cm = sd._space_stuck_mask(ctx, csp)
            cnt = bin(cm).count("1")
            if best_cnt is None or cnt < best_cnt:
                best_cnt = cnt
                best_csp = csp
                best_mask = cm
        assert best_csp is not None
        space = best_csp
        stuck_mask = best_mask
        dive_trace.append(
            {
                "step": step_idx,
                "q": q,
                "forced_unit": (q == 1),
                "remaining_stuck": int(best_cnt),
            }
        )

    if stuck_mask != 0:
        return {
            "found": False,
            "reason": f"still_stuck_{bin(stuck_mask).count('1')}",
            "dive_trace": dive_trace,
            "elapsed_seconds": round(time.perf_counter() - t0, 4),
        }

    tok_phis = hybrid._precompute_tok_phis(pre, ctx)
    mat = np.array(tok_phis, dtype=np.int64).reshape(len(tok_phis), d)
    p_tids = hybrid._tids_in_space(mat, space, int(ctx["prime"]))

    best_dict: list[str] | None = None
    for budget_try, max_iters in ((min(2.0, primal_budget_s), 500), (primal_budget_s, 1500)):
        lag_p = bc.run_lagrangian_dual(
            pre,
            allowed_tids=p_tids,
            target_refute_t=None,
            time_budget_s=budget_try,
            max_iters=max_iters,
            extract_primal=True,
        )
        cand = lag_p.get("dictionary")
        if cand is not None and bc.dictionary_spells_blocks(pre["blocks"], cand):
            pruned = bc.prune_dictionary(pre["blocks"], cand)
            if best_dict is None or len(pruned) < len(best_dict):
                best_dict = pruned
            if len(best_dict) <= target_ub:
                break

    return {
        "found": best_dict is not None and len(best_dict) <= target_ub,
        "dictionary": best_dict,
        "final_space_dim": len(space),
        "dive_trace": dive_trace,
        "subspace_tids": len(p_tids),
        "elapsed_seconds": round(time.perf_counter() - t0, 4),
    }


def recover_one_corpus(
    cid: str,
    programs: list[str],
    target_ub: int,
    *,
    primal_budget_s: float,
) -> dict[str, Any]:
    """Try E(0) -> q==1 unitprop -> beam=1 dive -> hybrid fallback on ONE target corpus only."""
    attempts = (
        ("e0_zero_branch", 0, True),
        ("unitprop_q1_zero_branch", 3, True),
        ("beam1_dive_no_tree", 3, False),
    )
    for method_name, max_steps, unit_only in attempts:
        res = _construct_branch_free_witness(
            programs,
            target_ub,
            max_steps=max_steps,
            unit_only=unit_only,
            primal_budget_s=primal_budget_s,
        )
        if res.get("found") and res.get("dictionary") is not None:
            dictionary = sorted(res["dictionary"])
            verified_len = vi.verify_dictionary_w2(programs, dictionary)
            if verified_len != len(dictionary) or verified_len > target_ub:
                raise RuntimeError(
                    f"{cid}: verify_dictionary_w2 returned {verified_len}, expected <= {target_ub}"
                )
            return {
                "construction_method": method_name,
                "dictionary": dictionary,
                "dictionary_size": verified_len,
                "final_space_dim": res["final_space_dim"],
                "dive_trace": res["dive_trace"],
                "subspace_tids": res["subspace_tids"],
                "elapsed_seconds": res["elapsed_seconds"],
            }

    # Final fallback on this single corpus only: hybrid subspace search
    t0 = time.perf_counter()
    pre = bc.preprocess_corpus(programs)
    ctx = sd.build_shared_defect_context(programs)
    hres = hybrid.solve_hybrid_certificate(
        programs,
        pre=pre,
        ctx=ctx,
        start_level=0,
        max_level=3,
        time_budget_s=max(15.0, primal_budget_s),
    )
    cand = hres.get("dictionary")
    if cand is None:
        raise RuntimeError(f"{cid}: failed to regenerate witness dictionary <= {target_ub}")
    pruned = sorted(bc.prune_dictionary(pre["blocks"], cand))
    verified_len = vi.verify_dictionary_w2(programs, pruned)
    if verified_len > target_ub:
        raise RuntimeError(f"{cid}: fallback witness has size {verified_len} > target {target_ub}")
    return {
        "construction_method": "hybrid_subspace_fallback",
        "dictionary": pruned,
        "dictionary_size": verified_len,
        "final_space_dim": None,
        "dive_trace": [],
        "subspace_tids": None,
        "elapsed_seconds": round(time.perf_counter() - t0, 4),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=HERE / "witness-archive-12-gains.json",
        help="Output path for the regenerated witness archive JSON",
    )
    parser.add_argument(
        "--primal-budget",
        type=float,
        default=8.0,
        help="Per-corpus primal Lagrangian time budget in seconds (targets 10 corpora only)",
    )
    args = parser.parse_args()

    audit = audit_retained_worker_records(PARENT)

    hard_meas = json.loads((PARENT / "fresh-measurements-hard.json").read_text(encoding="utf-8"))["measurements"]
    ord_meas = json.loads((PARENT / "fresh-measurements-ordinary.json").read_text(encoding="utf-8"))["measurements"]
    ablation = json.loads((PARENT / "primal-isolation-receipt.json").read_text(encoding="utf-8"))
    hard_inst = json.loads((PARENT / "instances-hard.json").read_text(encoding="utf-8"))["corpora"]
    ord_inst = json.loads((PARENT / "instances-ordinary.json").read_text(encoding="utf-8"))["corpora"]
    source_pins = json.loads((PARENT / "source-pins.json").read_text(encoding="utf-8"))["sources"]

    all_meas = {**hard_meas, **ord_meas}
    all_inst = {**hard_inst, **ord_inst}

    derivation = derive_gains_from_frozen_measurements(all_meas, ablation)
    if derivation["gain_decision_count"] != 12 or derivation["gain_corpora_count"] != 10:
        raise RuntimeError(
            f"Expected 12 gains across 10 corpora, got {derivation['gain_decision_count']} "
            f"across {derivation['gain_corpora_count']}"
        )

    gains_by_corpus: dict[str, list[dict[str, Any]]] = {}
    for g in derivation["gains"]:
        gains_by_corpus.setdefault(g["corpus_id"], []).append(g)

    witnesses: dict[str, Any] = {}
    decision_map: dict[str, Any] = {}

    for cid in derivation["gain_corpora"]:
        inst = all_inst[cid]
        programs = inst["programs"]
        base_rec = all_meas[cid]["r3_baseline_only"]
        gated_rec = all_meas[cid]["r3_baseline_plus_gated_tree"]
        rank = int(base_rec["rank"])
        alpha = int(base_rec["alphabet"])
        probes = sc.canonical_budget_probes(rank, alpha)
        target_ub = int(gated_rec["verified_certified_interval"][1])

        print(f"[RECOVER] {cid}: rank={rank}, alphabet={alpha}, target_ub={target_ub} ...", flush=True)
        rec = recover_one_corpus(cid, programs, target_ub, primal_budget_s=args.primal_budget)
        dict_sha = sha256_canonical_json(rec["dictionary"])
        src_key = inst["source"]
        src_meta = source_pins.get(src_key, {})
        c_decisions = [g["decision_id"] for g in gains_by_corpus[cid]]

        witnesses[cid] = {
            "corpus_id": cid,
            "stratum": "hard" if cid in hard_inst else "ordinary",
            "provenance_status": "regenerated_witness",
            "provenance_note": (
                "Original worker dictionary was verified in memory and discarded by run.py:504 / "
                "ablate_primal_isolation.py:446; this witness was regenerated strictly on this "
                "pinned corpus via targeted subspace primal construction and independently verified "
                "by verify_independent.verify_dictionary_w2."
            ),
            "construction_method": rec["construction_method"],
            "final_space_dim": rec["final_space_dim"],
            "dive_trace": rec["dive_trace"],
            "subspace_tids": rec["subspace_tids"],
            "regeneration_seconds": rec["elapsed_seconds"],
            "rank": rank,
            "alphabet": alpha,
            "probes": probes,
            "historical_baseline_interval": list(base_rec["verified_certified_interval"]),
            "historical_gated_interval": list(gated_rec["verified_certified_interval"]),
            "target_upper_bound": target_ub,
            "matches_exact_block_rank": rec["dictionary_size"] == rank,
            "dictionary_size": rec["dictionary_size"],
            "dictionary_sha256": dict_sha,
            "dictionary": rec["dictionary"],
            "decision_ids_settled": c_decisions,
            "source_pin": {
                "source": src_key,
                "pin": inst.get("pin", src_meta.get("pin")),
                "licence": inst.get("licence", src_meta.get("confirmed_licence")),
                "directory": inst.get("directory"),
                "archive_filename": src_meta.get("archive_filename"),
                "archive_sha256": src_meta.get("archive_sha256"),
                "confirmed_version": src_meta.get("confirmed_version"),
                "files": inst.get("files", []),
                "program_count": len(programs),
                "programs_sha256": [hashlib.sha256(p.encode("utf-8")).hexdigest() for p in programs],
            },
        }

        for g in gains_by_corpus[cid]:
            did = g["decision_id"]
            k = int(g["budget_k"])
            if rec["dictionary_size"] > k:
                raise RuntimeError(f"{did}: witness size {rec['dictionary_size']} > budget {k}")
            decision_map[did] = {
                "decision_id": did,
                "corpus_id": cid,
                "budget_k": k,
                "verdict": "YES",
                "provenance_status": "regenerated_witness",
                "witness_corpus_id": cid,
                "witness_dictionary_size": rec["dictionary_size"],
                "witness_dictionary_sha256": dict_sha,
                "construction_method": rec["construction_method"],
                "historical_baseline_verdict": g["historical_baseline_verdict"],
                "historical_gated_verdict": g["historical_gated_verdict"],
                "rank": rank,
                "alphabet": alpha,
                "matches_exact_block_rank": rec["dictionary_size"] == rank,
            }
        print(
            f"[OK] {cid}: |D|={rec['dictionary_size']} ({rec['construction_method']}, "
            f"{rec['elapsed_seconds']:.2f}s) -> settles {c_decisions}",
            flush=True,
        )

    archive = {
        "schema": "bits-sixbit-witness-archive/v1",
        "provenance_status": "regenerated_witness",
        "targeted_corpora_only": True,
        "targeted_corpora_count": len(witnesses),
        "settled_decision_ids_count": len(decision_map),
        "audit_of_retained_records": audit,
        "derivation_from_original_bounds": {
            k: v for k, v in derivation.items() if k != "gains"
        },
        "input_pins": {
            "SHA256SUMS-CODE": sha256_file(PARENT / "SHA256SUMS-CODE"),
            "SHA256SUMS-CORPUS": sha256_file(PARENT / "SHA256SUMS-CORPUS"),
            "instances-hard.json": sha256_file(PARENT / "instances-hard.json"),
            "instances-ordinary.json": sha256_file(PARENT / "instances-ordinary.json"),
            "source-pins.json": sha256_file(PARENT / "source-pins.json"),
            "fresh-measurements-hard.json": sha256_file(PARENT / "fresh-measurements-hard.json"),
            "fresh-measurements-ordinary.json": sha256_file(PARENT / "fresh-measurements-ordinary.json"),
            "primal-isolation-receipt.json": sha256_file(PARENT / "primal-isolation-receipt.json"),
            "verify_independent.py": sha256_file(PARENT / "verify_independent.py"),
        },
        "decision_map": decision_map,
        "witnesses": witnesses,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(archive, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Wrote {args.output} ({args.output.stat().st_size} bytes, sha256={sha256_file(args.output)})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
