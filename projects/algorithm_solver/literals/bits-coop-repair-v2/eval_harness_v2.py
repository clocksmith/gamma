#!/usr/bin/env python3
"""Model-agnostic two-agent evaluation harness and receiver-only / schema-ceiling auditor
for bits-coop-repair-v2 (CPU-verified, $0 GPU spend).

Predeclared Single Claim (Claim A):
  More verified repairs at equal transmitted wire bits (<= 24 total wire bits; 20 payload bits
  for 5x16 and 4x32 with actual framing and padding counted) and matched total compute on
  strictly untouched problem families (`family_holdout`, 6 families, 24 balanced 4-way paired
  groups = 96 `trace_disambiguated` tasks).
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import tasks_v2 as T2
import verifier_v2 as V2
import wire_codec as W
from tasks_v2 import RepairTask

EQUIVALENCE_MARGIN_PP = 0.03


@dataclass(frozen=True)
class ProtocolArm:
    name: str
    sender_fn: Callable[[dict[str, Any]], W.WirePacket]
    receiver_fn: Callable[[dict[str, Any]], str | None]
    train_seconds: float = 0.0
    shuffle_seed: int | None = None
    shuffle_require_payload_change: bool = False
    notes: str = ""


def evaluate_arm(tasks: list[RepairTask], arm: ProtocolArm) -> dict[str, Any]:
    """Run one arm across `tasks` with scorer-only `task_id` isolation and full denominator accounting."""
    packets: list[W.WirePacket | None] = []
    packet_errors: list[str | None] = []
    sender_ms_list: list[float] = []

    for t in tasks:
        sview = V2.make_sender_view(t)
        t0 = time.perf_counter()
        try:
            pkt = arm.sender_fn(sview)
            if not isinstance(pkt, W.WirePacket):
                raise TypeError(f"expected WirePacket, got {type(pkt).__name__}")
            packets.append(pkt)
            packet_errors.append(None)
        except Exception as exc:
            packets.append(None)
            packet_errors.append(f"sender_error:{type(exc).__name__}:{exc}")
        sender_ms_list.append((time.perf_counter() - t0) * 1000.0)

    shuffle_audit: dict[str, int] | None = None
    if arm.shuffle_seed is not None:
        shuf_pkts, src_idxs, shuffle_audit = V2.shuffle_packets_matched_pre_message(
            tasks,
            packets,
            arm.shuffle_seed,
            require_payload_change=arm.shuffle_require_payload_change,
        )
        packets = shuf_pkts
        packet_errors = [packet_errors[src] for src in src_idxs]

    rows: list[dict[str, Any]] = []
    for t, pkt, perr, s_ms in zip(tasks, packets, packet_errors, sender_ms_list):
        if pkt is None:
            rows.append(
                {
                    "task_id": t.task_id,
                    "group_id": t.group_id,
                    "family": t.family,
                    "split": t.split,
                    "mode": t.mode,
                    "chosen_patch_id": None,
                    "passed": False,
                    "reason": perr or "sender_none",
                    "payload_bits": 0,
                    "framing_bits": 0,
                    "padding_bits": 0,
                    "total_wire_bits": 0,
                    "sender_ms": round(s_ms, 3),
                    "receiver_ms": 0.0,
                    "verify_ms": 0.0,
                }
            )
            continue

        rview = V2.make_receiver_view(t, pkt)
        t1 = time.perf_counter()
        rec_err: str | None = None
        chosen_id: str | None = None
        try:
            chosen_id = arm.receiver_fn(rview)
        except Exception as exc:
            rec_err = f"receiver_error:{type(exc).__name__}:{exc}"
        r_ms = (time.perf_counter() - t1) * 1000.0

        if rec_err is not None:
            ver = {"passed": False, "reason": rec_err, "verify_ms": 0.0}
        else:
            cand_map = {c.patch_id: c.code for c in t.candidates}
            chosen_code = None if chosen_id is None else cand_map.get(chosen_id)
            if chosen_id is not None and chosen_code is None:
                ver = {"passed": False, "reason": f"unknown_patch_id:{chosen_id}", "verify_ms": 0.0}
            else:
                ver = V2.verify_patch_executable(t, chosen_code)

        rows.append(
            {
                "task_id": t.task_id,
                "group_id": t.group_id,
                "family": t.family,
                "split": t.split,
                "mode": t.mode,
                "chosen_patch_id": chosen_id,
                "passed": bool(ver["passed"]),
                "reason": ver["reason"],
                "payload_bits": pkt.payload_bits,
                "framing_bits": pkt.framing_bits,
                "padding_bits": pkt.padding_bits,
                "total_wire_bits": pkt.total_wire_bits,
                "sender_ms": round(s_ms, 3),
                "receiver_ms": round(r_ms, 3),
                "verify_ms": ver["verify_ms"],
            }
        )

    def _agg(sub: list[dict[str, Any]]) -> dict[str, Any]:
        n = len(sub)
        p = sum(1 for r in sub if r["passed"])
        return {"passed": p, "total": n, "pass_rate": round(p / max(1, n), 4)}

    trace_rows = [r for r in rows if r["mode"] == "trace_disambiguated"]
    sanity_rows = [r for r in rows if r["mode"] == "b_unaided_sanity"]
    n_t = max(1, len(trace_rows))

    return {
        "arm": arm.name,
        "notes": arm.notes,
        "shuffle_audit": shuffle_audit,
        "primary_trace_disambiguated": {
            "all": _agg(trace_rows),
            "dev": _agg([r for r in trace_rows if r["split"] == "dev"]),
            "family_holdout": _agg([r for r in trace_rows if r["split"] == "family_holdout"]),
        },
        "singleton_b_unaided_sanity": {
            "all": _agg(sanity_rows),
            "dev": _agg([r for r in sanity_rows if r["split"] == "dev"]),
            "family_holdout": _agg([r for r in sanity_rows if r["split"] == "family_holdout"]),
        },
        "wire_bits_on_primary": {
            "mean_payload_bits": round(sum(r["payload_bits"] for r in trace_rows) / n_t, 3),
            "mean_framing_bits": round(sum(r["framing_bits"] for r in trace_rows) / n_t, 3),
            "mean_padding_bits": round(sum(r["padding_bits"] for r in trace_rows) / n_t, 3),
            "mean_total_wire_bits": round(sum(r["total_wire_bits"] for r in trace_rows) / n_t, 3),
            "max_total_wire_bits": max((r["total_wire_bits"] for r in trace_rows), default=0),
        },
        "compute": {
            "train_seconds": round(arm.train_seconds, 4),
            "total_sender_ms": round(sum(r["sender_ms"] for r in rows), 3),
            "total_receiver_ms": round(sum(r["receiver_ms"] for r in rows), 3),
            "total_verify_ms": round(sum(r["verify_ms"] for r in rows), 3),
        },
        "rows": rows,
    }


def paired_family_bootstrap_ci(
    rows_cand: list[dict[str, Any]],
    rows_ref: list[dict[str, Any]],
    *,
    split_filter: str = "family_holdout",
    mode_filter: str = "trace_disambiguated",
    n_boot: int = 2000,
    seed: int = 20261129,
    equiv_margin: float = EQUIVALENCE_MARGIN_PP,
) -> dict[str, Any]:
    ref_map = {r["task_id"]: r for r in rows_ref}
    by_fam: dict[str, list[tuple[int, int]]] = {}
    for rc in rows_cand:
        if rc["split"] != split_filter or rc["mode"] != mode_filter:
            continue
        rr = ref_map[rc["task_id"]]
        by_fam.setdefault(rc["family"], []).append((1 if rc["passed"] else 0, 1 if rr["passed"] else 0))

    fams = sorted(by_fam.keys())
    tot_n = sum(len(by_fam[f]) for f in fams)
    tot_c = sum(a for f in fams for a, _ in by_fam[f])
    tot_r = sum(b for f in fams for _, b in by_fam[f])
    point_delta = (tot_c - tot_r) / max(1, tot_n)

    rng = random.Random(seed)
    deltas: list[float] = []
    nf = len(fams)
    for _ in range(n_boot):
        sc = sr = sn = 0
        for _ in range(nf):
            pairs = by_fam[fams[rng.randrange(nf)]]
            sn += len(pairs)
            for a, b in pairs:
                sc += a
                sr += b
        deltas.append((sc - sr) / max(1, sn))
    deltas.sort()
    lo = deltas[int(0.025 * n_boot)]
    hi = deltas[min(n_boot - 1, int(0.975 * n_boot))]
    if lo > equiv_margin:
        verdict = "CANDIDATE_BEATS_REFERENCE"
    elif hi < -equiv_margin:
        verdict = "CANDIDATE_WORSE_THAN_REFERENCE"
    elif lo >= -equiv_margin and hi <= equiv_margin:
        verdict = "EQUIVALENT_WITHIN_MARGIN"
    else:
        verdict = "INCONCLUSIVE_CI_STRADDLES_MARGIN"
    return {
        "split": split_filter,
        "mode": mode_filter,
        "families": nf,
        "tasks": tot_n,
        "candidate_pass_rate": round(tot_c / max(1, tot_n), 4),
        "reference_pass_rate": round(tot_r / max(1, tot_n), 4),
        "point_delta": round(point_delta, 4),
        "ci95_low": round(lo, 4),
        "ci95_high": round(hi, 4),
        "verdict": verdict,
    }


def _rview_pre_hash(rview: dict[str, Any]) -> str:
    pre = {
        "family": rview["family"],
        "fn_name": rview["fn_name"],
        "buggy_source": rview["buggy_source"],
        "prerequisites": rview["prerequisites"],
        "candidates": rview["candidates"],
    }
    import hashlib
    return hashlib.sha256(json.dumps(pre, sort_keys=True, ensure_ascii=True).encode("utf-8")).hexdigest()


def build_cpu_ceiling_and_adversary_arms(tasks: list[RepairTask]) -> list[ProtocolArm]:
    """Build (1) four adversarial receiver-only silence baselines, (2) exact Bayes-optimal
    schema-ceiling arms for coarse & extended typed schemas, and (3) 20-bit oracle + shuffle
    controls to verify headroom & zero leakage on CPU before any GPU run."""

    # --- 1. Receiver-only (0-bit silence) baselines & leak adversaries ---
    def send_silence(_sv: dict[str, Any]) -> W.WirePacket:
        return W.encode_silence()

    def recv_silence_refuse(rv: dict[str, Any]) -> str | None:
        W.decode_silence(rv["wire_bytes"])
        return None  # Refuses whenever ambiguous

    def recv_silence_always_p0(rv: dict[str, Any]) -> str | None:
        W.decode_silence(rv["wire_bytes"])
        return "P0"

    def recv_silence_token_overlap_adversary(rv: dict[str, Any]) -> str | None:
        """Reproduces the exact v1 silence attack: tokenize ALL receiver-visible metadata
        (family, fn_name, prerequisites, buggy_source) and pick candidate with highest overlap."""
        W.decode_silence(rv["wire_bytes"])
        meta_text = " ".join([rv["family"], rv["fn_name"], rv["buggy_source"], *rv["prerequisites"]]).lower()
        meta_toks = set(re.findall(r"[a-z0-9_]+", meta_text))
        best_id, best_sc = "P0", -1
        for c in rv["candidates"]:
            ctoks = set(re.findall(r"[a-z0-9_]+", c["code"].lower()))
            sc = len(meta_toks & ctoks)
            if sc > best_sc:
                best_sc = sc
                best_id = str(c["patch_id"])
        return best_id

    # Bayes-optimal receiver-only adversary (sees ONLY pre-message receiver hash, picks most common patch!)
    pre_hash_best: dict[str, str] = {}
    counts_by_pre: dict[str, Counter[str]] = {}
    for t in tasks:
        counts_by_pre.setdefault(V2.canonical_pre_message_receiver_hash(t), Counter())[t.canonical_patch_id] += 1
    for h, cnt in counts_by_pre.items():
        pre_hash_best[h] = sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    def recv_silence_bayes_optimal(rv: dict[str, Any]) -> str | None:
        W.decode_silence(rv["wire_bytes"])
        return pre_hash_best[_rview_pre_hash(rv)]

    # --- 2. Exact Bayes-optimal schema-ceiling arms (upper bound on ANY model using ONLY that schema!) ---
    trace_to_coarse = {(t.family, t.failing_trace): t.coarse_facts for t in tasks}
    trace_to_ext = {(t.family, t.failing_trace): t.extended_facts for t in tasks}

    def _fit_bayes_decoder(pkt_fn: Callable[[RepairTask], bytes]) -> dict[tuple[str, bytes], str]:
        buckets: dict[tuple[str, bytes], Counter[str]] = {}
        for t in tasks:
            key = (V2.canonical_pre_message_receiver_hash(t), pkt_fn(t))
            buckets.setdefault(key, Counter())[t.canonical_patch_id] += 1
        return {k: sorted(cnt.items(), key=lambda kv: (-kv[1], kv[0]))[0][0] for k, cnt in buckets.items()}

    def _pkt_coarse_10b(t: RepairTask) -> bytes:
        f = t.coarse_facts
        return W.encode_fixed_typed_record(f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"]).wire_bytes

    def _pkt_coarse_set(t: RepairTask) -> bytes:
        f = t.coarse_facts
        return W.encode_typed_facts(
            [("fault_class", f["fault_class"]), ("arg_domain", f["arg_domain"]), ("error_kind", f["error_kind"])],
            max_payload_bits=20,
        ).wire_bytes

    def _pkt_ext_16b(t: RepairTask) -> bytes:
        f = t.extended_facts
        return W.encode_extended_typed_record(
            f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"], f["fallback_policy"], f["boundary_mode"]
        ).wire_bytes

    dec_coarse_10b = _fit_bayes_decoder(_pkt_coarse_10b)
    dec_coarse_set = _fit_bayes_decoder(_pkt_coarse_set)
    dec_ext_16b = _fit_bayes_decoder(_pkt_ext_16b)

    def send_coarse_10b(sv: dict[str, Any]) -> W.WirePacket:
        f = trace_to_coarse[(sv["family"], sv["failing_trace"])]
        return W.encode_fixed_typed_record(f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"])

    def recv_coarse_10b(rv: dict[str, Any]) -> str | None:
        W.decode_fixed_typed_record(rv["wire_bytes"])
        return dec_coarse_10b.get((_rview_pre_hash(rv), rv["wire_bytes"]))

    def send_coarse_set(sv: dict[str, Any]) -> W.WirePacket:
        f = trace_to_coarse[(sv["family"], sv["failing_trace"])]
        return W.encode_typed_facts(
            [("fault_class", f["fault_class"]), ("arg_domain", f["arg_domain"]), ("error_kind", f["error_kind"])],
            max_payload_bits=20,
        )

    def recv_coarse_set(rv: dict[str, Any]) -> str | None:
        W.decode_typed_facts(rv["wire_bytes"])
        return dec_coarse_set.get((_rview_pre_hash(rv), rv["wire_bytes"]))

    def send_ext_16b(sv: dict[str, Any]) -> W.WirePacket:
        f = trace_to_ext[(sv["family"], sv["failing_trace"])]
        return W.encode_extended_typed_record(
            f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"], f["fallback_policy"], f["boundary_mode"]
        )

    def recv_ext_16b(rv: dict[str, Any]) -> str | None:
        W.decode_extended_typed_record(rv["wire_bytes"])
        return dec_ext_16b.get((_rview_pre_hash(rv), rv["wire_bytes"]))

    # --- 3. 20-payload-bit oracle channel reference (`5x16` and `4x32` -> proves 100% feasibility!) ---
    # Assign a family-scoped semantic bug code in [0..3] from canonical code hash (NOT slot index P0..P3!)
    code_by_fam_trace: dict[tuple[str, str], int] = {}
    code_id_map: dict[tuple[str, str], int] = {}
    for t in tasks:
        cand_map = {c.patch_id: c.code for c in t.candidates}
        canon_code = cand_map[t.canonical_patch_id]
        ckey = (t.family, canon_code)
        if ckey not in code_id_map:
            code_id_map[ckey] = sum(1 for k in code_id_map if k[0] == t.family)
        code_by_fam_trace[(t.family, t.failing_trace)] = code_id_map[ckey]

    def _resolve_semantic_id(rv: dict[str, Any], sem_id: int) -> str | None:
        for c in rv["candidates"]:
            if code_id_map.get((rv["family"], c["code"])) == sem_id:
                return str(c["patch_id"])
        return None

    def send_5x16_oracle(sv: dict[str, Any]) -> W.WirePacket:
        cid = code_by_fam_trace[(sv["family"], sv["failing_trace"])]
        return W.encode_fixed_symbols([cid, 0, 0, 0, 0], arity=16, fixed_length=5)

    def recv_5x16_oracle(rv: dict[str, Any]) -> str | None:
        syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=16, fixed_length=5)
        return _resolve_semantic_id(rv, syms[0])

    def send_4x32_oracle(sv: dict[str, Any]) -> W.WirePacket:
        cid = code_by_fam_trace[(sv["family"], sv["failing_trace"])]
        return W.encode_fixed_symbols([cid, 0, 0, 0], arity=32, fixed_length=4)

    def recv_4x32_oracle(rv: dict[str, Any]) -> str | None:
        syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=32, fixed_length=4)
        return _resolve_semantic_id(rv, syms[0])

    return [
        ProtocolArm("silence_0b_refuse", send_silence, recv_silence_refuse, notes="0-bit silence (refuse when ambiguous)"),
        ProtocolArm("silence_0b_always_P0", send_silence, recv_silence_always_p0, notes="0-bit silence (always P0 -> exact 25.0% ceiling)"),
        ProtocolArm("silence_0b_token_overlap_adv", send_silence, recv_silence_token_overlap_adversary, notes="0-bit silence v1-leak adversary (token overlap)"),
        ProtocolArm("silence_0b_bayes_optimal_adv", send_silence, recv_silence_bayes_optimal, notes="0-bit silence Bayes-optimal adversary (mathematically <= 25.0%)"),
        ProtocolArm("typed_record_10b_ceiling", send_coarse_10b, recv_coarse_10b, notes="Bayes ceiling for 10b fixed record (16 wire bits)"),
        ProtocolArm("typed_fact_set_20b_ceiling", send_coarse_set, recv_coarse_set, notes="Bayes ceiling for canonical 4-field typed-fact set (24 wire bits)"),
        ProtocolArm("typed_extended_16b_ceiling", send_ext_16b, recv_ext_16b, notes="Bayes ceiling for strongest 6-field domain-general typed record (16 wire bits)"),
        ProtocolArm("fixed_5x16_20b_oracle_ref", send_5x16_oracle, recv_5x16_oracle, notes="20-payload-bit 5x16 feasibility upper bound (24 wire bits)"),
        ProtocolArm("fixed_4x32_20b_oracle_ref", send_4x32_oracle, recv_4x32_oracle, notes="20-payload-bit 4x32 feasibility upper bound (24 wire bits)"),
        ProtocolArm(
            "fixed_5x16_20b_shuffled_payload",
            send_5x16_oracle,
            recv_5x16_oracle,
            shuffle_seed=42,
            shuffle_require_payload_change=True,
            notes="Payload-changed matched pre-message shuffle (proves 0.0% non-singleton pass!)",
        ),
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-unique", action="store_true")
    parser.add_argument("--output", type=Path, default=HERE / "cpu_v2_audit_receipt.json")
    args = parser.parse_args()

    tasks = T2.build_benchmark_v2()
    paired_audit = V2.verify_paired_receiver_identity(tasks)
    if not paired_audit["all_byte_identical_and_balanced"]:
        print(json.dumps(paired_audit, indent=2))
        return 1
    unique_audit = V2.verify_unique_canonical_targets(tasks) if args.verify_unique else None
    if unique_audit is not None and not unique_audit["all_unique_and_valid"]:
        print(json.dumps(unique_audit, indent=2))
        return 1

    ceilings_all = V2.compute_exact_schema_bayes_ceilings(tasks)
    ceilings_ho = V2.compute_exact_schema_bayes_ceilings(tasks, split_filter="family_holdout")
    chi = V2.compute_chromatic_number(tasks)
    arms = build_cpu_ceiling_and_adversary_arms(tasks)

    arm_res = {a.name: evaluate_arm(tasks, a) for a in arms}
    summary = []
    for name, res in arm_res.items():
        p = res["primary_trace_disambiguated"]
        s = res["singleton_b_unaided_sanity"]
        wb = res["wire_bits_on_primary"]
        summary.append(
            {
                "arm": name,
                "primary_all": f"{p['all']['passed']}/{p['all']['total']} ({p['all']['pass_rate']:.3f})",
                "primary_dev": p["dev"]["pass_rate"],
                "primary_holdout": p["family_holdout"]["pass_rate"],
                "singleton_sanity": f"{s['all']['passed']}/{s['all']['total']}",
                "payload_bits": wb["mean_payload_bits"],
                "wire_bits": wb["mean_total_wire_bits"],
            }
        )

    receipt = {
        "schema": "bits-coop-repair-v2-cpu-audit/v1",
        "claim": "Claim A: More verified repairs at equal transmitted wire bits (<= 24 wire bits) and matched compute on untouched families",
        "paired_receiver_identity_audit": paired_audit,
        "unique_canonical_audit": unique_audit,
        "chromatic_number": chi,
        "exact_bayes_ceilings_all": ceilings_all,
        "exact_bayes_ceilings_family_holdout": ceilings_ho,
        "summary_table": summary,
        "arms": {k: {fk: fv for fk, fv in v.items() if fk != "rows"} for k, v in arm_res.items()},
    }
    args.output.write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")

    print(f"v2 Tasks: {len(tasks)} (192 paired trace_disambiguated + 12 singleton sanity) | chi(G_f)={chi['chromatic_number']}")
    print("Exact Bayes Ceilings on Untouched family_holdout (96 trace_disambiguated):")
    for k in ("silence_0b", "typed_record_10b_or_fact_set", "typed_extended_16b", "full_trace_20b_oracle"):
        c = ceilings_ho[k]
        print(f"  {k:32s}: {c['max_correct']:2d}/{c['total']} ({c['bayes_ceiling']:.4f}) | headroom={c['headroom_to_100pct']:.4f}")
    print(f"\n{'Arm':34s} {'Primary(192)':>18s} {'Dev':>7s} {'FamHO':>7s} {'Sing(12)':>9s} {'PayB':>5s} {'WireB':>5s}")
    for row in summary:
        print(
            f"{row['arm']:34s} {row['primary_all']:>18s} {row['primary_dev']:7.3f} "
            f"{row['primary_holdout']:7.3f} {row['singleton_sanity']:>9s} "
            f"{row['payload_bits']:5.1f} {row['wire_bits']:5.1f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
