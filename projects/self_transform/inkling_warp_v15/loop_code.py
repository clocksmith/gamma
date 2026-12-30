"""Codec, row mapping, and budget guards for single-visit expert-score edits."""
from hashlib import sha256
import math
from pathlib import Path
import struct

from factors import GRID, SCALE, decode as decode_odd1
from half_code import SOURCES as JOINT_SOURCES, energy
from offset_code import encode as encode_joint

HERE = Path(__file__).resolve().parent
TRACE = (*range(6), *list(range(6, 18)) * 3, *range(18, 24))
VISITS = {2: (0, 12), 3: (12, 24)}
SLOTS = {2: (18, 30), 3: (30, 42)}
JOINT_PACKETS = ('blend01_calibrated.bin', 'orders01_logit2.bin', 'orders01_logit3.bin')
PRIORITY = ('primary_v3', 'primary_v2', 'equal_v3', 'equal_v2')
POLICIES = {
    'primary_v3': ('primary', 3),
    'primary_v2': ('primary', 2),
    'equal_v3': ('equal', 3),
    'equal_v2': ('equal', 2),
}

BUDGET_S = 3600.0
CLEANUP_RESERVE_S = 90.0
EST_STARTUP_S = 40.0
EST_FIRST_VISIT_S = 960.0
EST_REPEAT_PRIMARY_S = 780.0
EST_REPEAT_EQUAL_S = 620.0
EST_DECODE_ARM_S = 190.0

ZERO_FLOAT_ROW = b'\x00' * (128 * 4)
ZERO_QUANT_ROW = struct.pack('<h128b', 0, *([0] * 128))
FLOAT_HEADER = struct.pack('<4sBBH', b'S15P', 6, 3, 12288)
SL15_HEADER = struct.Struct('<4sBBHff')


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def visit_bounds(visit):
    check(visit in VISITS, 'visit')
    return VISITS[visit]


def inactive_bounds(visit):
    check(visit in VISITS, 'visit')
    return VISITS[3 if visit == 2 else 2]


def visit_rows(visit):
    return range(*visit_bounds(visit))


def inactive_rows(visit):
    return range(*inactive_bounds(visit))


def visit_slots(visit):
    check(visit in SLOTS, 'visit')
    return range(*SLOTS[visit])


def inactive_slots(visit):
    check(visit in SLOTS, 'visit')
    return range(*SLOTS[3 if visit == 2 else 2])


def check_zero_rows(rows, visit):
    check(len(rows) == 24, 'row count')
    inactive = set(inactive_rows(visit))
    for i, row in enumerate(rows):
        check(len(row) == 128, 'row width')
        for val in row:
            check(math.isfinite(val), 'nonfinite value')
            if i in inactive:
                check(val == 0.0, 'inactive rows nonzero')


def check_float_packet(blob, visit):
    check(
        len(blob) == 12328
        and blob[:8] == FLOAT_HEADER
        and sha256(blob[:-32]).digest() == blob[-32:],
        'float packet',
    )
    rows = list(struct.iter_unpack('<128f', blob[8:-32]))
    check(len(rows) == 24, 'row count')
    inactive = set(inactive_rows(visit))
    for i, row in enumerate(rows):
        check(all(map(math.isfinite, row)), 'nonfinite row')
        if i in inactive:
            offset = 8 + i * 512
            check(blob[offset:offset + 512] == ZERO_FLOAT_ROW, 'inactive float bytes nonzero')
            check(all(z == 0.0 for z in row), 'inactive rows nonzero')
    return rows


def quantize_rows(source, visit):
    rows = check_float_packet(source, visit)
    inactive = set(inactive_rows(visit))
    body = bytearray()
    for i, row in enumerate(rows):
        if i in inactive:
            body += ZERO_QUANT_ROW
            continue
        peak = max(map(abs, row))
        check(peak > 0.0, 'zero active row')
        k = math.ceil(math.log2(peak / 127))
        check(-24 <= k <= 0, 'range')
        words = [round(z * 2**-k) for z in row]
        check(max(map(abs, words)) <= 127, 'rounding')
        body += struct.pack('<h128b', k, *words)
    check(len(body) == 24 * 130, 'body size')
    return bytes(body)


def _unpack_quant_body(body, visit):
    check(len(body) == 24 * 130, 'body size')
    inactive = set(inactive_rows(visit))
    rows = []
    for i, (scale, *qs) in enumerate(struct.iter_unpack('<h128b', body)):
        check(-24 <= scale <= 0 and min(qs) >= -127, 'coefficients')
        if i in inactive:
            check(scale == 0 and all(q == 0 for q in qs), 'inactive rows nonzero')
        rows.append([q * 2.**scale for q in qs])
    check_zero_rows(rows, visit)
    return rows


def encode_primary(source, visit, order_gain, mix_gain):
    check((order_gain, mix_gain) in GRID, 'grid')
    header = struct.pack('<4sBBH', b'ODD1', SCALE.index(order_gain), SCALE.index(mix_gain), 3072)
    data = header + quantize_rows(source, visit)
    packet = data + sha256(data).digest()
    check(decode_odd1(packet)[1:] == (order_gain, mix_gain), 'odd1 roundtrip')
    check(decode_packet(packet, visit)[1:] == (order_gain, mix_gain), 'primary roundtrip')
    return packet


def target_norm(order, receipts=None):
    check(order in (1, 2, 3), 'order')
    root = HERE / 'receipts' if receipts is None else Path(receipts)
    src = (root / JOINT_SOURCES[order - 1]).read_bytes()
    pkt = (root / JOINT_PACKETS[order - 1]).read_bytes()
    check(encode_joint(src, 1.5, 1.5) == pkt, 'joint packet parity')
    rows, a, b = decode_odd1(pkt)
    check((a, b) == (1.5, 1.5), 'joint gains')
    return 1.5 * math.sqrt(energy(rows))


def encode_equal(source, visit, target):
    check(math.isfinite(target) and target > 0.0, 'target norm')
    body = quantize_rows(source, visit)
    rows = _unpack_quant_body(body, visit)
    single_norm = math.sqrt(energy(rows))
    check(single_norm > 0.0, 'zero single norm')
    gain = struct.unpack('<f', struct.pack('<f', target / single_norm))[0]
    check(math.isfinite(gain) and gain > 0.0, 'equal gain')
    rel_sq_err = abs((gain * single_norm / target) ** 2 - 1.0)
    check(rel_sq_err <= 1e-6, 'equal norm tolerance')
    data = SL15_HEADER.pack(b'SL15', visit, 24, 128, gain, gain) + body
    packet = data + sha256(data).digest()
    dec_rows, ga, gb = decode_packet(packet, visit)
    check(ga == gb == gain, 'equal roundtrip')
    check(abs((ga * math.sqrt(energy(dec_rows)) / target) ** 2 - 1.0) <= 1e-6, 'decoded norm tolerance')
    return packet


def decode_packet(packet, visit):
    check(visit in VISITS, 'visit')
    magic = packet[:4]
    if magic == b'ODD1':
        rows, a, b = decode_odd1(packet)
        checked_rows = _unpack_quant_body(packet[8:-32], visit)
        check(rows == checked_rows, 'odd1 decode mismatch')
        return rows, a, b
    if magic == b'SL15':
        check(len(packet) == 3168 and sha256(packet[:-32]).digest() == packet[-32:], 'sl15 record')
        tag, hdr_visit, count, width, a, b = SL15_HEADER.unpack_from(packet)
        check((tag, hdr_visit, count, width) == (b'SL15', visit, 24, 128), 'sl15 header')
        check(
            math.isfinite(a) and math.isfinite(b) and a >= 0.0 and b >= 0.0 and (a > 0.0 or b > 0.0),
            'sl15 gains',
        )
        rows = _unpack_quant_body(packet[16:-32], visit)
        return rows, a, b
    raise ValueError('packet magic')


def remaining_budget(budget, spent, elapsed):
    check(math.isfinite(budget) and budget > 0.0, 'budget')
    check(math.isfinite(spent) and spent >= 0.0, 'spent')
    check(math.isfinite(elapsed) and elapsed >= 0.0, 'elapsed')
    return budget - (spent + elapsed)


def can_start(budget, spent, elapsed, needed, reserve=CLEANUP_RESERVE_S):
    check(math.isfinite(needed) and needed >= 0.0, 'needed')
    check(math.isfinite(reserve) and reserve >= 0.0, 'reserve')
    return remaining_budget(budget, spent, elapsed) >= needed + reserve


def repeat_estimate(policy_kind):
    check(policy_kind in ('primary', 'equal'), 'policy kind')
    return EST_REPEAT_PRIMARY_S if policy_kind == 'primary' else EST_REPEAT_EQUAL_S
