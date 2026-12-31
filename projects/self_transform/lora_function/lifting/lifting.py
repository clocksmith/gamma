"""Truly one-to-one nonlinear reversible transformations on stored quantized, float32, and BF16 weights.

Implements five exact integer-reversible operators in one self-describing binary container (STTL v3
with grid_mode, dither flag, scale_factor, phase_shift, stored exact-odd int16 lookup tables, full
byte accounting, and SHA-256 integrity check). Every operator is strictly 1:1 bijective with explicit
algebraic inverse, strict overflow rejection (never clipping), atomic rollback across matrices, and
preservation of -0.0 / off-grid / Inf / NaN bit patterns:

  1. Subspace + local coupled transcendental Feistel lifting (sin, tanh, atan; free or strict-odd c=0):
       W_A' = W_A + step(scale * sum_m a_m * LUT[phase(W_B)])
       W_B' = W_B + step(scale * sum_m b_m * LUT[phase(W_A')])
     using stored int16 LUTs (256 periodic for sin; 257 dyadic over [-8, +8] for tanh/atan with
     lut[128] == 0) and associative int64 projections.
  2. Direct Free-Phase control (same stored int16 LUT on direct offsets r_i + g_j + c + phase_shift).
  3. Matched-byte Translation: additive row+column quantized shift on the same integer grid.
  4. Matched-byte Rotation: exact 3-shear Paeth/lifting Givens rotation on pairs (W_A, W_B); rejects
     any angle >= pi/2 - 1e-4 or weight overflow (never clips).
  5. Matched-byte Quantized LoRA: quantized low-rank B @ A at 1, 2, 4, or 8 bits.

Supported exact grids (encoded in the packet header so undo needs ONLY edited weights + packet):
  - 'int': arbitrary signed integer grid [qmin, qmax].
  - 'float32': IEEE-754 float32 uniform 2^-23 grid in (-2, +2), preserving -0.0 and off-grid pairs.
  - 'bf16_ulp': in-place IEEE-754 bfloat16 signed ULP-ordinal bijection u in [-32639, +32639]
    (0 extra persistent weight RAM vs float32 storage; transient per-matrix chunked work buffers).

Pure Python 3 standard library reference implementation plus optional row-chunked PyTorch backend.
Both backends use identical left-to-right IEEE-754 float64 addition order and exact int64 lifting
projections; for cross-process exactness, pair put and take on the same backend (especially for
rotation, which uses libm tan/sin).
"""
from array import array
from hashlib import sha256
import math
import struct

GRID = 1 << 23
FLOAT32_QMAX = (2 * GRID) - 1
BF16_ULP_MAX = 32639  # 0x7F7F: exact signed ordinal range [-32639, +32639] for finite non-(-0.0) BF16
MAGIC = b'STTL'
VERSION = 3

GRID_INT = 0
GRID_FLOAT32 = 1
GRID_BF16_ULP = 2
GRID_NAME_TO_ID = {'int': GRID_INT, 'float32': GRID_FLOAT32, 'bf16_ulp': GRID_BF16_ULP}
GRID_ID_TO_NAME = {v: k for k, v in GRID_NAME_TO_ID.items()}

FLAG_DITHER = 1

LUT_SIZE_SIN = 256
LUT_SIZE_ODD = 257  # exact center bin i=128 -> x=0.0 -> lut[128]==0, exact dyadic step 16/256=0.0625
LUT_SCALE = 16384   # int16 fixed-point scale: 16384 == 1.0 (atan max pi/2 ~ 25736 <= 32767)
LUT_DOMAIN = 8.0    # bounded input domain [-8, +8] for tanh/atan LUT; |arg| > 8 raises OverflowError (never clips)

OP_LIFTING_SIN = 0
OP_LIFTING_TANH = 1
OP_LIFTING_ATAN = 2
OP_LIFTING_SIN_ODD = 3
OP_LIFTING_TANH_ODD = 4
OP_LIFTING_ATAN_ODD = 5
OP_FREE_PHASE_SIN = 6
OP_FREE_PHASE_TANH = 7
OP_FREE_PHASE_ATAN = 8
OP_TRANSLATION = 9
OP_ROTATION = 10
OP_LORA = 11

OP_NAME_TO_ID = {
    'lifting_sin': OP_LIFTING_SIN,
    'lifting_tanh': OP_LIFTING_TANH,
    'lifting_atan': OP_LIFTING_ATAN,
    'lifting_sin_odd': OP_LIFTING_SIN_ODD,
    'lifting_tanh_odd': OP_LIFTING_TANH_ODD,
    'lifting_atan_odd': OP_LIFTING_ATAN_ODD,
    'free_phase_sin': OP_FREE_PHASE_SIN,
    'free_phase_tanh': OP_FREE_PHASE_TANH,
    'free_phase_atan': OP_FREE_PHASE_ATAN,
    'translation': OP_TRANSLATION,
    'rotation': OP_ROTATION,
    'lora': OP_LORA,
}
OP_ID_TO_NAME = {v: k for k, v in OP_NAME_TO_ID.items()}
LIFTING_OPS = frozenset({
    'lifting_sin', 'lifting_tanh', 'lifting_atan',
    'lifting_sin_odd', 'lifting_tanh_odd', 'lifting_atan_odd',
})
FREE_PHASE_OPS = frozenset({'free_phase_sin', 'free_phase_tanh', 'free_phase_atan'})
SIN_OPS = frozenset({'lifting_sin', 'lifting_sin_odd', 'free_phase_sin'})
LUT_OPS = LIFTING_OPS | FREE_PHASE_OPS

# 21-byte self-describing header:
# magic, version, op_id, bits, grid_id, flags, matrix_count, lut_size, scale_factor, phase_shift
HEAD_STRUCT = struct.Struct('<4sBBBBBHHff')
SITE_HEADER = struct.Struct('<HHHBx')    # site_id, rows, cols, channels, pad
SCALAR_F32 = struct.Struct('<f')
HALF_CHAN_META = struct.Struct('<fff')   # a, w_local, c
FREE_CHAN_META = struct.Struct('<ff')    # a, c


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def round_half_even(x):
    """Deterministic Python/IEEE round-to-nearest-even integer matching torch.round()."""
    return int(round(x))


def float32_round(x):
    """Round a Python float to exact IEEE-754 binary32."""
    return struct.unpack('<f', struct.pack('<f', x))[0]


def is_neg_zero(x):
    return x == 0.0 and math.copysign(1.0, x) < 0.0


def f32_to_bf16_bits(x):
    """Round float to exact IEEE-754 bfloat16 uint16 bit pattern (round-to-nearest-even)."""
    u32 = struct.unpack('<I', struct.pack('<f', x))[0]
    if (u32 & 0x7FFFFFFF) > 0x7F800000:
        return ((u32 >> 16) | 0x0040) & 0xFFFF
    lsb = (u32 >> 16) & 1
    return ((u32 + 0x7FFF + lsb) >> 16) & 0xFFFF


def bf16_bits_to_f32(b16):
    """Convert uint16 bfloat16 bit pattern to exact IEEE-754 float32."""
    return struct.unpack('<f', struct.pack('<I', (int(b16) & 0xFFFF) << 16))[0]


def bf16_bits_to_ulp(b16):
    """Map finite non-(-0.0) BF16 uint16 bits 1-to-1 to signed ordinal u in [-32639, +32639]; None for -0.0/Inf/NaN."""
    b = int(b16) & 0xFFFF
    if b == 0x8000 or (b & 0x7F80) == 0x7F80:
        return None
    return -(b & 0x7FFF) if (b & 0x8000) else b


def ulp_to_bf16_bits(u):
    """Exact inverse of bf16_bits_to_ulp; strictly raises OverflowError outside [-32639, +32639] (never clips)."""
    if u < -BF16_ULP_MAX or u > BF16_ULP_MAX:
        raise OverflowError(f'BF16 ULP ordinal out of finite range: {u} (never clip)')
    return (0x8000 | (-u)) if u < 0 else u


def bf16_matrix_from_f32_rows(rows):
    return [array('H', (f32_to_bf16_bits(x) for x in row)) for row in rows]


def clone_bf16_matrix(mat):
    return [array('H', row) for row in mat]


def fingerprint_bf16_matrix(mat):
    """Bit-exact SHA-256 over raw uint16 BF16 bit patterns."""
    h = sha256()
    for row in mat:
        h.update(row.tobytes())
    return h.hexdigest()


def coord_dither(site_id, row, col):
    """Fixed deterministic coordinate hash in [-0.5, +0.5); depends ONLY on (site_id, row, col), never on weights."""
    h = ((site_id * 374761393) ^ (row * 2654435761) ^ (col * 2246822519) ^ 0x9E3779B9) & 0xFFFFFFFF
    h = (((h ^ (h >> 16)) * 0x45D9F3B) & 0xFFFFFFFF)
    h = (h ^ (h >> 16)) & 0xFFFFFFFF
    return (h / 4294967296.0) - 0.5


def quant_step(delta_f, dither, site_id, row, col):
    """Deterministic integer step: round-half-even when dither=False, fixed coordinate-hash dither when dither=True."""
    if dither:
        return int(math.floor(delta_f + 0.5 + coord_dither(site_id, row, col)))
    return round_half_even(delta_f)


def lut_size_for_op(op_name):
    if op_name in SIN_OPS:
        return LUT_SIZE_SIN
    if op_name in LUT_OPS:
        return LUT_SIZE_ODD
    return 0


def build_lut(op_name, lut_size=None):
    """Build exact signed int16 lookup table stored inside the STTL file (eliminates runtime libm drift)."""
    check(op_name in LUT_OPS, f'op does not use a LUT: {op_name!r}')
    expected = lut_size_for_op(op_name)
    if lut_size is None:
        lut_size = expected
    check(lut_size == expected, f'expected lut_size={expected} for {op_name}, got {lut_size}')
    table = []
    if op_name in SIN_OPS:
        for i in range(lut_size):
            val = math.sin(2.0 * math.pi * i / lut_size)
            table.append(round_half_even(val * LUT_SCALE))
    elif op_name in ('lifting_tanh', 'lifting_tanh_odd', 'free_phase_tanh'):
        step = (2.0 * LUT_DOMAIN) / (lut_size - 1)
        for i in range(lut_size):
            x = -LUT_DOMAIN + step * i
            table.append(round_half_even(math.tanh(x) * LUT_SCALE))
    elif op_name in ('lifting_atan', 'lifting_atan_odd', 'free_phase_atan'):
        step = (2.0 * LUT_DOMAIN) / (lut_size - 1)
        for i in range(lut_size):
            x = -LUT_DOMAIN + step * i
            table.append(round_half_even(math.atan(x) * LUT_SCALE))
    else:
        raise ValueError(f'unhandled LUT op: {op_name!r}')
    return tuple(table)


def lut_lookup(op_name, lut, arg):
    """Map continuous float64 arg to exact int16 LUT value; periodic wrap for sin, strict OverflowError for tanh/atan."""
    if not math.isfinite(arg):
        raise OverflowError(f'non-finite LUT argument: {arg!r}')
    if op_name in SIN_OPS:
        idx = round_half_even(arg * (LUT_SIZE_SIN / (2.0 * math.pi))) & (LUT_SIZE_SIN - 1)
        return lut[idx]
    if abs(arg) > LUT_DOMAIN:
        raise OverflowError(f'LUT argument {arg:.4f} exceeds [-{LUT_DOMAIN}, +{LUT_DOMAIN}] (never clip)')
    pos = (arg + LUT_DOMAIN) * ((LUT_SIZE_ODD - 1) / (2.0 * LUT_DOMAIN))
    idx = round_half_even(pos)
    if idx < 0 or idx >= LUT_SIZE_ODD:
        raise OverflowError(f'LUT index out of range: {idx}')
    return lut[idx]


def float32_matrix_from_rows(rows):
    return [array('f', row) for row in rows]


def clone_float32_matrix(mat):
    return [array('f', row) for row in mat]


def fingerprint_float32_matrix(mat):
    """Bit-exact SHA-256 over raw IEEE-754 binary32 bytes (distinguishes -0.0 from +0.0)."""
    h = sha256()
    for row in mat:
        h.update(row.tobytes())
    return h.hexdigest()


def clone_int_matrix(mat):
    return [list(row) for row in mat]


def fingerprint_int_matrix(mat):
    """Exact SHA-256 over signed int64 matrix entries."""
    h = sha256()
    for row in mat:
        h.update(struct.pack(f'<{len(row)}q', *row))
    return h.hexdigest()


def quantize_vector(vec, bits):
    """Quantize float vector into signed integer codes (1, 2, 4, or 8 bits) and float32 step size (0.0 if exact zero)."""
    check(bits in (1, 2, 4, 8), f'unsupported quantization bits: {bits}')
    n = len(vec)
    check(n > 0, 'empty vector')
    max_abs = max(abs(x) for x in vec)
    if max_abs <= 1e-12:
        if bits in (1, 2):
            return [1] * n, 0.0
        return [0] * n, 0.0
    if bits == 1:
        mean_abs = math.fsum(abs(x) for x in vec) / n
        step = float32_round(mean_abs)
        codes = [1 if x >= 0.0 else -1 for x in vec]
        return codes, step
    if bits == 2:
        best = None
        for frac in (0.5, 0.65, 0.8, 0.9, 1.0):
            step = float32_round((max_abs * frac) / 3.0)
            if step <= 0.0:
                continue
            cand = []
            dot_qx = 0.0
            dot_qq = 0.0
            for x in vec:
                z = x / step
                if z <= -2.0:
                    c = -3
                elif z < 0.0:
                    c = -1
                elif z < 2.0:
                    c = 1
                else:
                    c = 3
                cand.append(c)
                dot_qx += c * x
                dot_qq += c * c
            score = (dot_qx * dot_qx) / dot_qq if dot_qq > 0.0 else 0.0
            if best is None or score > best[0]:
                opt_step = float32_round(abs(dot_qx / dot_qq)) if dot_qq > 0.0 else step
                if dot_qx < 0.0:
                    cand = [-c for c in cand]
                best = (score, cand, opt_step)
        return best[1], best[2]
    qmax = (1 << (bits - 1)) - 1
    step = float32_round(max_abs / qmax)
    inv = 1.0 / step
    codes = [max(-qmax, min(qmax, round_half_even(x * inv))) for x in vec]
    return codes, step


def pack_codes(codes, bits):
    """Bit-pack signed integer codes (1, 2, 4, or 8 bits) cleanly into bytes."""
    n = len(codes)
    if bits == 1:
        out = bytearray((n + 7) // 8)
        for i, c in enumerate(codes):
            if c > 0:
                out[i >> 3] |= 1 << (i & 7)
        return bytes(out)
    if bits == 2:
        out = bytearray((n + 3) // 4)
        for i, c in enumerate(codes):
            sym = (c + 3) // 2
            check(c in (-3, -1, 1, 3) and 0 <= sym <= 3, f'2-bit code out of set: {c}')
            out[i >> 2] |= sym << (2 * (i & 3))
        return bytes(out)
    if bits == 4:
        out = bytearray((n + 1) // 2)
        for i, c in enumerate(codes):
            nib = c + 8
            check(0 <= nib <= 15, f'4-bit code out of range: {c}')
            if (i & 1) == 0:
                out[i >> 1] |= nib
            else:
                out[i >> 1] |= nib << 4
        return bytes(out)
    if bits == 8:
        return struct.pack(f'<{n}b', *codes)
    raise ValueError(f'unsupported bits: {bits}')


def unpack_codes(buf, offset, n, bits):
    """Unpack signed integer codes and return (codes_list, new_offset)."""
    if bits == 1:
        nbytes = (n + 7) // 8
        raw = buf[offset:offset + nbytes]
        check(len(raw) == nbytes, 'truncated 1-bit vector')
        codes = [1 if ((raw[i >> 3] >> (i & 7)) & 1) else -1 for i in range(n)]
        return codes, offset + nbytes
    if bits == 2:
        nbytes = (n + 3) // 4
        raw = buf[offset:offset + nbytes]
        check(len(raw) == nbytes, 'truncated 2-bit vector')
        codes = []
        for i in range(n):
            sym = (raw[i >> 2] >> (2 * (i & 3))) & 3
            codes.append(2 * sym - 3)
        return codes, offset + nbytes
    if bits == 4:
        nbytes = (n + 1) // 2
        raw = buf[offset:offset + nbytes]
        check(len(raw) == nbytes, 'truncated 4-bit vector')
        codes = []
        for i in range(n):
            byte_val = raw[i >> 1]
            nib = (byte_val & 0x0F) if ((i & 1) == 0) else ((byte_val >> 4) & 0x0F)
            codes.append(nib - 8)
        return codes, offset + nbytes
    if bits == 8:
        check(offset + n <= len(buf), 'truncated 8-bit vector')
        codes = list(struct.unpack_from(f'<{n}b', buf, offset))
        return codes, offset + n
    raise ValueError(f'unsupported bits: {bits}')


def _encoded_vec_bytes(n, bits):
    if bits == 1:
        return (n + 7) // 8
    if bits == 2:
        return (n + 3) // 4
    if bits == 4:
        return (n + 1) // 2
    if bits == 8:
        return n
    raise ValueError(f'unsupported bits: {bits}')


def estimate_packet_bytes(op_name, shapes, channels, bits):
    """Exact serialized STTL v3 byte count for a list of (rows, cols) matrices (header + LUT + sites + SHA-256)."""
    total = HEAD_STRUCT.size + 2 * lut_size_for_op(op_name) + 32
    for rows, cols in shapes:
        half = cols // 2
        if op_name in LIFTING_OPS:
            per_chan = HALF_CHAN_META.size + 4 + _encoded_vec_bytes(rows, bits) + 4 + _encoded_vec_bytes(half, bits)
            total += SITE_HEADER.size + 4 + 2 * channels * per_chan
        elif op_name in FREE_PHASE_OPS:
            per_chan = FREE_CHAN_META.size + 4 + _encoded_vec_bytes(rows, bits) + 4 + _encoded_vec_bytes(cols, bits)
            total += SITE_HEADER.size + channels * per_chan
        elif op_name == 'translation':
            per_chan = 4 + 4 + _encoded_vec_bytes(rows, bits) + 4 + _encoded_vec_bytes(cols, bits)
            total += SITE_HEADER.size + channels * per_chan
        elif op_name == 'rotation':
            total += SITE_HEADER.size + 4 + 4 + _encoded_vec_bytes(rows, bits) + 4 + _encoded_vec_bytes(half, bits)
        elif op_name == 'lora':
            per_chan = 4 + _encoded_vec_bytes(rows, bits) + _encoded_vec_bytes(cols, bits)
            total += SITE_HEADER.size + channels * per_chan
        else:
            raise ValueError(f'unknown op_name: {op_name!r}')
    return total


def pack_packet(
    op_name,
    bits,
    sites,
    *,
    lut=None,
    grid_mode='float32',
    dither=False,
    scale_factor=None,
    phase_shift=0.0,
):
    """Serialize a multi-site reversible edit into a self-describing SHA-256-checked STTL v3 binary blob.

    Encodes grid_mode, dither flag, scale_factor, phase_shift, and stored int16 LUT in the header so a
    fresh process can undo from edited weights and this blob alone with zero out-of-band flags.
    """
    check(op_name in OP_NAME_TO_ID, f'unknown op_name: {op_name!r}')
    check(bits in (1, 2, 4, 8), f'unsupported bits: {bits}')
    check(grid_mode in GRID_NAME_TO_ID, f'unknown grid_mode: {grid_mode!r}')
    check(len(sites) > 0, 'empty sites')

    if scale_factor is None:
        scale_val = float(GRID) if grid_mode == 'float32' else 1.0
    else:
        scale_val = float32_round(float(scale_factor))
    check(math.isfinite(scale_val) and scale_val > 0.0, f'invalid scale_factor: {scale_val}')
    phase_val = float32_round(float(phase_shift))
    check(math.isfinite(phase_val), f'invalid phase_shift: {phase_val}')

    flags = FLAG_DITHER if dither else 0
    ordered = sorted(sites, key=lambda s: s['site_id'])
    seen_ids = set()

    uses_lut = op_name in LUT_OPS
    expected_lut = lut_size_for_op(op_name)
    lut_table = tuple(lut) if (uses_lut and lut is not None) else (build_lut(op_name) if uses_lut else ())
    if uses_lut:
        check(len(lut_table) == expected_lut, f'LUT length must be {expected_lut}')
        check(all(-32768 <= v <= 32767 for v in lut_table), 'LUT int16 out of range')

    data = bytearray(HEAD_STRUCT.pack(
        MAGIC, VERSION, OP_NAME_TO_ID[op_name], bits, GRID_NAME_TO_ID[grid_mode],
        flags, len(ordered), len(lut_table), scale_val, phase_val,
    ))
    if uses_lut:
        data += struct.pack(f'<{expected_lut}h', *lut_table)

    for site in ordered:
        sid = int(site['site_id'])
        check(sid not in seen_ids, f'duplicate site_id: {sid}')
        seen_ids.add(sid)
        rows = int(site['rows'])
        cols = int(site['cols'])
        check(rows > 0 and cols > 0 and (cols % 2 == 0), f'matrix shape must have positive even cols: {(rows, cols)}')
        half = cols // 2

        if op_name in LIFTING_OPS:
            step1 = site['step1']
            step2 = site['step2']
            check(len(step1) == len(step2) and len(step1) >= 1, 'lifting step1 and step2 channel mismatch')
            chans = len(step1)
            sigma = float32_round(float(site['sigma']))
            check(math.isfinite(sigma) and sigma > 0.0, f'invalid sigma: {sigma}')
            data += SITE_HEADER.pack(sid, rows, cols, chans)
            data += SCALAR_F32.pack(sigma)
            is_odd = op_name.endswith('_odd')
            for half_steps in (step1, step2):
                for ch in half_steps:
                    a = float32_round(float(ch['a']))
                    w_loc = float32_round(float(ch.get('w_local', 0.0)))
                    c_val = 0.0 if is_odd else float32_round(float(ch.get('c', 0.0)))
                    u_codes, u_step = quantize_vector(ch['u'], bits)
                    p_codes, p_step = quantize_vector(ch['p'], bits)
                    check(len(u_codes) == rows and len(p_codes) == half, 'lifting vector length mismatch')
                    data += HALF_CHAN_META.pack(a, w_loc, c_val)
                    data += SCALAR_F32.pack(u_step) + pack_codes(u_codes, bits)
                    data += SCALAR_F32.pack(p_step) + pack_codes(p_codes, bits)
        elif op_name in FREE_PHASE_OPS:
            terms = site['terms']
            check(len(terms) >= 1, 'empty free_phase terms')
            data += SITE_HEADER.pack(sid, rows, cols, len(terms))
            for term in terms:
                a = float32_round(float(term['a']))
                c_val = float32_round(float(term.get('c', 0.0)))
                r_codes, r_step = quantize_vector(term['r'], bits)
                g_codes, g_step = quantize_vector(term['g'], bits)
                check(len(r_codes) == rows and len(g_codes) == cols, 'free_phase vector length mismatch')
                data += FREE_CHAN_META.pack(a, c_val)
                data += SCALAR_F32.pack(r_step) + pack_codes(r_codes, bits)
                data += SCALAR_F32.pack(g_step) + pack_codes(g_codes, bits)
        elif op_name == 'translation':
            terms = site['terms']
            check(len(terms) >= 1, 'empty translation terms')
            data += SITE_HEADER.pack(sid, rows, cols, len(terms))
            for term in terms:
                gain = float32_round(float(term['gain']))
                r_codes, r_step = quantize_vector(term['r'], bits)
                g_codes, g_step = quantize_vector(term['g'], bits)
                check(len(r_codes) == rows and len(g_codes) == cols, 'translation vector length mismatch')
                data += SCALAR_F32.pack(gain)
                data += SCALAR_F32.pack(r_step) + pack_codes(r_codes, bits)
                data += SCALAR_F32.pack(g_step) + pack_codes(g_codes, bits)
        elif op_name == 'rotation':
            angle_scale = float32_round(float(site['angle_scale']))
            check(math.isfinite(angle_scale) and abs(angle_scale) < math.pi / 2.0, 'rotation angle_scale out of bounds')
            a_codes, a_step = quantize_vector(site['alpha'], bits)
            b_codes, b_step = quantize_vector(site['beta'], bits)
            check(len(a_codes) == rows and len(b_codes) == half, 'rotation vector length mismatch')
            data += SITE_HEADER.pack(sid, rows, cols, 1)
            data += SCALAR_F32.pack(angle_scale)
            data += SCALAR_F32.pack(a_step) + pack_codes(a_codes, bits)
            data += SCALAR_F32.pack(b_step) + pack_codes(b_codes, bits)
        elif op_name == 'lora':
            terms = site['terms']
            check(len(terms) >= 1, 'empty lora terms')
            data += SITE_HEADER.pack(sid, rows, cols, len(terms))
            for term in terms:
                u_codes, u_step = quantize_vector(term['u'], bits)
                v_codes, v_step = quantize_vector(term['v'], bits)
                check(len(u_codes) == rows and len(v_codes) == cols, 'lora vector length mismatch')
                eff_gain = float32_round(float(term['gain']) * u_step * v_step)
                data += SCALAR_F32.pack(eff_gain)
                data += pack_codes(u_codes, bits)
                data += pack_codes(v_codes, bits)
        else:
            raise ValueError(f'unhandled op_name: {op_name!r}')

    return bytes(data) + sha256(data).digest()


def unpack_packet(blob):
    """Verify SHA-256 and unpack a self-describing binary STTL v3 packet."""
    check(isinstance(blob, (bytes, bytearray)) and len(blob) > HEAD_STRUCT.size + 32, 'truncated packet')
    body, digest = blob[:-32], blob[-32:]
    check(sha256(body).digest() == digest, 'packet checksum mismatch (damaged file)')
    magic, version, op_id, bits, grid_id, flags, count, lut_size, scale_val, phase_val = HEAD_STRUCT.unpack_from(body, 0)
    check(magic == MAGIC and version == VERSION, 'bad packet magic or version')
    check(op_id in OP_ID_TO_NAME and bits in (1, 2, 4, 8), 'bad packet op_id or bits')
    check(grid_id in GRID_ID_TO_NAME, f'bad packet grid_id: {grid_id}')
    check((flags & ~FLAG_DITHER) == 0, f'unknown packet flags: {flags}')
    check(math.isfinite(scale_val) and scale_val > 0.0, f'bad packet scale_factor: {scale_val}')
    check(math.isfinite(phase_val), f'bad packet phase_shift: {phase_val}')
    op_name = OP_ID_TO_NAME[op_id]
    grid_mode = GRID_ID_TO_NAME[grid_id]
    dither = bool(flags & FLAG_DITHER)

    at = HEAD_STRUCT.size
    lut = ()
    expected_lut = lut_size_for_op(op_name)
    if op_name in LUT_OPS:
        check(lut_size == expected_lut, f'expected LUT size {expected_lut}, got {lut_size}')
        lut = struct.unpack_from(f'<{expected_lut}h', body, at)
        at += 2 * expected_lut
    else:
        check(lut_size == 0, f'unexpected LUT for op {op_name}')

    sites = {}
    for _ in range(count):
        sid, rows, cols, chans = SITE_HEADER.unpack_from(body, at)
        at += SITE_HEADER.size
        check(sid not in sites, f'repeated site_id: {sid}')
        half = cols // 2

        if op_name in LIFTING_OPS:
            (sigma,) = SCALAR_F32.unpack_from(body, at)
            at += 4
            steps_out = []
            for _ in range(2):
                half_list = []
                for _ in range(chans):
                    a, w_loc, c_val = HALF_CHAN_META.unpack_from(body, at)
                    at += HALF_CHAN_META.size
                    (u_step,) = SCALAR_F32.unpack_from(body, at)
                    at += 4
                    u_codes, at = unpack_codes(body, at, rows, bits)
                    (p_step,) = SCALAR_F32.unpack_from(body, at)
                    at += 4
                    p_codes, at = unpack_codes(body, at, half, bits)
                    half_list.append(dict(
                        a=float(a),
                        w_local=float(w_loc),
                        c=float(c_val),
                        u=[c * float(u_step) for c in u_codes],
                        p=[c * float(p_step) for c in p_codes],
                        u_codes=u_codes,
                        u_step=float(u_step),
                        p_codes=p_codes,
                        p_step=float(p_step),
                    ))
                steps_out.append(half_list)
            sites[sid] = dict(site_id=sid, rows=rows, cols=cols, sigma=float(sigma), step1=steps_out[0], step2=steps_out[1])
        elif op_name in FREE_PHASE_OPS:
            terms = []
            for _ in range(chans):
                a, c_val = FREE_CHAN_META.unpack_from(body, at)
                at += FREE_CHAN_META.size
                (r_step,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                r_codes, at = unpack_codes(body, at, rows, bits)
                (g_step,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                g_codes, at = unpack_codes(body, at, cols, bits)
                terms.append(dict(
                    a=float(a),
                    c=float(c_val),
                    r=[c * float(r_step) for c in r_codes],
                    g=[c * float(g_step) for c in g_codes],
                ))
            sites[sid] = dict(site_id=sid, rows=rows, cols=cols, terms=terms)
        elif op_name == 'translation':
            terms = []
            for _ in range(chans):
                (gain,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                (r_step,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                r_codes, at = unpack_codes(body, at, rows, bits)
                (g_step,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                g_codes, at = unpack_codes(body, at, cols, bits)
                terms.append(dict(
                    gain=float(gain),
                    r=[c * float(r_step) for c in r_codes],
                    g=[c * float(g_step) for c in g_codes],
                ))
            sites[sid] = dict(site_id=sid, rows=rows, cols=cols, terms=terms)
        elif op_name == 'rotation':
            (angle_scale,) = SCALAR_F32.unpack_from(body, at)
            at += 4
            (a_step,) = SCALAR_F32.unpack_from(body, at)
            at += 4
            a_codes, at = unpack_codes(body, at, rows, bits)
            (b_step,) = SCALAR_F32.unpack_from(body, at)
            at += 4
            b_codes, at = unpack_codes(body, at, half, bits)
            sites[sid] = dict(
                site_id=sid,
                rows=rows,
                cols=cols,
                angle_scale=float(angle_scale),
                alpha=[c * float(a_step) for c in a_codes],
                beta=[c * float(b_step) for c in b_codes],
            )
        elif op_name == 'lora':
            terms = []
            for _ in range(chans):
                (eff_gain,) = SCALAR_F32.unpack_from(body, at)
                at += 4
                u_codes, at = unpack_codes(body, at, rows, bits)
                v_codes, at = unpack_codes(body, at, cols, bits)
                terms.append(dict(
                    gain=float(eff_gain),
                    u=[float(c) for c in u_codes],
                    v=[float(c) for c in v_codes],
                ))
            sites[sid] = dict(site_id=sid, rows=rows, cols=cols, terms=terms)

    check(at == len(body), f'packet trailing bytes: {at} != {len(body)}')
    return dict(
        op_name=op_name,
        bits=bits,
        grid_mode=grid_mode,
        dither=dither,
        scale_factor=float(scale_val),
        phase_shift=float(phase_val),
        bytes=len(blob),
        lut=lut,
        sites=sites,
    )


def _lifting_half_delta_int(op_name, lut, partner_int, channels, sigma, scale_factor, mask, *, dither=False, site_id=0, col_parity=0):
    """Compute exact integer delta matrix for one Feistel half-step using matched left-to-right float64 order."""
    rows = len(partner_int)
    half = len(partner_int[0])
    inv_norm = 1.0 / (scale_factor * sigma)
    inv_sqrt_h = 1.0 / math.sqrt(half)
    inv_sqrt_m = 1.0 / math.sqrt(rows)

    q_act = [
        [partner_int[i][j] if mask[i][j] else 0 for j in range(half)]
        for i in range(rows)
    ]
    z_norm = [[q_act[i][j] * inv_norm for j in range(half)] for i in range(rows)]

    acc = [[0.0] * half for _ in range(rows)]
    inv_lut_scale = 1.0 / LUT_SCALE
    for ch in channels:
        a = ch['a']
        w_loc = ch['w_local']
        c_val = ch['c']

        if 'p_codes' in ch:
            p_step = ch['p_step']
            p_codes = ch['p_codes']
            if p_step != 0.0:
                p_scale = p_step * inv_norm * inv_sqrt_h
                s_vec = [sum(q_act[i][j] * p_codes[j] for j in range(half)) * p_scale for i in range(rows)]
            else:
                s_vec = [0.0] * rows
        else:
            p = ch['p']
            use_p = any(x != 0.0 for x in p)
            s_vec = [sum(z_norm[i][j] * p[j] for j in range(half)) * inv_sqrt_h for i in range(rows)] if use_p else [0.0] * rows

        if 'u_codes' in ch:
            u_step = ch['u_step']
            u_codes = ch['u_codes']
            if u_step != 0.0:
                u_scale = u_step * inv_norm * inv_sqrt_m
                t_vec = [sum(u_codes[i] * q_act[i][j] for i in range(rows)) * u_scale for j in range(half)]
            else:
                t_vec = [0.0] * half
        else:
            u = ch['u']
            use_u = any(x != 0.0 for x in u)
            t_vec = [sum(u[i] * z_norm[i][j] for i in range(rows)) * inv_sqrt_m for j in range(half)] if use_u else [0.0] * half

        a_scaled = a * scale_factor * inv_lut_scale
        for i in range(rows):
            si = s_vec[i]
            zi = z_norm[i]
            acci = acc[i]
            mi = mask[i]
            for j in range(half):
                if not mi[j]:
                    continue
                # Exact left-to-right addition order matching PyTorch: ((s_vec[i] + t_vec[j]) + c_val) + w_loc * z[i,j]
                arg = (si + t_vec[j]) + c_val
                if w_loc != 0.0:
                    arg = arg + (w_loc * zi[j])
                acci[j] = acci[j] + (a_scaled * lut_lookup(op_name, lut, arg))

    return [
        [quant_step(acc[i][j], dither, site_id, i, 2 * j + col_parity) if mask[i][j] else 0 for j in range(half)]
        for i in range(rows)
    ]


def _compute_rotation_angles(site):
    """Compute pairwise rotation angles; strictly reject |theta| >= pi/2 - 1e-4 with OverflowError (never clip)."""
    rows = site['rows']
    half = site['cols'] // 2
    scale = site['angle_scale']
    alpha = site['alpha']
    beta = site['beta']
    limit = math.pi / 2.0 - 1e-4
    angles = []
    for i in range(rows):
        ai = alpha[i]
        row_ang = []
        for j in range(half):
            th = scale * (ai + beta[j])
            if (not math.isfinite(th)) or abs(th) >= limit:
                raise OverflowError(f'rotation angle out of safe bounds: {th:.4f} (never clip)')
            row_ang.append(th)
        angles.append(row_ang)
    return angles


def apply_int_grid(mat, op_name, site, sign, *, qmin, qmax, scale_factor=1.0, active_mask=None, lut=(), phase_shift=0.0, dither=False):
    """Apply (+1) or invert (-1) an exact 1:1 reversible op on integer matrix mat in place.

    Atomic: rejects overflow by raising OverflowError BEFORE writing any entry of mat (never clips).
    Returns (moved_entries, skipped_pairs).
    """
    check(sign in (1, -1), f'sign must be +1 or -1, got {sign!r}')
    rows = len(mat)
    cols = len(mat[0])
    check((rows, cols) == (site['rows'], site['cols']), f'shape mismatch: {(rows, cols)} != {(site["rows"], site["cols"])}')
    half = cols // 2
    sid = int(site['site_id'])

    mask = [[True] * half for _ in range(rows)] if active_mask is None else active_mask
    new_mat = [list(row) for row in mat]
    moved = 0
    skipped = 0

    if op_name in LIFTING_OPS:
        lut_use = lut if lut else build_lut(op_name)
        a_half = [[mat[i][2 * j] for j in range(half)] for i in range(rows)]
        b_half = [[mat[i][2 * j + 1] for j in range(half)] for i in range(rows)]
        sigma = site['sigma']
        if sign > 0:
            d1 = _lifting_half_delta_int(op_name, lut_use, b_half, site['step1'], sigma, scale_factor, mask, dither=dither, site_id=sid, col_parity=0)
            for i in range(rows):
                for j in range(half):
                    if mask[i][j]:
                        nv = a_half[i][j] + d1[i][j]
                        if nv < qmin or nv > qmax:
                            raise OverflowError('lifting step 1 overflow')
                        a_half[i][j] = nv
            d2 = _lifting_half_delta_int(op_name, lut_use, a_half, site['step2'], sigma, scale_factor, mask, dither=dither, site_id=sid, col_parity=1)
            for i in range(rows):
                for j in range(half):
                    if mask[i][j]:
                        nv = b_half[i][j] + d2[i][j]
                        if nv < qmin or nv > qmax:
                            raise OverflowError('lifting step 2 overflow')
                        b_half[i][j] = nv
        else:
            d2 = _lifting_half_delta_int(op_name, lut_use, a_half, site['step2'], sigma, scale_factor, mask, dither=dither, site_id=sid, col_parity=1)
            for i in range(rows):
                for j in range(half):
                    if mask[i][j]:
                        nv = b_half[i][j] - d2[i][j]
                        if nv < qmin or nv > qmax:
                            raise OverflowError('lifting inverse step 2 overflow')
                        b_half[i][j] = nv
            d1 = _lifting_half_delta_int(op_name, lut_use, b_half, site['step1'], sigma, scale_factor, mask, dither=dither, site_id=sid, col_parity=0)
            for i in range(rows):
                for j in range(half):
                    if mask[i][j]:
                        nv = a_half[i][j] - d1[i][j]
                        if nv < qmin or nv > qmax:
                            raise OverflowError('lifting inverse step 1 overflow')
                        a_half[i][j] = nv

        for i in range(rows):
            for j in range(half):
                if mask[i][j]:
                    if a_half[i][j] != mat[i][2 * j]:
                        moved += 1
                    if b_half[i][j] != mat[i][2 * j + 1]:
                        moved += 1
                    new_mat[i][2 * j] = a_half[i][j]
                    new_mat[i][2 * j + 1] = b_half[i][j]
                else:
                    skipped += 1

    elif op_name in FREE_PHASE_OPS:
        lut_use = lut if lut else build_lut(op_name)
        terms = site['terms']
        inv_lut_scale = 1.0 / LUT_SCALE
        for i in range(rows):
            for j in range(half):
                if not mask[i][j]:
                    skipped += 1
                    continue
                for col_idx in (2 * j, 2 * j + 1):
                    delta_f = 0.0
                    for term in terms:
                        arg = ((term['r'][i] + term['g'][col_idx]) + term['c']) + phase_shift
                        delta_f = delta_f + ((term['a'] * scale_factor * inv_lut_scale) * lut_lookup(op_name, lut_use, arg))
                    step = quant_step(delta_f, dither, sid, i, col_idx) * sign
                    nv = mat[i][col_idx] + step
                    if nv < qmin or nv > qmax:
                        raise OverflowError('free_phase overflow')
                    if step != 0:
                        moved += 1
                    new_mat[i][col_idx] = nv

    elif op_name == 'rotation':
        angles = _compute_rotation_angles(site)
        for i in range(rows):
            for j in range(half):
                if not mask[i][j]:
                    skipped += 1
                    continue
                th = angles[i][j]
                t_half = math.tan(0.5 * th)
                s_th = math.sin(th)
                a = mat[i][2 * j]
                b = mat[i][2 * j + 1]
                if sign > 0:
                    a1 = a - round_half_even(t_half * b)
                    if a1 < qmin or a1 > qmax:
                        raise OverflowError('rotation shear 1 overflow')
                    b1 = b + round_half_even(s_th * a1)
                    if b1 < qmin or b1 > qmax:
                        raise OverflowError('rotation shear 2 overflow')
                    a2 = a1 - round_half_even(t_half * b1)
                    if a2 < qmin or a2 > qmax:
                        raise OverflowError('rotation shear 3 overflow')
                    na, nb = a2, b1
                else:
                    a1 = a + round_half_even(t_half * b)
                    if a1 < qmin or a1 > qmax:
                        raise OverflowError('rotation inverse shear 3 overflow')
                    b0 = b - round_half_even(s_th * a1)
                    if b0 < qmin or b0 > qmax:
                        raise OverflowError('rotation inverse shear 2 overflow')
                    a0 = a1 + round_half_even(t_half * b0)
                    if a0 < qmin or a0 > qmax:
                        raise OverflowError('rotation inverse shear 1 overflow')
                    na, nb = a0, b0
                if na != a:
                    moved += 1
                if nb != b:
                    moved += 1
                new_mat[i][2 * j] = na
                new_mat[i][2 * j + 1] = nb

    elif op_name == 'translation':
        terms = site['terms']
        for i in range(rows):
            for j in range(half):
                if not mask[i][j]:
                    skipped += 1
                    continue
                for col_idx in (2 * j, 2 * j + 1):
                    delta_f = 0.0
                    for t in terms:
                        delta_f = delta_f + ((t['gain'] * scale_factor) * (t['r'][i] + t['g'][col_idx]))
                    step = quant_step(delta_f, dither, sid, i, col_idx) * sign
                    nv = mat[i][col_idx] + step
                    if nv < qmin or nv > qmax:
                        raise OverflowError('translation overflow')
                    if step != 0:
                        moved += 1
                    new_mat[i][col_idx] = nv

    elif op_name == 'lora':
        terms = site['terms']
        for i in range(rows):
            for j in range(half):
                if not mask[i][j]:
                    skipped += 1
                    continue
                for col_idx in (2 * j, 2 * j + 1):
                    delta_f = 0.0
                    for t in terms:
                        delta_f = delta_f + ((t['gain'] * scale_factor) * (t['u'][i] * t['v'][col_idx]))
                    step = quant_step(delta_f, dither, sid, i, col_idx) * sign
                    nv = mat[i][col_idx] + step
                    if nv < qmin or nv > qmax:
                        raise OverflowError('lora overflow')
                    if step != 0:
                        moved += 1
                    new_mat[i][col_idx] = nv
    else:
        raise ValueError(f'unknown op_name: {op_name!r}')

    for i in range(rows):
        mat[i][:] = new_mat[i]
    return moved, skipped


def apply_float32_grid(mat, op_name, site, sign, *, lut=(), scale_factor=float(GRID), phase_shift=0.0, dither=False):
    """Apply (+1) or invert (-1) on IEEE-754 float32 row arrays (GRID = 1 << 23), preserving -0.0 and off-grid values."""
    rows = len(mat)
    cols = len(mat[0])
    half = cols // 2
    q_mat = [[0] * cols for _ in range(rows)]
    mask = [[False] * half for _ in range(rows)]

    for i in range(rows):
        row = mat[i]
        for j in range(half):
            va = float(row[2 * j])
            vb = float(row[2 * j + 1])
            qa = va * GRID
            qb = vb * GRID
            a_ok = math.isfinite(va) and (qa == math.floor(qa)) and (abs(qa) < 2 * GRID) and (not is_neg_zero(va))
            b_ok = math.isfinite(vb) and (qb == math.floor(qb)) and (abs(qb) < 2 * GRID) and (not is_neg_zero(vb))
            if a_ok and b_ok:
                mask[i][j] = True
                q_mat[i][2 * j] = int(qa)
                q_mat[i][2 * j + 1] = int(qb)

    moved, skipped = apply_int_grid(
        q_mat,
        op_name,
        site,
        sign,
        qmin=-FLOAT32_QMAX,
        qmax=FLOAT32_QMAX,
        scale_factor=scale_factor,
        active_mask=mask,
        lut=lut,
        phase_shift=phase_shift,
        dither=dither,
    )

    for i in range(rows):
        row = mat[i]
        for j in range(half):
            if mask[i][j]:
                row[2 * j] = float32_round(q_mat[i][2 * j] / GRID)
                row[2 * j + 1] = float32_round(q_mat[i][2 * j + 1] / GRID)
    return moved, skipped


def apply_bf16_ulp(mat_u16, op_name, site, sign, *, lut=(), scale_factor=1.0, phase_shift=0.0, dither=False):
    """Apply (+1) or invert (-1) on pure BF16 uint16 bit arrays in signed ULP-ordinal space (u in [-32639, +32639])."""
    rows = len(mat_u16)
    cols = len(mat_u16[0])
    half = cols // 2
    u_mat = [[0] * cols for _ in range(rows)]
    mask = [[False] * half for _ in range(rows)]

    for i in range(rows):
        row = mat_u16[i]
        for j in range(half):
            ua = bf16_bits_to_ulp(row[2 * j])
            ub = bf16_bits_to_ulp(row[2 * j + 1])
            if ua is not None and ub is not None:
                mask[i][j] = True
                u_mat[i][2 * j] = ua
                u_mat[i][2 * j + 1] = ub

    moved, skipped = apply_int_grid(
        u_mat,
        op_name,
        site,
        sign,
        qmin=-BF16_ULP_MAX,
        qmax=BF16_ULP_MAX,
        scale_factor=scale_factor,
        active_mask=mask,
        lut=lut,
        phase_shift=phase_shift,
        dither=dither,
    )

    for i in range(rows):
        row = mat_u16[i]
        for j in range(half):
            if mask[i][j]:
                row[2 * j] = ulp_to_bf16_bits(u_mat[i][2 * j])
                row[2 * j + 1] = ulp_to_bf16_bits(u_mat[i][2 * j + 1])
    return moved, skipped


def apply_packet_float32(matrices, packet, sign):
    """Apply (+1) or undo (-1) a self-describing float32 STTL v3 packet atomically (reads all flags from packet)."""
    check(packet['grid_mode'] == 'float32', f'expected grid_mode="float32", got {packet["grid_mode"]!r}')
    op_name = packet['op_name']
    lut = packet['lut']
    scale_factor = packet['scale_factor']
    phase_shift = packet['phase_shift']
    dither = packet['dither']
    written = []
    tot_moved = 0
    tot_skipped = 0
    try:
        for sid, site in sorted(packet['sites'].items()):
            check(sid in matrices, f'missing matrix for site_id {sid}')
            moved, skipped = apply_float32_grid(
                matrices[sid], op_name, site, sign,
                lut=lut, scale_factor=scale_factor, phase_shift=phase_shift, dither=dither,
            )
            written.append((sid, site))
            tot_moved += moved
            tot_skipped += skipped
    except (OverflowError, ValueError, KeyError):
        for sid, site in reversed(written):
            apply_float32_grid(
                matrices[sid], op_name, site, -sign,
                lut=lut, scale_factor=scale_factor, phase_shift=phase_shift, dither=dither,
            )
        raise
    return dict(moved=tot_moved, skipped_pairs=tot_skipped)


def apply_packet_bf16_ulp(matrices_u16, packet, sign):
    """Apply (+1) or undo (-1) a self-describing bf16_ulp STTL v3 packet atomically (reads all flags from packet)."""
    check(packet['grid_mode'] == 'bf16_ulp', f'expected grid_mode="bf16_ulp", got {packet["grid_mode"]!r}')
    op_name = packet['op_name']
    lut = packet['lut']
    scale_factor = packet['scale_factor']
    phase_shift = packet['phase_shift']
    dither = packet['dither']
    written = []
    tot_moved = 0
    tot_skipped = 0
    try:
        for sid, site in sorted(packet['sites'].items()):
            check(sid in matrices_u16, f'missing matrix for site_id {sid}')
            moved, skipped = apply_bf16_ulp(
                matrices_u16[sid], op_name, site, sign,
                lut=lut, scale_factor=scale_factor, phase_shift=phase_shift, dither=dither,
            )
            written.append((sid, site))
            tot_moved += moved
            tot_skipped += skipped
    except (OverflowError, ValueError, KeyError):
        for sid, site in reversed(written):
            apply_bf16_ulp(
                matrices_u16[sid], op_name, site, -sign,
                lut=lut, scale_factor=scale_factor, phase_shift=phase_shift, dither=dither,
            )
        raise
    return dict(moved=tot_moved, skipped_pairs=tot_skipped)


def apply_packet_int(matrices, packet, sign, *, qmin, qmax):
    """Apply (+1) or undo (-1) a self-describing int STTL v3 packet atomically (reads all flags from packet)."""
    check(packet['grid_mode'] == 'int', f'expected grid_mode="int", got {packet["grid_mode"]!r}')
    op_name = packet['op_name']
    lut = packet['lut']
    scale_factor = packet['scale_factor']
    phase_shift = packet['phase_shift']
    dither = packet['dither']
    written = []
    tot_moved = 0
    tot_skipped = 0
    try:
        for sid, site in sorted(packet['sites'].items()):
            check(sid in matrices, f'missing matrix for site_id {sid}')
            moved, skipped = apply_int_grid(
                matrices[sid], op_name, site, sign, qmin=qmin, qmax=qmax,
                scale_factor=scale_factor, lut=lut, phase_shift=phase_shift, dither=dither,
            )
            written.append((sid, site))
            tot_moved += moved
            tot_skipped += skipped
    except (OverflowError, ValueError, KeyError):
        for sid, site in reversed(written):
            apply_int_grid(
                matrices[sid], op_name, site, -sign, qmin=qmin, qmax=qmax,
                scale_factor=scale_factor, lut=lut, phase_shift=phase_shift, dither=dither,
            )
        raise
    return dict(moved=tot_moved, skipped_pairs=tot_skipped)


def apply_packet(matrices, packet, sign, *, qmin=None, qmax=None):
    """Universal self-describing pure-Python apply/undo dispatching strictly by packet['grid_mode']."""
    mode = packet['grid_mode']
    if mode == 'float32':
        return apply_packet_float32(matrices, packet, sign)
    if mode == 'bf16_ulp':
        return apply_packet_bf16_ulp(matrices, packet, sign)
    if mode == 'int':
        check(qmin is not None and qmax is not None, 'int grid_mode requires qmin and qmax')
        return apply_packet_int(matrices, packet, sign, qmin=qmin, qmax=qmax)
    raise ValueError(f'unknown grid_mode: {mode!r}')


def _apply_torch_chunked_grid(
    a_i32,
    b_i32,
    on,
    packet,
    site,
    sign,
    *,
    qmax_bound,
    row_chunk=256,
):
    """Row-chunked PyTorch exact integer-grid kernel matching pure-Python left-to-right float64 addition order.

    Bounds transient float64/int64 buffers to row_chunk rows at a time (~20-30 MB on cols=2304) while
    staging integer results in compact int32 buffers (~28 MB for a 3072x2304 matrix) for atomic overflow checks.
    """
    import torch

    op_name = packet['op_name']
    lut = packet['lut']
    scale_factor = float(packet['scale_factor'])
    phase_shift = float(packet['phase_shift'])
    dither = bool(packet['dither'])

    rows, half = a_i32.shape
    cols = 2 * half
    device = a_i32.device
    sid = int(site['site_id'])
    chunk = max(1, int(row_chunk))

    even_cols = torch.arange(0, cols, 2, dtype=torch.int64, device=device)
    odd_cols = torch.arange(1, cols, 2, dtype=torch.int64, device=device)

    def quant_chunk(delta_t, r0, r1, col_indices):
        if not dither:
            return delta_t.round().to(torch.int64)
        r_idx = torch.arange(r0, r1, dtype=torch.int64, device=device)[:, None]
        c_idx = col_indices[None, :]
        h = ((sid * 374761393) ^ (r_idx * 2654435761) ^ (c_idx * 2246822519) ^ 0x9E3779B9) & 0xFFFFFFFF
        h = (((h ^ (h >> 16)) * 0x45D9F3B) & 0xFFFFFFFF)
        h = (h ^ (h >> 16)) & 0xFFFFFFFF
        dith = h.double() / 4294967296.0 - 0.5
        return torch.floor(delta_t + 0.5 + dith).to(torch.int64)

    def lut_gather_chunk(arg_t, lut_t, active_t):
        if bool((~torch.isfinite(arg_t[active_t])).any()):
            raise OverflowError('non-finite LUT argument')
        if op_name in SIN_OPS:
            idx = (arg_t * (LUT_SIZE_SIN / (2.0 * math.pi))).round().to(torch.int64) & (LUT_SIZE_SIN - 1)
            return lut_t[idx].double()
        if bool((arg_t[active_t].abs() > LUT_DOMAIN).any()):
            raise OverflowError(f'LUT argument exceeds [-{LUT_DOMAIN}, +{LUT_DOMAIN}] (never clip)')
        idx = ((arg_t + LUT_DOMAIN) * ((LUT_SIZE_ODD - 1) / (2.0 * LUT_DOMAIN))).round().to(torch.int64)
        idx_safe = torch.where(active_t, idx, torch.zeros_like(idx))
        if bool(((idx_safe < 0) | (idx_safe >= LUT_SIZE_ODD)).any()):
            raise OverflowError('LUT index out of range')
        return lut_t[idx_safe].double()

    a_out = a_i32.clone()
    b_out = b_i32.clone()

    if op_name in LIFTING_OPS:
        lut_t = torch.tensor(lut if lut else build_lut(op_name), dtype=torch.int16, device=device)
        sigma = float(site['sigma'])
        inv_norm = 1.0 / (scale_factor * sigma)
        inv_sqrt_h = 1.0 / math.sqrt(half)
        inv_sqrt_m = 1.0 / math.sqrt(rows)
        inv_lut_scale = 1.0 / LUT_SCALE

        def run_half_step(partner_i32, target_i32, channels, col_indices, step_sign, overflow_msg):
            # Pass 1: exact associative int64 reduction for t_vec per channel (chunked over rows).
            t_vecs = []
            for ch in channels:
                if 'u_codes' in ch and ch['u_step'] != 0.0:
                    uc = torch.tensor(ch['u_codes'], dtype=torch.int64, device=device)
                    t_acc = torch.zeros(half, dtype=torch.int64, device=device)
                    for r0 in range(0, rows, chunk):
                        r1 = min(rows, r0 + chunk)
                        q_ch = torch.where(on[r0:r1], partner_i32[r0:r1].to(torch.int64), torch.zeros((r1 - r0, half), dtype=torch.int64, device=device))
                        t_acc = t_acc + (uc[r0:r1, None] * q_ch).sum(dim=0)
                    t_vecs.append(t_acc.double() * (ch['u_step'] * inv_norm * inv_sqrt_m))
                elif any(x != 0.0 for x in ch['u']):
                    u_f = torch.tensor(ch['u'], dtype=torch.float64, device=device)
                    t_acc = torch.zeros(half, dtype=torch.float64, device=device)
                    for r0 in range(0, rows, chunk):
                        r1 = min(rows, r0 + chunk)
                        z_ch = torch.where(on[r0:r1], partner_i32[r0:r1].double() * inv_norm, torch.zeros((r1 - r0, half), dtype=torch.float64, device=device))
                        t_acc = t_acc + (u_f[r0:r1] @ z_ch)
                    t_vecs.append(t_acc * inv_sqrt_m)
                else:
                    t_vecs.append(torch.zeros(half, dtype=torch.float64, device=device))

            # Pass 2: chunked s_vec, LUT lookup, and atomic stage into out_i32.
            out_i32 = target_i32.clone()
            for r0 in range(0, rows, chunk):
                r1 = min(rows, r0 + chunk)
                on_ch = on[r0:r1]
                q_ch = torch.where(on_ch, partner_i32[r0:r1].to(torch.int64), torch.zeros((r1 - r0, half), dtype=torch.int64, device=device))
                z_ch = q_ch.double() * inv_norm
                acc = torch.zeros((r1 - r0, half), dtype=torch.float64, device=device)
                for idx_c, ch in enumerate(channels):
                    if 'p_codes' in ch and ch['p_step'] != 0.0:
                        pc = torch.tensor(ch['p_codes'], dtype=torch.int64, device=device)
                        s_ch = (q_ch * pc[None, :]).sum(dim=1).double() * (ch['p_step'] * inv_norm * inv_sqrt_h)
                    elif any(x != 0.0 for x in ch['p']):
                        p_f = torch.tensor(ch['p'], dtype=torch.float64, device=device)
                        s_ch = (z_ch @ p_f) * inv_sqrt_h
                    else:
                        s_ch = torch.zeros(r1 - r0, dtype=torch.float64, device=device)
                    # Identical parenthesization to pure Python: ((s + t) + c) + (w_local * z)
                    arg = (s_ch[:, None] + t_vecs[idx_c][None, :]) + ch['c']
                    if ch['w_local'] != 0.0:
                        arg = arg + (ch['w_local'] * z_ch)
                    val = lut_gather_chunk(arg, lut_t, on_ch)
                    acc = acc + ((ch['a'] * scale_factor * inv_lut_scale) * val)
                step_i64 = torch.where(on_ch, quant_chunk(acc, r0, r1, col_indices), torch.zeros((r1 - r0, half), dtype=torch.int64, device=device))
                cand = target_i32[r0:r1].to(torch.int64) + step_sign * step_i64
                if bool((cand[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError(overflow_msg)
                out_i32[r0:r1] = torch.where(on_ch, cand.to(torch.int32), target_i32[r0:r1])
            return out_i32

        if sign > 0:
            a_out = run_half_step(b_out, a_out, site['step1'], even_cols, 1, 'lifting step 1 overflow')
            b_out = run_half_step(a_out, b_out, site['step2'], odd_cols, 1, 'lifting step 2 overflow')
        else:
            b_out = run_half_step(a_out, b_out, site['step2'], odd_cols, -1, 'lifting inverse step 2 overflow')
            a_out = run_half_step(b_out, a_out, site['step1'], even_cols, -1, 'lifting inverse step 1 overflow')

    elif op_name in FREE_PHASE_OPS:
        lut_t = torch.tensor(lut if lut else build_lut(op_name), dtype=torch.int16, device=device)
        inv_lut_scale = 1.0 / LUT_SCALE
        terms = site['terms']
        g_tensors = [torch.tensor(t['g'], dtype=torch.float64, device=device) for t in terms]
        r_tensors = [torch.tensor(t['r'], dtype=torch.float64, device=device) for t in terms]
        for r0 in range(0, rows, chunk):
            r1 = min(rows, r0 + chunk)
            on_ch = on[r0:r1]
            on_full = torch.zeros((r1 - r0, cols), dtype=torch.bool, device=device)
            on_full[:, ::2] = on_ch
            on_full[:, 1::2] = on_ch
            delta = torch.zeros((r1 - r0, cols), dtype=torch.float64, device=device)
            for idx_t, term in enumerate(terms):
                arg = ((r_tensors[idx_t][r0:r1, None] + g_tensors[idx_t][None, :]) + term['c']) + phase_shift
                val = lut_gather_chunk(arg, lut_t, on_full)
                delta = delta + ((term['a'] * scale_factor * inv_lut_scale) * val)
            step_a = quant_chunk(delta[:, ::2], r0, r1, even_cols) * sign
            step_b = quant_chunk(delta[:, 1::2], r0, r1, odd_cols) * sign
            cand_a = a_i32[r0:r1].to(torch.int64) + step_a
            cand_b = b_i32[r0:r1].to(torch.int64) + step_b
            if bool((cand_a[on_ch].abs() > qmax_bound).any() or (cand_b[on_ch].abs() > qmax_bound).any()):
                raise OverflowError('free_phase overflow')
            a_out[r0:r1] = torch.where(on_ch, cand_a.to(torch.int32), a_i32[r0:r1])
            b_out[r0:r1] = torch.where(on_ch, cand_b.to(torch.int32), b_i32[r0:r1])

    elif op_name == 'rotation':
        alpha = torch.tensor(site['alpha'], dtype=torch.float64, device=device)
        beta = torch.tensor(site['beta'], dtype=torch.float64, device=device)
        limit = math.pi / 2.0 - 1e-4
        for r0 in range(0, rows, chunk):
            r1 = min(rows, r0 + chunk)
            on_ch = on[r0:r1]
            th = site['angle_scale'] * (alpha[r0:r1, None] + beta[None, :])
            if bool(((~torch.isfinite(th)) | (th.abs() >= limit)).any()):
                raise OverflowError('rotation angle out of safe bounds (never clip)')
            t_half = torch.tan(0.5 * th)
            s_th = torch.sin(th)
            aw = torch.where(on_ch, a_i32[r0:r1].to(torch.int64), torch.zeros((r1 - r0, half), dtype=torch.int64, device=device))
            bw = torch.where(on_ch, b_i32[r0:r1].to(torch.int64), torch.zeros((r1 - r0, half), dtype=torch.int64, device=device))
            if sign > 0:
                a1 = aw - (t_half * bw.double()).round().to(torch.int64)
                if bool((a1[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation shear 1 overflow')
                b1 = bw + (s_th * a1.double()).round().to(torch.int64)
                if bool((b1[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation shear 2 overflow')
                a2 = a1 - (t_half * b1.double()).round().to(torch.int64)
                if bool((a2[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation shear 3 overflow')
                na, nb = a2, b1
            else:
                a1 = aw + (t_half * bw.double()).round().to(torch.int64)
                if bool((a1[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation inverse shear 3 overflow')
                b0 = bw - (s_th * a1.double()).round().to(torch.int64)
                if bool((b0[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation inverse shear 2 overflow')
                a0 = a1 + (t_half * b0.double()).round().to(torch.int64)
                if bool((a0[on_ch].abs() > qmax_bound).any()):
                    raise OverflowError('rotation inverse shear 1 overflow')
                na, nb = a0, b0
            a_out[r0:r1] = torch.where(on_ch, na.to(torch.int32), a_i32[r0:r1])
            b_out[r0:r1] = torch.where(on_ch, nb.to(torch.int32), b_i32[r0:r1])

    elif op_name in ('translation', 'lora'):
        terms = site['terms']
        if op_name == 'translation':
            l_vecs = [torch.tensor(t['r'], dtype=torch.float64, device=device) for t in terms]
            r_vecs = [torch.tensor(t['g'], dtype=torch.float64, device=device) for t in terms]
        else:
            l_vecs = [torch.tensor(t['u'], dtype=torch.float64, device=device) for t in terms]
            r_vecs = [torch.tensor(t['v'], dtype=torch.float64, device=device) for t in terms]
        for r0 in range(0, rows, chunk):
            r1 = min(rows, r0 + chunk)
            on_ch = on[r0:r1]
            delta = torch.zeros((r1 - r0, cols), dtype=torch.float64, device=device)
            for idx_t, term in enumerate(terms):
                if op_name == 'translation':
                    delta = delta + ((term['gain'] * scale_factor) * (l_vecs[idx_t][r0:r1, None] + r_vecs[idx_t][None, :]))
                else:
                    delta = delta + ((term['gain'] * scale_factor) * (l_vecs[idx_t][r0:r1, None] * r_vecs[idx_t][None, :]))
            step_a = quant_chunk(delta[:, ::2], r0, r1, even_cols) * sign
            step_b = quant_chunk(delta[:, 1::2], r0, r1, odd_cols) * sign
            cand_a = a_i32[r0:r1].to(torch.int64) + step_a
            cand_b = b_i32[r0:r1].to(torch.int64) + step_b
            if bool((cand_a[on_ch].abs() > qmax_bound).any() or (cand_b[on_ch].abs() > qmax_bound).any()):
                raise OverflowError(f'{op_name} overflow')
            a_out[r0:r1] = torch.where(on_ch, cand_a.to(torch.int32), a_i32[r0:r1])
            b_out[r0:r1] = torch.where(on_ch, cand_b.to(torch.int32), b_i32[r0:r1])
    else:
        raise ValueError(f'unknown op_name: {op_name!r}')

    moved = int((on & (a_out != a_i32)).sum() + (on & (b_out != b_i32)).sum())
    skipped = int((~on).sum())
    return a_out, b_out, moved, skipped


def apply_torch_site(w_tensor, packet, site_id, sign, *, row_chunk=256):
    """Self-describing PyTorch apply/undo for one site: reads grid_mode, dither, phase, scale strictly from packet."""
    import torch

    check(site_id in packet['sites'], f'missing site_id {site_id} in packet')
    site = packet['sites'][site_id]
    check(w_tensor.ndim == 2 and tuple(w_tensor.shape) == (site['rows'], site['cols']), 'shape mismatch')
    check(sign in (1, -1), 'sign must be +1 or -1')
    mode = packet['grid_mode']

    with torch.no_grad():
        if mode == 'float32':
            check(w_tensor.dtype == torch.float32, f'expected float32 tensor for grid_mode="float32", got {w_tensor.dtype}')
            q = w_tensor.double() * GRID
            a_d, b_d = q[:, ::2], q[:, 1::2]
            on_a = torch.isfinite(w_tensor[:, ::2]) & (a_d == a_d.round()) & (a_d.abs() < 2 * GRID) & ~((a_d == 0) & w_tensor[:, ::2].signbit())
            on_b = torch.isfinite(w_tensor[:, 1::2]) & (b_d == b_d.round()) & (b_d.abs() < 2 * GRID) & ~((b_d == 0) & w_tensor[:, 1::2].signbit())
            on = on_a & on_b
            a_i32 = torch.where(on, a_d.to(torch.int32), torch.zeros_like(a_d, dtype=torch.int32))
            b_i32 = torch.where(on, b_d.to(torch.int32), torch.zeros_like(b_d, dtype=torch.int32))
            del q, a_d, b_d
            a_new, b_new, moved, skipped = _apply_torch_chunked_grid(
                a_i32, b_i32, on, packet, site, sign, qmax_bound=FLOAT32_QMAX, row_chunk=row_chunk,
            )
            w_tensor[:, ::2] = torch.where(on, (a_new.double() / GRID).float(), w_tensor[:, ::2])
            w_tensor[:, 1::2] = torch.where(on, (b_new.double() / GRID).float(), w_tensor[:, 1::2])
            return moved, skipped

        if mode == 'bf16_ulp':
            check(w_tensor.dtype == torch.bfloat16, f'expected bfloat16 tensor for grid_mode="bf16_ulp", got {w_tensor.dtype}')
            raw = w_tensor.view(torch.int16).to(torch.int32) & 0xFFFF
            ba, bb = raw[:, ::2], raw[:, 1::2]
            on = (ba != 0x8000) & ((ba & 0x7F80) != 0x7F80) & (bb != 0x8000) & ((bb & 0x7F80) != 0x7F80)
            ua = torch.where((ba & 0x8000) != 0, -(ba & 0x7FFF), ba)
            ub = torch.where((bb & 0x8000) != 0, -(bb & 0x7FFF), bb)
            a_i32 = torch.where(on, ua, torch.zeros_like(ua))
            b_i32 = torch.where(on, ub, torch.zeros_like(ub))
            del raw, ba, bb, ua, ub
            a_new, b_new, moved, skipped = _apply_torch_chunked_grid(
                a_i32, b_i32, on, packet, site, sign, qmax_bound=BF16_ULP_MAX, row_chunk=row_chunk,
            )
            del a_i32, b_i32
            out_i16 = w_tensor.view(torch.int16).clone()
            out_a = torch.where(a_new < 0, 0x8000 | (-a_new), a_new).to(torch.int16)
            out_b = torch.where(b_new < 0, 0x8000 | (-b_new), b_new).to(torch.int16)
            out_i16[:, ::2] = torch.where(on, out_a, out_i16[:, ::2])
            out_i16[:, 1::2] = torch.where(on, out_b, out_i16[:, 1::2])
            w_tensor.copy_(out_i16.view(torch.bfloat16))
            return moved, skipped

    raise ValueError(f'unsupported torch grid_mode: {mode!r}')


def apply_torch_packet(matrices, packet, sign, *, row_chunk=256):
    """Atomic multi-matrix self-describing PyTorch apply/undo with rollback on overflow or error."""
    written = []
    tot_moved = 0
    tot_skipped = 0
    try:
        for sid in sorted(packet['sites'].keys()):
            check(sid in matrices, f'missing tensor for site_id {sid}')
            moved, skipped = apply_torch_site(matrices[sid], packet, sid, sign, row_chunk=row_chunk)
            written.append(sid)
            tot_moved += moved
            tot_skipped += skipped
    except (OverflowError, ValueError, KeyError):
        for sid in reversed(written):
            apply_torch_site(matrices[sid], packet, sid, -sign, row_chunk=row_chunk)
        raise
    return dict(moved=tot_moved, skipped_pairs=tot_skipped)


def apply_torch_matrix(w_tensor, packet, site_id, sign, *, row_chunk=256):
    """Strict float32 wrapper around apply_torch_site (reads all flags from self-describing STTL v3 packet)."""
    check(packet['grid_mode'] == 'float32', f'expected grid_mode="float32", got {packet["grid_mode"]!r}')
    return apply_torch_site(w_tensor, packet, site_id, sign, row_chunk=row_chunk)


def apply_torch_bf16_ulp(w_bf16, packet, site_id, sign, *, row_chunk=256):
    """Strict bfloat16 wrapper around apply_torch_site (reads all flags from self-describing STTL v3 packet)."""
    check(packet['grid_mode'] == 'bf16_ulp', f'expected grid_mode="bf16_ulp", got {packet["grid_mode"]!r}')
    return apply_torch_site(w_bf16, packet, site_id, sign, row_chunk=row_chunk)
