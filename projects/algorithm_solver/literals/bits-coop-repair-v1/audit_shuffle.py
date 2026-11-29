#!/usr/bin/env python3
"""Per-case causal shuffle audit for bits-coop-repair-v1 (CPU only, zero GPU spend).

Explains why raw context-and-shape-matched shuffling produced 67/180 passes vs 12/180 under
silence, separating:
  1. Singleton strata (`size == 1`, i.e. the 12 `b_unaided_solvable` tasks that cannot shuffle);
  2. Non-singleton shuffled cases where `src_wire_bytes == dst_wire_bytes` / decoded facts DID NOT
     change (a packet moving to a different parameterized case of the same bug does NOT change
     its meaning!);
  3. Non-singleton shuffled cases where decoded facts GENUINELY CHANGED, broken down by whether
     those changed facts still fit the receiving case, whether the receiver still picked the
     receiving case's canonical patch, and whether any non-canonical patch ever passed (must be 0).

Also runs a strict payload-changing matched shuffle (`src_wire_bytes != dst_wire_bytes` inside
identical receiver context AND identical message shape) across all non-silence arms to measure
true content-change collapse cleanly.
"""
from __future__ import annotations

import argparse
import json
import random
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import eval_harness as H
import generate_benchmark as GB
import verifier as V
import wire_codec as W
from tasks import RepairTask


def decode_packet_semantic_meaning(pkt: W.WirePacket) -> Any:
    """Decode the canonical semantic payload carried by `pkt` (used only for audit accounting)."""
    k = pkt.channel_kind
    if k == "silence":
        W.decode_silence(pkt.wire_bytes)
        return None
    if k == "typed_record_deterministic_10b":
        return W.decode_fixed_typed_record(pkt.wire_bytes)
    if k == "typed_fact_set":
        return {fld: val for fld, val in W.decode_typed_facts(pkt.wire_bytes)}
    if k == "concise_text_utf8":
        return W.decode_concise_text(pkt.wire_bytes)
    if k == "fixed_5x16":
        syms = W.decode_fixed_symbols(pkt.wire_bytes, arity=16, fixed_length=5)
        acc = ((syms[0] & 0x3) << 8) | (syms[1] << 4) | syms[2]
        return H._int10_to_facts(acc)
    if k == "fixed_4x32":
        syms = W.decode_fixed_symbols(pkt.wire_bytes, arity=32, fixed_length=4)
        acc = (syms[0] << 5) | syms[1]
        return H._int10_to_facts(acc)
    return pkt.wire_bytes.hex()


def shuffle_packets_payload_changed(
    tasks: list[RepairTask],
    packets: list[W.WirePacket],
    seed: int,
) -> tuple[list[W.WirePacket], list[int], dict[str, int]]:
    """Shuffle strictly inside identical `(receiver_context, message_shape)` strata AND enforce
    `src_wire_bytes != dst_wire_bytes` whenever a stratum has >= 2 distinct payloads and no single
    payload exceeds half the stratum size (guaranteed feasible via cycle shift over sorted payloads)."""
    rng = random.Random(seed)
    strata: dict[tuple[Any, ...], list[int]] = {}
    for idx, (t, pkt) in enumerate(zip(tasks, packets)):
        key = (V.receiver_context_key(t), V.message_shape_key(pkt))
        strata.setdefault(key, []).append(idx)

    src_indices = list(range(len(tasks)))
    strata_ge2 = 0
    items_in_ge2 = 0
    items_payload_changed = 0
    items_same_payload_unavoidable = 0
    items_singleton = 0

    for idxs in strata.values():
        if len(idxs) < 2:
            items_singleton += len(idxs)
            continue
        strata_ge2 += 1
        items_in_ge2 += len(idxs)

        # Group indices by wire_bytes inside this identical-(context, shape) stratum
        by_bytes: dict[bytes, list[int]] = {}
        for i in idxs:
            by_bytes.setdefault(packets[i].wire_bytes, []).append(i)
        if len(by_bytes) < 2:
            # All items in stratum share identical bytes; only index derangement is possible
            perm = idxs[1:] + idxs[:1]
            for dst, src in zip(idxs, perm):
                src_indices[dst] = src
            items_same_payload_unavoidable += len(idxs)
            continue

        # Classic cyclic shift by max_group_size on payload-grouped order guarantees
        # wire_bytes[src] != wire_bytes[dst] for EVERY element whenever max_group <= len // 2!
        groups = list(by_bytes.values())
        rng.shuffle(groups)
        for g in groups:
            rng.shuffle(g)
        groups.sort(key=len, reverse=True)
        flat = [i for g in groups for i in g]
        shift = len(groups[0])
        shifted = flat[shift:] + flat[:shift]
        for dst, src in zip(flat, shifted):
            src_indices[dst] = src
            if packets[dst].wire_bytes != packets[src].wire_bytes:
                items_payload_changed += 1
            else:
                items_same_payload_unavoidable += 1

    shuffled = [packets[src] for src in src_indices]
    # Fail-closed invariant verification
    for dst, src in enumerate(src_indices):
        if V.receiver_context_key(tasks[dst]) != V.receiver_context_key(tasks[src]):
            raise AssertionError("Context mismatch in payload-changed shuffle")
        if V.message_shape_key(packets[dst]) != V.message_shape_key(packets[src]):
            raise AssertionError("Shape mismatch in payload-changed shuffle")

    stats = {
        "strata_total": len(strata),
        "strata_ge2": strata_ge2,
        "items_singleton": items_singleton,
        "items_in_ge2": items_in_ge2,
        "items_payload_changed": items_payload_changed,
        "items_same_payload_unavoidable": items_same_payload_unavoidable,
        "context_mismatches": 0,
        "shape_mismatches": 0,
    }
    return shuffled, src_indices, stats


def audit_arm_shuffle(
    tasks: list[RepairTask],
    arm: H.ProtocolArm,
    *,
    seed: int = 42,
    require_payload_change: bool = False,
) -> dict[str, Any]:
    """Run per-case audit comparing unshuffled vs shuffled packets for `arm`."""
    orig_packets: list[W.WirePacket] = [arm.sender_fn(V.make_sender_view(t)) for t in tasks]
    if require_payload_change:
        shuf_packets, src_idxs, shuf_stats = shuffle_packets_payload_changed(tasks, orig_packets, seed)
    else:
        shuf_opt, src_idxs, shuf_stats = V.shuffle_packets_matched_context_shape(tasks, orig_packets, seed)
        shuf_packets = [p for p in shuf_opt if p is not None]

    # Precompute stratum sizes so singleton groups are reported strictly separately
    strata_sizes: Counter[tuple[Any, ...]] = Counter(
        (V.receiver_context_key(t), V.message_shape_key(p)) for t, p in zip(tasks, orig_packets)
    )

    case_rows: list[dict[str, Any]] = []
    buckets: Counter[str] = Counter()
    singleton_summary = {"total": 0, "passed": 0, "failed": 0}
    non_singleton_summary = {
        "total": 0,
        "passed": 0,
        "failed": 0,
        "packet_moved_diff_task": 0,
        "packet_bytes_identical": 0,
        "decoded_facts_unchanged": 0,
        "decoded_facts_changed": 0,
        "unchanged_facts_passed": 0,
        "unchanged_facts_failed": 0,
        "changed_facts_still_fit_receiving_true_facts": 0,
        "changed_facts_receiver_picked_canonical_passed": 0,
        "changed_facts_receiver_picked_different_patch_passed": 0,
        "changed_facts_receiver_picked_different_patch_failed": 0,
        "changed_facts_receiver_refused": 0,
    }

    for dst_idx, (task, orig_pkt, shuf_pkt, src_idx) in enumerate(
        zip(tasks, orig_packets, shuf_packets, src_idxs)
    ):
        src_task = tasks[src_idx]
        stratum_size = strata_sizes[(V.receiver_context_key(task), V.message_shape_key(orig_pkt))]
        is_singleton = stratum_size == 1

        orig_meaning = decode_packet_semantic_meaning(orig_pkt)
        shuf_meaning = decode_packet_semantic_meaning(shuf_pkt)
        bytes_changed = orig_pkt.wire_bytes != shuf_pkt.wire_bytes
        facts_changed = orig_meaning != shuf_meaning

        # Check whether the shuffled decoded facts match ALL fields of the receiving task's `true_facts`
        # (for subset schemas like typed_fact_set, check every transmitted field against task.true_facts)
        if isinstance(shuf_meaning, dict):
            still_fits_true_facts = all(task.true_facts.get(k) == v for k, v in shuf_meaning.items())
        else:
            still_fits_true_facts = shuf_meaning == orig_meaning

        # Evaluate receiver on shuffled packet under strict isolation
        rview = V.make_receiver_view(task, shuf_pkt)
        chosen_id = arm.receiver_fn(rview)
        cand_map = {c.patch_id: c.code for c in task.candidates}
        chosen_code = None if chosen_id is None else cand_map.get(chosen_id)
        ver = V.verify_patch_executable(task, chosen_code)
        passed = bool(ver["passed"])
        picked_canonical = chosen_id == task.canonical_patch_id
        picked_different = chosen_id is not None and chosen_id != task.canonical_patch_id

        # Also check unshuffled receiver choice for direct comparison
        orig_chosen = arm.receiver_fn(V.make_receiver_view(task, orig_pkt))
        changed_receiver_choice = chosen_id != orig_chosen

        if is_singleton:
            singleton_summary["total"] += 1
            if passed:
                singleton_summary["passed"] += 1
                bucket = "singleton_unshuffled_pass"
            else:
                singleton_summary["failed"] += 1
                bucket = "singleton_unshuffled_fail"
        else:
            non_singleton_summary["total"] += 1
            if passed:
                non_singleton_summary["passed"] += 1
            else:
                non_singleton_summary["failed"] += 1
            if src_idx != dst_idx:
                non_singleton_summary["packet_moved_diff_task"] += 1
            if not bytes_changed:
                non_singleton_summary["packet_bytes_identical"] += 1
            if not facts_changed:
                non_singleton_summary["decoded_facts_unchanged"] += 1
                if passed:
                    non_singleton_summary["unchanged_facts_passed"] += 1
                    bucket = "shuffled_same_decoded_facts_pass"
                else:
                    non_singleton_summary["unchanged_facts_failed"] += 1
                    bucket = "shuffled_same_decoded_facts_fail"
            else:
                non_singleton_summary["decoded_facts_changed"] += 1
                if still_fits_true_facts:
                    non_singleton_summary["changed_facts_still_fit_receiving_true_facts"] += 1
                if picked_canonical and passed:
                    non_singleton_summary["changed_facts_receiver_picked_canonical_passed"] += 1
                    bucket = "shuffled_changed_facts_receiver_still_picked_canonical_pass"
                elif picked_different and passed:
                    non_singleton_summary["changed_facts_receiver_picked_different_patch_passed"] += 1
                    bucket = "shuffled_changed_facts_different_patch_passed"
                elif picked_different and not passed:
                    non_singleton_summary["changed_facts_receiver_picked_different_patch_failed"] += 1
                    bucket = "shuffled_changed_facts_different_patch_failed"
                else:
                    non_singleton_summary["changed_facts_receiver_refused"] += 1
                    bucket = "shuffled_changed_facts_receiver_refused"

        buckets[bucket] += 1
        case_rows.append(
            {
                "task_id": task.task_id,
                "family": task.family,
                "split": task.split,
                "mode": task.mode,
                "stratum_size": stratum_size,
                "is_singleton": is_singleton,
                "src_task_id": src_task.task_id,
                "packet_moved_to_different_case": src_idx != dst_idx,
                "packet_bytes_changed": bytes_changed,
                "decoded_facts_changed": facts_changed,
                "decoded_facts_still_fit_receiving_true_facts": still_fits_true_facts,
                "orig_decoded_meaning": orig_meaning,
                "shuffled_decoded_meaning": shuf_meaning,
                "receiving_true_facts": task.true_facts,
                "canonical_patch_id": task.canonical_patch_id,
                "orig_chosen_patch_id": orig_chosen,
                "shuffled_chosen_patch_id": chosen_id,
                "receiver_changed_choice": changed_receiver_choice,
                "receiver_picked_canonical": picked_canonical,
                "receiver_picked_different_patch": picked_different,
                "passed": passed,
                "bucket": bucket,
            }
        )

    # Pull out exact examples where decoded facts CHANGED yet receiver still picked canonical patch and passed
    changed_but_passed = [
        {
            "task_id": r["task_id"],
            "family": r["family"],
            "src_task_id": r["src_task_id"],
            "orig_decoded_meaning": r["orig_decoded_meaning"],
            "shuffled_decoded_meaning": r["shuffled_decoded_meaning"],
            "still_fits_receiving_true_facts": r["decoded_facts_still_fit_receiving_true_facts"],
        }
        for r in case_rows
        if r["bucket"] == "shuffled_changed_facts_receiver_still_picked_canonical_pass"
    ]

    return {
        "arm": arm.name,
        "seed": seed,
        "require_payload_change": require_payload_change,
        "total_tasks": len(tasks),
        "total_passed": singleton_summary["passed"] + non_singleton_summary["passed"],
        "singleton_strata_summary": singleton_summary,
        "non_singleton_shuffled_summary": non_singleton_summary,
        "bucket_counts": dict(sorted(buckets.items())),
        "shuffle_stats": shuf_stats,
        "changed_facts_but_canonical_passed_cases": changed_but_passed,
        "cases": case_rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path, default=HERE / "shuffle_audit_receipt.json")
    args = parser.parse_args()

    tasks = GB.build_scaled_benchmark()
    all_arms = {a.name: a for a in H.build_cpu_reference_arms(tasks)}

    # 1. Exact forensic audit of the 67/180 `typed_record_10b` index-deranged matched shuffle
    raw_10b = audit_arm_shuffle(tasks, all_arms["typed_record_10b"], seed=args.seed, require_payload_change=False)

    # 2. Strict payload-changing matched shuffle across ALL active channels
    strict_reports = {}
    for name in ("typed_record_10b", "typed_fact_set_20b", "concise_text_24b", "fixed_5x16_20b", "fixed_4x32_20b"):
        rep = audit_arm_shuffle(tasks, all_arms[name], seed=args.seed, require_payload_change=True)
        strict_reports[name] = {k: v for k, v in rep.items() if k != "cases"}

    out = {
        "schema": "bits-coop-repair-shuffle-audit/v1",
        "seed": args.seed,
        "task_count": len(tasks),
        "silence_baseline_passed": 12,
        "raw_matched_index_shuffle_typed_record_10b": raw_10b,
        "strict_payload_changed_matched_shuffle": strict_reports,
    }
    args.output.write_text(json.dumps(out, indent=2) + "\n", encoding="utf-8")

    print("=== RAW MATCHED INDEX SHUFFLE (typed_record_10b, seed=42) ===")
    print("Total passed:", f"{raw_10b['total_passed']}/{raw_10b['total_tasks']}")
    print("Singleton strata (size==1):", json.dumps(raw_10b["singleton_strata_summary"]))
    print("Non-singleton shuffled (168 items):", json.dumps(raw_10b["non_singleton_shuffled_summary"], indent=2))
    print("Buckets:", json.dumps(raw_10b["bucket_counts"], indent=2))
    print("Changed-facts-yet-canonical-passed examples:", json.dumps(raw_10b["changed_facts_but_canonical_passed_cases"], indent=2))

    print("\n=== STRICT PAYLOAD-CHANGED MATCHED SHUFFLE (src_wire_bytes != dst_wire_bytes) ===")
    for name, rep in strict_reports.items():
        ns = rep["non_singleton_shuffled_summary"]
        sg = rep["singleton_strata_summary"]
        print(
            f"{name:22s}: total={rep['total_passed']:3d}/180 | singletons={sg['passed']:2d}/{sg['total']:2d} | "
            f"non_sing={ns['passed']:2d}/{ns['total']:3d} "
            f"(facts_changed={ns['decoded_facts_changed']}/{ns['total']}, "
            f"changed_canon_pass={ns['changed_facts_receiver_picked_canonical_passed']}, "
            f"diff_patch_pass={ns['changed_facts_receiver_picked_different_patch_passed']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
