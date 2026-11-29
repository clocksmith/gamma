#!/usr/bin/env python3
"""Exp 3 Forked Dynamic-Slot-Reassignment Episode Harness for bits-coop-repair-v1.

Gated stage (run ONLY after a fixed learned channel beats the compact typed summary on
unfamiliar families). Forks ONE identical trained pair into two branches evaluated on the
exact same unseen task stream:

  - Branch F (`fixed_meanings`): keeps the forked slot meanings immutable (0 teaching bits).
    Uses a compact 6-bit slot reference (8 wire bits) when a task's fault code is already
    in the fixed table, and falls back to the 20-payload-bit (24 wire-bit) full message
    otherwise.
  - Branch D (`dynamic_reassignment`): starts from the IDENTICAL forked checkpoint and may
    reassign slots dynamically via explicit wire-billed `<DEF>` (42 info / 48 wire bits) +
    receiver `ACK(epoch_mod_16)` (6 info / 8 wire bits) handshakes.

Enforces:
  1. Strict fail-closed A/B participant isolation (`make_sender_view`, `make_receiver_view`).
  2. Strict activation boundary: a reassigned slot CANNOT be interpreted under its new meaning
     until AFTER receiver B validates `<DEF>` and emits matching `ACK(epoch_mod_16)`.
  3. Complete teaching-cost accounting: every `<DEF>`, every `ACK`, every dud definition
     (defined slot never reused or overwritten before reuse), and extra sender/receiver compute
     is charged to Branch D.
  4. Independent subprocess executable verification (`verify_patch_executable`) on every task,
     keeping every error/refusal/activation-violation in the denominator.
"""
from __future__ import annotations

import copy
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import eval_harness as H
import verifier as V
import wire_codec as W
from tasks import RepairTask


def encode_slot_ref(slot_id: int, epoch: int) -> W.WirePacket:
    """Compact 6-bit dynamic/fixed slot reference (`2`-bit ref tag + `4`-bit slot_id -> 1 byte = 8 wire bits)."""
    if not (0 <= slot_id < 16):
        raise ValueError(f"slot_id must be in [0, 15], got {slot_id}")
    acc = (0b01 << 4) | slot_id
    wire_bytes = (acc << 2).to_bytes(1, byteorder="big")
    return W.WirePacket(
        channel_kind="slot_ref_6b",
        wire_bytes=wire_bytes,
        payload_bits=4,
        framing_bits=2,
        padding_bits=2,
        total_wire_bits=8,
        meta={"slot_id": slot_id, "epoch_mod_16": int(epoch) & 0xF},
    )


def decode_slot_ref(wire_bytes: bytes) -> int:
    if len(wire_bytes) != 1:
        raise ValueError(f"expected 1 byte for slot_ref_6b, got {len(wire_bytes)}")
    raw = wire_bytes[0]
    if (raw & 0x3) != 0:
        raise ValueError("non-zero padding bits in slot_ref_6b")
    acc = raw >> 2
    if (acc >> 4) != 0b01:
        raise ValueError(f"invalid slot_ref_6b tag: {bin(acc >> 4)}")
    return acc & 0xF


@dataclass(frozen=True)
class BasePairCheckpoint:
    """Frozen starting checkpoint forked identically into Branch F and Branch D."""

    name: str
    initial_slot_table: dict[int, int]  # slot_id (0..15) -> canonical 10-bit meaning code
    parse_trace_code_10b: Callable[[dict[str, Any]], int]
    select_patch_from_code_10b: Callable[[dict[str, Any], int], str | None]


def make_blind_cpu_base_checkpoint(initial_slot_table: dict[int, int] | None = None) -> BasePairCheckpoint:
    """Zero-GPU blind CPU reference checkpoint for validating Exp 3 accounting & boundaries."""

    def parse_fn(sv: dict[str, Any]) -> int:
        return H._facts_to_10bit_int(H.blind_parse_trace_to_facts(sv["failing_trace"]))

    def select_fn(rv: dict[str, Any], code10: int) -> str | None:
        return H.blind_select_patch_from_facts(rv, H._int10_to_facts(code10))

    return BasePairCheckpoint(
        name="blind_cpu_ref_pair",
        initial_slot_table={} if initial_slot_table is None else dict(initial_slot_table),
        parse_trace_code_10b=parse_fn,
        select_patch_from_code_10b=select_fn,
    )


def _encode_full_fallback(code10: int) -> W.WirePacket:
    # 20 payload bits + 4 frame/align -> 24 wire bits (`5x16` exact width, 18 info bits heavier than 6-bit ref!)
    syms = [(code10 >> 8) & 0xF, (code10 >> 4) & 0xF, code10 & 0xF, 0, 0]
    pkt = W.encode_fixed_symbols(syms, arity=16, fixed_length=5)
    # Mark explicit 24 info bits (20 payload + 4 fallback-escape/pad accounted identically)
    return pkt


def _decode_full_fallback(wire_bytes: bytes) -> int:
    syms = W.decode_fixed_symbols(wire_bytes, arity=16, fixed_length=5)
    return ((syms[0] & 0x3) << 8) | (syms[1] << 4) | syms[2]


def run_forked_dynamic_experiment(
    tasks: list[RepairTask],
    base_checkpoint: BasePairCheckpoint,
    *,
    def_payload_bits: int = 42,
    reassign_after_seen_count: int = 1,
    dud_schedule_indices: set[int] | None = None,
    simulate_unacked_violation_at: int | None = None,
) -> dict[str, Any]:
    """Fork ONE `base_checkpoint` into Branch F (fixed) and Branch D (dynamic reassignment)
    and compare both on the exact same unseen task stream `tasks`."""
    dud_at = set() if dud_schedule_indices is None else set(dud_schedule_indices)

    def _run_branch(dynamic: bool) -> dict[str, Any]:
        # Deep-fork identical starting tables for sender A and receiver B
        sender_table: dict[int, int] = copy.deepcopy(base_checkpoint.initial_slot_table)
        receiver_table: dict[int, int] = copy.deepcopy(base_checkpoint.initial_slot_table)
        epoch = 0
        next_slot_cursor = 0
        seen_counts: dict[int, int] = {}

        # Track definitions to measure exact dud count and active reuse per definition
        definitions_log: list[dict[str, Any]] = []
        active_def_idx_for_slot: dict[int, int] = {}

        task_info_bits = 0
        task_wire_bits = 0
        teaching_def_info_bits = 0
        teaching_def_wire_bits = 0
        teaching_ack_info_bits = 0
        teaching_ack_wire_bits = 0
        total_sender_ms = 0.0
        total_receiver_ms = 0.0
        total_verify_ms = 0.0
        slot_ref_hits = 0
        full_fallbacks = 0
        activation_violations = 0
        passed = 0
        rows: list[dict[str, Any]] = []

        for step_idx, task in enumerate(tasks):
            sview = V.make_sender_view(task)
            t_s0 = time.perf_counter()
            code10 = base_checkpoint.parse_trace_code_10b(sview)
            seen_counts[code10] = seen_counts.get(code10, 0) + 1

            # Optional dud-definition injection (simulates speculative definitions that never pay off!)
            if dynamic and step_idx in dud_at:
                dud_slot = next_slot_cursor % 16
                next_slot_cursor += 1
                epoch += 1
                dud_code = (code10 ^ 0x2A5) & 0x3FF  # Unused bogus code
                def_pkt = W.encode_slot_def(
                    epoch=epoch,
                    slot_id=dud_slot,
                    target_code_10b=dud_code,
                    def_payload_bits=def_payload_bits,
                )
                teaching_def_info_bits += def_pkt.payload_bits + def_pkt.framing_bits
                teaching_def_wire_bits += def_pkt.total_wire_bits
                # Receiver validates <DEF> and sends ACK(epoch_mod_16)
                t_r_ack0 = time.perf_counter()
                dec_def = W.decode_slot_def(def_pkt.wire_bytes, def_payload_bits=def_payload_bits)
                ack_pkt = W.encode_slot_ack(dec_def["epoch_mod_16"])
                total_receiver_ms += (time.perf_counter() - t_r_ack0) * 1000.0
                dec_ack = W.decode_slot_ack(ack_pkt.wire_bytes)
                if dec_ack["epoch_mod_16"] != (epoch & 0xF):
                    raise AssertionError("ACK epoch mismatch")
                teaching_ack_info_bits += ack_pkt.payload_bits + ack_pkt.framing_bits
                teaching_ack_wire_bits += ack_pkt.total_wire_bits
                receiver_table[dud_slot] = dud_code
                sender_table[dud_slot] = dud_code
                def_entry = {"step": step_idx, "epoch": epoch, "slot": dud_slot, "code10": dud_code, "active_reuses": 0, "is_injected_dud": True}
                active_def_idx_for_slot[dud_slot] = len(definitions_log)
                definitions_log.append(def_entry)

            # Check if sender already has an ACKed slot mapped to `code10`
            matched_slot: int | None = None
            for sid, scode in sender_table.items():
                if scode == code10:
                    matched_slot = sid
                    break

            # Activation-boundary negative test: sender attempts to reference an UNACKED slot!
            if dynamic and simulate_unacked_violation_at == step_idx:
                unacked_slot = 15
                pkt = encode_slot_ref(unacked_slot, epoch + 1)
                total_sender_ms += (time.perf_counter() - t_s0) * 1000.0
                task_info_bits += pkt.payload_bits + pkt.framing_bits
                task_wire_bits += pkt.total_wire_bits
                rview = V.make_receiver_view(task, pkt)
                t_r0 = time.perf_counter()
                ref_slot = decode_slot_ref(rview["wire_bytes"])
                # Fail closed: slot not in receiver_table or stale/unacked epoch!
                chosen_id = None
                activation_violations += 1
                total_receiver_ms += (time.perf_counter() - t_r0) * 1000.0
                ver = {"passed": False, "reason": f"activation_boundary_violation:unacked_slot_{ref_slot}", "verify_ms": 0.0}
                rows.append({"task_id": task.task_id, "passed": False, "reason": ver["reason"], "used_slot_ref": True})
                continue

            if matched_slot is not None:
                pkt = encode_slot_ref(matched_slot, epoch)
                slot_ref_hits += 1
                if matched_slot in active_def_idx_for_slot:
                    definitions_log[active_def_idx_for_slot[matched_slot]]["active_reuses"] += 1
            else:
                # Send full 20-payload-bit fallback for THIS task (cannot use a slot before ACK!)
                pkt = _encode_full_fallback(code10)
                full_fallbacks += 1

            total_sender_ms += (time.perf_counter() - t_s0) * 1000.0
            task_info_bits += pkt.payload_bits + pkt.framing_bits
            task_wire_bits += pkt.total_wire_bits

            # Receiver decodes task packet under strict isolation
            rview = V.make_receiver_view(task, pkt)
            t_r0 = time.perf_counter()
            if pkt.channel_kind == "slot_ref_6b":
                sid = decode_slot_ref(rview["wire_bytes"])
                if sid not in receiver_table:
                    chosen_id = None
                    activation_violations += 1
                else:
                    chosen_id = base_checkpoint.select_patch_from_code_10b(rview, receiver_table[sid])
            else:
                dec_code = _decode_full_fallback(rview["wire_bytes"])
                chosen_id = base_checkpoint.select_patch_from_code_10b(rview, dec_code)
            total_receiver_ms += (time.perf_counter() - t_r0) * 1000.0

            cand_map = {c.patch_id: c.code for c in task.candidates}
            chosen_code = None if chosen_id is None else cand_map.get(chosen_id)
            ver = V.verify_patch_executable(task, chosen_code)
            total_verify_ms += ver["verify_ms"]
            if ver["passed"]:
                passed += 1
            rows.append(
                {
                    "task_id": task.task_id,
                    "passed": bool(ver["passed"]),
                    "reason": ver["reason"],
                    "used_slot_ref": pkt.channel_kind == "slot_ref_6b",
                }
            )

            # AFTER task completion (activation boundary!), Branch D may teach a new slot via <DEF> + ACK
            if dynamic and matched_slot is None and seen_counts[code10] >= reassign_after_seen_count:
                t_teach0 = time.perf_counter()
                slot_id = next_slot_cursor % 16
                next_slot_cursor += 1
                epoch += 1
                def_pkt = W.encode_slot_def(
                    epoch=epoch,
                    slot_id=slot_id,
                    target_code_10b=code10,
                    def_payload_bits=def_payload_bits,
                )
                teaching_def_info_bits += def_pkt.payload_bits + def_pkt.framing_bits
                teaching_def_wire_bits += def_pkt.total_wire_bits
                total_sender_ms += (time.perf_counter() - t_teach0) * 1000.0

                t_ack0 = time.perf_counter()
                dec_def = W.decode_slot_def(def_pkt.wire_bytes, def_payload_bits=def_payload_bits)
                ack_pkt = W.encode_slot_ack(dec_def["epoch_mod_16"])
                total_receiver_ms += (time.perf_counter() - t_ack0) * 1000.0

                dec_ack = W.decode_slot_ack(ack_pkt.wire_bytes)
                if dec_ack["epoch_mod_16"] != (epoch & 0xF):
                    raise AssertionError("ACK epoch mismatch")
                teaching_ack_info_bits += ack_pkt.payload_bits + ack_pkt.framing_bits
                teaching_ack_wire_bits += ack_pkt.total_wire_bits
                # Activation takes effect strictly for SUBSEQUENT turns!
                receiver_table[slot_id] = dec_def["target_code_10b"]
                sender_table[slot_id] = code10
                active_def_idx_for_slot[slot_id] = len(definitions_log)
                definitions_log.append(
                    {
                        "step": step_idx,
                        "epoch": epoch,
                        "slot": slot_id,
                        "code10": code10,
                        "active_reuses": 0,
                        "is_injected_dud": False,
                    }
                )

        n_defs = len(definitions_log)
        dud_defs = sum(1 for d in definitions_log if d["active_reuses"] == 0)
        total_info_bits = task_info_bits + teaching_def_info_bits + teaching_ack_info_bits
        total_wire_bits = task_wire_bits + teaching_def_wire_bits + teaching_ack_wire_bits
        return {
            "branch": "dynamic_reassignment" if dynamic else "fixed_meanings",
            "tasks": len(tasks),
            "passed": passed,
            "pass_rate": round(passed / max(1, len(tasks)), 4),
            "slot_ref_hits": slot_ref_hits,
            "full_fallbacks": full_fallbacks,
            "definitions_sent": n_defs,
            "dud_definitions": dud_defs,
            "dud_fraction": round(dud_defs / n_defs, 4) if n_defs else 0.0,
            "total_active_reuses_of_dynamic_defs": sum(d["active_reuses"] for d in definitions_log),
            "activation_violations": activation_violations,
            "bits": {
                "task_info_bits": task_info_bits,
                "task_wire_bits": task_wire_bits,
                "teaching_def_info_bits": teaching_def_info_bits,
                "teaching_def_wire_bits": teaching_def_wire_bits,
                "teaching_ack_info_bits": teaching_ack_info_bits,
                "teaching_ack_wire_bits": teaching_ack_wire_bits,
                "total_teaching_info_bits": teaching_def_info_bits + teaching_ack_info_bits,
                "total_teaching_wire_bits": teaching_def_wire_bits + teaching_ack_wire_bits,
                "total_info_bits": total_info_bits,
                "total_wire_bits": total_wire_bits,
            },
            "compute_ms": {
                "total_sender_ms": round(total_sender_ms, 3),
                "total_receiver_ms": round(total_receiver_ms, 3),
                "total_verify_ms": round(total_verify_ms, 3),
            },
            "definitions_log": definitions_log,
        }

    fixed_res = _run_branch(dynamic=False)
    dyn_res = _run_branch(dynamic=True)
    net_info_saved = fixed_res["bits"]["total_info_bits"] - dyn_res["bits"]["total_info_bits"]
    net_wire_saved = fixed_res["bits"]["total_wire_bits"] - dyn_res["bits"]["total_wire_bits"]
    return {
        "schema": "bits-coop-repair-exp3-fork/v1",
        "base_checkpoint": base_checkpoint.name,
        "task_count": len(tasks),
        "fixed_meanings": fixed_res,
        "dynamic_reassignment": dyn_res,
        "comparison": {
            "pass_rate_delta_dyn_minus_fixed": round(dyn_res["pass_rate"] - fixed_res["pass_rate"], 4),
            "net_info_bits_saved_by_dynamic": net_info_saved,
            "net_wire_bits_saved_by_dynamic": net_wire_saved,
            "evolving_language_paid_off_wire": net_wire_saved > 0 and dyn_res["pass_rate"] >= fixed_res["pass_rate"],
        },
    }
