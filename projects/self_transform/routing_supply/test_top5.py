"""Tests on made-up data for top5.py (lure, noise, known-date isolation, lazy DEV, determinism, scale)."""
import ast
import datetime
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import top5


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def write_jsonl(path, rows):
    Path(path).write_text(
        ''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows),
        encoding='utf-8',
    )


def day_str(start_date, offset_days):
    return (start_date + datetime.timedelta(days=offset_days)).isoformat()


def make_lure_dataset(base_date=datetime.date(2020, 1, 1)):
    """Synthetic 6-class dataset with a planted lure word making C0 steal C1 cases.

    C0 has 14 strong core words plus 'luretrap'. C1 has 14 core words in 70% of cases
    (so Unlearned fills OWN(C1) with easy core words) and 30% lured cases containing
    'luretrap' (pulling nearest_average to C0 while C1 stays in top 5) plus rare-subscope
    clues 'subclue1a/b' and false-positive markers 'fpcue0a/b' (never in true C0).
    """
    classes = [f'VAL_{k}' for k in range(6)]
    history = []
    known = []
    dev = []

    def core_words(k):
        return ' '.join(f'corek{k}w{j:02d}' for j in range(14))

    # 240 history rows across 240 distinct days (1 per day), known = same day.
    for i in range(240):
        k = i % 6
        rid = f'HID_{i:04d}'
        d = day_str(base_date, i)
        if k == 0:
            text = f'{core_words(0)} luretrap luretrap luretrap c0anchor'
        elif k == 1 and (i // 6) % 3 == 0:
            # Lured C1 case: C0 lure pulls nearest_average to VAL_0 while VAL_1 stays in top 5.
            # Does NOT contain C1's top-12 core words, so Unlearned misses it while Learned fixes it.
            text = 'luretrap luretrap luretrap luretrap corek0w00 corek0w01 corek0w02 corek0w03 corek0w04 subclue1a subclue1b fpcue0a fpcue0b'
        else:
            text = f'{core_words(k)} normaltok{k}'
        history.append(dict(id=rid, date=d, group=f'HG_{i:04d}', text=text, label=classes[k]))
        known.append(dict(id=rid, known=d))

    # 60 dev rows after history (days 250..309).
    for i in range(60):
        k = i % 6
        rid = f'DID_{i:04d}'
        d = day_str(base_date, 250 + i)
        if k == 0:
            text = f'{core_words(0)} luretrap luretrap luretrap c0anchor'
        elif k == 1 and (i // 6) % 2 == 0:
            # 5 lured C1 dev cases out of 60 (>8% of dev).
            text = 'luretrap luretrap luretrap luretrap corek0w00 corek0w01 corek0w02 corek0w03 corek0w04 subclue1a subclue1b fpcue0a fpcue0b'
        else:
            text = f'{core_words(k)} normaltok{k}'
        dev.append(dict(id=rid, date=d, group=f'DG_{i:04d}', text=text, label=classes[k]))

    return history, dev, known


def make_noise_dataset(seed=77, n_hist=200, n_dev=60, n_classes=6):
    """Pure random noise across classes: must STOP cleanly."""
    rng = random.Random(seed)
    base = datetime.date(2020, 1, 1)
    vocab = [f'tok{i:03d}' for i in range(120)]
    classes = [f'NOISE_{k}' for k in range(n_classes)]
    history = []
    known = []
    dev = []
    for i in range(n_hist):
        rid = f'NH_{i:04d}'
        d = day_str(base, i)
        text = ' '.join(rng.sample(vocab, 10))
        history.append(dict(id=rid, date=d, group=f'NHG_{i:04d}', text=text, label=classes[rng.randrange(n_classes)]))
        known.append(dict(id=rid, known=d))
    for i in range(n_dev):
        rid = f'ND_{i:04d}'
        d = day_str(base, n_hist + 10 + i)
        text = ' '.join(rng.sample(vocab, 10))
        dev.append(dict(id=rid, date=d, group=f'NDG_{i:04d}', text=text, label=classes[rng.randrange(n_classes)]))
    return history, dev, known


def test_1_planted_lure_learned_beats_unlearned_and_opens():
    history, dev, known = make_lure_dataset()
    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'history.jsonl'
        dp = Path(tmp) / 'dev.jsonl'
        kp = Path(tmp) / 'known.jsonl'
        write_jsonl(hp, history)
        write_jsonl(dp, dev)
        write_jsonl(kp, known)

        res = top5.run_top5(hp, dp, kp)
        require(res['decision'] == 'OPEN', f'expected OPEN on planted lure, got: {res}')
        require(res['holdout']['bars']['gate_a_passed'] is True, f'holdout gate a failed: {res}')
        require(res['dev']['opened'] is True, 'dev must be opened')

        # Learned must beat nearest_average and unlearned on both holdout and dev!
        ha = res['holdout']['arms']
        da = res['dev']['arms']
        require(ha['learned']['right'] > ha['nearest_average']['right'], f'holdout learned <= base: {ha}')
        require(ha['learned']['right'] > ha['unlearned']['right'], f'holdout learned <= unlearned: {ha}')
        require(da['learned']['right'] > da['nearest_average']['right'], f'dev learned <= base: {da}')
        require(da['learned']['right'] > da['unlearned']['right'], f'dev learned <= unlearned: {da}')
        require(da['r1_median']['right'] <= da['nearest_average']['right'], f'R1 beat base: {da}')
        require(da['r2_median']['right'] <= da['nearest_average']['right'], f'R2 beat base: {da}')
        require(da['learned']['lost'] == 0, f'expected 0 regressions on clean lure, got {da["learned"]}')

        # Verify usurper-mixture contrast kept rival lure word 'luretrap' OUT of OWN(VAL_1)!
        fit_full = top5.build_all_cards(history, {r['id']: r['known'] for r in known})
        lure_wid = fit_full['word_to_id']['luretrap']
        require(lure_wid not in fit_full['learned']['VAL_1'][0], 'rival lure word leaked into OWN(VAL_1)!')
        require(fit_full['word_to_id']['subclue1a'] in fit_full['learned']['VAL_1'][0], 'subclue1a missing from OWN(VAL_1)')
        require(fit_full['word_to_id']['fpcue0a'] in fit_full['learned']['VAL_0'][1], 'fpcue0a missing from NOT-OURS(VAL_0)')

        # Verify exact per-value card length matching and disjoint halves across Learned, Unlearned, R1, R2.
        for v, (k_pos, k_neg) in fit_full['card_counts'].items():
            for arm_cards in [fit_full['learned'], fit_full['unlearned']] + fit_full['r1'] + fit_full['r2']:
                own_s, not_s = arm_cards[v]
                require(len(own_s) == k_pos and len(not_s) == k_neg, f'length mismatch for {v}: {(len(own_s), len(not_s))} != {(k_pos, k_neg)}')
                require(own_s.isdisjoint(not_s), f'overlapping OWN and NOT-OURS for {v}')

        # Verify CLI prints counts only: NEVER an ID, value, or word!
        proc = subprocess.run(
            [sys.executable, '-B', str(HERE / 'top5.py'), str(hp), str(dp), str(kp)],
            capture_output=True,
            text=True,
            check=True,
        )
        out = proc.stdout
        for forbidden in ('HID_0000', 'DID_0000', 'VAL_0', 'VAL_1', 'luretrap', 'subclue1a', 'fpcue0a'):
            require(forbidden not in out, f'stdout leaked forbidden token {forbidden!r}')
        parsed = json.loads(out)
        require(parsed == res, 'CLI output must equal run_top5 output')
    print('PASS test_1_planted_lure_learned_beats_unlearned_and_opens')


def test_2_pure_noise_stops():
    history, dev, known = make_noise_dataset()
    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'history.jsonl'
        dp = Path(tmp) / 'dev.jsonl'
        kp = Path(tmp) / 'known.jsonl'
        write_jsonl(hp, history)
        write_jsonl(dp, dev)
        write_jsonl(kp, known)
        res = top5.run_top5(hp, dp, kp)
        require(res['decision'] == 'STOP', f'expected STOP on pure noise, got: {res}')
        require(res['holdout']['bars']['gate_a_passed'] is False, 'gate (a) must fail on pure noise')
        require(res['dev']['opened'] is False, 'DEV must NOT be opened when gate (a) fails')
    print('PASS test_2_pure_noise_stops')


def test_4_missing_dev_while_gate_a_fails_does_not_crash():
    history, _, known = make_noise_dataset(seed=88)
    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'history.jsonl'
        kp = Path(tmp) / 'known.jsonl'
        missing_dp = Path(tmp) / 'DOES_NOT_EXIST_DEV.jsonl'
        write_jsonl(hp, history)
        write_jsonl(kp, known)
        require(not missing_dp.exists(), 'dev must not exist on disk')

        proc = subprocess.run(
            [sys.executable, '-B', str(HERE / 'top5.py'), str(hp), str(missing_dp), str(kp)],
            capture_output=True,
            text=True,
            check=True,
        )
        res = json.loads(proc.stdout)
        require(res['decision'] == 'STOP', f'expected STOP when gate (a) fails, got: {res}')
        require(res['holdout']['bars']['gate_a_passed'] is False, 'gate (a) must fail')
        require(res['dev']['opened'] is False, 'DEV must not be opened')
        for forbidden in ('NH_0000', 'NOISE_0', 'tok000'):
            require(forbidden not in proc.stdout, f'stdout leaked {forbidden!r}')
    print('PASS test_4_missing_dev_while_gate_a_fails_does_not_crash')


def test_3_future_known_cases_cannot_enter_replay_or_cards():
    history, dev, known = make_lure_dataset()
    known_map = {r['id']: r['known'] for r in known}

    # (3a) Eval-time future known: add extra late-known cases in train/history whose answers
    # come out ON or AFTER holdout/dev start, containing planted poison words.
    # Changing their text/label must leave holdout AND dev cards/results BIT-FOR-BIT identical!
    train_rows, holdout_rows = top5.split_history_holdout(history)
    holdout_start = min(r['date'] for r in holdout_rows)
    dev_start = min(r['date'] for r in dev)

    def with_future_poison(poison_word, poison_label):
        h2 = list(history)
        k2 = list(known)
        # Case filed early (day 10) whose answer is not known until holdout_start (exact boundary ==).
        h2.append(dict(id='FUT_HOLD', date='2020-01-11', group='GFH', text=f'{poison_word} {poison_word} luretrap', label=poison_label))
        k2.append(dict(id='FUT_HOLD', known=holdout_start))
        # Case filed late in history whose answer is not known until dev_start (exact boundary ==).
        h2.append(dict(id='FUT_DEV', date='2020-01-12', group='GFD', text=f'{poison_word} {poison_word} luretrap', label=poison_label))
        k2.append(dict(id='FUT_DEV', known=dev_start))
        return h2, k2

    h_a, k_a = with_future_poison('poisonaaa', 'VAL_2')
    h_b, k_b = with_future_poison('poisonbbb', 'VAL_3')

    # Verify cards built on train (known < holdout_start) and full history (known < dev_start) exclude FUT_HOLD / FUT_DEV.
    km_a = {r['id']: r['known'] for r in k_a}
    km_b = {r['id']: r['known'] for r in k_b}

    elig_train_a = [r for r in h_a if r['group'] not in {x['group'] for x in holdout_rows} and km_a[r['id']] < holdout_start]
    elig_train_b = [r for r in h_b if r['group'] not in {x['group'] for x in holdout_rows} and km_b[r['id']] < holdout_start]
    require('FUT_HOLD' not in {r['id'] for r in elig_train_a}, 'FUT_HOLD leaked into train')
    require('FUT_DEV' not in {r['id'] for r in elig_train_a}, 'FUT_DEV leaked into train')

    fit_a = top5.build_all_cards(elig_train_a, km_a)
    fit_b = top5.build_all_cards(elig_train_b, km_b)
    require('poisonaaa' not in fit_a['word_to_id'], 'future-known poison word entered vocab')
    require(fit_a['card_counts'] == fit_b['card_counts'], 'future-known changed card counts')

    # (3b) Replay-time future known: take a case filed on day 0, set its known date to day 1000
    # (actually set to day 175, BEFORE holdout_start day 180, so it IS in eligible_train,
    #  and verify it cannot enter replay centroids for ANY request with date <= day 175!).
    h_early = [dict(r) for r in train_rows]
    km_early = dict(known_map)
    # Give the first 30 cases (days 0..29) known = day 175 (equal to max train date 179 - 4).
    # Then on days 0..175 there are fewer cases available; specifically if ALL cases had known = day 175,
    # NO request with date <= day 175 can see ANY prior case (0 active cases -> 0 replay mistakes -> 0 card words!).
    km_all_late = {r['id']: '2020-06-25' for r in h_early}
    # Ensure every request date in h_early is <= 2020-06-25 (days 0..179 -> 2020-01-01..2020-06-28).
    # Shift all dates of h_early to <= 2020-06-25 so known >= request_date for EVERY pair!
    h_locked = [dict(r, date=min(r['date'], '2020-06-25')) for r in h_early]
    fit_locked = top5.build_all_cards(h_locked, km_all_late)
    require(
        fit_locked['card_sizes']['total_own_words'] == 0 and fit_locked['card_sizes']['total_not_ours_words'] == 0,
        f'cards learned from cases whose answer was not out yet: {fit_locked["card_sizes"]}',
    )

    # (3c) Exact mid-history boundary (known == req_date must NOT enter replay on req_date):
    # Give 6 seed cases (one per class) date=2020-01-01, known=2020-01-10, and one target query on 2020-01-10.
    # Because known == req_date (not <), active set on 2020-01-10 is empty -> 0 mistakes recorded.
    mini_rows = [
        dict(id=f'M{i}', date='2020-01-01', group=f'MG{i}', text=f'w{i} shared', label=f'L{i}')
        for i in range(6)
    ] + [
        dict(id='MQ_SAME', date='2020-01-10', group='MGQ', text='w0 shared', label='L1'),
        dict(id='MQ_NEXT', date='2020-01-11', group='MGQ2', text='w0 shared', label='L1'),
    ]
    mini_known = {r['id']: '2020-01-10' for r in mini_rows}
    mini_known['MQ_SAME'] = '2020-01-12'
    mini_known['MQ_NEXT'] = '2020-01-12'
    mini_ordered = sorted(mini_rows, key=lambda r: (r['date'], r['id']))
    mini_dd = top5._prepare_docs(mini_ordered)
    mp, _, _, _ = top5._causal_replay_batch(mini_ordered, mini_dd, mini_known, [[r['label'] for r in mini_ordered]])
    # Only MQ_NEXT (2020-01-11 > 2020-01-10) can see the 6 seed cases and record a mistake for L1; MQ_SAME cannot!
    mistake_ids = [mini_ordered[idx]['id'] for idx in mp[0]['L1']]
    require(mistake_ids == ['MQ_NEXT'], f'known == req_date leaked into replay: {mistake_ids}')

    # Also verify exact end-to-end invariance on run_top5 when FUT_DEV's text/label changes (known == dev_start).
    with tempfile.TemporaryDirectory() as tmp:
        dp = Path(tmp) / 'dev.jsonl'
        write_jsonl(dp, dev)
        h1 = list(history) + [dict(id='FUT_X', date='2020-01-12', group='GFX', text='zpoison1 zpoison1 luretrap', label='VAL_4')]
        k1 = list(known) + [dict(id='FUT_X', known=dev_start)]
        h2 = list(history) + [dict(id='FUT_X', date='2020-01-12', group='GFX', text='zpoison2 zpoison2 luretrap', label='VAL_5')]
        k2 = list(known) + [dict(id='FUT_X', known=dev_start)]
        hp1, kp1 = Path(tmp) / 'h1.jsonl', Path(tmp) / 'k1.jsonl'
        hp2, kp2 = Path(tmp) / 'h2.jsonl', Path(tmp) / 'k2.jsonl'
        write_jsonl(hp1, h1)
        write_jsonl(kp1, k1)
        write_jsonl(hp2, h2)
        write_jsonl(kp2, k2)
        r1 = top5.run_top5(hp1, dp, kp1)
        r2 = top5.run_top5(hp2, dp, kp2)
        require(r1['holdout'] == r2['holdout'] and r1['dev'] == r2['dev'], 'future-known row changed output')
        require(r1['dev']['excluded_history_future_known_rows'] == 1, 'must report 1 excluded future-known row')
    print('PASS test_3_future_known_cases_cannot_enter_replay_or_cards')


def test_5_determinism_same_input_same_output():
    history, dev, known = make_lure_dataset()
    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'history.jsonl'
        dp = Path(tmp) / 'dev.jsonl'
        kp = Path(tmp) / 'known.jsonl'
        write_jsonl(hp, history)
        write_jsonl(dp, dev)
        write_jsonl(kp, known)
        p1 = subprocess.run([sys.executable, '-B', str(HERE / 'top5.py'), str(hp), str(dp), str(kp)], capture_output=True, text=True, check=True)
        p2 = subprocess.run([sys.executable, '-B', str(HERE / 'top5.py'), str(hp), str(dp), str(kp)], capture_output=True, text=True, check=True)
        require(p1.stdout == p2.stdout, 'non-deterministic output across identical runs')
    print('PASS test_5_determinism_same_input_same_output')


def test_6_scale_speed_1000_history_250_dev_under_60s():
    rng = random.Random(2026)
    base = datetime.date(2015, 1, 1)
    n_classes = 38
    classes = [f'COMP_{c:02d}' for c in range(n_classes)]
    common_vocab = [f'cmn{i:03d}' for i in range(400)]

    def make_row(i, prefix, offset_days, lured):
        c = i % n_classes
        d = day_str(base, offset_days)
        core = [f'c{c}w{j:02d}' for j in range(14)]
        bg = rng.sample(common_vocab, 14)
        if lured and c in (1, 2, 3):
            # Lured toward class 0 while keeping true class c at rank 2 in top 5.
            toks = [
                'c0w00', 'c0w01', 'c0w02', 'c0w03', 'c0w04', 'c0w05', 'c0w06', 'c0w07',
                'lurebig', 'lurebig', 'lurebig', 'lurebig',
                f'sub{c}x', f'sub{c}y', f'fp0for{c}x', f'fp0for{c}y',
            ] + bg
        elif c == 0:
            toks = core + ['lurebig', 'lurebig'] + bg
        else:
            toks = core + bg
        return dict(id=f'{prefix}_{i:04d}', date=d, group=f'{prefix}G_{i:04d}', text=' '.join(toks), label=classes[c])

    # Lure ~40% of classes 1, 2, 3 so holdout gate (a) passes and BOTH holdout + full 1,000-item dev replays run!
    history = [make_row(i, 'SH', i, lured=((i // n_classes) % 5 < 2)) for i in range(1000)]
    known = [dict(id=r['id'], known=r['date']) for r in history]
    dev = [make_row(i, 'SD', 1010 + i, lured=((i // n_classes) % 2 == 0)) for i in range(250)]

    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'h.jsonl'
        dp = Path(tmp) / 'd.jsonl'
        kp = Path(tmp) / 'k.jsonl'
        write_jsonl(hp, history)
        write_jsonl(dp, dev)
        write_jsonl(kp, known)
        t0 = time.perf_counter()
        res = top5.run_top5(hp, dp, kp)
        elapsed = time.perf_counter() - t0
        print(f'  [benchmark] 1000 hist + 250 dev (38 classes, dev_opened={res["dev"]["opened"]}, decision={res["decision"]}): {elapsed:.2f}s')
        require(res['dev']['opened'] is True, f'benchmark should exercise full holdout + dev path: {res["holdout"]["bars"]}')
        require(elapsed < 60.0, f'scale benchmark exceeded 60s: {elapsed:.2f}s')
    print('PASS test_6_scale_speed_1000_history_250_dev_under_60s')


def test_7_no_asserts_and_stdlib_only():
    src = (HERE / 'top5.py').read_text(encoding='utf-8')
    tree = ast.parse(src, filename='top5.py')
    asserts = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
    require(not asserts, f'top5.py contains assert on lines {asserts}')
    stdlib = getattr(sys, 'stdlib_module_names', None)
    if stdlib is not None:
        allowed = set(stdlib) | {'count'}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    require(alias.name.split('.')[0] in allowed, f'non-stdlib import: {alias.name}')
            elif isinstance(node, ast.ImportFrom) and node.module:
                require(node.module.split('.')[0] in allowed, f'non-stdlib import: {node.module}')
    print('PASS test_7_no_asserts_and_stdlib_only')


def main():
    test_1_planted_lure_learned_beats_unlearned_and_opens()
    test_2_pure_noise_stops()
    test_3_future_known_cases_cannot_enter_replay_or_cards()
    test_4_missing_dev_while_gate_a_fails_does_not_crash()
    test_5_determinism_same_input_same_output()
    test_6_scale_speed_1000_history_250_dev_under_60s()
    test_7_no_asserts_and_stdlib_only()
    print('OK 7/7 tests passed')


if __name__ == '__main__':
    main()
