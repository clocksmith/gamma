#!/usr/bin/env python3
"""Pinned wire channels with serialized-byte cost accounting and strict canonicality rejection.

Core invariants:
  1. The harness owns channel framing, validation, and byte-length accounting.
  2. Wire cost is derived EXCLUSIVELY from `len(wire_bytes) * 8` after canonical validation.
     Sender-declared bit or byte counts are never accepted.
  3. Every arm is pinned to one `ChannelSpec`. Any packet that violates the pinned channel
     (wrong type, wrong channel tag, wrong byte length, non-zero padding bits, out-of-range
     symbols, or non-canonical structure) is REJECTED and counted as FAIL in the denominator.
  4. Comparisons under `<= 24` wire bits must state "same 24-bit cap" rather than "equal
     transmitted cost" unless measured serialized byte lengths actually match.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


class NonCanonicalPacketError(ValueError):
    """Raised when serialized wire bytes fail the pinned channel's canonical grammar."""


@dataclass(frozen=True)
class ChannelSpec:
    name: str
    channel_tag: int           # 4-bit pinned channel identifier stored in framing header (when framed)
    payload_bits: int          # Semantic payload bits
    framing_bits: int          # Explicit framing bits (e.g. 4-bit channel tag)
    padding_bits: int          # Zero-enforced padding bits to reach whole bytes
    exact_byte_len: int        # Exact required serialized length: len(wire_bytes)
    symbol_count: int = 0      # Number of symbols (for symbol-tuple channels)
    alphabet_size: int = 0     # Alphabet size per symbol (for symbol-tuple channels)

    @property
    def exact_wire_bits(self) -> int:
        return self.exact_byte_len * 8

    def verify_math(self) -> None:
        if self.payload_bits + self.framing_bits + self.padding_bits != self.exact_wire_bits:
            raise ValueError(
                f"ChannelSpec {self.name}: {self.payload_bits}+{self.framing_bits}+"
                f"{self.padding_bits} != {self.exact_wire_bits}"
            )
        if not (0 <= self.channel_tag < 16):
            raise ValueError(f"ChannelSpec {self.name}: channel_tag must be 4-bit")


# Pinned channel registry (all bit budgets verified against exact serialized byte length)
CHANNEL_SILENCE_0B = ChannelSpec(
    name="silence_0b",
    channel_tag=0x0,
    payload_bits=0,
    framing_bits=0,
    padding_bits=0,
    exact_byte_len=0,
)
CHANNEL_SYM_1X4_8B = ChannelSpec(
    name="sym_1x4_wire8b",
    channel_tag=0x1,
    payload_bits=2,
    framing_bits=4,
    padding_bits=2,
    exact_byte_len=1,
    symbol_count=1,
    alphabet_size=4,
)
CHANNEL_SYM_2X4_8B = ChannelSpec(
    name="sym_2x4_wire8b",
    channel_tag=0x2,
    payload_bits=4,
    framing_bits=4,
    padding_bits=0,
    exact_byte_len=1,
    symbol_count=2,
    alphabet_size=4,
)
CHANNEL_PREDICATE_12B_WIRE16B = ChannelSpec(
    name="predicate_12b_wire16b",
    channel_tag=0x3,
    payload_bits=12,
    framing_bits=4,
    padding_bits=0,
    exact_byte_len=2,
)
CHANNEL_WITNESS_20B_WIRE24B = ChannelSpec(
    name="witness_20b_wire24b",
    channel_tag=0x4,
    payload_bits=20,
    framing_bits=4,
    padding_bits=0,
    exact_byte_len=3,
)
CHANNEL_SYM_5X16_WIRE24B = ChannelSpec(
    name="sym_5x16_wire24b",
    channel_tag=0x5,
    payload_bits=20,
    framing_bits=4,
    padding_bits=0,
    exact_byte_len=3,
    symbol_count=5,
    alphabet_size=16,
)
CHANNEL_SYM_4X32_WIRE24B = ChannelSpec(
    name="sym_4x32_wire24b",
    channel_tag=0x6,
    payload_bits=20,
    framing_bits=4,
    padding_bits=0,
    exact_byte_len=3,
    symbol_count=4,
    alphabet_size=32,
)
CHANNEL_TEXT_24B = ChannelSpec(
    name="concise_text_cap24b",
    channel_tag=0x7,
    payload_bits=16,
    framing_bits=8,
    padding_bits=0,
    exact_byte_len=3,
)

ALL_CHANNELS: dict[str, ChannelSpec] = {
    c.name: c
    for c in (
        CHANNEL_SILENCE_0B,
        CHANNEL_SYM_1X4_8B,
        CHANNEL_SYM_2X4_8B,
        CHANNEL_PREDICATE_12B_WIRE16B,
        CHANNEL_WITNESS_20B_WIRE24B,
        CHANNEL_SYM_5X16_WIRE24B,
        CHANNEL_SYM_4X32_WIRE24B,
        CHANNEL_TEXT_24B,
    )
}
for _ch in ALL_CHANNELS.values():
    _ch.verify_math()


def _bits_per_symbol(alphabet_size: int) -> int:
    if alphabet_size <= 0 or (alphabet_size & (alphabet_size - 1)) != 0:
        raise ValueError(f"alphabet_size must be a power of 2, got {alphabet_size}")
    return alphabet_size.bit_length() - 1


def encode_silence() -> bytes:
    return b""


def encode_symbols(channel: ChannelSpec, symbols: tuple[int, ...] | list[int]) -> bytes:
    """Canonically pack `channel.symbol_count` symbols into `channel.exact_byte_len` bytes.

    Bit layout (MSB-first):
      [4-bit channel_tag] [symbol_0] ... [symbol_{k-1}] [zero padding bits]
    """
    if channel.symbol_count <= 0 or channel.alphabet_size <= 0:
        raise ValueError(f"Channel {channel.name} is not a symbol channel")
    if len(symbols) != channel.symbol_count:
        raise NonCanonicalPacketError(
            f"{channel.name}: expected {channel.symbol_count} symbols, got {len(symbols)}"
        )
    bps = _bits_per_symbol(channel.alphabet_size)
    acc = channel.channel_tag & 0xF
    for sym in symbols:
        if not isinstance(sym, int) or isinstance(sym, bool) or not (0 <= sym < channel.alphabet_size):
            raise NonCanonicalPacketError(
                f"{channel.name}: symbol {sym!r} out of range [0, {channel.alphabet_size - 1}]"
            )
        acc = (acc << bps) | sym
    if channel.padding_bits:
        acc <<= channel.padding_bits
    return acc.to_bytes(channel.exact_byte_len, "big")


def decode_symbols(channel: ChannelSpec, wire_bytes: bytes) -> tuple[int, ...]:
    """Validate and decode a pinned symbol-channel packet strictly from serialized bytes."""
    validate_wire_packet(channel, wire_bytes)
    bps = _bits_per_symbol(channel.alphabet_size)
    val = int.from_bytes(wire_bytes, "big")
    if channel.padding_bits:
        val >>= channel.padding_bits
    mask = (1 << bps) - 1
    syms: list[int] = []
    for _ in range(channel.symbol_count):
        syms.append(val & mask)
        val >>= bps
    syms.reverse()
    return tuple(syms)


def encode_bitmask_payload(channel: ChannelSpec, bitmask: int) -> bytes:
    """Canonically pack an integer `bitmask` of width `channel.payload_bits` into framed bytes."""
    if channel.exact_byte_len == 0:
        raise ValueError("Cannot pack bitmask into 0-byte silence channel")
    if not isinstance(bitmask, int) or isinstance(bitmask, bool):
        raise NonCanonicalPacketError(f"{channel.name}: bitmask must be int")
    max_val = (1 << channel.payload_bits) - 1
    if not (0 <= bitmask <= max_val):
        raise NonCanonicalPacketError(
            f"{channel.name}: bitmask {bitmask} out of range [0, {max_val}]"
        )
    acc = ((channel.channel_tag & 0xF) << channel.payload_bits) | bitmask
    if channel.padding_bits:
        acc <<= channel.padding_bits
    return acc.to_bytes(channel.exact_byte_len, "big")


def decode_bitmask_payload(channel: ChannelSpec, wire_bytes: bytes) -> int:
    """Validate and decode an integer bitmask payload strictly from serialized bytes."""
    validate_wire_packet(channel, wire_bytes)
    val = int.from_bytes(wire_bytes, "big")
    if channel.padding_bits:
        val >>= channel.padding_bits
    return val & ((1 << channel.payload_bits) - 1)


def encode_text_cap24b(text: str) -> bytes:
    """Pack up to 2 ASCII characters into 3 bytes: [tag:4b | len:4b] [b0] [b1] (0-padded)."""
    if not isinstance(text, str):
        raise NonCanonicalPacketError("concise_text_cap24b: expected str")
    raw = text.encode("ascii")
    if len(raw) > 2:
        raise NonCanonicalPacketError(f"concise_text_cap24b: length {len(raw)} > 2 bytes")
    if any(b == 0 for b in raw):
        raise NonCanonicalPacketError("concise_text_cap24b: NUL byte forbidden inside text")
    hdr = ((CHANNEL_TEXT_24B.channel_tag & 0xF) << 4) | (len(raw) & 0xF)
    padded = raw + b"\x00" * (2 - len(raw))
    return bytes([hdr]) + padded


def decode_text_cap24b(wire_bytes: bytes) -> str:
    validate_wire_packet(CHANNEL_TEXT_24B, wire_bytes)
    length = wire_bytes[0] & 0xF
    return wire_bytes[1 : 1 + length].decode("ascii")


def validate_wire_packet(channel: ChannelSpec, wire_bytes: Any) -> dict[str, int]:
    """Enforce pinned channel canonicality strictly from serialized bytes.

    Returns measured wire accounting derived exclusively from `len(wire_bytes)`.
    Raises `NonCanonicalPacketError` on ANY deviation.
    """
    if not isinstance(wire_bytes, (bytes, bytearray)):
        raise NonCanonicalPacketError(
            f"{channel.name}: wire packet must be bytes, got {type(wire_bytes).__name__}"
        )
    raw = bytes(wire_bytes)
    if len(raw) != channel.exact_byte_len:
        raise NonCanonicalPacketError(
            f"{channel.name}: expected exactly {channel.exact_byte_len} bytes "
            f"({channel.exact_wire_bits} wire bits), got {len(raw)} bytes ({len(raw) * 8} bits)"
        )
    if channel.exact_byte_len == 0:
        return {
            "measured_wire_bytes": 0,
            "measured_wire_bits": 0,
            "payload_bits": 0,
            "framing_bits": 0,
            "padding_bits": 0,
        }

    # Check pinned 4-bit channel header tag
    tag = (raw[0] >> 4) & 0xF
    if tag != channel.channel_tag:
        raise NonCanonicalPacketError(
            f"{channel.name}: channel tag mismatch (expected 0x{channel.channel_tag:x}, got 0x{tag:x})"
        )

    # Check zero-enforced trailing padding bits
    if channel.padding_bits > 0:
        val = int.from_bytes(raw, "big")
        pad_mask = (1 << channel.padding_bits) - 1
        if (val & pad_mask) != 0:
            raise NonCanonicalPacketError(
                f"{channel.name}: non-zero trailing padding bits detected (0x{val & pad_mask:x})"
            )

    # Extra canonicality rules for concise text channel
    if channel.name == CHANNEL_TEXT_24B.name:
        length = raw[0] & 0xF
        if length > 2:
            raise NonCanonicalPacketError(f"{channel.name}: invalid length nibble {length} > 2")
        payload_slice = raw[1 : 1 + length]
        pad_slice = raw[1 + length :]
        if any(b != 0 for b in pad_slice):
            raise NonCanonicalPacketError(f"{channel.name}: non-zero trailing padding bytes")
        if any(b == 0 or b >= 128 for b in payload_slice):
            raise NonCanonicalPacketError(f"{channel.name}: non-ASCII or NUL byte in payload")

    measured_bytes = len(raw)
    return {
        "measured_wire_bytes": measured_bytes,
        "measured_wire_bits": measured_bytes * 8,
        "payload_bits": channel.payload_bits,
        "framing_bits": channel.framing_bits,
        "padding_bits": channel.padding_bits,
    }


def format_wire_cap_label(wire_bits_by_arm: dict[str, float], cap_bits: int = 24) -> str:
    """Enforce accurate wording: say 'same N-bit cap' unless measured wire bits match."""
    vals = {round(v, 6) for v in wire_bits_by_arm.values()}
    if len(vals) == 1:
        only = next(iter(vals))
        return f"equal measured transmitted cost ({only:g} wire bits, cap <= {cap_bits} bits)"
    return f"same {cap_bits}-bit cap (measured serialized wire bits differ across arms)"
