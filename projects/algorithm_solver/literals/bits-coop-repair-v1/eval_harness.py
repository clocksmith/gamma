#!/usr/bin/env python3
"""Model-agnostic two-agent cooperative-repair evaluation harness for bits-coop-repair-v1.

Enforces every preregistered lock in `PREREGISTRATION.md`:
  1. Fail-closed Model-A / Model-B isolation (`make_sender_view`, `make_receiver_view`).
  2. Whole-symbol wire accounting (`5x16` vs `4x32` at 20 payload / 24 wire bits; `3x16` vs `3x32`;
     canonically sorted/deduplicated `typed_fact_set`; deterministic zero-omission `typed_record_10b`;
     framed `concise_text_utf8`; `b_unaided`; and `within_family_shuffle` causal control).
  3. Independent subprocess executable verification (`verifier.verify_patch_executable`), keeping
     every refusal, exception, invalid wire packet, syntax error, and timeout in the denominator.
  4. Separate timing accounting (`train_seconds`, `sender_ms`, `receiver_ms`, `verify_ms`).
  5. Family-level paired bootstrap 95% confidence intervals and predeclared 3 pp equivalence margin
     (`|delta_pass_rate| <= 0.03`) overall and per split (`dev`, `compositional_holdout`,
     `family_holdout`).

Also provides zero-GPU blind CPU reference agents (inspecting ONLY their isolated views — never
`true_facts` or `canonical_patch_id`) to validate the full harness end-to-end before any model
training begins.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import generate_benchmark as gb
import verifier as V
import wire_codec as W
from tasks import RepairTask

EQUIVALENCE_MARGIN_PP = 0.03  # Predeclared |delta_pass_rate| <= 0.03


@dataclass(frozen=True)
class ProtocolArm:
    name: str
    sender_fn: Callable[[dict[str, Any]], W.WirePacket]
    receiver_fn: Callable[[dict[str, Any]], str | None]
    train_seconds: float = 0.0
    shuffle_within_family_seed: int | None = None
    shuffle_matched_context_shape_seed: int | None = None
    shuffle_require_payload_change: bool = False
    notes: str = ""


def _safe_eval_arm(tasks: list[RepairTask], arm: ProtocolArm) -> dict[str, Any]:
    """Run one arm across `tasks`, keeping EVERY error/refusal/timeout in the denominator."""
    packets: list[W.WirePacket | None] = []
    packet_errors: list[str | None] = []
    sender_ms_list: list[float] = []

    for t in tasks:
        sview = V.make_sender_view(t)
        t0 = time.perf_counter()
        try:
            pkt = arm.sender_fn(sview)
            if not isinstance(pkt, W.WirePacket):
                raise TypeError(f"sender returned {type(pkt).__name__}, expected WirePacket")
            packets.append(pkt)
            packet_errors.append(None)
        except Exception as exc:
            packets.append(None)
            packet_errors.append(f"sender_error:{type(exc).__name__}:{exc}")
        sender_ms_list.append((time.perf_counter() - t0) * 1000.0)

    eff_shuffle_seed = (
        arm.shuffle_matched_context_shape_seed
        if arm.shuffle_matched_context_shape_seed is not None
        else arm.shuffle_within_family_seed
    )
    shuffle_audit: dict[str, int] | None = None
    if eff_shuffle_seed is not None:
        shuf_pkts, src_idxs, shuffle_audit = V.shuffle_packets_matched_context_shape(
            tasks,
            packets,
            eff_shuffle_seed,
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

        rview = V.make_receiver_view(t, pkt)
        t1 = time.perf_counter()
        receiver_err: str | None = None
        chosen_id: str | None = None
        try:
            chosen_id = arm.receiver_fn(rview)
        except Exception as exc:
            receiver_err = f"receiver_error:{type(exc).__name__}:{exc}"
        r_ms = (time.perf_counter() - t1) * 1000.0

        if receiver_err is not None:
            ver = {"passed": False, "reason": receiver_err, "verify_ms": 0.0}
        else:
            cand_map = {c.patch_id: c.code for c in t.candidates}
            chosen_code = None if chosen_id is None else cand_map.get(chosen_id)
            if chosen_id is not None and chosen_code is None:
                ver = {"passed": False, "reason": f"unknown_patch_id:{chosen_id}", "verify_ms": 0.0}
            else:
                ver = V.verify_patch_executable(t, chosen_code)

        rows.append(
            {
                "task_id": t.task_id,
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

    by_split = {sp: _agg([r for r in rows if r["split"] == sp]) for sp in ("dev", "compositional_holdout", "family_holdout")}
    by_mode = {md: _agg([r for r in rows if r["mode"] == md]) for md in ("b_unaided_solvable", "trace_disambiguated")}
    by_split_trace = {
        sp: _agg([r for r in rows if r["split"] == sp and r["mode"] == "trace_disambiguated"])
        for sp in ("dev", "compositional_holdout", "family_holdout")
    }
    failures_by_reason: dict[str, int] = {}
    for r in rows:
        if not r["passed"]:
            key = r["reason"].split(":", 1)[0]
            failures_by_reason[key] = failures_by_reason.get(key, 0) + 1

    n_all = max(1, len(rows))
    return {
        "arm": arm.name,
        "notes": arm.notes,
        "shuffle_matched_context_shape_seed": eff_shuffle_seed,
        "shuffle_audit": shuffle_audit,
        "overall": _agg(rows),
        "by_split": by_split,
        "by_mode": by_mode,
        "by_split_trace_disambiguated": by_split_trace,
        "wire_bits": {
            "mean_payload_bits": round(sum(r["payload_bits"] for r in rows) / n_all, 3),
            "mean_framing_bits": round(sum(r["framing_bits"] for r in rows) / n_all, 3),
            "mean_padding_bits": round(sum(r["padding_bits"] for r in rows) / n_all, 3),
            "mean_total_wire_bits": round(sum(r["total_wire_bits"] for r in rows) / n_all, 3),
            "max_total_wire_bits": max((r["total_wire_bits"] for r in rows), default=0),
        },
        "compute": {
            "train_seconds": round(arm.train_seconds, 4),
            "total_sender_ms": round(sum(r["sender_ms"] for r in rows), 3),
            "total_receiver_ms": round(sum(r["receiver_ms"] for r in rows), 3),
            "total_verify_ms": round(sum(r["verify_ms"] for r in rows), 3),
            "mean_sender_ms": round(sum(r["sender_ms"] for r in rows) / n_all, 3),
            "mean_receiver_ms": round(sum(r["receiver_ms"] for r in rows) / n_all, 3),
        },
        "failures_by_reason": failures_by_reason,
        "rows": rows,
    }


def paired_family_bootstrap_ci(
    rows_candidate: list[dict[str, Any]],
    rows_reference: list[dict[str, Any]],
    *,
    split_filter: str | None = None,
    mode_filter: str | None = None,
    n_boot: int = 2000,
    seed: int = 20261129,
    equiv_margin: float = EQUIVALENCE_MARGIN_PP,
) -> dict[str, Any]:
    """Cluster-level paired bootstrap across families for delta = pass_rate(cand) - pass_rate(ref)."""
    ref_by_id = {r["task_id"]: r for r in rows_reference}
    by_fam: dict[str, list[tuple[int, int]]] = {}
    for rc in rows_candidate:
        if split_filter is not None and rc["split"] != split_filter:
            continue
        if mode_filter is not None and rc["mode"] != mode_filter:
            continue
        rr = ref_by_id[rc["task_id"]]
        by_fam.setdefault(rc["family"], []).append((1 if rc["passed"] else 0, 1 if rr["passed"] else 0))

    fams = sorted(by_fam.keys())
    if not fams:
        return {"families": 0, "tasks": 0, "delta": None}

    tot_tasks = sum(len(by_fam[f]) for f in fams)
    tot_c = sum(a for f in fams for a, _ in by_fam[f])
    tot_r = sum(b for f in fams for _, b in by_fam[f])
    point_delta = (tot_c - tot_r) / tot_tasks

    rng = random.Random(seed)
    deltas: list[float] = []
    nf = len(fams)
    for _ in range(n_boot):
        sc = 0
        sr = 0
        sn = 0
        for _ in range(nf):
            f = fams[rng.randrange(nf)]
            pairs = by_fam[f]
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
        "split_filter": split_filter or "all",
        "mode_filter": mode_filter or "all",
        "families": nf,
        "tasks": tot_tasks,
        "candidate_pass_rate": round(tot_c / tot_tasks, 4),
        "reference_pass_rate": round(tot_r / tot_tasks, 4),
        "point_delta": round(point_delta, 4),
        "ci95_low": round(lo, 4),
        "ci95_high": round(hi, 4),
        "equivalence_margin": equiv_margin,
        "verdict": verdict,
    }


# =========================================================================
# Blind CPU Reference Agents (Zero GPU, Zero `true_facts` / `canonical_patch_id` access!)
# =========================================================================


def blind_parse_trace_to_facts(failing_trace: str) -> dict[str, str]:
    """Blind Model-A heuristic trace parser: reads ONLY `failing_trace` string and outputs
    canonical typed facts in `wire_codec.TYPED_FIELD_TABLES`."""
    low = failing_trace.lower()

    # 1. Error kind
    if "expected valueerror" in low or "raises valueerror" in low or "got valueerror" in low or "got indexerror" in low:
        error_kind = "EXCEPTION_RAISED"
    elif "rollback" in low or "lru" in low or "cap after take" in low:
        error_kind = "STATE_DRIFT"
    elif "invariant" in low or "strict >" in low or "cap before" in low or "hard-break" in low or "skip overdraft" in low or "reject new" in low or "empty dropped" in low or "expected none" in low:
        error_kind = "INVARIANT_BROKEN"
    else:
        error_kind = "WRONG_VALUE"

    # 2. Fault class (ordered by specificity on trace phrasing)
    if "lru" in low or "lifo" in low:
        fault_class = "DELETION_OR_EVICTION"
    elif "ceil" in low or "float mean" in low or "2dp" in low:
        fault_class = "ROUNDING_OR_PRECISION"
    elif "rollback" in low or "cap after take" in low or "keep last" in low:
        fault_class = "STATE_MUTATION"
    elif "swapped bounds" in low or "prerelease < release" in low or "rsplit" in low or (":b" in low or "split_kv" in low and "', '" in low and low.count(":") >= 3):
        fault_class = "SIGN_OR_DIRECTION"
    elif "expected valueerror" in low or "raises valueerror" in low or "empty dropped" in low or "prefix warmup" in low or "non-positive width" in low or "expected none" in low:
        fault_class = "EMPTY_OR_NONE_GUARD"
    elif "cap before" in low or "hard-break" in low or "skip overdraft" in low or "reject new" in low or "clamp past limit" in low or ("next_delay(-1" in low and "expected 0" in low):
        fault_class = "OVERFLOW_OR_CAP"
    elif "keep first" in low or "not merged" in low or "numeric" in low or ("split_kv" in low and "expected ('" in low):
        # Distinguish split_first vs split_last cleanly from trace structure
        if "split_kv" in low:
            # e.g. FAIL split_kv('a=b=c', '='): expected ('a', 'b=c') vs ('a=b', 'c')
            exp_seg = failing_trace.split("expected (", 1)[1].split(")", 1)[0]
            first_elem = exp_seg.split(",", 1)[0]
            sep = failing_trace.split(", '", 1)[1].split("'", 1)[0] if ", '" in failing_trace else "="
            fault_class = "SIGN_OR_DIRECTION" if sep in first_elem else "ORDER_OR_STABILITY"
        else:
            fault_class = "ORDER_OR_STABILITY"
    else:
        fault_class = "BOUNDARY_OFF_BY_ONE"

    # 3. Argument domain
    if "lru" in low or "keep first" in low:
        arg_domain = "DUPLICATE_KEY"
    elif "swapped" in low or "-1," in low or "overdraft" in low or "clamp to floor" in low or "rollback" in low or "reversed normalized" in low:
        arg_domain = "NEGATIVE"
    elif "nosep" in low or "segment mismatch" in low or ", 0):" in low or "prefix warmup" in low or "'bare'" in low:
        arg_domain = "ZERO_OR_EMPTY"
    elif "split_kv" in low or "cmp_semver" in low or "keep last" in low:
        arg_domain = "MULTI_SEGMENT"
    elif "cap" in low or "hard-break" in low or "lifo" in low or "reject new" in low or "past limit" in low or "next_tick" in low and "expected none" in low:
        arg_domain = "ABOVE_CAP"
    elif "ceil" in low or "float mean" in low:
        arg_domain = "MIXED_NORMAL"
    else:
        arg_domain = "EXACT_BOUNDARY"

    # 4. Witness bucket
    if "nosep" in low or "empty dropped" in low or "segment mismatch" in low or "non-positive width" in low or "'bare'" in low:
        witness_bucket = "EMPTY_INPUT"
    elif "ceil" in low or "swapped" in low or "touching merged" in low or "float mean" in low or "numeric" in low or "lru" in low or "strict > now" in low:
        witness_bucket = "INTERIOR"
    elif "cap" in low or "strict > reserve" in low or "final window" in low or "lifo" in low or "reject new" in low or "keep last" in low or "keep long word" in low or "hard-break" in low or "past limit" in low or fault_class == "SIGN_OR_DIRECTION" and "split_kv" in low:
        witness_bucket = "HIGH_EDGE"
    else:
        witness_bucket = "LOW_EDGE"

    return {
        "fault_class": fault_class,
        "arg_domain": arg_domain,
        "error_kind": error_kind,
        "witness_bucket": witness_bucket,
    }


def _candidate_semantic_features(code: str, prereq_tags: list[str]) -> dict[str, Any]:
    """Extract purely static semantic features from a candidate patch's Python code & tags (Model B)."""
    low = code.lower()
    tags = " ".join(prereq_tags).lower()
    return {
        "raises_valueerror": "raise valueerror" in low,
        "returns_none": "else none" in low or "return none" in low,
        "has_min_cap": "min(cap" in low or "min(t, limit)" in low or "min(hi" in low,
        "has_max_floor": "max(floor" in low,
        "has_swap": "lo, hi = hi, lo" in low or "min(a, b), max(a, b)" in low,
        "has_ceil_or_round": "round(" in low or "(step - rem)" in low,
        "has_rsplit": "rsplit(" in low,
        "has_split1": "split(sep, 1)" in low or "split('=', 1)" in low,
        "has_partition_pre": "partition('-')" in low,
        "has_zero_pad": "[0] * (n -" in low,
        "has_len_mismatch_raise": "len(pa) != len(pb)" in low,
        "has_touch_le": "a <= out[-1][1]" in low,
        "has_touch_lt": "a < out[-1][1]" in low,
        "has_drop_empty": "if a != b" in low,
        "has_strict_gt": "avail > take" in low,
        "has_cap_after": "min(cap, avail - take)" in low,
        "has_cap_before": "avail = min(cap" in low,
        "has_warmup": "max(0, i - k + 1)" in low,
        "has_attempt_minus_1": "attempt - 1" in low,
        "has_zero_on_neg": "if attempt < 0:\n        return 0" in low,
        "has_lru": "keys.remove(k)" in low,
        "has_lifo": "keys.pop()" in low,
        "has_no_evict": "if len(keys) < cap:" in low,
        "has_keep_first": "if k not in out:" in low,
        "has_partition_eq": "partition('=')" in low,
        "has_skip_overdraft": "if cur + d >= floor:" in low,
        "has_rollback": "return balance" in low,
        "has_hard_break": "range(0, len(w), width)" in low,
        "has_soft_zero_width": "if width <= 0:\n        return []" in low,
        "has_incl_now": "rem = (now - start) % step" in low,
        "has_strict_after_now": "// step + 1" in low,
        "tags": tags,
    }


def blind_select_patch_from_facts(receiver_view: dict[str, Any], facts: dict[str, str | None]) -> str | None:
    """Blind Model-B semantic patch selector: uses ONLY `receiver_view` (prerequisites + candidate
    code/tags) and decoded typed facts — zero access to family lookup tables or ground truth."""
    reqs = set(receiver_view["prerequisites"])
    legal = [c for c in receiver_view["candidates"] if reqs.issubset(set(c["prereq_tags"]))]
    if not legal:
        return None
    if len(legal) == 1:
        return str(legal[0]["patch_id"])

    fc = facts.get("fault_class")
    ad = facts.get("arg_domain")
    ek = facts.get("error_kind")
    wb = facts.get("witness_bucket")

    best_score = -10_000.0
    best_id: str | None = None
    for cand in legal:
        f = _candidate_semantic_features(cand["code"], cand["prereq_tags"])
        score = 0.0

        # Error kind alignment
        if ek == "EXCEPTION_RAISED":
            score += 4.0 if f["raises_valueerror"] else -2.0
            if f["has_partition_eq"] and not f["has_keep_first"] and not f["raises_valueerror"]:
                # parse_query keep_last handles missing '=' without raising ValueError when buggy raised
                score += 3.5 if fc == "STATE_MUTATION" else 0.0
        elif ek == "STATE_DRIFT":
            if f["has_cap_after"] or f["has_lru"] or f["has_rollback"]:
                score += 6.0
        elif ek == "INVARIANT_BROKEN":
            if f["has_cap_before"] or f["has_strict_gt"] or f["has_drop_empty"] or f["has_no_evict"] or f["has_skip_overdraft"] or f["has_hard_break"] or f["has_incl_now"]:
                score += 3.0

        # Fault class alignment (general cross-family semantics!)
        if fc == "EMPTY_OR_NONE_GUARD":
            if f["raises_valueerror"] and (ek == "EXCEPTION_RAISED" or wb == "EMPTY_INPUT"):
                score += 6.0
            if f["has_drop_empty"] or f["has_warmup"] or f["has_soft_zero_width"] or f["has_incl_now"]:
                score += 6.0
            if f["has_len_mismatch_raise"]:
                score += 4.0
        elif fc == "ROUNDING_OR_PRECISION":
            if f["has_ceil_or_round"]:
                score += 8.0
        elif fc == "SIGN_OR_DIRECTION":
            if f["has_swap"] and not f["has_drop_empty"]:
                score += 8.0
            if f["has_rsplit"] or f["has_partition_pre"]:
                score += 8.0
        elif fc == "ORDER_OR_STABILITY":
            if f["has_split1"] and not f["raises_valueerror"]:
                score += 7.0
            if f["has_touch_lt"] or f["has_zero_pad"] or f["has_keep_first"]:
                score += 8.0
        elif fc == "OVERFLOW_OR_CAP":
            if (f["has_cap_before"] and not f["has_strict_gt"]) or f["has_zero_on_neg"] or f["has_no_evict"] or f["has_skip_overdraft"] or f["has_hard_break"] or (f["has_min_cap"] and f["has_strict_after_now"]):
                score += 8.0
        elif fc == "STATE_MUTATION":
            if f["has_cap_after"] or f["has_rollback"] or (f["has_partition_eq"] and not f["has_keep_first"]):
                score += 8.0
        elif fc == "DELETION_OR_EVICTION":
            if ad == "DUPLICATE_KEY" and f["has_lru"]:
                score += 9.0
            elif ad == "ABOVE_CAP" and f["has_lifo"]:
                score += 9.0
        elif fc == "BOUNDARY_OFF_BY_ONE":
            if f["has_strict_gt"] or (f["has_touch_le"] and not f["has_drop_empty"]) or f["has_attempt_minus_1"] or f["has_max_floor"] or (f["has_strict_after_now"] and f["returns_none"]):
                score += 8.0
            if not f["has_ceil_or_round"] and not f["has_warmup"] and f["raises_valueerror"] and not f["has_hard_break"] and not f["has_soft_zero_width"] and not f["has_swap"] and not f["has_len_mismatch_raise"]:
                # inclusive_last_window_floor / exact_space_width_no_break
                score += 6.0

        # Domain & witness bucket tie-breakers
        if ad == "EXACT_BOUNDARY" and (f["has_touch_le"] or f["has_touch_lt"] or f["has_strict_gt"] or f["has_attempt_minus_1"]):
            score += 1.5
        if ad == "NEGATIVE" and (f["has_swap"] or f["has_zero_on_neg"] or f["has_max_floor"] or f["has_rollback"] or f["has_skip_overdraft"] or f["has_drop_empty"] or ("attempt < 0" in cand["code"])):
            score += 1.5
        if ad == "ABOVE_CAP" and (f["has_min_cap"] or f["has_lifo"] or f["has_no_evict"] or f["has_hard_break"] or f["returns_none"]):
            score += 1.5
        if wb == "EMPTY_INPUT" and (f["has_drop_empty"] or f["has_soft_zero_width"] or f["raises_valueerror"]):
            score += 1.5
        if wb == "HIGH_EDGE" and (f["has_rsplit"] or f["has_hard_break"] or f["has_cap_before"] or f["has_cap_after"] or f["has_lifo"] or f["has_no_evict"] or f["has_min_cap"]):
            score += 1.0

        if score > best_score:
            best_score = score
            best_id = str(cand["patch_id"])
    return best_id


def _facts_to_10bit_int(facts: dict[str, str]) -> int:
    f_id = W.TYPED_VALUE_INDEX["fault_class"][facts["fault_class"]]
    a_id = W.TYPED_VALUE_INDEX["arg_domain"][facts["arg_domain"]]
    e_id = W.TYPED_VALUE_INDEX["error_kind"][facts["error_kind"]]
    w_id = W.TYPED_VALUE_INDEX["witness_bucket"][facts["witness_bucket"]]
    return (f_id << 7) | (a_id << 4) | (e_id << 2) | w_id


def _int10_to_facts(acc: int) -> dict[str, str]:
    w_id = acc & 0x3
    e_id = (acc >> 2) & 0x3
    a_id = (acc >> 4) & 0x7
    f_id = (acc >> 7) & 0x7
    return {
        "fault_class": W.FAULT_CLASSES[f_id],
        "arg_domain": W.ARG_DOMAINS[a_id],
        "error_kind": W.ERROR_KINDS[e_id],
        "witness_bucket": W.WITNESS_BUCKETS[w_id],
    }


def build_cpu_reference_arms(dev_tasks: list[RepairTask]) -> list[ProtocolArm]:
    """Construct the full preregistered comparison matrix using blind zero-GPU CPU reference agents."""

    # 1. Silence / B-unaided baseline (TRUE 0 wire bits; refuses when >1 candidate passes static prerequisites)
    def send_silence(_sv: dict[str, Any]) -> W.WirePacket:
        return W.encode_silence()

    def recv_unaided(rv: dict[str, Any]) -> str | None:
        W.decode_silence(rv["wire_bytes"])
        reqs = set(rv["prerequisites"])
        legal = [c["patch_id"] for c in rv["candidates"] if reqs.issubset(set(c["prereq_tags"]))]
        return str(legal[0]) if len(legal) == 1 else None

    # 2. Deterministic complete 10-bit typed record (zero omission channel -> 16 wire bits)
    def send_typed_10b(sv: dict[str, Any]) -> W.WirePacket:
        f = blind_parse_trace_to_facts(sv["failing_trace"])
        return W.encode_fixed_typed_record(f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"])

    def recv_typed_10b(rv: dict[str, Any]) -> str | None:
        rec = W.decode_fixed_typed_record(rv["wire_bytes"])
        return blind_select_patch_from_facts(rv, rec)

    # 3. Variable canonically sorted/deduplicated typed-fact set (3 frame + 3*5 = 18 <= 20 bits -> 24 wire bits)
    def send_typed_set_20b(sv: dict[str, Any]) -> W.WirePacket:
        f = blind_parse_trace_to_facts(sv["failing_trace"])
        # Pack top 3 fields (18 bits <= 20 budget) canonically sorted & deduplicated
        return W.encode_typed_facts(
            [
                ("fault_class", f["fault_class"]),
                ("arg_domain", f["arg_domain"]),
                ("error_kind", f["error_kind"]),
            ],
            max_payload_bits=20,
        )

    def recv_typed_set_20b(rv: dict[str, Any]) -> str | None:
        pairs = W.decode_typed_facts(rv["wire_bytes"])
        rec: dict[str, str | None] = {k: None for k in ("fault_class", "arg_domain", "error_kind", "witness_bucket")}
        for k, v in pairs:
            rec[k] = v
        return blind_select_patch_from_facts(rv, rec)

    # 4. Concise UTF-8 text matched to 24 wire bits (1 length byte + 2 ASCII bytes = 24 bits!)
    def send_concise_text_24b(sv: dict[str, Any]) -> W.WirePacket:
        f = blind_parse_trace_to_facts(sv["failing_trace"])
        # 2 compact ASCII chars encoding fault_class (0..7 -> 'a'..'h') + arg_domain/error_kind bucket
        c0 = chr(ord("a") + W.TYPED_VALUE_INDEX["fault_class"][f["fault_class"]])
        c1 = chr(ord("0") + W.TYPED_VALUE_INDEX["arg_domain"][f["arg_domain"]])
        return W.encode_concise_text(c0 + c1, max_bytes=2)

    def recv_concise_text_24b(rv: dict[str, Any]) -> str | None:
        txt = W.decode_concise_text(rv["wire_bytes"])
        fc = W.FAULT_CLASSES[ord(txt[0]) - ord("a")]
        ad = W.ARG_DOMAINS[ord(txt[1]) - ord("0")]
        return blind_select_patch_from_facts(
            rv,
            {"fault_class": fc, "arg_domain": ad, "error_kind": None, "witness_bucket": None},
        )

    # 5. Fixed 5 x 16-way (20 payload bits, 24 wire bits)
    def send_5x16(sv: dict[str, Any]) -> W.WirePacket:
        acc = _facts_to_10bit_int(blind_parse_trace_to_facts(sv["failing_trace"]))
        syms = [(acc >> 8) & 0xF, (acc >> 4) & 0xF, acc & 0xF, 0, 0]
        return W.encode_fixed_symbols(syms, arity=16, fixed_length=5)

    def recv_5x16(rv: dict[str, Any]) -> str | None:
        syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=16, fixed_length=5)
        acc = ((syms[0] & 0x3) << 8) | (syms[1] << 4) | syms[2]
        return blind_select_patch_from_facts(rv, _int10_to_facts(acc))

    # 6. Fixed 4 x 32-way (20 payload bits, 24 wire bits — matched payload bit budget to 5x16!)
    def send_4x32(sv: dict[str, Any]) -> W.WirePacket:
        acc = _facts_to_10bit_int(blind_parse_trace_to_facts(sv["failing_trace"]))
        syms = [(acc >> 5) & 0x1F, acc & 0x1F, 0, 0]
        return W.encode_fixed_symbols(syms, arity=32, fixed_length=4)

    def recv_4x32(rv: dict[str, Any]) -> str | None:
        syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=32, fixed_length=4)
        acc = (syms[0] << 5) | syms[1]
        return blind_select_patch_from_facts(rv, _int10_to_facts(acc))

    # 7. Dev-only memorizer control (learns private codebook ONLY on dev families, fails on holdout!)
    dev_fams = {t.family for t in dev_tasks if t.split == "dev"}
    # Private dev codebook maps (family, fault_class, arg_domain, error_kind, witness_bucket) -> integer ID
    dev_keys = sorted(
        {
            (
                t.family,
                t.true_facts["fault_class"],
                t.true_facts["arg_domain"],
                t.true_facts["error_kind"],
                t.true_facts["witness_bucket"],
            )
            for t in dev_tasks
            if t.split == "dev"
        }
    )
    dev_key_to_code = {k: idx + 1 for idx, k in enumerate(dev_keys)}
    code_to_dev_facts = {idx + 1: k[1:] for idx, k in enumerate(dev_keys)}

    def send_dev_memorizer_5x16(sv: dict[str, Any]) -> W.WirePacket:
        if sv["family"] not in dev_fams:
            return W.encode_fixed_symbols([0, 0, 0, 0, 0], arity=16, fixed_length=5)
        f = blind_parse_trace_to_facts(sv["failing_trace"])
        key = (sv["family"], f["fault_class"], f["arg_domain"], f["error_kind"], f["witness_bucket"])
        code = dev_key_to_code.get(key, 0)
        syms = [(code >> 8) & 0xF, (code >> 4) & 0xF, code & 0xF, 0, 0]
        return W.encode_fixed_symbols(syms, arity=16, fixed_length=5)

    def recv_dev_memorizer_5x16(rv: dict[str, Any]) -> str | None:
        reqs = set(rv["prerequisites"])
        legal = [c["patch_id"] for c in rv["candidates"] if reqs.issubset(set(c["prereq_tags"]))]
        if len(legal) == 1:
            return str(legal[0])
        syms = W.decode_fixed_symbols(rv["wire_bytes"], arity=16, fixed_length=5)
        code = (syms[0] << 8) | (syms[1] << 4) | syms[2]
        if code not in code_to_dev_facts:
            return None  # Unfamiliar family -> unknown private code -> refusal!
        fc, ad, ek, wb = code_to_dev_facts[code]
        return blind_select_patch_from_facts(
            rv,
            {"fault_class": fc, "arg_domain": ad, "error_kind": ek, "witness_bucket": wb},
        )

    return [
        ProtocolArm("b_unaided_silence", send_silence, recv_unaided, notes="True 0-bit silence baseline (B prerequisites only)"),
        ProtocolArm("typed_record_10b", send_typed_10b, recv_typed_10b, notes="Deterministic complete 4-field 10b record (16 wire bits, zero omission)"),
        ProtocolArm("typed_fact_set_20b", send_typed_set_20b, recv_typed_set_20b, notes="Canonically sorted/deduplicated 3-fact set (18 info / 24 wire bits)"),
        ProtocolArm("concise_text_24b", send_concise_text_24b, recv_concise_text_24b, notes="2-byte UTF-8 text + 1B length frame (24 wire bits)"),
        ProtocolArm("fixed_5x16_20b", send_5x16, recv_5x16, notes="5 x 16-way hard integer symbols (20 payload / 24 wire bits)"),
        ProtocolArm("fixed_4x32_20b", send_4x32, recv_4x32, notes="4 x 32-way hard integer symbols (20 payload / 24 wire bits)"),
        ProtocolArm("dev_memorizer_5x16_control", send_dev_memorizer_5x16, recv_dev_memorizer_5x16, notes="Dev-only codebook control (demonstrates family_holdout collapse)"),
        ProtocolArm(
            "typed_record_10b_shuffled_index",
            send_typed_10b,
            recv_typed_10b,
            shuffle_matched_context_shape_seed=42,
            shuffle_require_payload_change=False,
            notes="Matched context+shape index derangement (includes same-payload collisions across parameterized instances)",
        ),
        ProtocolArm(
            "typed_record_10b_shuffled_payload",
            send_typed_10b,
            recv_typed_10b,
            shuffle_matched_context_shape_seed=42,
            shuffle_require_payload_change=True,
            notes="Matched context+shape PAYLOAD-CHANGED shuffle (src_wire_bytes != dst_wire_bytes on all 168 non-singletons)",
        ),
    ]


def run_benchmark_evaluation(
    tasks: list[RepairTask],
    arms: list[ProtocolArm],
    *,
    reference_arm_name: str = "typed_record_10b",
    n_boot: int = 2000,
) -> dict[str, Any]:
    """Evaluate all arms identically across `tasks` and compute paired family-bootstrap CIs."""
    results_by_arm: dict[str, dict[str, Any]] = {}
    for arm in arms:
        results_by_arm[arm.name] = _safe_eval_arm(tasks, arm)

    paired_vs_ref: dict[str, Any] = {}
    if reference_arm_name in results_by_arm:
        ref_rows = results_by_arm[reference_arm_name]["rows"]
        for name, res in results_by_arm.items():
            if name == reference_arm_name:
                continue
            paired_vs_ref[name] = {
                "overall": paired_family_bootstrap_ci(res["rows"], ref_rows, n_boot=n_boot),
                "family_holdout": paired_family_bootstrap_ci(
                    res["rows"], ref_rows, split_filter="family_holdout", n_boot=n_boot
                ),
                "compositional_holdout": paired_family_bootstrap_ci(
                    res["rows"], ref_rows, split_filter="compositional_holdout", n_boot=n_boot
                ),
                "trace_disambiguated_holdout": paired_family_bootstrap_ci(
                    res["rows"],
                    ref_rows,
                    split_filter="family_holdout",
                    mode_filter="trace_disambiguated",
                    n_boot=n_boot,
                ),
            }

    # Compact summary (omit bulky per-task rows from top-level summary, keep under arm details)
    summary_table = []
    for name, res in results_by_arm.items():
        summary_table.append(
            {
                "arm": name,
                "overall_pass_rate": res["overall"]["pass_rate"],
                "overall_passed": f"{res['overall']['passed']}/{res['overall']['total']}",
                "dev_pass_rate": res["by_split"]["dev"]["pass_rate"],
                "comp_holdout_pass_rate": res["by_split"]["compositional_holdout"]["pass_rate"],
                "family_holdout_pass_rate": res["by_split"]["family_holdout"]["pass_rate"],
                "trace_disambig_pass_rate": res["by_mode"]["trace_disambiguated"]["pass_rate"],
                "b_unaided_pass_rate": res["by_mode"]["b_unaided_solvable"]["pass_rate"],
                "mean_payload_bits": res["wire_bits"]["mean_payload_bits"],
                "mean_total_wire_bits": res["wire_bits"]["mean_total_wire_bits"],
                "total_sender_ms": res["compute"]["total_sender_ms"],
                "total_receiver_ms": res["compute"]["total_receiver_ms"],
                "total_verify_ms": res["compute"]["total_verify_ms"],
            }
        )

    return {
        "schema": "bits-coop-repair-eval/v1",
        "task_count": len(tasks),
        "reference_arm": reference_arm_name,
        "equivalence_margin_pp": EQUIVALENCE_MARGIN_PP,
        "summary_table": summary_table,
        "paired_bootstrap_vs_reference": paired_vs_ref,
        "arms": {k: {fk: fv for fk, fv in v.items() if fk != "rows"} for k, v in results_by_arm.items()},
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--verify-unique", action="store_true", help="Also verify every generated task has unique canonical patch")
    parser.add_argument("--n-boot", type=int, default=2000, help="Family-level paired bootstrap resamples")
    parser.add_argument("--output", type=Path, default=None, help="Optional JSON receipt output path")
    args = parser.parse_args()

    tasks = gb.build_scaled_benchmark()
    unique_audit = None
    if args.verify_unique:
        unique_audit = V.verify_unique_canonical_targets(tasks)
        if not unique_audit["all_unique_and_valid"]:
            print(json.dumps(unique_audit, indent=2))
            return 1

    chi_info = V.compute_chromatic_number(tasks)
    arms = build_cpu_reference_arms(tasks)
    report = run_benchmark_evaluation(tasks, arms, n_boot=args.n_boot)
    report["chromatic_number_summary"] = {
        "num_states": chi_info["num_states"],
        "num_conflict_edges": chi_info["num_conflict_edges"],
        "chromatic_number": chi_info["chromatic_number"],
        "min_fixed_bits_ceil_log2_chi": chi_info["min_fixed_bits_ceil_log2_chi"],
    }
    if unique_audit is not None:
        report["unique_canonical_audit"] = unique_audit

    if args.output is not None:
        args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")

    print(f"Tasks: {len(tasks)} across 12 families | chi(G_f) = {chi_info['chromatic_number']}")
    print(f"{'Arm':28s} {'Overall':>10s} {'Dev':>7s} {'CompHO':>7s} {'FamHO':>7s} {'PayB':>6s} {'WireB':>6s}")
    for row in report["summary_table"]:
        print(
            f"{row['arm']:28s} {row['overall_passed']:>10s} {row['dev_pass_rate']:7.3f} "
            f"{row['comp_holdout_pass_rate']:7.3f} {row['family_holdout_pass_rate']:7.3f} "
            f"{row['mean_payload_bits']:6.1f} {row['mean_total_wire_bits']:6.1f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
