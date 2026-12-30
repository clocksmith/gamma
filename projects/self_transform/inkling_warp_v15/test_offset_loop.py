"""Model-free unit tests for loop_code.py and offset_loop.py."""
import ast
from contextlib import nullcontext
from hashlib import sha256
import math
from pathlib import Path
import struct
import sys
import types

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from factors import GRID, decode as decode_odd1, encode as encode_factors
import loop_code as lc
import offset_code
import offset_loop as ol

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


def masked_float_packet(source_blob, visit):
    rows = extract_rows(source_blob)
    for r in lc.inactive_rows(visit):
        rows[r] = [0.0] * 128
    return make_float_packet(rows)


def test_row_and_slot_mapping():
    # Parse TRACE directly from mediation.py without importing torch.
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
    require(lc.TRACE == med_trace and len(lc.TRACE) == 48, 'TRACE mismatch')

    require(list(lc.visit_rows(2)) == list(range(0, 12)), 'visit 2 rows')
    require(list(lc.visit_slots(2)) == list(range(18, 30)), 'visit 2 slots')
    require(list(lc.inactive_rows(2)) == list(range(12, 24)), 'visit 2 inactive rows')
    require(list(lc.inactive_slots(2)) == list(range(30, 42)), 'visit 2 inactive slots')

    require(list(lc.visit_rows(3)) == list(range(12, 24)), 'visit 3 rows')
    require(list(lc.visit_slots(3)) == list(range(30, 42)), 'visit 3 slots')
    require(list(lc.inactive_rows(3)) == list(range(0, 12)), 'visit 3 inactive rows')
    require(list(lc.inactive_slots(3)) == list(range(18, 30)), 'visit 3 inactive slots')

    # Both receiving visits cover the exact same 12 physical layers 6..17.
    for visit in (2, 3):
        slots = list(lc.visit_slots(visit))
        rows = list(lc.visit_rows(visit))
        require([s - 18 for s in slots] == rows, 'slot-row offset mismatch')
        require([lc.TRACE[s] for s in slots] == list(range(6, 18)), 'layer mapping mismatch')

    expect_raises(ValueError, lc.visit_rows, 1)
    expect_raises(ValueError, lc.visit_rows, 4)


def test_unchanged_joint_path_and_target_norms():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    for pair in GRID:
        a = offset_code.encode(origin, *pair)
        b = encode_factors(origin, *pair)
        require(a == b, f'joint quantizer parity failed for {pair}')

    pinned = [
        ('router01_logit1.bin', 'blend01_calibrated.bin', 28.29611),
        ('orders01_logit2float.bin', 'orders01_logit2.bin', 28.04078),
        ('orders01_logit3float.bin', 'orders01_logit3.bin', 28.51654),
    ]
    for order, (src_name, pkt_name, expected_norm) in enumerate(pinned, 1):
        src = (RECEIPTS / src_name).read_bytes()
        pkt = (RECEIPTS / pkt_name).read_bytes()
        require(offset_code.encode(src, 1.5, 1.5) == pkt, f'pinned bytes mismatch order {order}')
        norm = lc.target_norm(order, RECEIPTS)
        require(abs(norm - expected_norm) < 5e-6, f'target norm mismatch order {order}: {norm}')


def test_zero_row_encoding_vs_offset_code():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    for visit in (2, 3):
        masked = masked_float_packet(origin, visit)
        # offset_code.encode takes log2(0) on an all-zero row and must fail.
        expect_raises(ValueError, offset_code.encode, masked, 1.5, 1.5)

        # encode_primary explicitly encodes inactive rows as zeros and matches active rows identically.
        full_odd1 = offset_code.encode(origin, 1.5, 1.5)
        full_rows, _, _ = decode_odd1(full_odd1)
        for pair in GRID:
            pkt = lc.encode_primary(masked, visit, *pair)
            require(len(pkt) == 3160, 'ODD1 length')
            rows, ga, gb = lc.decode_packet(pkt, visit)
            require((ga, gb) == pair, 'primary gains')
            require(decode_odd1(pkt) == (rows, ga, gb), 'factors.decode parity')
            for r in lc.visit_rows(visit):
                require(rows[r] == full_rows[r], f'active row {r} mismatch')
            for r in lc.inactive_rows(visit):
                require(all(z == 0.0 for z in rows[r]), f'inactive row {r} not zero')
                raw_rec = pkt[8 + r * 130 : 8 + (r + 1) * 130]
                require(raw_rec == lc.ZERO_QUANT_ROW, f'inactive raw record {r} not explicit zero')

        # Equal-norm packet shares exact quantized row bytes and meets 1e-6 squared-norm tolerance.
        target = lc.target_norm(1, RECEIPTS)
        eq_pkt = lc.encode_equal(masked, visit, target)
        prim_pkt = lc.encode_primary(masked, visit, 1.5, 1.5)
        require(len(eq_pkt) == 3168, 'SL15 length')
        require(eq_pkt[16:-32] == prim_pkt[8:-32], 'equal packet must share primary quantized rows')
        eq_rows, ga, gb = lc.decode_packet(eq_pkt, visit)
        require(ga == gb and ga > 0.0, 'equal gains')
        rel_sq_err = abs((ga * math.sqrt(lc.energy(eq_rows)) / target) ** 2 - 1.0)
        require(rel_sq_err <= 1e-6, f'equal norm tolerance exceeded: {rel_sq_err}')
        # Wrong visit header must be refused fail-closed.
        expect_raises(ValueError, lc.decode_packet, eq_pkt, 3 if visit == 2 else 2)


def test_planted_nonzero_refused_fail_closed():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    target = lc.target_norm(1, RECEIPTS)
    for visit in (2, 3):
        clean_float = masked_float_packet(origin, visit)
        clean_primary = lc.encode_primary(clean_float, visit, 1.5, 1.5)
        clean_equal = lc.encode_equal(clean_float, visit, target)
        clean_rows, _, _ = lc.decode_packet(clean_primary, visit)

        # Plant a tiny nonzero in EVERY ONE of the 12 inactive rows.
        for bad_row in lc.inactive_rows(visit):
            col = (bad_row * 17) % 128

            # 1) Float packet tampered -> refused by check_float_packet, encode_primary, encode_equal.
            rows = extract_rows(clean_float)
            rows[bad_row][col] = 1e-12
            bad_float = make_float_packet(rows)
            expect_raises(ValueError, lc.check_float_packet, bad_float, visit)
            expect_raises(ValueError, lc.encode_primary, bad_float, visit, 1.5, 1.5)
            expect_raises(ValueError, lc.encode_equal, bad_float, visit, target)

            # 2) ODD1 quantized packet tampered (valid sha256, nonzero int8 in inactive row) -> refused.
            raw = bytearray(clean_primary[:-32])
            rec_off = 8 + bad_row * 130
            struct.pack_into('<h', raw, rec_off, -10)
            raw[rec_off + 2 + col] = 1
            bad_odd1 = bytes(raw) + sha256(raw).digest()
            expect_raises(ValueError, lc.decode_packet, bad_odd1, visit)

            # 3) ODD1 tampered with nonzero scale even when all q==0 -> refused.
            raw_scale = bytearray(clean_primary[:-32])
            struct.pack_into('<h', raw_scale, rec_off, -1)
            bad_scale = bytes(raw_scale) + sha256(raw_scale).digest()
            expect_raises(ValueError, lc.decode_packet, bad_scale, visit)

            # 4) SL15 equal-norm packet tampered (valid sha256, nonzero int8 in inactive row) -> refused.
            raw_eq = bytearray(clean_equal[:-32])
            eq_off = 16 + bad_row * 130
            raw_eq[eq_off + 2 + col] = 1
            bad_eq = bytes(raw_eq) + sha256(raw_eq).digest()
            expect_raises(ValueError, lc.decode_packet, bad_eq, visit)

            # 5) Decoded table passed to use-time guard -> refused.
            bad_table = [list(r) for r in clean_rows]
            bad_table[bad_row][col] = 1e-9
            expect_raises(ValueError, lc.check_zero_rows, bad_table, visit)
            expect_raises(ValueError, ol.bind_visit, None, None, (bad_table, 1.5, 1.5), visit)
            expect_raises(ValueError, ol.measure_visit, None, None, None, (bad_table, 1.5, 1.5), visit)


def test_masked_fit_and_trainer_reuse():
    # Test MaskedFit gradient masking before clip/Adam and fail-closed checks.
    # Runs with real torch when installed, or with a pure-Python mirror harness when torch is absent.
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

        for visit in (2, 3):
            cls = ol.make_masked_fit(MiniFit, visit, t)
            fit = cls(None, 'logit', 151901, False)
            lo, hi = lc.inactive_bounds(visit)
            alo, ahi = lc.visit_bounds(visit)
            # Run 3 steps with huge gradients on BOTH active and inactive rows.
            for _ in range(3):
                fit.opt.zero_grad(set_to_none=True)
                blob = fit.blob()
                vals = fit.training(blob)
                # Huge weight on inactive slots to verify clipping is unaffected by inactive grads.
                loss = sum((vals[s] * 100.0).sum() for s in lc.inactive_slots(visit))
                loss = loss + sum((vals[s] * 0.01).sum() for s in lc.visit_slots(visit))
                loss.backward()
                raw_active_norm = float(fit.beta.grad[alo:ahi].norm())
                stats = fit.update()
                require(abs(stats['gradient'] - raw_active_norm) < 1e-6, 'inactive grad leaked into clip norm')
                require(bool((fit.beta[lo:hi] == 0).all()), 'inactive rows drifted')
                require(float(fit.beta[alo:ahi].abs().max()) > 0.0, 'active rows did not update')
                lc.check_float_packet(fit.blob(), visit)
            # Plant nonzero in beta -> blob() refuses fail-closed.
            with t.no_grad():
                fit.beta[lo, 0] = 1e-6
            expect_raises(ValueError, fit.blob)
            # Plant nonzero in blob passed to training() -> refuses fail-closed.
            with t.no_grad():
                fit.beta[lo, 0] = 0.0
            bad_rows = extract_rows(fit.blob())
            bad_rows[lo][3] = 0.25
            expect_raises(ValueError, fit.training, make_float_packet(bad_rows))
    else:
        class FakeTensor:
            __hash__ = object.__hash__

            def __init__(self, data):
                self.data = [list(r) for r in data]
                self.shape = (len(self.data), len(self.data[0]))
                self.grad = None

            def __getitem__(self, item):
                if isinstance(item, slice):
                    return FakeSlice(self, item)
                return FakeRow(self.data[item])

            def __eq__(self, other):
                return FakeBool([[v == other for v in r] for r in self.data])

        class FakeRow:
            def __init__(self, row):
                self.row = row

            def __eq__(self, other):
                return FakeBool([[v == other for v in self.row]])

        class FakeSlice:
            def __init__(self, parent, sl):
                self.parent = parent
                self.sl = sl

            def zero_(self):
                for i in range(*self.sl.indices(len(self.parent.data))):
                    self.parent.data[i] = [0.0] * len(self.parent.data[i])

            def __eq__(self, other):
                return FakeBool([[v == other for v in r] for r in self.parent.data[self.sl]])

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
                return {slot: FakeRow(rows[i]) for i, slot in enumerate(range(18, 42))}

            def update(self):
                norm = math.sqrt(sum(v * v for r in self.beta.grad.data for v in r))
                lc.check(norm > 0.0, 'dead intervention')
                self.opt.step()
                return dict(gradient=norm)

        fake_smallfit = types.SimpleNamespace(Fit=FakeBaseFit, emit=lambda **kw: kw)
        for visit in (2, 3):
            with ol.masked_trainer(fake_smallfit, visit, f'v{visit}_o1', FakeTorch) as cls:
                fit = fake_smallfit.Fit(None, 'logit', 151901, False)
                require(isinstance(fit, cls), 'context manager replaced Fit')
                ev = fake_smallfit.emit(event='update', arm='logit1')
                require(ev['arm'] == f'v{visit}_o1' and ev['visit'] == visit, 'tagged emit')
                lo, hi = lc.inactive_bounds(visit)
                alo, ahi = lc.visit_bounds(visit)
                # Put huge gradient on inactive rows and tiny gradient on active rows.
                g = [[100.0 if lo <= r < hi else 0.01 for _ in range(128)] for r in range(24)]
                fit.beta.grad = FakeTensor(g)
                expected_norm = math.sqrt(12 * 128 * (0.01 ** 2))
                stats = fit.update()
                require(abs(stats['gradient'] - expected_norm) < 1e-9, 'inactive grad leaked into norm')
                for r in range(lo, hi):
                    require(all(v == 0.0 for v in fit.beta.data[r]), 'inactive row moved')
                for r in range(alo, ahi):
                    require(any(v != 0.0 for v in fit.beta.data[r]), 'active row stayed zero')
                lc.check_float_packet(fit.blob(), visit)
                # Planted nonzero in beta -> refused by blob().
                fit.beta.data[lo][5] = 1e-6
                expect_raises(ValueError, fit.blob)
                fit.beta.data[lo][5] = 0.0
                # Planted nonzero in blob -> refused by training().
                bad = extract_rows(fit.blob())
                bad[lo][5] = 0.5
                expect_raises(ValueError, fit.training, make_float_packet(bad))
                # Planted nonzero in Adam state -> refused by update().
                fit.opt.state[fit.beta]['exp_avg'].data[lo][0] = 1e-4
                fit.beta.grad = FakeTensor(g)
                expect_raises(ValueError, fit.update)
            require(fake_smallfit.Fit is FakeBaseFit, 'Fit not restored after context exit')


def test_select_primary_tie_breaking():
    origin = (RECEIPTS / 'router01_logit1.bin').read_bytes()
    masked = masked_float_packet(origin, 3)
    seen = []

    class FakeBlend:
        @staticmethod
        def measure(run, val, config):
            seen.append((config[1], config[2]))
            # Equal lowest loss on indices 1 and 4 -> index 1 must win (first on a tie).
            idx = len(seen) - 1
            loss = 0.25 if idx in (1, 4) else 0.50
            return loss, 10, 20

    chosen = ol.select_primary(
        FakeBlend,
        lambda **kw: None,
        lambda: 1024,
        lambda b: sha256(b).hexdigest(),
        None,
        None,
        masked,
        3,
        1,
        'v3_o1_primary',
        GRID,
    )
    require(seen == list(GRID), 'grid evaluation order')
    require(lc.decode_packet(chosen, 3)[1:] == GRID[1], 'tie must pick first in GRID')


def test_budget_and_cli_parsing():
    require(lc.PRIORITY == ('primary_v3', 'primary_v2', 'equal_v3', 'equal_v2'), 'priority order')
    require(lc.BUDGET_S == 3600.0, 'budget cap')

    # Budget admission vs refusal.
    require(lc.can_start(3600.0, 0.0, 0.0, lc.EST_STARTUP_S + lc.EST_FIRST_VISIT_S), 'fresh first fits')
    require(lc.can_start(3600.0, 1850.0, 0.0, lc.EST_STARTUP_S + lc.EST_REPEAT_PRIMARY_S), 'repeat primary fits')
    require(not lc.can_start(3600.0, 2900.0, 0.0, lc.EST_STARTUP_S + lc.EST_REPEAT_PRIMARY_S), 'over-budget primary refused')
    require(lc.can_start(3600.0, 2800.0, 0.0, lc.EST_STARTUP_S + lc.EST_REPEAT_EQUAL_S), 'equal fits with 800s left')
    require(not lc.can_start(3600.0, 3000.0, 0.0, lc.EST_STARTUP_S + lc.EST_REPEAT_EQUAL_S), 'over-budget equal refused')

    # CLI parsing for both entry points.
    a1 = ol.parse_args(['first', '/tmp/out1'])
    require(a1.mode == 'first' and a1.visit_list == (2, 3) and a1.spent == 0.0 and a1.budget == 3600.0, 'first defaults')
    require(a1.grid_pairs == GRID, 'default grid')

    a2 = ol.parse_args(['first', '/tmp/out1', '--visits', '3', '--spent', '12.5', '--grid', '1:1,1.5:1.5'])
    require(a2.visit_list == (3,) and a2.spent == 12.5 and a2.grid_pairs == ((1, 1), (1.5, 1.5)), 'first custom')

    a3 = ol.parse_args(['repeat', '/tmp/out2', '--policy', 'primary_v3', '--spent', '1820'])
    require(a3.mode == 'repeat' and a3.policy_kind == 'primary' and a3.visit == 3, 'repeat policy')
    require(a3.order_list == (2, 3) and a3.spent == 1820.0, 'repeat defaults')

    a4 = ol.parse_args(['repeat', '/tmp/out2', '--policy', 'equal_v2', '--spent', '2100', '--orders', '2'])
    require(a4.policy_kind == 'equal' and a4.visit == 2 and a4.order_list == (2,), 'repeat single order')

    # Repeat must require --spent.
    expect_raises(SystemExit, ol.parse_args, ['repeat', '/tmp/out2', '--policy', 'primary_v3'])
    # Negative spent rejected.
    expect_raises(ValueError, ol.parse_args, ['repeat', '/tmp/out2', '--policy', 'primary_v3', '--spent', '-1'])


def test_no_asserts_and_existing_pins_intact():
    for name in ('loop_code.py', 'offset_loop.py'):
        tree = ast.parse((HERE / name).read_text())
        asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
        require(not asserts, f'assert statement found in {name}')

    for manifest in ('SMALLFIT.sha256', 'BLEND.sha256', 'ORDERS.sha256', 'HALF.sha256'):
        for line in (HERE / manifest).read_text().splitlines():
            expected, rel = line.split()
            actual = sha256((HERE / rel).read_bytes()).hexdigest()
            require(actual == expected, f'pinned file changed: {manifest} -> {rel}')


def main():
    tests = [
        test_row_and_slot_mapping,
        test_unchanged_joint_path_and_target_norms,
        test_zero_row_encoding_vs_offset_code,
        test_planted_nonzero_refused_fail_closed,
        test_masked_fit_and_trainer_reuse,
        test_select_primary_tie_breaking,
        test_budget_and_cli_parsing,
        test_no_asserts_and_existing_pins_intact,
    ]
    for fn in tests:
        fn()
        print(f'PASS {fn.__name__}')
    print(f'OK {len(tests)}/{len(tests)} tests passed')


if __name__ == '__main__':
    main()
