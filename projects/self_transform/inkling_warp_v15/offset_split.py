"""Split 12-row (loop 2 even layers + loop 3 odd layers) expert-score edit runner."""
import argparse
from contextlib import contextmanager
from hashlib import sha256
import math
from pathlib import Path
import struct
from time import perf_counter as tick

from factors import GRID, SCALE, decode as decode_odd1
import loop_code as lc
import offset_loop as ol

SPLIT_TAG = 0
LOOP2_SLOTS = (18, 20, 22, 24, 26, 28)
LOOP3_SLOTS = (31, 33, 35, 37, 39, 41)
ACTIVE_SLOTS = LOOP2_SLOTS + LOOP3_SLOTS
ACTIVE_ROWS = tuple(slot - 18 for slot in ACTIVE_SLOTS)
ACTIVE_ROW_SET = frozenset(ACTIVE_ROWS)
INACTIVE_ROWS = tuple(r for r in range(24) if r not in ACTIVE_ROW_SET)
INACTIVE_ROW_SET = frozenset(INACTIVE_ROWS)
INACTIVE_SLOTS = tuple(18 + r for r in INACTIVE_ROWS)
ACTIVE_LAYERS = tuple(lc.TRACE[slot] for slot in ACTIVE_SLOTS)


def check_zero_rows(rows):
    lc.check(len(rows) == 24, 'row count')
    for i, row in enumerate(rows):
        lc.check(len(row) == 128, 'row width')
        for val in row:
            lc.check(math.isfinite(val), 'nonfinite value')
            if i in INACTIVE_ROW_SET:
                lc.check(val == 0.0, 'inactive rows nonzero')


def check_float_packet(blob):
    lc.check(
        len(blob) == 12328
        and blob[:8] == lc.FLOAT_HEADER
        and sha256(blob[:-32]).digest() == blob[-32:],
        'float packet',
    )
    rows = list(struct.iter_unpack('<128f', blob[8:-32]))
    lc.check(len(rows) == 24, 'row count')
    for i, row in enumerate(rows):
        lc.check(all(map(math.isfinite, row)), 'nonfinite row')
        if i in INACTIVE_ROW_SET:
            offset = 8 + i * 512
            lc.check(blob[offset:offset + 512] == lc.ZERO_FLOAT_ROW, 'inactive float bytes nonzero')
            lc.check(all(z == 0.0 for z in row), 'inactive rows nonzero')
    return rows


def quantize_rows(source):
    rows = check_float_packet(source)
    body = bytearray()
    for i, row in enumerate(rows):
        if i in INACTIVE_ROW_SET:
            body += lc.ZERO_QUANT_ROW
            continue
        peak = max(map(abs, row))
        lc.check(peak > 0.0, 'zero active row')
        k = math.ceil(math.log2(peak / 127))
        lc.check(-24 <= k <= 0, 'range')
        words = [round(z * 2**-k) for z in row]
        lc.check(max(map(abs, words)) <= 127, 'rounding')
        body += struct.pack('<h128b', k, *words)
    lc.check(len(body) == 24 * 130, 'body size')
    return bytes(body)


def _unpack_quant_body(body):
    lc.check(len(body) == 24 * 130, 'body size')
    rows = []
    for i, (scale, *qs) in enumerate(struct.iter_unpack('<h128b', body)):
        lc.check(-24 <= scale <= 0 and min(qs) >= -127, 'coefficients')
        if i in INACTIVE_ROW_SET:
            lc.check(scale == 0 and all(q == 0 for q in qs), 'inactive rows nonzero')
        rows.append([q * 2.**scale for q in qs])
    check_zero_rows(rows)
    return rows


def encode_primary(source, order_gain, mix_gain):
    lc.check((order_gain, mix_gain) in GRID, 'grid')
    header = struct.pack('<4sBBH', b'ODD1', SCALE.index(order_gain), SCALE.index(mix_gain), 3072)
    data = header + quantize_rows(source)
    packet = data + sha256(data).digest()
    lc.check(decode_odd1(packet)[1:] == (order_gain, mix_gain), 'odd1 roundtrip')
    lc.check(decode_packet(packet)[1:] == (order_gain, mix_gain), 'primary roundtrip')
    return packet


def encode_equal(source, target):
    lc.check(math.isfinite(target) and target > 0.0, 'target norm')
    body = quantize_rows(source)
    rows = _unpack_quant_body(body)
    split_norm = math.sqrt(lc.energy(rows))
    lc.check(split_norm > 0.0, 'zero split norm')
    gain = struct.unpack('<f', struct.pack('<f', target / split_norm))[0]
    lc.check(math.isfinite(gain) and gain > 0.0, 'equal gain')
    lc.check(abs((gain * split_norm / target) ** 2 - 1.0) <= 1e-6, 'equal norm tolerance')
    data = lc.SL15_HEADER.pack(b'SL15', SPLIT_TAG, 24, 128, gain, gain) + body
    packet = data + sha256(data).digest()
    dec_rows, ga, gb = decode_packet(packet)
    lc.check(ga == gb == gain, 'equal roundtrip')
    lc.check(abs((ga * math.sqrt(lc.energy(dec_rows)) / target) ** 2 - 1.0) <= 1e-6, 'decoded norm tolerance')
    return packet


def decode_packet(packet):
    magic = packet[:4]
    if magic == b'ODD1':
        rows, a, b = decode_odd1(packet)
        checked_rows = _unpack_quant_body(packet[8:-32])
        lc.check(rows == checked_rows, 'odd1 decode mismatch')
        return rows, a, b
    if magic == b'SL15':
        lc.check(len(packet) == 3168 and sha256(packet[:-32]).digest() == packet[-32:], 'sl15 record')
        tag, hdr_mode, count, width, a, b = lc.SL15_HEADER.unpack_from(packet)
        lc.check((tag, hdr_mode, count, width) == (b'SL15', SPLIT_TAG, 24, 128), 'sl15 header')
        lc.check(
            math.isfinite(a) and math.isfinite(b) and a >= 0.0 and b >= 0.0 and (a > 0.0 or b > 0.0),
            'sl15 gains',
        )
        rows = _unpack_quant_body(packet[16:-32])
        return rows, a, b
    raise ValueError('packet magic')


def make_masked_fit(base_cls, torch_mod):
    """Subclass programs.Fit to zero inactive split-row gradients before clip and Adam."""
    class SplitMaskedFit(base_cls):
        def __init__(self, session, kind, seed, warm=False):
            lc.check(kind == 'logit' and not warm, 'split logit only')
            super().__init__(session, kind, seed, warm)
            lc.check(tuple(self.beta.shape) == (24, 128), 'table shape')
            lc.check(all(bool((self.beta[r] == 0).all()) for r in INACTIVE_ROWS), 'initial inactive nonzero')

        @torch_mod.no_grad()
        def blob(self):
            lc.check(all(bool((self.beta[r] == 0).all()) for r in INACTIVE_ROWS), 'inactive rows nonzero')
            data = super().blob()
            check_float_packet(data)
            return data

        @torch_mod.enable_grad()
        def training(self, blob):
            check_float_packet(blob)
            values = super().training(blob)
            for slot in INACTIVE_SLOTS:
                lc.check(bool((values[slot] == 0).all()), 'inactive slot nonzero')
            return values

        @torch_mod.no_grad()
        def update(self):
            lc.check(
                self.beta.grad is not None and tuple(self.beta.grad.shape) == (24, 128),
                'missing grad',
            )
            lc.check(bool(torch_mod.isfinite(self.beta.grad).all()), 'nonfinite grad')
            for r in INACTIVE_ROWS:
                self.beta.grad[r].zero_()
            lc.check(all(bool((self.beta.grad[r] == 0).all()) for r in INACTIVE_ROWS), 'inactive grad nonzero')
            stats = super().update()
            lc.check(all(bool((self.beta[r] == 0).all()) for r in INACTIVE_ROWS), 'inactive rows nonzero')
            state = self.opt.state.get(self.beta)
            if state:
                for key in ('exp_avg', 'exp_avg_sq'):
                    if key in state:
                        lc.check(all(bool((state[key][r] == 0).all()) for r in INACTIVE_ROWS), 'inactive adam state')
            return stats

    return SplitMaskedFit


@contextmanager
def masked_trainer(smallfit_mod, label, torch_mod):
    """Reuse smallfit.learn() with SplitMaskedFit without modifying pinned files."""
    orig_fit = smallfit_mod.Fit
    orig_emit = smallfit_mod.emit
    masked_cls = make_masked_fit(orig_fit, torch_mod)

    def tagged_emit(**kw):
        kw = dict(kw)
        kw['arm'] = label
        kw['mask'] = 'split'
        return orig_emit(**kw)

    smallfit_mod.Fit = masked_cls
    smallfit_mod.emit = tagged_emit
    try:
        yield masked_cls
    finally:
        smallfit_mod.Fit = orig_fit
        smallfit_mod.emit = orig_emit


def bind_split(blend_mod, run, config):
    check_zero_rows(config[0])
    lc.check(
        math.isfinite(config[1]) and math.isfinite(config[2]) and config[1] >= 0.0 and config[2] >= 0.0,
        'gains',
    )
    return blend_mod.bind(run, config)


def measure_split(blend_mod, run, val, config):
    check_zero_rows(config[0])
    return blend_mod.measure(run, val, config)


def select_primary(blend_mod, emit_fn, ceiling_fn, sha_fn, run, val, start_blob, arm, grid_pairs):
    results = []
    for i, (a, b) in enumerate(grid_pairs):
        blob = encode_primary(start_blob, a, b)
        config = decode_packet(blob)
        t0 = tick()
        loss, hits, n = measure_split(blend_mod, run, val, config)
        emit_fn(
            event='grid',
            arm=arm,
            mask='split',
            order=1,
            index=i,
            order_gain=a,
            mix_gain=b,
            packet=sha_fn(blob),
            loss=loss,
            hits=hits,
            total=n,
            seconds=tick() - t0,
            peak_kib=ceiling_fn(),
        )
        results.append((loss, i, blob))
    return min(results)[2]


def evaluate_arm(blend_mod, emit_fn, ceiling_fn, sha_fn, run, dev, out, arm, policy, pkt_bytes, begin):
    attach0 = tick()
    config = decode_packet(pkt_bytes)
    table_norm = math.sqrt(lc.energy(config[0]))
    with bind_split(blend_mod, run, config) as stats:
        install = tick() - attach0
        facts = run.facts()
        emit_fn(
            event='active',
            arm=arm,
            mask='split',
            order=1,
            policy=policy,
            order_gain=config[1],
            mix_gain=config[2],
            table_norm=table_norm,
            packet=sha_fn(pkt_bytes),
            bytes=len(pkt_bytes),
            setup=install,
            **facts,
        )
        run.decode(dev, arm, out)
        end = tick()
    undo = tick() - end
    run.verify(arm, full=True)
    total_elapsed = tick() - begin
    emit_fn(
        event='closed',
        arm=arm,
        mask='split',
        order=1,
        policy=policy,
        **stats,
        seconds=tick() - attach0,
        undo=undo,
        verify=tick() - end - undo,
        total_spent=total_elapsed,
        peak_kib=ceiling_fn(),
    )
    lc.check(total_elapsed < lc.BUDGET_S, 'deadline')
    return facts


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description='Train and evaluate one split 12-row (loop 2 even + loop 3 odd) expert-score edit.'
    )
    parser.add_argument('out', type=Path, help='Output directory for packets and predictions.')
    return parser.parse_args(argv)


def run_split(out):
    import torch as t
    from mask import Resident, attach, emit, rows, runtime, sha
    from live import PROBES
    import smallfit
    import blend

    out = out.resolve()
    begin = tick()
    runtime('st15_loop_split', 'train,validation,dev-prompts,retain')
    origin, norms = ol.verify_joint_baselines()
    out.mkdir(parents=True, exist_ok=True)

    emit(
        event='study',
        phase='split',
        order=1,
        seed=151901,
        active_slots=list(ACTIVE_SLOTS),
        active_rows=list(ACTIVE_ROWS),
        active_layers=list(ACTIVE_LAYERS),
        policies=['primary', 'equal'],
        grid=[list(g) for g in GRID],
        inputs=smallfit.check_inputs(),
        origin=sha(origin),
        target_norms={str(k): v for k, v in norms.items()},
        budget_s=lc.BUDGET_S,
    )
    tok = attach()
    tr, val, dev = (rows(tok, k) for k in ('train', 'validation', 'dev'))
    lc.check((len(tr), len(val), len(dev)) == (16, 4, 16), 'data')
    run = Resident(tok)
    root = smallfit.digest(run.weights)

    with bind_split(blend, run, ([[0.0] * 128 for _ in range(24)], 1.5, 1.5)):
        q = run.facts()
        lc.check(q['sha'] == PROBES, 'zero reference')
        emit(event='zero', **q)
    run.verify('zero', full=True)

    fit_label = 'split_o1'
    with masked_trainer(smallfit, fit_label, t):
        kind, orig, visits = smallfit.learn(run, 'logit1', tr, val, root)
    lc.check(kind == 'logit' and visits == 3, 'fit')
    float_bytes = ol.store(out, fit_label + '_float', orig)
    check_float_packet(float_bytes)
    run.verify(fit_label + '_fit', full=True)
    lc.check(tick() - begin < lc.BUDGET_S, 'deadline')

    primary_arm = fit_label + '_primary'
    primary_raw = select_primary(
        blend, emit, smallfit.ceiling, sha, run, val, float_bytes, primary_arm, GRID
    )
    primary_bytes = ol.store(out, primary_arm, primary_raw)
    decode_packet(primary_bytes)

    equal_arm = fit_label + '_equal'
    equal_raw = encode_equal(float_bytes, norms[1])
    lc.check(equal_raw[16:-32] == primary_bytes[8:-32], 'same quantized fit')
    equal_bytes = ol.store(out, equal_arm, equal_raw)
    decode_packet(equal_bytes)

    completed = []
    incomplete = False
    for pol, arm, pkt_bytes in (
        ('primary', primary_arm, primary_bytes),
        ('equal', equal_arm, equal_bytes),
    ):
        if not lc.can_start(lc.BUDGET_S, 0.0, tick() - begin, lc.EST_DECODE_ARM_S):
            emit(
                event='skipped',
                phase='split',
                reason='budget',
                arm=arm,
                order=1,
                policy=pol,
                remaining_s=lc.remaining_budget(lc.BUDGET_S, 0.0, tick() - begin),
                needed_s=lc.EST_DECODE_ARM_S + lc.CLEANUP_RESERVE_S,
            )
            incomplete = True
            break
        evaluate_arm(
            blend, emit, smallfit.ceiling, sha, run, dev, out,
            arm, pol, pkt_bytes, begin,
        )
        completed.append(arm)

    emit(
        event='complete',
        phase='split',
        count=len(completed),
        completed=completed,
        incomplete=incomplete,
        seconds=tick() - begin,
        total_spent=tick() - begin,
        peak_kib=smallfit.ceiling(),
    )


def main(argv=None):
    run_split(parse_args(argv).out)


if __name__ == '__main__':
    main()
