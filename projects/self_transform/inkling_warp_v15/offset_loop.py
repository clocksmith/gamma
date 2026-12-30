"""Single-visit (loop 2 or loop 3) pre-sigmoid expert-score edits with fail-closed zero masks."""
import argparse
from contextlib import contextmanager
import math
from pathlib import Path
import sys
from time import perf_counter as tick

from factors import GRID, encode as original
from loop_code import (
    BUDGET_S,
    CLEANUP_RESERVE_S,
    EST_DECODE_ARM_S,
    EST_FIRST_VISIT_S,
    EST_STARTUP_S,
    HERE,
    POLICIES,
    PRIORITY,
    VISITS,
    can_start,
    check,
    check_float_packet,
    check_zero_rows,
    decode_packet,
    encode_equal,
    encode_primary,
    inactive_bounds,
    inactive_slots,
    remaining_budget,
    repeat_estimate,
    target_norm,
)
from offset_code import encode as encode_joint


def make_masked_fit(base_cls, visit, torch_mod):
    """Subclass programs.Fit to mask inactive-row gradients before clipping and Adam."""
    check(visit in VISITS, 'visit')
    lo, hi = inactive_bounds(visit)
    inactive = slice(lo, hi)
    zero_slots = tuple(inactive_slots(visit))

    class MaskedFit(base_cls):
        def __init__(self, session, kind, seed, warm=False):
            check(kind == 'logit' and not warm, 'single-visit logit only')
            super().__init__(session, kind, seed, warm)
            check(tuple(self.beta.shape) == (24, 128), 'table shape')
            check(bool((self.beta[inactive] == 0).all()), 'initial inactive nonzero')

        @torch_mod.no_grad()
        def blob(self):
            check(bool((self.beta[inactive] == 0).all()), 'inactive rows nonzero')
            data = super().blob()
            check_float_packet(data, visit)
            return data

        @torch_mod.enable_grad()
        def training(self, blob):
            check_float_packet(blob, visit)
            values = super().training(blob)
            for slot in zero_slots:
                check(bool((values[slot] == 0).all()), 'inactive slot nonzero')
            return values

        @torch_mod.no_grad()
        def update(self):
            check(
                self.beta.grad is not None and tuple(self.beta.grad.shape) == (24, 128),
                'missing grad',
            )
            check(bool(torch_mod.isfinite(self.beta.grad).all()), 'nonfinite grad')
            self.beta.grad[inactive].zero_()
            check(bool((self.beta.grad[inactive] == 0).all()), 'inactive grad nonzero')
            stats = super().update()
            check(bool((self.beta[inactive] == 0).all()), 'inactive rows nonzero')
            state = self.opt.state.get(self.beta)
            if state:
                for key in ('exp_avg', 'exp_avg_sq'):
                    if key in state:
                        check(bool((state[key][inactive] == 0).all()), 'inactive adam state')
            return stats

    return MaskedFit


@contextmanager
def masked_trainer(smallfit_mod, visit, label, torch_mod):
    """Reuse smallfit.learn() with a masked Fit subclass without modifying smallfit.py."""
    orig_fit = smallfit_mod.Fit
    orig_emit = smallfit_mod.emit
    masked_cls = make_masked_fit(orig_fit, visit, torch_mod)

    def tagged_emit(**kw):
        kw = dict(kw)
        kw['arm'] = label
        kw['visit'] = visit
        return orig_emit(**kw)

    smallfit_mod.Fit = masked_cls
    smallfit_mod.emit = tagged_emit
    try:
        yield masked_cls
    finally:
        smallfit_mod.Fit = orig_fit
        smallfit_mod.emit = orig_emit


def parse_int_list(text, allowed, name):
    parts = [p.strip() for p in text.split(',') if p.strip()]
    check(parts, name)
    values = []
    for p in parts:
        check(p.isdigit(), name)
        v = int(p)
        check(v in allowed and v not in values, name)
        values.append(v)
    return tuple(values)


def parse_grid(text):
    if text is None:
        return GRID
    pairs = []
    for item in text.split(','):
        item = item.strip()
        check(':' in item, 'grid item')
        a_str, b_str = item.split(':', 1)
        a, b = float(a_str), float(b_str)
        a = int(a) if a.is_integer() else a
        b = int(b) if b.is_integer() else b
        pair = (a, b)
        check(pair in GRID and pair not in pairs, 'grid pair')
        pairs.append(pair)
    check(pairs, 'empty grid')
    return tuple(pairs)


def build_parser():
    parser = argparse.ArgumentParser(
        description='Train and evaluate single-visit (loop 2 or loop 3) pre-sigmoid expert-score edits.'
    )
    sub = parser.add_subparsers(dest='mode', required=True)

    p_first = sub.add_parser('first', help='Order 151901, both visits, both policies.')
    p_first.add_argument('out', type=Path, help='Output directory for packets and predictions.')
    p_first.add_argument('--visits', default='2,3', help='Visits to run (default: 2,3).')
    p_first.add_argument('--spent', type=float, default=0.0, help='Wall seconds already spent.')
    p_first.add_argument('--budget', type=float, default=BUDGET_S, help='Shared wall cap in seconds.')
    p_first.add_argument('--grid', default=None, help='Optional subset of GRID as a:b,...')

    p_repeat = sub.add_parser('repeat', help='Orders 151902 and 151903 for one chosen policy.')
    p_repeat.add_argument('out', type=Path, help='Output directory for packets and predictions.')
    p_repeat.add_argument('--policy', required=True, choices=PRIORITY, help='Chosen clean policy.')
    p_repeat.add_argument('--spent', required=True, type=float, help='Wall seconds spent so far (incl. grading).')
    p_repeat.add_argument('--orders', default='2,3', help='Orders to run (default: 2,3).')
    p_repeat.add_argument('--budget', type=float, default=BUDGET_S, help='Shared wall cap in seconds.')
    p_repeat.add_argument('--grid', default=None, help='Optional subset of GRID as a:b,...')
    return parser


def parse_args(argv=None):
    args = build_parser().parse_args(argv)
    check(math.isfinite(args.spent) and args.spent >= 0.0, 'spent')
    check(math.isfinite(args.budget) and args.budget > 0.0, 'budget')
    args.grid_pairs = parse_grid(args.grid)
    if args.mode == 'first':
        args.visit_list = parse_int_list(args.visits, (2, 3), 'visits')
    else:
        args.order_list = parse_int_list(args.orders, (2, 3), 'orders')
        args.policy_kind, args.visit = POLICIES[args.policy]
    return args


def store(out, name, packet):
    file = out / (name + '.bin')
    with file.open('xb') as f:
        f.write(packet)
    saved = file.read_bytes()
    check(saved == packet, 'persistence')
    return saved


def bind_visit(blend_mod, run, config, visit):
    check_zero_rows(config[0], visit)
    check(
        math.isfinite(config[1]) and math.isfinite(config[2]) and config[1] >= 0.0 and config[2] >= 0.0,
        'gains',
    )
    return blend_mod.bind(run, config)


def measure_visit(blend_mod, run, val, config, visit):
    check_zero_rows(config[0], visit)
    return blend_mod.measure(run, val, config)


def select_primary(blend_mod, emit_fn, ceiling_fn, sha_fn, run, val, start_blob, visit, order, arm, grid_pairs):
    results = []
    for i, (a, b) in enumerate(grid_pairs):
        blob = encode_primary(start_blob, visit, a, b)
        config = decode_packet(blob, visit)
        t0 = tick()
        loss, hits, n = measure_visit(blend_mod, run, val, config, visit)
        emit_fn(
            event='grid',
            arm=arm,
            visit=visit,
            order=order,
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


def evaluate_arm(blend_mod, emit_fn, ceiling_fn, sha_fn, run, dev, out, arm, visit, order, policy, pkt_bytes, begin, spent, budget):
    attach0 = tick()
    config = decode_packet(pkt_bytes, visit)
    with bind_visit(blend_mod, run, config, visit) as stats:
        install = tick() - attach0
        facts = run.facts()
        emit_fn(
            event='active',
            arm=arm,
            visit=visit,
            order=order,
            policy=policy,
            order_gain=config[1],
            mix_gain=config[2],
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
        visit=visit,
        order=order,
        policy=policy,
        **stats,
        seconds=tick() - attach0,
        undo=undo,
        verify=tick() - end - undo,
        total_spent=spent + total_elapsed,
        peak_kib=ceiling_fn(),
    )
    check(spent + total_elapsed < budget, 'deadline')
    return facts


def verify_joint_baselines():
    origin = (HERE / 'receipts/router01_logit1.bin').read_bytes()
    check(all(encode_joint(origin, *g) == original(origin, *g) for g in GRID), 'quantizer parity')
    norms = {order: target_norm(order) for order in (1, 2, 3)}
    return origin, norms


def run_first(args):
    import torch as t
    from mask import Resident, attach, emit, rows, runtime, sha
    from live import PROBES
    import smallfit
    import blend

    out = args.out.resolve()
    begin = tick()
    runtime('st15_loop_first', 'train,validation,dev-prompts,retain')
    origin, norms = verify_joint_baselines()
    if not can_start(args.budget, args.spent, tick() - begin, EST_STARTUP_S + EST_FIRST_VISIT_S):
        emit(
            event='refused',
            phase='first',
            reason='budget',
            spent_s=args.spent,
            budget_s=args.budget,
            remaining_s=remaining_budget(args.budget, args.spent, tick() - begin),
            needed_s=EST_STARTUP_S + EST_FIRST_VISIT_S + CLEANUP_RESERVE_S,
        )
        raise ValueError('budget')
    out.mkdir(parents=True, exist_ok=True)

    emit(
        event='study',
        phase='first',
        order=1,
        seed=151901,
        visits=list(args.visit_list),
        policies=['primary', 'equal'],
        grid=[list(g) for g in args.grid_pairs],
        inputs=smallfit.check_inputs(),
        origin=sha(origin),
        target_norms={str(k): v for k, v in norms.items()},
        spent_s=args.spent,
        budget_s=args.budget,
    )
    tok = attach()
    tr, val, dev = (rows(tok, k) for k in ('train', 'validation', 'dev'))
    check((len(tr), len(val), len(dev)) == (16, 4, 16), 'data')
    run = Resident(tok)
    root = smallfit.digest(run.weights)

    with bind_visit(blend, run, ([[0.0] * 128 for _ in range(24)], 1.5, 1.5), 2):
        q = run.facts()
        check(q['sha'] == PROBES, 'zero reference')
        emit(event='zero', **q)
    run.verify('zero', full=True)

    completed = []
    incomplete = False
    for visit in args.visit_list:
        if not can_start(args.budget, args.spent, tick() - begin, EST_FIRST_VISIT_S):
            emit(
                event='skipped',
                phase='first',
                reason='budget',
                visit=visit,
                order=1,
                remaining_s=remaining_budget(args.budget, args.spent, tick() - begin),
                needed_s=EST_FIRST_VISIT_S + CLEANUP_RESERVE_S,
            )
            incomplete = True
            break

        fit_label = f'v{visit}_o1'
        with masked_trainer(smallfit, visit, fit_label, t):
            kind, orig, visits = smallfit.learn(run, 'logit1', tr, val, root)
        check(kind == 'logit' and visits == 3, 'fit')
        float_bytes = store(out, fit_label + '_float', orig)
        check_float_packet(float_bytes, visit)
        run.verify(fit_label + '_fit', full=True)
        check(args.spent + (tick() - begin) < args.budget, 'deadline')

        primary_arm = f'v{visit}_o1_primary'
        primary_raw = select_primary(
            blend, emit, smallfit.ceiling, sha, run, val, float_bytes, visit, 1, primary_arm, args.grid_pairs
        )
        primary_bytes = store(out, primary_arm, primary_raw)
        decode_packet(primary_bytes, visit)

        equal_arm = f'v{visit}_o1_equal'
        equal_raw = encode_equal(float_bytes, visit, norms[1])
        check(equal_raw[16:-32] == primary_bytes[8:-32], 'same quantized fit')
        equal_bytes = store(out, equal_arm, equal_raw)
        decode_packet(equal_bytes, visit)

        for pol, arm, pkt_bytes in (
            ('primary', primary_arm, primary_bytes),
            ('equal', equal_arm, equal_bytes),
        ):
            if not can_start(args.budget, args.spent, tick() - begin, EST_DECODE_ARM_S):
                emit(
                    event='skipped',
                    phase='first',
                    reason='budget',
                    arm=arm,
                    visit=visit,
                    order=1,
                    policy=pol,
                    remaining_s=remaining_budget(args.budget, args.spent, tick() - begin),
                    needed_s=EST_DECODE_ARM_S + CLEANUP_RESERVE_S,
                )
                incomplete = True
                break
            evaluate_arm(
                blend, emit, smallfit.ceiling, sha, run, dev, out,
                arm, visit, 1, pol, pkt_bytes, begin, args.spent, args.budget,
            )
            completed.append(arm)
        if incomplete:
            break

    emit(
        event='complete',
        phase='first',
        count=len(completed),
        completed=completed,
        incomplete=incomplete,
        seconds=tick() - begin,
        total_spent=args.spent + (tick() - begin),
        peak_kib=smallfit.ceiling(),
    )


def run_repeat(args):
    import torch as t
    from mask import Resident, attach, emit, rows, runtime, sha
    import smallfit
    import blend

    out = args.out.resolve()
    begin = tick()
    runtime('st15_loop_repeat', 'train,validation,dev-prompts,retain')
    origin, norms = verify_joint_baselines()
    per_order_est = repeat_estimate(args.policy_kind)

    if not can_start(args.budget, args.spent, tick() - begin, EST_STARTUP_S + per_order_est):
        emit(
            event='refused',
            phase='repeat',
            reason='budget',
            policy=args.policy,
            visit=args.visit,
            orders=list(args.order_list),
            spent_s=args.spent,
            budget_s=args.budget,
            remaining_s=remaining_budget(args.budget, args.spent, tick() - begin),
            needed_s=EST_STARTUP_S + per_order_est + CLEANUP_RESERVE_S,
        )
        raise ValueError('budget')
    out.mkdir(parents=True, exist_ok=True)

    emit(
        event='study',
        phase='repeat',
        policy=args.policy,
        policy_kind=args.policy_kind,
        visit=args.visit,
        orders=list(args.order_list),
        grid=[list(g) for g in args.grid_pairs],
        inputs=smallfit.check_inputs(),
        origin=sha(origin),
        target_norms={str(k): v for k, v in norms.items()},
        spent_s=args.spent,
        budget_s=args.budget,
    )
    tok = attach()
    tr, val, dev = (rows(tok, k) for k in ('train', 'validation', 'dev'))
    check((len(tr), len(val), len(dev)) == (16, 4, 16), 'data')
    run = Resident(tok)
    root = smallfit.digest(run.weights)

    completed = []
    incomplete = False
    stopped_reason = None
    for order in args.order_list:
        if not can_start(args.budget, args.spent, tick() - begin, per_order_est):
            emit(
                event='skipped',
                phase='repeat',
                reason='budget',
                policy=args.policy,
                visit=args.visit,
                order=order,
                remaining_s=remaining_budget(args.budget, args.spent, tick() - begin),
                needed_s=per_order_est + CLEANUP_RESERVE_S,
            )
            incomplete = True
            break

        fit_label = f'v{args.visit}_o{order}'
        with masked_trainer(smallfit, args.visit, fit_label, t):
            kind, orig, visits = smallfit.learn(run, f'logit{order}', tr, val, root)
        check(kind == 'logit' and visits == 3, 'fit')
        float_bytes = store(out, fit_label + '_float', orig)
        check_float_packet(float_bytes, args.visit)
        run.verify(fit_label + '_fit', full=True)
        check(args.spent + (tick() - begin) < args.budget, 'deadline')

        arm = f'v{args.visit}_o{order}_{args.policy_kind}'
        if args.policy_kind == 'primary':
            pkt_raw = select_primary(
                blend, emit, smallfit.ceiling, sha, run, val, float_bytes, args.visit, order, arm, args.grid_pairs
            )
        else:
            pkt_raw = encode_equal(float_bytes, args.visit, norms[order])
        pkt_bytes = store(out, arm, pkt_raw)
        decode_packet(pkt_bytes, args.visit)

        facts = evaluate_arm(
            blend, emit, smallfit.ceiling, sha, run, dev, out,
            arm, args.visit, order, args.policy_kind, pkt_bytes, begin, args.spent, args.budget,
        )
        completed.append(arm)
        if facts['kept'] < 15:
            stopped_reason = 'lost_fact'
            emit(
                event='stopped',
                phase='repeat',
                reason='lost_fact',
                arm=arm,
                order=order,
                kept=facts['kept'],
                lost=facts['lost'],
            )
            break

    emit(
        event='complete',
        phase='repeat',
        policy=args.policy,
        count=len(completed),
        completed=completed,
        incomplete=incomplete,
        stopped_reason=stopped_reason,
        seconds=tick() - begin,
        total_spent=args.spent + (tick() - begin),
        peak_kib=smallfit.ceiling(),
    )


def main(argv=None):
    args = parse_args(argv)
    if args.mode == 'first':
        run_first(args)
    else:
        run_repeat(args)


if __name__ == '__main__':
    main()
