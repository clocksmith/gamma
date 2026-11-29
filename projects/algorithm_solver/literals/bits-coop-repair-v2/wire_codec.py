#!/usr/bin/env python3
"""Bit-exact wire serialization and accounting for bits-coop-repair-v2.

Preserves v1's exact whole-symbol arithmetic (`5x16` vs `4x32` at 20 payload / 24 wire bits),
true 0-bit silence, canonical sorted/deduplicated typed-fact sets, deterministic 10-bit fixed
records, concise UTF-8 text, and adds a stronger domain-general 16-bit extended fixed typed
record (`typed_extended_16b`, 6 generic fields -> 16 wire bits) so v2 baselines are non-strawman
while remaining strictly general across untouched families.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

# Coarse 4-field canonical typed schema (identical to v1: 3 + 3 + 2 + 2 = 10 payload bits)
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

# Stronger domain-general extension fields (adds 3 + 3 = 6 bits -> 16 payload / 16 wire bits total!)
# Still strictly family-agnostic software semantics (no family-specific tags).
FALLBACK_POLICIES: tuple[str, ...] = (
    "CLAMP_OR_CAP",
    "RAISE_ERROR",
    "RETURN_SENTINEL",
    "KEEP_EXISTING",
    "DROP_OR_SKIP",
    "NORMALIZE_INPUT",
    "ROLLBACK_STATE",
    "OTHER_POLICY",
)
BOUNDARY_MODES: tuple[str, ...] = (
    "INCLUSIVE_LE",
    "STRICT_LT",
    "LEFT_OR_FIRST",
    "RIGHT_OR_LAST",
    "FLOOR_DOWN",
    "CEIL_OR_ROUND",
    "PRESERVE_ORDER",
    "OTHER_MODE",
)

TYPED_FIELD_TABLES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("fault_class", FAULT_CLASSES),
    ("arg_domain", ARG_DOMAINS),
    ("error_kind", ERROR_KINDS),
    ("witness_bucket", WITNESS_BUCKETS),
)
EXTENDED_FIELD_TABLES: tuple[tuple[str, tuple[str, ...]], ...] = TYPED_FIELD_TABLES + (
    ("fallback_policy", FALLBACK_POLICIES),
    ("boundary_mode", BOUNDARY_MODES),
)

TYPED_FIELD_INDEX = {name: i for i, (name, _) in enumerate(TYPED_FIELD_TABLES)}
TYPED_VALUE_INDEX = {name: {val: j for j, val in enumerate(vals)} for name, vals in EXTENDED_FIELD_TABLES}


@dataclass(frozen=True)
class WirePacket:
    channel_kind: str
    wire_bytes: bytes
    payload_bits: int
    framing_bits: int
    padding_bits: int
    total_wire_bits: int
    meta: dict[str, Any]


def encode_silence() -> WirePacket:
    """True 0-bit silence baseline (0 payload, 0 framing, 0 padding, 0 wire bits)."""
    return WirePacket("silence", b"", 0, 0, 0, 0, {})


def decode_silence(wire_bytes: bytes) -> None:
    if wire_bytes:
        raise ValueError(f"silence packet must be empty, got {len(wire_bytes)} B")
    return None


def encode_fixed_symbols(symbols: list[int], arity: int, fixed_length: int) -> WirePacket:
    """Exact fixed-length hard-integer symbol packet (0 EOS framing bits, exact byte padding)."""
    if arity < 2 or (arity & (arity - 1)) != 0:
        raise ValueError(f"arity must be a power of 2 >= 2, got {arity}")
    bps = arity.bit_length() - 1
    if len(symbols) != fixed_length:
        raise ValueError(f"expected exactly {fixed_length} symbols, got {len(symbols)}")
    acc = 0
    for idx, s in enumerate(symbols):
        if not isinstance(s, int) or isinstance(s, bool) or not (0 <= s < arity):
            raise ValueError(f"symbol[{idx}]={s!r} outside [0, {arity - 1}]")
        acc = (acc << bps) | s
    payload_bits = fixed_length * bps
    nbytes = (payload_bits + 7) // 8
    total_wire_bits = nbytes * 8
    padding_bits = total_wire_bits - payload_bits
    wire_bytes = (acc << padding_bits).to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind=f"fixed_{fixed_length}x{arity}",
        wire_bytes=wire_bytes,
        payload_bits=payload_bits,
        framing_bits=0,
        padding_bits=padding_bits,
        total_wire_bits=total_wire_bits,
        meta={"arity": arity, "fixed_length": fixed_length, "bits_per_symbol": bps},
    )


def decode_fixed_symbols(wire_bytes: bytes, arity: int, fixed_length: int) -> list[int]:
    bps = arity.bit_length() - 1
    payload_bits = fixed_length * bps
    nbytes = (payload_bits + 7) // 8
    if len(wire_bytes) != nbytes:
        raise ValueError(f"expected {nbytes} wire bytes, got {len(wire_bytes)}")
    padding_bits = nbytes * 8 - payload_bits
    packed = int.from_bytes(wire_bytes, byteorder="big")
    if padding_bits > 0 and (packed & ((1 << padding_bits) - 1)) != 0:
        raise ValueError("non-zero padding bits detected")
    acc = packed >> padding_bits
    mask = (1 << bps) - 1
    out = [0] * fixed_length
    for idx in range(fixed_length - 1, -1, -1):
        out[idx] = acc & mask
        acc >>= bps
    return out


def canonicalize_typed_facts(facts: list[tuple[str, str]]) -> list[tuple[str, str]]:
    seen: dict[str, set[str]] = {}
    for field, val in facts:
        if field not in TYPED_FIELD_INDEX:
            raise ValueError(f"unknown coarse typed fact field: {field!r}")
        if val not in TYPED_VALUE_INDEX[field]:
            raise ValueError(f"unknown value {val!r} for field {field!r}")
        seen.setdefault(field, set()).add(val)
    ordered: list[tuple[str, str]] = []
    for fname, vals in TYPED_FIELD_TABLES:
        for v in vals:
            if v in seen.get(fname, set()):
                ordered.append((fname, v))
    return ordered


def encode_typed_facts(facts: list[tuple[str, str]], *, max_payload_bits: int = 20) -> WirePacket:
    """Canonically sorted & deduplicated coarse typed-fact set (`3`-bit count frame + `5`-bit atoms)."""
    canon = canonicalize_typed_facts(facts)
    framing_bits = 3
    payload_bits = 5 * len(canon)
    info_bits = framing_bits + payload_bits
    if info_bits > max_payload_bits:
        raise ValueError(f"typed fact set requires {info_bits} bits > budget {max_payload_bits}")
    acc = len(canon)
    for field, val in canon:
        code = (TYPED_FIELD_INDEX[field] << 3) | TYPED_VALUE_INDEX[field][val]
        acc = (acc << 5) | code
    nbytes = (info_bits + 7) // 8
    total_wire_bits = nbytes * 8
    padding_bits = total_wire_bits - info_bits
    wire_bytes = (acc << padding_bits).to_bytes(nbytes, byteorder="big")
    return WirePacket(
        channel_kind="typed_fact_set",
        wire_bytes=wire_bytes,
        payload_bits=payload_bits,
        framing_bits=framing_bits,
        padding_bits=padding_bits,
        total_wire_bits=total_wire_bits,
        meta={"fact_count": len(canon), "canonical_facts": canon},
    )


def decode_typed_facts(wire_bytes: bytes) -> list[tuple[str, str]]:
    if not wire_bytes:
        raise ValueError("empty typed fact packet")
    total_bits = len(wire_bytes) * 8
    raw = int.from_bytes(wire_bytes, byteorder="big")
    count = raw >> (total_bits - 3)
    used_bits = 3 + 5 * count
    if used_bits > total_bits:
        raise ValueError("truncated typed fact packet")
    pad_bits = total_bits - used_bits
    if pad_bits > 0 and (raw & ((1 << pad_bits) - 1)) != 0:
        raise ValueError("non-zero padding bits")
    body = raw >> pad_bits
    codes: list[int] = []
    for _ in range(count):
        codes.append(body & 0x1F)
        body >>= 5
    codes.reverse()
    out: list[tuple[str, str]] = []
    prev = (-1, -1)
    for code in codes:
        fid, vid = (code >> 3) & 0x3, code & 0x7
        fname, table = TYPED_FIELD_TABLES[fid]
        if vid >= len(table) or (fid, vid) <= prev:
            raise ValueError("invalid or non-canonical typed fact packet")
        prev = (fid, vid)
        out.append((fname, table[vid]))
    return out


def encode_fixed_typed_record(
    fault_class: str, arg_domain: str, error_kind: str, witness_bucket: str
) -> WirePacket:
    """Complete 4-field fixed typed record: 10 payload bits + 0 frame + 6 pad = 16 wire bits (zero omission)."""
    acc = (
        (TYPED_VALUE_INDEX["fault_class"][fault_class] << 7)
        | (TYPED_VALUE_INDEX["arg_domain"][arg_domain] << 4)
        | (TYPED_VALUE_INDEX["error_kind"][error_kind] << 2)
        | TYPED_VALUE_INDEX["witness_bucket"][witness_bucket]
    )
    wire_bytes = (acc << 6).to_bytes(2, byteorder="big")
    return WirePacket(
        channel_kind="typed_record_10b",
        wire_bytes=wire_bytes,
        payload_bits=10,
        framing_bits=0,
        padding_bits=6,
        total_wire_bits=16,
        meta={"fault_class": fault_class, "arg_domain": arg_domain, "error_kind": error_kind, "witness_bucket": witness_bucket},
    )


def decode_fixed_typed_record(wire_bytes: bytes) -> dict[str, str]:
    if len(wire_bytes) != 2:
        raise ValueError(f"expected 2 bytes, got {len(wire_bytes)}")
    raw = int.from_bytes(wire_bytes, byteorder="big")
    if (raw & 0x3F) != 0:
        raise ValueError("non-zero padding bits")
    acc = raw >> 6
    return {
        "fault_class": FAULT_CLASSES[(acc >> 7) & 0x7],
        "arg_domain": ARG_DOMAINS[(acc >> 4) & 0x7],
        "error_kind": ERROR_KINDS[(acc >> 2) & 0x3],
        "witness_bucket": WITNESS_BUCKETS[acc & 0x3],
    }


def encode_extended_typed_record(
    fault_class: str,
    arg_domain: str,
    error_kind: str,
    witness_bucket: str,
    fallback_policy: str,
    boundary_mode: str,
) -> WirePacket:
    """Stronger domain-general 6-field fixed record: 3+3+2+2+3+3 = 16 payload bits, 0 frame, 0 pad = 16 wire bits."""
    acc = (
        (TYPED_VALUE_INDEX["fault_class"][fault_class] << 13)
        | (TYPED_VALUE_INDEX["arg_domain"][arg_domain] << 10)
        | (TYPED_VALUE_INDEX["error_kind"][error_kind] << 8)
        | (TYPED_VALUE_INDEX["witness_bucket"][witness_bucket] << 6)
        | (TYPED_VALUE_INDEX["fallback_policy"][fallback_policy] << 3)
        | TYPED_VALUE_INDEX["boundary_mode"][boundary_mode]
    )
    wire_bytes = acc.to_bytes(2, byteorder="big")
    return WirePacket(
        channel_kind="typed_extended_16b",
        wire_bytes=wire_bytes,
        payload_bits=16,
        framing_bits=0,
        padding_bits=0,
        total_wire_bits=16,
        meta={
            "fault_class": fault_class,
            "arg_domain": arg_domain,
            "error_kind": error_kind,
            "witness_bucket": witness_bucket,
            "fallback_policy": fallback_policy,
            "boundary_mode": boundary_mode,
        },
    )


def decode_extended_typed_record(wire_bytes: bytes) -> dict[str, str]:
    if len(wire_bytes) != 2:
        raise ValueError(f"expected 2 bytes, got {len(wire_bytes)}")
    acc = int.from_bytes(wire_bytes, byteorder="big")
    return {
        "fault_class": FAULT_CLASSES[(acc >> 13) & 0x7],
        "arg_domain": ARG_DOMAINS[(acc >> 10) & 0x7],
        "error_kind": ERROR_KINDS[(acc >> 8) & 0x3],
        "witness_bucket": WITNESS_BUCKETS[(acc >> 6) & 0x3],
        "fallback_policy": FALLBACK_POLICIES[(acc >> 3) & 0x7],
        "boundary_mode": BOUNDARY_MODES[acc & 0x7],
    }


def encode_concise_text(text: str, *, max_bytes: int | None = None) -> WirePacket:
    """UTF-8 concise text baseline with explicit 1-byte length framing."""
    raw = text.encode("utf-8")
    if max_bytes is not None and len(raw) > max_bytes:
        raise ValueError(f"text length {len(raw)} B exceeds max_bytes={max_bytes}")
    if len(raw) > 255:
        raise ValueError("text length exceeds 1-byte length frame")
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
        raise ValueError("text frame length mismatch")
    return wire_bytes[1:].decode("utf-8")
