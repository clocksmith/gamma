"""Unit tests and planted-fault checks for count.py (PLAN.md, made-up rows only)."""
import ast
from collections import Counter
import json
from pathlib import Path
import random
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import count as cc


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def expect_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f'expected {exc_type.__name__} from {fn.__name__}')


def write_jsonl(path, rows):
    path.write_text('\n'.join(json.dumps(r) for r in rows) + '\n', encoding='utf-8')


def hand_worked_fixture():
    """Small synthetic fixture whose exact six-answerer scores are worked out by hand.

    History (10 rows, 10 groups g01..g10, all dl=3 -> avgdl=3.0):
      practice_train = g01..g08 (8 rows: cat001=4, dog001=3, bird01=1)
      practice_val   = g09..g10 (newest fifth = 10//5 = 2 groups: h09=cat001, h10=dog001)

    On practice_val (2/2 seen in practice_train):
      h09 ("meow purr whiskers", cat001): all 5 base answerers -> cat001 (RIGHT)
      h10 ("bark woof paw",      dog001): commonest -> cat001 (WRONG);
          bm25_1nn, bm25_vote4, naive_bayes (all 3 alphas), nearest_centroid -> dog001 (RIGHT).
      practice_right = {commonest:1, bm25_1nn:2, bm25_vote4:2, naive_bayes:2, nearest_centroid:2},
      chosen_nb_alpha = 1.0 (tie among 0.01/0.1/1.0 breaks to 1.0),
      practice_order  = [bm25_1nn, bm25_vote4, naive_bayes, nearest_centroid, commonest].

    Refit on all 10 history rows (cat001=5, dog001=4, bird01=1; |V|=16; class word totals: 15, 12, 3):
      Dev (6 raw rows, 5 groups gd1..gd5; gd1 dedups d1a before d1b; gd5 has unseen label fish01 -> excluded):
        d1a (gd1, cat001): "meow purr cat"   -> exact copy of h01 (near_copy=True); all 6 RIGHT.
        d2  (gd2, dog001): "bark woof fetch" -> commonest WRONG; bm25_1nn/vote4/nb/centroid/combo RIGHT.
        d3  (gd3, bird01): "chirp"           ->
          - commonest: cat001 (WRONG)
          - bm25_1nn:  h08(bird01) (RIGHT)
          - bm25_vote4: [h08(bird01), h01(cat001), h02(cat001), h03(cat001)] -> cat001 (WRONG)
          - naive_bayes (alpha=1, |V|=16): P(cat001) ~ (5/10)*(1/31)=0.01613 > P(bird01) ~ (1/10)*(2/19)=0.01053 -> cat001 (WRONG)
          - nearest_centroid: only bird01 has nonzero weight on "chirp" -> bird01 (RIGHT)
          - combination: bird01 gets 2+2=4 (bm25_1nn, nearest_centroid), cat001 gets 1+2+2=5 (commonest, vote4, nb) -> cat001 (WRONG)
        d4  (gd4, bird01): "tail"            ->
          - h03(cat001) & h06(dog001) match "tail"; bird01 seen in history but NOT in top-4 (seen_not_in_top4=1).
          - all 6 predict cat001 or dog001 -> shared_misses = 1.
        d5  (gd5, fish01): "swim fin gill"   -> unseen in history (unseen_in_history=1, NOT scored).

    Exact scores out of 4 scored dev rows (d1a, d2, d3, d4):
      commonest:        1/4 (unique_wins=0)
      bm25_1nn:         3/4 (unique_wins=0)
      bm25_vote4:       2/4 (unique_wins=0)
      naive_bayes:      2/4 (unique_wins=0)
      nearest_centroid: 3/4 (unique_wins=0)
      combination:      2/4 (unique_wins=0)
      shared_misses:    1/4 (d4)
      best_answerer:    bm25_1nn (tied 3/4 with nearest_centroid, earlier in ALL_ANSWERERS)
      paired_best_vs_vote4: both_right=2 (d1a, d2), best_only=1 (d3), vote4_only=0, neither=1 (d4).
    """
    history = [
        dict(id='h01', date='2025-01-01', group='g01', text='meow purr cat', label='cat001'),
        dict(id='h02', date='2025-01-02', group='g02', text='meow whiskers cat', label='cat001'),
        dict(id='h03', date='2025-01-03', group='g03', text='claw tail fur', label='cat001'),
        dict(id='h04', date='2025-01-04', group='g04', text='purr nap mat', label='cat001'),
        dict(id='h05', date='2025-01-05', group='g05', text='bark woof dog', label='dog001'),
        dict(id='h06', date='2025-01-06', group='g06', text='bark paw tail', label='dog001'),
        dict(id='h07', date='2025-01-07', group='g07', text='woof fetch bone', label='dog001'),
        dict(id='h08', date='2025-01-08', group='g08', text='chirp wing beak', label='bird01'),
        dict(id='h09', date='2025-01-09', group='g09', text='meow purr whiskers', label='cat001'),
        dict(id='h10', date='2025-01-10', group='g10', text='bark woof paw', label='dog001'),
    ]
    dev = [
        dict(id='d1b', date='2025-01-12', group='gd1', text='ignored later duplicate group row', label='bird01'),
        dict(id='d1a', date='2025-01-11', group='gd1', text='meow purr cat', label='cat001'),
        dict(id='d2', date='2025-01-11', group='gd2', text='bark woof fetch', label='dog001'),
        dict(id='d3', date='2025-01-12', group='gd3', text='chirp', label='bird01'),
        dict(id='d4', date='2025-01-13', group='gd4', text='tail', label='bird01'),
        dict(id='d5', date='2025-01-14', group='gd5', text='swim fin gill', label='fish01'),
    ]
    return history, dev


def test_hand_worked_case_cli_label_prefix_and_shuffles():
    history, dev = hand_worked_fixture()
    res = cc.count_corpus(history, dev, shuffles=20)

    require(res['history']['rows'] == 10 and res['history']['groups'] == 10 and res['history']['labels'] == 3, 'history')
    require(res['history']['commonest_label'] == 'cat001' and abs(res['history']['commonest_share'] - 0.5) < 1e-12, 'commonest')
    require(res['practice']['train_groups'] == 8 and res['practice']['val_groups'] == 2, 'practice split 4/5 vs 1/5')
    require(res['practice']['chosen_nb_alpha'] == 1.0, f"chosen_nb_alpha: {res['practice']['chosen_nb_alpha']}")
    require(res['practice']['weights']['commonest']['right'] == 1, 'practice commonest weight')
    require(res['practice']['weights']['bm25_1nn']['right'] == 2, 'practice bm25_1nn weight')

    require(res['dev']['rows_raw'] == 6 and res['dev']['groups'] == 5, 'dev dedup')
    require(res['dev']['seen_in_history'] == 4 and res['dev']['unseen_in_history'] == 1, 'seen vs unseen split')
    require(abs(res['dev']['seen_in_history_share'] - 0.8) < 1e-12, 'seen share')

    expected = dict(
        commonest=1,
        bm25_1nn=3,
        bm25_vote4=2,
        naive_bayes=2,
        nearest_centroid=3,
        combination=2,
    )
    for name, want in expected.items():
        got = res['answerers'][name]
        require(got['right'] == want and got['total'] == 4, f'{name} mismatch: {got}')
        require(got['unique_wins'] == 0, f'{name} unique_wins mismatch: {got}')
        require(0.0 <= got['wilson_95_low'] <= got['rate'] <= got['wilson_95_high'] <= 1.0, f'{name} wilson')

    require(res['shared_misses']['count'] == 1 and res['shared_misses']['total'] == 4, 'shared_misses')
    require(res['seen_not_in_top4']['count'] == 1 and abs(res['seen_not_in_top4']['share'] - 0.25) < 1e-12, 'seen_not_in_top4')
    require(res['near_copies']['count'] == 1 and res['near_copies']['all_dev_groups_count'] == 1, 'near_copies')

    paired = res['paired_best_vs_vote4']
    require(paired['best_answerer'] == 'bm25_1nn', 'best_answerer')
    require(
        (paired['both_right'], paired['best_only'], paired['vote4_only'], paired['neither']) == (2, 1, 0, 1),
        f'paired_best_vs_vote4 mismatch: {paired}',
    )

    # Verify fast text-cached shuffles match full from-scratch count_corpus(..., shuffles=0) bit-for-bit!
    require(res['shuffles']['count'] == 20 and len(res['shuffles']['leads']) == 20, '20 shuffle leads')
    rng = random.Random(cc.SHUFFLE_SEED)
    ordered_hist = sorted(history, key=lambda r: r['id'])
    orig_labels = [r['label'] for r in ordered_hist]
    for k in range(5):
        shuf_labels = list(orig_labels)
        rng.shuffle(shuf_labels)
        shuf_hist = [dict(r, label=lbl) for r, lbl in zip(ordered_hist, shuf_labels)]
        fresh = cc.count_corpus(shuf_hist, dev, shuffles=0)
        require(
            abs(fresh['gate_2']['best_minus_commonest'] - res['shuffles']['leads'][k]) < 1e-12,
            f'cached shuffle {k} diverged from full from-scratch refit',
        )

    # Verify CLI defaults (--shuffles 20) and --label-prefix.
    with tempfile.TemporaryDirectory() as tmp:
        hp = Path(tmp) / 'history.jsonl'
        dp = Path(tmp) / 'dev.jsonl'
        write_jsonl(hp, history)
        write_jsonl(dp, dev)
        proc = subprocess.run([sys.executable, '-B', str(HERE / 'count.py'), str(hp), str(dp)], capture_output=True, text=True)
        require(proc.returncode == 0, f'CLI failed: {proc.stderr}')
        require(json.loads(proc.stdout) == res, 'CLI JSON differs from count_corpus()')

        # Test --label-prefix 4 merging 6-digit codes into 4-digit headings.
        h_pref = [dict(r, label='850410' if r['label'] == 'cat001' else ('850420' if r['label'] == 'dog001' else '901010')) for r in history]
        d_pref = [dict(r, label='850499' if r['label'] == 'fish01' else ('850410' if r['label'] == 'cat001' else '901010')) for r in dev]
        write_jsonl(hp, h_pref)
        write_jsonl(dp, d_pref)
        r_full = cc.count_corpus(h_pref, d_pref, shuffles=0)
        require(r_full['dev']['unseen_in_history'] == 1 and r_full['history']['labels'] == 3, 'full 6-digit labels')
        proc4 = subprocess.run(
            [sys.executable, '-B', str(HERE / 'count.py'), str(hp), str(dp), '--label-prefix', '4', '--shuffles', '5'],
            capture_output=True,
            text=True,
        )
        require(proc4.returncode == 0, f'CLI --label-prefix failed: {proc4.stderr}')
        r4 = json.loads(proc4.stdout)
        require(r4['label_prefix'] == 4 and r4['history']['labels'] == 2 and r4['dev']['unseen_in_history'] == 0, 'prefix 4 merge')
        require(r4['shuffles']['count'] == 5 and len(r4['shuffles']['leads']) == 5, 'custom shuffles count')

    # PLAN.md tokenizer: lower-case runs of a to z and 0 to 9 only.
    require(cc.tokenize('Code_8504-AB, 42kg! cafe\u00e9') == ['code', '8504', 'ab', '42kg', 'cafe'], 'a-z0-9 tokenizer')


def test_planted_faults_validation():
    history, dev = hand_worked_fixture()

    # 1) Leaked group.
    bad_g = [dict(r) for r in dev]
    bad_g[1]['group'] = history[0]['group']
    expect_raises(ValueError, cc.count_corpus, history, bad_g, shuffles=0)

    # 2) Swapped date order (dev row earlier than newest history date, or swapped splits).
    bad_date = [dict(r) for r in dev]
    bad_date[0]['date'] = '2025-01-09'
    expect_raises(ValueError, cc.count_corpus, history, bad_date, shuffles=0)
    expect_raises(ValueError, cc.count_corpus, dev, history, shuffles=0)

    # 3) Repeated id (within history, within dev, across files) + empty text/label.
    bad_h = [dict(r) for r in history]
    bad_h[1]['id'] = bad_h[0]['id']
    expect_raises(ValueError, cc.count_corpus, bad_h, dev, shuffles=0)

    bad_d = [dict(r) for r in dev]
    bad_d[1]['id'] = bad_d[0]['id']
    expect_raises(ValueError, cc.count_corpus, history, bad_d, shuffles=0)

    bad_cross = [dict(r) for r in dev]
    bad_cross[0]['id'] = history[0]['id']
    expect_raises(ValueError, cc.count_corpus, history, bad_cross, shuffles=0)

    with tempfile.TemporaryDirectory() as tmp:
        p1 = Path(tmp) / 'empty_text.jsonl'
        write_jsonl(p1, [dict(history[0], text='   ')])
        expect_raises(ValueError, cc.load_jsonl, p1, 'history')
        p2 = Path(tmp) / 'empty_label.jsonl'
        write_jsonl(p2, [dict(history[0], label='')])
        expect_raises(ValueError, cc.load_jsonl, p2, 'history')


def assert_no_dev_label_leak(run_fn, history, dev):
    """Fail if changing dev labels alters any model choice or any answerer prediction."""
    dev_dedup = cc.dedup_by_group(dev)
    base_choice, base_preds = run_fn(history, dev_dedup)
    mutated = [dict(r, label='LEAK_PROBE_LABEL') for r in dev_dedup]
    mut_choice, mut_preds = run_fn(history, mutated)
    if base_choice != mut_choice:
        raise ValueError(f'model choice leaked dev labels: {base_choice} != {mut_choice}')
    if base_preds != mut_preds:
        raise ValueError('predictions leaked dev labels')


def test_planted_fault_dev_labels_in_training_and_choice():
    history, dev = hand_worked_fixture()

    # Clean count.py path must pass invariance check.
    def clean_runner(h_rows, d_rows):
        ordered = sorted(h_rows, key=lambda r: r['id'])
        unlabeled = [dict(id=r['id'], date=r['date'], group=r['group'], text=r['text']) for r in d_rows]
        cache = cc.PreparedTextCache(ordered, unlabeled)
        _, pmeta, preds = cc.fit_and_predict_prepared(cache, [r['label'] for r in ordered])
        return (pmeta['chosen_nb_alpha'], pmeta['weights'], pmeta['practice_order']), preds

    assert_no_dev_label_leak(clean_runner, history, dev)

    # Planted fault A: dev labels used in training.
    def leaky_training_runner(h_rows, d_rows):
        combined = sorted(list(h_rows) + list(d_rows), key=lambda r: r['id'])
        unlabeled = [dict(id=r['id'], date=r['date'], group=r['group'], text=r['text']) for r in d_rows]
        cache = cc.PreparedTextCache(combined, unlabeled)
        _, pmeta, preds = cc.fit_and_predict_prepared(cache, [r['label'] for r in combined])
        return (pmeta['chosen_nb_alpha'], pmeta['weights'], pmeta['practice_order']), preds

    expect_raises(ValueError, assert_no_dev_label_leak, leaky_training_runner, history, dev)

    # Planted fault B: choice (NB alpha and combination weights) made on development labels.
    def leaky_choice_runner(h_rows, d_rows):
        ordered = sorted(h_rows, key=lambda r: r['id'])
        h_labels = [r['label'] for r in ordered]
        unlabeled = [dict(id=r['id'], date=r['date'], group=r['group'], text=r['text']) for r in d_rows]
        cache = cc.PreparedTextCache(ordered, unlabeled)
        models = cc.LabelModels(cache.full_text, h_labels, nb_alphas=cc.NB_ALPHAS)
        scores = {
            a: sum(1 for pos, r in enumerate(d_rows) if models.predict_nb(cache.dev_qcounts[pos], a) == r['label'])
            for a in cc.NB_ALPHAS
        }
        chosen_alpha = max(cc.NB_ALPHAS, key=lambda a: (scores[a], a))
        d_right = {m: 0 for m in cc.BASE_ANSWERERS}
        for pos, r in enumerate(d_rows):
            top4 = [h_labels[idx] for idx in cache.dev_top4[pos]]
            bpreds = dict(
                commonest=models.commonest,
                bm25_1nn=top4[0],
                bm25_vote4=cc.vote_nearest(top4),
                naive_bayes=models.predict_nb(cache.dev_qcounts[pos], chosen_alpha),
                nearest_centroid=models.predict_centroid_from_unit(cache.dev_unit_tfidf[pos]),
            )
            for m, pred in bpreds.items():
                if pred == r['label']:
                    d_right[m] += 1
        d_order = sorted(cc.BASE_ANSWERERS, key=lambda m: (-d_right[m], cc.BASE_ANSWERERS.index(m)))
        preds = []
        for pos in range(len(d_rows)):
            top4 = [h_labels[idx] for idx in cache.dev_top4[pos]]
            base = dict(
                commonest=models.commonest,
                bm25_1nn=top4[0],
                bm25_vote4=cc.vote_nearest(top4),
                naive_bayes=models.predict_nb(cache.dev_qcounts[pos], chosen_alpha),
                nearest_centroid=models.predict_centroid_from_unit(cache.dev_unit_tfidf[pos]),
            )
            preds.append(dict(**base, combination=cc.combine_votes(base, d_right, d_order), top4_labels=top4))
        return (chosen_alpha, d_right, d_order), preds

    expect_raises(ValueError, assert_no_dev_label_leak, leaky_choice_runner, history, dev)


def assert_ties_broken_right(vote4_fn, combo_fn):
    if vote4_fn(['zebra', 'alpha', 'alpha', 'zebra']) != 'zebra':
        raise ValueError('vote4 tie broken wrong way')
    practice_right = dict(commonest=1, bm25_1nn=2, bm25_vote4=2, naive_bayes=5, nearest_centroid=0)
    practice_order = ['naive_bayes', 'bm25_1nn', 'bm25_vote4', 'commonest', 'nearest_centroid']
    base_preds = dict(commonest='alpha', bm25_1nn='alpha', bm25_vote4='alpha', naive_bayes='zebra', nearest_centroid='zebra')
    if combo_fn(base_preds, practice_right, practice_order) != 'zebra':
        raise ValueError('combination tie broken wrong way')


def test_planted_fault_tie_broken_wrong_way():
    assert_ties_broken_right(cc.vote_nearest, cc.combine_votes)

    def buggy_alpha_vote4(labels):
        c = {}
        for l in labels:
            c[l] = c.get(l, 0) + 1
        return min(c, key=lambda l: (-c[l], l))

    def buggy_alpha_combo(base_preds, practice_right, practice_order):
        w = {}
        for m, l in base_preds.items():
            w[l] = w.get(l, 0) + practice_right[m]
        return min(w, key=lambda l: (-w[l], l))

    expect_raises(ValueError, assert_ties_broken_right, buggy_alpha_vote4, cc.combine_votes)
    expect_raises(ValueError, assert_ties_broken_right, cc.vote_nearest, buggy_alpha_combo)


def test_planted_fault_random_labels_fail_row6_and_signal_passes_shuffles():
    rng = random.Random(20261230)
    vocab = [f'word{i}' for i in range(400)]
    labels = ['A', 'B', 'C', 'D', 'E']

    # Random labels MUST fail PLAN.md row 6 (lead < 10pp and does not beat all 20 shuffles).
    hist_rand = [
        dict(
            id=f'rh{i:04d}',
            date=f'2025-01-{(i % 20) + 1:02d}',
            group=f'rhg{i:04d}',
            text=' '.join(rng.choices(vocab, k=18)),
            label=rng.choice(labels),
        )
        for i in range(600)
    ]
    dev_rand = [
        dict(
            id=f'rd{i:04d}',
            date='2025-02-01',
            group=f'rdg{i:04d}',
            text=' '.join(rng.choices(vocab, k=18)),
            label=rng.choice(labels),
        )
        for i in range(250)
    ]
    res_rand = cc.count_corpus(hist_rand, dev_rand, shuffles=20)
    require(res_rand['gate_2']['row_6_best_beats_commonest_by_10pp'] is False, f"random passed 10pp: {res_rand['gate_2']}")
    require(res_rand['gate_2']['row_6_pass'] is False, f"random passed row 6: {res_rand['gate_2']}")
    require(res_rand['shuffles']['real_beats_all_shuffles'] is False, f"random beat all 20 shuffles: {res_rand['shuffles']}")

    # Genuine topic signal MUST beat commonest by >= 10pp AND beat all 20 shuffles.
    hist_sig = []
    for i in range(500):
        lbl = labels[i % 5]
        topic = [f'sig{lbl.lower()}{j}' for j in rng.sample(range(25), 5)]
        noise = rng.choices(vocab, k=10)
        hist_sig.append(dict(id=f'sh{i:04d}', date=f'2025-01-{(i % 20) + 1:02d}', group=f'shg{i:04d}', text=' '.join(topic + noise), label=lbl))
    dev_sig = []
    for i in range(220):
        lbl = labels[i % 5]
        topic = [f'sig{lbl.lower()}{j}' for j in rng.sample(range(25), 4)]
        noise = rng.choices(vocab, k=12)
        dev_sig.append(dict(id=f'sd{i:04d}', date='2025-02-01', group=f'sdg{i:04d}', text=' '.join(topic + noise), label=lbl))
    res_sig = cc.count_corpus(hist_sig, dev_sig, shuffles=20)
    require(res_sig['gate_2']['row_6_pass'] is True, f"genuine signal failed row 6: {res_sig['gate_2']}")
    require(res_sig['shuffles']['real_beats_all_shuffles'] is True, 'genuine signal must beat all 20 shuffles')


def test_jaccard_exactness_and_scale_speed():
    rng = random.Random(12345)
    vocab = [f'w{i}' for i in range(300)]

    hist_small = [
        dict(id=f'h{i:03d}', date='2025-01-01', group=f'hg{i}', text=' '.join(rng.sample(vocab, rng.randint(5, 14))), label=f'L{i % 4}')
        for i in range(150)
    ]
    hist_small.append(dict(id='hbnd', date='2025-01-01', group='hgbnd', text='w0 w1 w2 w3 w4', label='L0'))
    dev_small = [
        dict(id='db1', date='2025-01-02', group='dgb1', text='w0 w1 w2 w3', label='L0'),
        dict(id='db2', date='2025-01-02', group='dgb2', text='w0 w1 w2 w3 w5', label='L0'),
    ] + [
        dict(
            id=f'd{i:03d}',
            date='2025-01-02',
            group=f'dg{i}',
            text=' '.join(hist_small[i]['text'].split()[:-1]) if i % 5 == 0 else ' '.join(rng.sample(vocab, rng.randint(5, 14))),
            label=f'L{i % 4}',
        )
        for i in range(40)
    ]
    tidx = cc.TextIndex([cc.tokenize(r['text']) for r in hist_small])
    h_sets = [frozenset(cc.tokenize(r['text'])) for r in hist_small]
    for r in dev_small:
        q = frozenset(cc.tokenize(r['text']))
        brute = any((len(q & hs) / len(q | hs)) >= 0.8 for hs in h_sets if (q | hs))
        require(tidx.has_near_copy(cc.tokenize(r['text'])) == brute, f"Jaccard mismatch on {r['id']}")

    # Scale check 1: UK rulings shape (3,000 history x 950 dev, 300 labels) WITH all 20 shuffles!
    big_vocab = [f't{i}' for i in range(4000)]
    hist_uk = [
        dict(id=f'uh{i:04d}', date=f'2024-{(i % 12) + 1:02d}-01', group=f'uhg{i:04d}', text=' '.join(rng.choices(big_vocab, k=30)), label=f'{1000 + (i % 300):04d}')
        for i in range(3000)
    ]
    dev_uk = [
        dict(id=f'ud{i:04d}', date='2025-01-15', group=f'udg{i:04d}', text=' '.join(rng.choices(big_vocab, k=30)), label=f'{1000 + (i % 300):04d}')
        for i in range(950)
    ]
    t0 = time.perf_counter()
    res_uk = cc.count_corpus(hist_uk, dev_uk, shuffles=20)
    elapsed_uk = time.perf_counter() - t0
    require(res_uk['history']['rows'] == 3000 and res_uk['dev']['scored_rows'] == 950 and res_uk['shuffles']['count'] == 20, '3k x 950 counts')
    require(elapsed_uk < 60.0, f'3k x 950 + 20 shuffles too slow: {elapsed_uk:.2f}s')

    # Scale check 2: 10,000 history x 1,000 dev (50 labels) WITH all 20 shuffles!
    hist_10k = [
        dict(id=f'bh{i:05d}', date=f'2024-{(i % 12) + 1:02d}-01', group=f'bhg{i:05d}', text=' '.join(rng.choices(big_vocab, k=25)), label=f'C{i % 50:02d}')
        for i in range(10000)
    ]
    dev_1k = [
        dict(id=f'bd{i:04d}', date='2025-01-15', group=f'bdg{i:04d}', text=' '.join(rng.choices(big_vocab, k=25)), label=f'C{i % 50:02d}')
        for i in range(1000)
    ]
    t1 = time.perf_counter()
    res_10k = cc.count_corpus(hist_10k, dev_1k, shuffles=20)
    elapsed_10k = time.perf_counter() - t1
    require(res_10k['history']['rows'] == 10000 and res_10k['dev']['scored_rows'] == 1000 and res_10k['shuffles']['count'] == 20, '10k x 1k counts')
    require(elapsed_10k < 60.0, f'10k x 1k + 20 shuffles too slow: {elapsed_10k:.2f}s')
    print(f'  [benchmark] 3k x 950 (300 labels, 20 shuffles): {elapsed_uk:.2f}s | 10k x 1k (50 labels, 20 shuffles): {elapsed_10k:.2f}s')


def test_no_asserts_and_stdlib_only():
    tree = ast.parse((HERE / 'count.py').read_text())
    asserts = [n for n in ast.walk(tree) if isinstance(n, ast.Assert)]
    require(not asserts, 'assert found in count.py')
    stdlib = getattr(sys, 'stdlib_module_names', None)
    if stdlib is not None:
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    require(alias.name.split('.')[0] in stdlib, f'non-stdlib import: {alias.name}')
            elif isinstance(node, ast.ImportFrom) and node.module:
                require(node.module.split('.')[0] in stdlib, f'non-stdlib import: {node.module}')


def main():
    tests = [
        test_hand_worked_case_cli_label_prefix_and_shuffles,
        test_planted_faults_validation,
        test_planted_fault_dev_labels_in_training_and_choice,
        test_planted_fault_tie_broken_wrong_way,
        test_planted_fault_random_labels_fail_row6_and_signal_passes_shuffles,
        test_jaccard_exactness_and_scale_speed,
        test_no_asserts_and_stdlib_only,
    ]
    for fn in tests:
        fn()
        print(f'PASS {fn.__name__}')
    print(f'OK {len(tests)}/{len(tests)} tests passed')


if __name__ == '__main__':
    main()
