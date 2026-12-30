"""Model-free unit tests for offset_split.py."""
import ast
from hashlib import sha256
import math
from pathlib import Path
import struct
import sys
import types

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from factors import GRID, decode as decode_odd1
import loop_code as lc
import offset_code
import offset_split as osplit

RECEIPTS = HERE / 'receipts'


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def expect_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f'expected {exc_type.__name__} from {fn.__name__}')


def make_float_packet(rows):
    body = b''.join(struct.pack('<128f', *row) for row in rows)
    pre = lc.FLOAT_HEADER + body
    return pre + sha256(pre).digest()


def extract_rows(blob):
    return [list(r) for r in struct.iter_unpack('<128f', blob[8:-32])]


def masked_split_float(source_blob):
    rows = extract_rows(source_blob)
    for r in osplit.INACTIVE_ROWS:
        rows[r] = [0.0] * 128
    return make_float_packet(rows)


def test_split_row_loop_and_layer_mapping():
    med_src = (HERE / 'mediation.py').read_text()
    med_tree = ast.parse(med_src)
    trace_expr = None
    for node in med_tree.body:
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == 'TRACE' for t in node.targets
        ):
            trace_expr = ast.get_source_segment(med_src, node.value)
            break
    require(trace_expr is not None, 'TRACE missing in mediation.py')
    med_trace = tuple(eval(trace_expr, {'range': range, 'list': list}))
    require(lc.TRACE == med_trace and len(med_trace) == 48, 'TRACE mismatch')

    require(osplit.LOOP2_SLOTS == (18, 20, 22, 24, 26, 28), 'loop 2 slots')
    require(osplit.LOOP3_SLOTS == (31, 33, 35, 37, 39, 41), 'loop 3 slots')
    require(osplit.ACTIVE_SLOTS == (18, 20, 22, 24, 26, 28, 31, 33, 35, 37, 39, 41), 'active slots')
    require(osplit.ACTIVE_ROWS == (0, 2, 4, 6, 8, 10, 13, 15, 17, 19, 21, 23), 'active rows')
    require(osplit.INACTIVE_ROWS == (1, 3, 5, 7, 9, 11, 12, 14, 16, 18, 20, 22), 'inactive rows')
    require(osplit.INACTIVE_SLOTS == (19, 21, 23, 25, 27, 29, 30, 32, 34, 36, 38, 40), 'inactive slots')

    # Verify loop membership and exact layer parity for each half.
    loop2_set = set(lc.visit_slots(2))
    loop3_set = set(lc.visit_slots(3))
    require(all(s in loop2_set for s in osplit.LOOP2_SLOTS), 'loop 2 slot membership')
    require(all(s in loop3_set for s in osplit.LOOP3_SLOTS), 'loop 3 slot membership')
    require([med_trace[s] for s in osplit.LOOP2_SLOTS] == [6, 8, 10, 12, 14, 16], 'loop 2 even layers')
    require([med_trace[s] for s in osplit.LOOP3_SLOTS] == [7, 9, 11, 13, 15, 17], 'loop 3 odd layers')

    # Verify each physical layer 6..17 is edited exactly once across the 12 active rows.
    edited_layers = [med_trace[18 + r] for r in osplit.ACTIVE_ROWS]
    require(len(edited_layers) == 12, '12 active rows')
    require(len(set(edited_layers)) == 12, 'duplicate layer edited')
    require(sorted(edited_layers) == list(range(6, 18)), 'layers 6..17 not covered once each')

    # Active and inactive partition all 24 rows cleanly.
    require(set(osplit.ACTIVE_ROWS) | set(osplit.INACTIVE_ROWS) == set(range(24)), 'partition union')
    require(not (set(osplit.ACTIVE_ROWS) & set(osplit.INACTIVE_ROWS)), 'partition disjoint')


def test_zero_row_encoding_and_equal_norm():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    masked = masked_split_float(origin)

    # offset_code.encode fails on log2(0) for inactive zero rows.
    expect_raises(ValueError, offset_code.encode, masked, 1.5, 1.5)

    full_rows, _, _ = decode_odd1(offset_code.encode(origin, 1.5, 1.5))
    for pair in GRID:
        pkt = osplit.encode_primary(masked, *pair)
        require(len(pkt) == 3160, 'ODD1 size')
        rows, ga, gb = osplit.decode_packet(pkt)
        require((ga, gb) == pair, 'primary gains')
        require(decode_odd1(pkt) == (rows, ga, gb), 'factors.decode parity')
        for r in osplit.ACTIVE_ROWS:
            require(rows[r] == full_rows[r], f'active row {r} mismatch')
        for r in osplit.INACTIVE_ROWS:
            require(all(z == 0.0 for z in rows[r]), f'inactive row {r} nonzero')
            raw_rec = pkt[8 + r * 130 : 8 + (r + 1) * 130]
            require(raw_rec == lc.ZERO_QUANT_ROW, f'inactive raw record {r} not explicit zero')

    target = lc.target_norm(1, RECEIPTS)
    eq_pkt = osplit.encode_equal(masked, target)
    prim_pkt = osplit.encode_primary(masked, 1.5, 1.5)
    require(len(eq_pkt) == 3168, 'SL15 size')
    require(eq_pkt[16:-32] == prim_pkt[8:-32], 'equal packet must share primary quantized body')
    eq_rows, ga, gb = osplit.decode_packet(eq_pkt)
    require(ga == gb and ga > 0.0, 'equal gains')
    rel_sq_err = abs((ga * math.sqrt(lc.energy(eq_rows)) / target) ** 2 - 1.0)
    require(rel_sq_err <= 1e-6, f'equal norm tolerance exceeded: {rel_sq_err}')

    # Cross-format separation: single-visit decoder rejects split SL15 header and vice versa.
    expect_raises(ValueError, lc.decode_packet, eq_pkt, 2)
    expect_raises(ValueError, lc.decode_packet, eq_pkt, 3)
    v2_pkt = lc.encode_equal(
        make_float_packet([extract_rows(origin)[r] if r < 12 else [0.0] * 128 for r in range(24)]),
        2,
        target,
    )
    expect_raises(ValueError, osplit.decode_packet, v2_pkt)


def test_planted_nonzero_refused_fail_closed():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    target = lc.target_norm(1, RECEIPTS)
    clean_float = masked_split_float(origin)
    clean_primary = osplit.encode_primary(clean_float, 1.5, 1.5)
    clean_equal = osplit.encode_equal(clean_float, target)
    clean_rows, _, _ = osplit.decode_packet(clean_primary)

    for bad_row in osplit.INACTIVE_ROWS:
        col = (bad_row * 13) % 128

        # 1) Float packet tampered -> refused.
        rows = extract_rows(clean_float)
        rows[bad_row][col] = 1e-12
        bad_float = make_float_packet(rows)
        expect_raises(ValueError, osplit.check_float_packet, bad_float)
        expect_raises(ValueError, osplit.encode_primary, bad_float, 1.5, 1.5)
        expect_raises(ValueError, osplit.encode_equal, bad_float, target)

        # 2) ODD1 quantized packet tampered -> refused.
        raw = bytearray(clean_primary[:-32])
        rec_off = 8 + bad_row * 130
        struct.pack_into('<h', raw, rec_off, -10)
        raw[rec_off + 2 + col] = 1
        bad_odd1 = bytes(raw) + sha256(raw).digest()
        expect_raises(ValueError, osplit.decode_packet, bad_odd1)

        # 3) ODD1 nonzero scale with all-zero q -> refused.
        raw_scale = bytearray(clean_primary[:-32])
        struct.pack_into('<h', raw_scale, rec_off, -1)
        bad_scale = bytes(raw_scale) + sha256(raw_scale).digest()
        expect_raises(ValueError, osplit.decode_packet, bad_scale)

        # 4) SL15 packet tampered -> refused.
        raw_eq = bytearray(clean_equal[:-32])
        eq_off = 16 + bad_row * 130
        raw_eq[eq_off + 2 + col] = 1
        bad_eq = bytes(raw_eq) + sha256(raw_eq).digest()
        expect_raises(ValueError, osplit.decode_packet, bad_eq)

        # 5) Use-time guards -> refused.
        bad_table = [list(r) for r in clean_rows]
        bad_table[bad_row][col] = 1e-9
        expect_raises(ValueError, osplit.check_zero_rows, bad_table)
        expect_raises(ValueError, osplit.bind_split, None, None, (bad_table, 1.5, 1.5))
        expect_raises(ValueError, osplit.measure_split, None, None, None, (bad_table, 1.5, 1.5))


def test_masked_fit_and_trainer_reuse():
    try:
        import torch as t
    except ImportError:
        t = None

    if t is not None:
        class MiniFit:
            def __init__(self, session, kind, seed, warm=False):
                self.kind = kind
                self.passes = 3
                self.beta = t.zeros(24, 128, requires_grad=True)
                self.leaves = [self.beta]
                self.opt = t.optim.Adam([dict(params=[self.beta], lr=0.05)], eps=1e-9, foreach=False)

            @t.no_grad()
            def blob(self):
                return make_float_packet(self.beta.detach().tolist())

            @t.enable_grad()
            def training(self, blob):
                rows = t.tensor(extract_rows(blob), dtype=t.float32)
                return {slot: rows[i] + (self.beta[i] - self.beta[i].detach()) for i, slot in enumerate(range(18, 42))}

            @t.no_grad()
            def update(self):
                norms = [float(x.grad.norm()) for x in self.leaves]
                grad = float(t.nn.utils.clip_grad_norm_(self.leaves, 1.0, error_if_nonfinite=True))
                lc.check(grad > 0 and norms[-1] > 0, 'dead intervention')
                self.opt.step()
                return dict(gradient=grad, parts=norms, peak=float(self.beta.abs().max()))

        cls = osplit.make_masked_fit(MiniFit, t)
        fit = cls(None, 'logit', 151901, False)
        for _ in range(3):
            fit.opt.zero_grad(set_to_none=True)
            blob = fit.blob()
            vals = fit.training(blob)
            loss = sum((vals[s] * 100.0).sum() for s in osplit.INACTIVE_SLOTS)
            loss = loss + sum((vals[s] * 0.01).sum() for s in osplit.ACTIVE_SLOTS)
            loss.backward()
            raw_active_norm = math.sqrt(sum(float(fit.beta.grad[r].square().sum()) for r in osplit.ACTIVE_ROWS))
            stats = fit.update()
            require(abs(stats['gradient'] - raw_active_norm) < 1e-5, 'inactive grad leaked into clip norm')
            for r in osplit.INACTIVE_ROWS:
                require(bool((fit.beta[r] == 0).all()), f'inactive row {r} drifted')
            for r in osplit.ACTIVE_ROWS:
                require(float(fit.beta[r].abs().max()) > 0.0, f'active row {r} did not update')
            osplit.check_float_packet(fit.blob())
        with t.no_grad():
            fit.beta[osplit.INACTIVE_ROWS[0], 0] = 1e-6
        expect_raises(ValueError, fit.blob)
        with t.no_grad():
            fit.beta[osplit.INACTIVE_ROWS[0], 0] = 0.0
        bad_rows = extract_rows(fit.blob())
        bad_rows[osplit.INACTIVE_ROWS[-1]][7] = 0.25
        expect_raises(ValueError, fit.training, make_float_packet(bad_rows))
    else:
        class FakeRow:
            def __init__(self, parent, idx):
                self.parent = parent
                self.idx = idx

            def zero_(self):
                self.parent.data[self.idx] = [0.0] * len(self.parent.data[self.idx])

            def __eq__(self, other):
                return FakeBool([[v == other for v in self.parent.data[self.idx]]])

        class FakeTensor:
            __hash__ = object.__hash__

            def __init__(self, data):
                self.data = [list(r) for r in data]
                self.shape = (len(self.data), len(self.data[0]))
                self.grad = None

            def __getitem__(self, idx):
                return FakeRow(self, idx)

        class FakeBool:
            def __init__(self, grid):
                self.grid = grid

            def all(self):
                return all(all(r) for r in self.grid)

        class FakeOpt:
            def __init__(self, param):
                self.param = param
                self.state = {
                    param: {
                        'exp_avg': FakeTensor([[0.0] * 128 for _ in range(24)]),
                        'exp_avg_sq': FakeTensor([[0.0] * 128 for _ in range(24)]),
                    }
                }

            def step(self):
                st = self.state[self.param]
                for i in range(24):
                    for j in range(128):
                        g = self.param.grad.data[i][j]
                        m = 0.9 * st['exp_avg'].data[i][j] + 0.1 * g
                        v = 0.999 * st['exp_avg_sq'].data[i][j] + 0.001 * g * g
                        st['exp_avg'].data[i][j] = m
                        st['exp_avg_sq'].data[i][j] = v
                        self.param.data[i][j] -= 0.05 * m / (math.sqrt(v) + 1e-9)

        class FakeTorch:
            @staticmethod
            def no_grad():
                def dec(fn):
                    return fn
                return dec

            @staticmethod
            def enable_grad():
                def dec(fn):
                    return fn
                return dec

            @staticmethod
            def isfinite(tensor):
                return FakeBool([[math.isfinite(v) for v in r] for r in tensor.data])

        class FakeBaseFit:
            def __init__(self, session, kind, seed, warm=False):
                self.kind = kind
                self.passes = 3
                self.beta = FakeTensor([[0.0] * 128 for _ in range(24)])
                self.opt = FakeOpt(self.beta)

            def blob(self):
                return make_float_packet(self.beta.data)

            def training(self, blob):
                rows = extract_rows(blob)
                t = FakeTensor(rows)
                return {slot: FakeRow(t, i) for i, slot in enumerate(range(18, 42))}

            def update(self):
                norm = math.sqrt(sum(v * v for r in self.beta.grad.data for v in r))
                lc.check(norm > 0.0, 'dead intervention')
                self.opt.step()
                return dict(gradient=norm)

        fake_smallfit = types.SimpleNamespace(Fit=FakeBaseFit, emit=lambda **kw: kw)
        with osplit.masked_trainer(fake_smallfit, 'split_o1', FakeTorch) as cls:
            fit = fake_smallfit.Fit(None, 'logit', 151901, False)
            require(isinstance(fit, cls), 'context manager replaced Fit')
            ev = fake_smallfit.emit(event='update', arm='logit1')
            require(ev['arm'] == 'split_o1' and ev['mask'] == 'split', 'tagged emit')
            g = [[100.0 if r in osplit.INACTIVE_ROW_SET else 0.01 for _ in range(128)] for r in range(24)]
            fit.beta.grad = FakeTensor(g)
            expected_norm = math.sqrt(12 * 128 * (0.01 ** 2))
            stats = fit.update()
            require(abs(stats['gradient'] - expected_norm) < 1e-9, 'inactive grad leaked into norm')
            for r in osplit.INACTIVE_ROWS:
                require(all(v == 0.0 for v in fit.beta.data[r]), f'inactive row {r} moved')
            for r in osplit.ACTIVE_ROWS:
                require(any(v != 0.0 for v in fit.beta.data[r]), f'active row {r} stayed zero')
            osplit.check_float_packet(fit.blob())

            # Plant nonzero in beta -> refused by blob().
            fit.beta.data[osplit.INACTIVE_ROWS[0]][5] = 1e-6
            expect_raises(ValueError, fit.blob)
            fit.beta.data[osplit.INACTIVE_ROWS[0]][5] = 0.0

            # Plant nonzero in blob -> refused by training().
            bad = extract_rows(fit.blob())
            bad[osplit.INACTIVE_ROWS[-1]][5] = 0.5
            expect_raises(ValueError, fit.training, make_float_packet(bad))

            # Plant nonzero in Adam state -> refused by update().
            fit.opt.state[fit.beta]['exp_avg'].data[osplit.INACTIVE_ROWS[3]][0] = 1e-4
            fit.beta.grad = FakeTensor(g)
            expect_raises(ValueError, fit.update)
        require(fake_smallfit.Fit is FakeBaseFit, 'Fit not restored after context exit')


def test_select_primary_cli_and_pins_intact():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    masked = masked_split_float(origin)
    seen = []

    class FakeBlend:
        @staticmethod
        def measure(run, val, config):
            seen.append((config[1], config[2]))
            idx = len(seen) - 1
            loss = 0.2 if idx in (2, 5) else 0.6
            return loss, 10, 20

    chosen = osplit.select_primary(
        FakeBlend,
        lambda **kw: None,
        lambda: 1024,
        lambda b: sha256(b).hexdigest(),
        None,
        None,
        masked,
        'split_o1_primary',
        GRID,
    )
    require(seen == list(GRID), 'grid order')
    require(osplit.decode_packet(chosen)[1:] == GRID[2], 'tie must pick first in GRID')

    a1 = osplit.parse_args(['/tmp/split_out'])
    require(a1.out == Path('/tmp/split_out'), 'cli out path')
    expect_raises(SystemExit, osplit.parse_args, ['/tmp/split_out', '--spent', '10'])

    # Zero assert statements in offset_split.py.
    tree = ast.parse((HERE / 'offset_split.py').read_text())
    asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    require(not asserts, 'assert statement found in offset_split.py')

    # Verify all existing pinned manifests remain 100% intact.
    manifests = (
        'ONE-LOOP-RESULT.sha256',
        'SMALLFIT.sha256',
        'BLEND.sha256',
        'ORDERS.sha256',
        'HALF.sha256',
    )
    for manifest in manifests:
        for line in (HERE / manifest).read_text().splitlines():
            expected, rel = line.split()
            actual = sha256((HERE / rel).read_bytes()).hexdigest()
            require(actual == expected, f'pinned file changed: {manifest} -> {rel}')


def main():
    tests = [
        test_split_row_loop_and_layer_mapping,
        test_zero_row_encoding_and_equal_norm,
        test_planted_nonzero_refused_fail_closed,
        test_masked_fit_and_trainer_reuse,
        test_select_primary_cli_and_pins_intact,
    ]
    for fn in tests:
        fn()
        print(f'PASS {fn.__name__}')
    print(f'OK {len(tests)}/{len(tests)} tests passed')


if __name__ == '__main__':
    main()
