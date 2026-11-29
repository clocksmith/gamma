#!/usr/bin/env python3
"""Bit-exact wire serialization and accounting for bits-coop-repair-v1.

Enforces whole-symbol channel arithmetic (zero fractional steps), exact framing and
padding accounting, canonical deduplicated/sorted typed-fact serialization, concise UTF-8
text serialization, and dynamic DEF/ACK episode cost accounting.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

# Canonical typed fact schema domains (fixed finite enums; zero free-text smuggling).
FAULT_CLASSES: tuple[str, ...] = (
    "BOUNDARY_OFF_BY_ONE",
    "SIGN_OR_DIRECTION",
    "EMPTY_OR_NONE_GUARD",
    "OVERFLOW_OR_CAP",
    "ORDER_OR_STABILITY",
    "STATE_MUTATION",
    "ROUNDING_OR_PRECISION",
    "DELETION_OR_EVICTION",
)
ARG_DOMAINS: tuple[str, ...] = (
    "ZERO_OR_EMPTY",
    "NEGATIVE",
    "EXACT_BOUNDARY",
    "ABOVE_CAP",
    "DUPLICATE_KEY",
    "MULTI_SEGMENT",
    "MONOTONE_SEQ",
    "MIXED_NORMAL",
)
ERROR_KINDS: tuple[str, ...] = (
    "WRONG_VALUE",
    "EXCEPTION_RAISED",
    "INVARIANT_BROKEN",
    "STATE_DRIFT",
)
WITNESS_BUCKETS: tuple[str, ...] = (
    "LOW_EDGE",
    "HIGH_EDGE",
    "INTERIOR",
    "EMPTY_INPUT",
)

# Fixed integer bit-widths for canonical typed fact entries:
# Each typed fact is a (field_id: 2 bits, value_id: 3 bits) = 5-bit atomic code.
TYPED_FIELD_TABLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("fault_class", FAULT_CLASSES),      # 8 values -> 3 bits
    ("arg_domain", ARG_DOMAINS),         # 8 values -> 3 bits
    ("error_kind", ERROR_KINDS),         # 4 values -> 2 bits (stored in 3-bit slot)
    ("witness_bucket", WITNESS_BUCKETS), # 4 values -> 2 bits (stored in 3-bit slot)
)
TYPED_FIELD_INDEX = {name: i for i, (name, _) in enumerate(TYPED_FIELD_TABLES)}
TYPED_VALUE_INDEX = {
    name: {val: j for j, val in enumerate(vals)}
    for name, vals in TYPED_FIELD_TABLES
}

# Fixed-bit channel specs (whole symbols only!).
FIXED_SYMBOL_CHANNELS: dict[str, dict[str, int]] = {
    "sym_3x16": {"arity": 16, "length": 3, "bits_per_symbol": 4, "payload_bits": 12, "distinct_messages": 16**3},
    "sym_2x32": {"arity": 32, "length": 2, "bits_per_symbol": 5, "payload_bits": 10, "distinct_messages": 32**2},
    "sym_3x32": {"arity": 32, "length": 3, "bits_per_symbol": 5, "payload_bits": 15, "distinct_messages": 32**3},
    "sym_5x16": {"arity": 16, "length": 5, "bits_per_symbol": 4, "payload_bits": 20, "distinct_messages": 16**5},
    "sym_4x32": {"arity": 32, "length": 4, "bits_per_symbol": 5, "payload_bits": 20, "distinct_messages": 32**4},
}


@dataclass(frozen=True)
class WirePacket:
    channel_kind: str
    wire_bytes: bytes
    payload_bits: int
    framing_bits: int
    padding_bits: int
    total_wire_bits: int
    meta: dict[str, Any]


def whole_symbol_capacity(payload_bit_budget: int, arity: int) -> dict[str, int]:
    """Exact whole-symbol capacity under a payload bit budget (no fractional model steps!)."""
    if arity < 2 or (arity & (arity - 1)) != 0:
        raise ValueError(f"arity must be a power of 2 >= 2, got {arity}")
    if payload_bit_budget < 0:
        raise ValueError("payload_bit_budget must be >= 0")
    bps = arity.bit_length() - 1
    steps = payload_bit_budget // bps
    used_bits = steps * bps
    unused_bits = payload_bit_budget - used_bits
    return {
        "arity": arity,
        "bits_per_symbol": bps,
        "whole_symbols": steps,
        "used_payload_bits": used_bits,
        "unused_payload_bits": unused_bits,
        "distinct_messages": arity**steps,
    }


def encode_fixed_symbols(symbols: list[int], arity: int, fixed_length: int) -> WirePacket:
    """Serialize an exact fixed-length hard-integer symbol tuple with 0 EOS bits + exact padding."""
    if arity < 2 or (arity & (arity - 1)) != 0:
        raise ValueError(f"arity must be a power of 2 >= 2, got {arity}")
    bps = arity.bit_length() - 1
    if len(symbols) != fixed_length:
        raise ValueError(f"fixed-length channel requires exactly {fixed_length} symbols, got {len(symbols)}")
    acc = 0
    for idx, s in enumerate(symbols):
        if not isinstance(s, int) or isinstance(s, bool) or not (0 <= s < arity):
            raise ValueError(f"symbol[{idx}]={s!r} outside [0, {arity - 1}]")
        acc = (acc << bps) | s
    payload_bits = fixed_length * bps
    framing_bits = 0  # Exact fixed length requires zero EOS / length prefix
    nbytes = (payload_bits + 7) // 8
    total_wire_bits = nbytes * 8
    padding_bits = total_wire_bits - payload_bits
    # Left-align payload bits inside nbytes (zero-pad trailing LSBs)
    packed_int = acc << padding_bits
    wire_bytes = packed_int.to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind=f"fixed_{fixed_length}x{arity}",
        wire_bytes=wire_bytes,
        payload_bits=payload_bits,
        framing_bits=framing_bits,
        padding_bits=padding_bits,
        total_wire_bits=total_wire_bits,
        meta={"arity": arity, "fixed_length": fixed_length, "bits_per_symbol": bps},
    )


def decode_fixed_symbols(wire_bytes: bytes, arity: int, fixed_length: int) -> list[int]:
    if arity < 2 or (arity & (arity - 1)) != 0:
        raise ValueError(f"arity must be a power of 2 >= 2, got {arity}")
    bps = arity.bit_length() - 1
    payload_bits = fixed_length * bps
    nbytes = (payload_bits + 7) // 8
    if len(wire_bytes) != nbytes:
        raise ValueError(f"expected {nbytes} wire bytes, got {len(wire_bytes)}")
    padding_bits = nbytes * 8 - payload_bits
    packed = int.from_bytes(wire_bytes, byteorder="big")
    if padding_bits > 0 and (packed & ((1 << padding_bits) - 1)) != 0:
        raise ValueError("non-zero padding bits detected in wire packet")
    acc = packed >> padding_bits
    mask = (1 << bps) - 1
    out = [0] * fixed_length
    for idx in range(fixed_length - 1, -1, -1):
        out[idx] = acc & mask
        acc >>= bps
    return out


def canonicalize_typed_facts(facts: list[tuple[str, str]]) -> list[tuple[str, str]]:
    """Validate, deduplicate, and canonically sort typed `(field, value)` facts so ordering
    cannot smuggle side-channel information."""
    seen: dict[str, set[str]] = {}
    for item in facts:
        if not isinstance(item, (tuple, list)) or len(item) != 2:
            raise ValueError(f"invalid typed fact entry: {item!r}")
        field, val = str(item[0]), str(item[1])
        if field not in TYPED_VALUE_INDEX:
            raise ValueError(f"unknown typed fact field: {field!r}")
        if val not in TYPED_VALUE_INDEX[field]:
            raise ValueError(f"unknown value {val!r} for field {field!r}")
        seen.setdefault(field, set()).add(val)
    # Canonical total order by (field_id, value_id)
    ordered: list[tuple[str, str]] = []
    for field_name, vals in TYPED_FIELD_TABLES:
        if field_name not in seen:
            continue
        for v in vals:
            if v in seen[field_name]:
                ordered.append((field_name, v))
    return ordered


def encode_typed_facts(facts: list[tuple[str, str]], *, max_payload_bits: int = 20) -> WirePacket:
    """Serialize canonically sorted & deduplicated typed facts into a bit-exact wire packet.

    Wire format:
      - 3-bit framing count `m` in [0, 7] (number of 5-bit atomic facts)
      - `m` sorted unique 5-bit atomic codes: `(field_id: 2 bits << 3) | value_id: 3 bits`
      - Zero-padded to whole bytes.
    At `max_payload_bits = 20`, holds up to 3 facts (`3 + 3*5 = 18 <= 20` payload+frame bits,
    or 4 fixed-slot facts in a 10-bit fixed record when all 4 fields are populated!).
    """
    canon = canonicalize_typed_facts(facts)
    if len(canon) > 7:
        raise ValueError(f"too many facts for 3-bit count header: {len(canon)}")
    framing_bits = 3
    payload_bits = 5 * len(canon)
    total_info_bits = framing_bits + payload_bits
    if total_info_bits > max_payload_bits:
        raise ValueError(
            f"typed fact message needs {total_info_bits} bits (3 frame + {payload_bits} payload), "
            f"exceeding budget {max_payload_bits} bits"
        )
    acc = len(canon)
    for field, val in canon:
        fid = TYPED_FIELD_INDEX[field]
        vid = TYPED_VALUE_INDEX[field][val]
        code = (fid << 3) | vid
        acc = (acc << 5) | code
    nbytes = (total_info_bits + 7) // 8
    total_wire_bits = nbytes * 8
    padding_bits = total_wire_bits - total_info_bits
    wire_bytes = (acc << padding_bits).to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind="typed_fact_set",
        wire_bytes=wire_bytes,
        payload_bits=payload_bits,
        framing_bits=framing_bits,
        padding_bits=padding_bits,
        total_wire_bits=total_wire_bits,
        meta={"fact_count": len(canon), "canonical_facts": canon, "max_payload_bits": max_payload_bits},
    )


def decode_typed_facts(wire_bytes: bytes) -> list[tuple[str, str]]:
    if not wire_bytes:
        raise ValueError("empty typed fact wire packet")
    total_bits = len(wire_bytes) * 8
    raw = int.from_bytes(wire_bytes, byteorder="big")
    count = raw >> (total_bits - 3)
    used_bits = 3 + 5 * count
    if used_bits > total_bits:
        raise ValueError(f"truncated typed fact packet: header claims {count} facts ({used_bits} bits > {total_bits})")
    pad_bits = total_bits - used_bits
    if pad_bits > 0 and (raw & ((1 << pad_bits) - 1)) != 0:
        raise ValueError("non-zero padding bits in typed fact packet")
    body = raw >> pad_bits
    codes: list[int] = []
    for _ in range(count):
        codes.append(body & 0x1F)
        body >>= 5
    codes.reverse()
    out: list[tuple[str, str]] = []
    prev_pair = (-1, -1)
    for code in codes:
        fid = (code >> 3) & 0x3
        vid = code & 0x7
        fname, table = TYPED_FIELD_TABLES[fid]
        if vid >= len(table):
            raise ValueError(f"invalid value_id {vid} for field {fname}")
        pair = (fid, vid)
        if pair <= prev_pair:
            raise ValueError("typed fact packet is not strictly canonically sorted and deduplicated")
        prev_pair = pair
        out.append((fname, table[vid]))
    return out


def encode_fixed_typed_record(
    fault_class: str,
    arg_domain: str,
    error_kind: str,
    witness_bucket: str,
) -> WirePacket:
    """Deterministic 4-field complete typed record (zero omission channel!):
    3 + 3 + 2 + 2 = 10 exact payload bits (0 framing bits, 6 padding bits -> 2 bytes = 16 wire bits)."""
    f_id = TYPED_VALUE_INDEX["fault_class"][fault_class]
    a_id = TYPED_VALUE_INDEX["arg_domain"][arg_domain]
    e_id = TYPED_VALUE_INDEX["error_kind"][error_kind]
    w_id = TYPED_VALUE_INDEX["witness_bucket"][witness_bucket]
    acc = (f_id << 7) | (a_id << 4) | (e_id << 2) | w_id
    payload_bits = 10
    nbytes = 2
    padding_bits = 6
    wire_bytes = (acc << padding_bits).to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind="typed_record_deterministic_10b",
        wire_bytes=wire_bytes,
        payload_bits=payload_bits,
        framing_bits=0,
        padding_bits=padding_bits,
        total_wire_bits=16,
        meta={
            "fault_class": fault_class,
            "arg_domain": arg_domain,
            "error_kind": error_kind,
            "witness_bucket": witness_bucket,
        },
    )


def decode_fixed_typed_record(wire_bytes: bytes) -> dict[str, str]:
    if len(wire_bytes) != 2:
        raise ValueError(f"expected 2 bytes for deterministic typed record, got {len(wire_bytes)}")
    raw = int.from_bytes(wire_bytes, byteorder="big")
    if (raw & 0x3F) != 0:
        raise ValueError("non-zero padding bits in deterministic typed record")
    acc = raw >> 6
    w_id = acc & 0x3
    e_id = (acc >> 2) & 0x3
    a_id = (acc >> 4) & 0x7
    f_id = (acc >> 7) & 0x7
    return {
        "fault_class": FAULT_CLASSES[f_id],
        "arg_domain": ARG_DOMAINS[a_id],
        "error_kind": ERROR_KINDS[e_id],
        "witness_bucket": WITNESS_BUCKETS[w_id],
    }


def encode_silence() -> WirePacket:
    """True 0-bit silence baseline (zero payload, zero framing, zero padding, zero wire bytes)."""
    return WirePacket(
        channel_kind="silence",
        wire_bytes=b"",
        payload_bits=0,
        framing_bits=0,
        padding_bits=0,
        total_wire_bits=0,
        meta={},
    )


def decode_silence(wire_bytes: bytes) -> None:
    if wire_bytes:
        raise ValueError(f"silence packet must be 0 bytes, got {len(wire_bytes)}")
    return None


def encode_slot_def(
    *,
    epoch: int,
    slot_id: int,
    target_code_10b: int,
    def_payload_bits: int = 42,
) -> WirePacket:
    """Explicit Exp 3 `<DEF>` control message teaching receiver B a new slot meaning.

    Bit layout (default 42 bits = 6-bit `<DEF>` tag + 4-bit epoch_mod_16 + 4-bit slot_id +
    10-bit canonical meaning code + 18-bit descriptor/CRC extension):
      - `def_payload_bits` exact control bits (6 framing/tag + (def_payload_bits - 6) body)
      - Padded cleanly to whole bytes (42 bits -> 6 bytes = 48 wire bits, 6 padding bits).
    """
    if def_payload_bits < 24:
        raise ValueError(f"def_payload_bits must be >= 24, got {def_payload_bits}")
    if not (0 <= slot_id < 16):
        raise ValueError(f"slot_id must be in [0, 15], got {slot_id}")
    if not (0 <= target_code_10b < 1024):
        raise ValueError(f"target_code_10b must be in [0, 1023], got {target_code_10b}")
    ep4 = int(epoch) & 0xF
    tag6 = 0b111110  # Reserved 6-bit <DEF> escape tag
    ext_bits = def_payload_bits - 24
    # Simple deterministic 18-bit integrity tag over (ep4, slot_id, target_code_10b)
    ext_val = ((ep4 * 131 + slot_id * 17 + target_code_10b * 37 + 5) & ((1 << ext_bits) - 1)) if ext_bits else 0
    acc = (tag6 << 18) | (ep4 << 14) | (slot_id << 10) | target_code_10b
    acc = (acc << ext_bits) | ext_val
    nbytes = (def_payload_bits + 7) // 8
    total_wire_bits = nbytes * 8
    padding_bits = total_wire_bits - def_payload_bits
    wire_bytes = (acc << padding_bits).to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind="dynamic_def",
        wire_bytes=wire_bytes,
        payload_bits=def_payload_bits - 6,
        framing_bits=6,
        padding_bits=padding_bits,
        total_wire_bits=total_wire_bits,
        meta={
            "epoch_mod_16": ep4,
            "slot_id": slot_id,
            "target_code_10b": target_code_10b,
            "def_info_bits": def_payload_bits,
        },
    )


def decode_slot_def(wire_bytes: bytes, *, def_payload_bits: int = 42) -> dict[str, int]:
    nbytes = (def_payload_bits + 7) // 8
    if len(wire_bytes) != nbytes:
        raise ValueError(f"expected {nbytes} bytes for <DEF>, got {len(wire_bytes)}")
    padding_bits = nbytes * 8 - def_payload_bits
    raw = int.from_bytes(wire_bytes, byteorder="big")
    if padding_bits > 0 and (raw & ((1 << padding_bits) - 1)) != 0:
        raise ValueError("non-zero padding bits in <DEF> packet")
    acc = raw >> padding_bits
    ext_bits = def_payload_bits - 24
    ext_val = acc & ((1 << ext_bits) - 1) if ext_bits else 0
    head = acc >> ext_bits
    target_code_10b = head & 0x3FF
    slot_id = (head >> 10) & 0xF
    ep4 = (head >> 14) & 0xF
    tag6 = (head >> 18) & 0x3F
    if tag6 != 0b111110:
        raise ValueError(f"invalid <DEF> tag: {bin(tag6)}")
    want_ext = ((ep4 * 131 + slot_id * 17 + target_code_10b * 37 + 5) & ((1 << ext_bits) - 1)) if ext_bits else 0
    if ext_val != want_ext:
        raise ValueError("corrupted <DEF> extension checksum")
    return {"epoch_mod_16": ep4, "slot_id": slot_id, "target_code_10b": target_code_10b}


def encode_slot_ack(epoch: int) -> WirePacket:
    """Explicit 6-bit Exp 3 `ACK(epoch_mod_16)` packet (2-bit ACK tag + 4-bit epoch_mod_16)."""
    ep4 = int(epoch) & 0xF
    acc = (0b10 << 4) | ep4
    wire_bytes = (acc << 2).to_bytes(1, byteorder="big")
    return WirePacket(
        channel_kind="dynamic_ack",
        wire_bytes=wire_bytes,
        payload_bits=4,
        framing_bits=2,
        padding_bits=2,
        total_wire_bits=8,
        meta={"epoch_mod_16": ep4, "ack_info_bits": 6},
    )


def decode_slot_ack(wire_bytes: bytes) -> dict[str, int]:
    if len(wire_bytes) != 1:
        raise ValueError(f"expected 1 byte for ACK, got {len(wire_bytes)}")
    raw = wire_bytes[0]
    if (raw & 0x3) != 0:
        raise ValueError("non-zero padding bits in ACK packet")
    acc = raw >> 2
    if (acc >> 4) != 0b10:
        raise ValueError(f"invalid ACK tag: {bin(acc >> 4)}")
    return {"epoch_mod_16": acc & 0xF}


def encode_concise_text(text: str, *, max_bytes: int | None = None) -> WirePacket:
    """UTF-8 concise text baseline with explicit 1-byte length framing."""
    raw = text.encode("utf-8")
    if max_bytes is not None and len(raw) > max_bytes:
        raise ValueError(f"text length {len(raw)} B exceeds max_bytes={max_bytes}")
    if len(raw) > 255:
        raise ValueError(f"text length {len(raw)} B exceeds 1-byte length frame")
    wire = bytes([len(raw)]) + raw
    return WirePacket(
        channel_kind="concise_text_utf8",
        wire_bytes=wire,
        payload_bits=len(raw) * 8,
        framing_bits=8,
        padding_bits=0,
        total_wire_bits=len(wire) * 8,
        meta={"utf8_bytes": len(raw)},
    )


def decode_concise_text(wire_bytes: bytes) -> str:
    if not wire_bytes:
        raise ValueError("empty text packet")
    n = wire_bytes[0]
    if len(wire_bytes) != 1 + n:
        raise ValueError(f"text frame length mismatch: header={n}, body={len(wire_bytes) - 1}")
    return wire_bytes[1:].decode("utf-8")


def dynamic_reassignment_breakeven(
    *,
    def_payload_bits: int = 42,
    ack_bits: int = 6,
    gross_save_per_use_bits: int = 18,
    dud_fraction: float = 0.0,
) -> dict[str, Any]:
    """Exact break-even reuse threshold for Exp 3 dynamic slot reassignment (counting DEF + ACK + duds)."""
    if not (0.0 <= dud_fraction < 1.0):
        raise ValueError("dud_fraction must be in [0, 1)")
    if gross_save_per_use_bits <= 0:
        raise ValueError("gross_save_per_use_bits must be > 0")
    setup_bits = def_payload_bits + ack_bits
    eff_save_per_active_use = (1.0 - dud_fraction) * gross_save_per_use_bits
    exact_threshold = setup_bits / eff_save_per_active_use
    # Strictly positive net savings requires active reuse count > exact_threshold
    min_active_uses = int(math.floor(exact_threshold)) + 1
    net_at_min = round(min_active_uses * eff_save_per_active_use - setup_bits, 4)
    return {
        "setup_bits_with_ack": setup_bits,
        "dud_fraction": dud_fraction,
        "gross_save_per_use_bits": gross_save_per_use_bits,
        "exact_breakeven_active_uses": round(exact_threshold, 4),
        "min_integer_active_uses_for_net_win": min_active_uses,
        "net_bits_per_definition_at_min_uses": net_at_min,
    }
