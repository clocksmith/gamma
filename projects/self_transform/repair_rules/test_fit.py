"""Tests on made-up SQLite databases for fit.py (updated FIT-SPEC.md with the reviewer's five changes)."""
import ast
import json
import os
from pathlib import Path
import random
import shutil
import sqlite3
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if os.environ.get('REPAIR_LIB_DIR'):
    sys.path.insert(0, os.environ['REPAIR_LIB_DIR'])

import fit

CEILING, GRADE = fit.load_libs(os.environ.get('REPAIR_LIB_DIR'))


def require(cond, msg):
    if not cond:
        raise AssertionError(msg)


def expect_raises(exc_type, fn, *args, **kwargs):
    try:
        fn(*args, **kwargs)
    except exc_type:
        return
    raise AssertionError(f'expected {exc_type.__name__} from {fn.__name__}')


def find_group_pairs(db_name, target_half, count, prefix='g'):
    """Deterministically find group pairs hashing to target_half under ceiling.py's half()."""
    pairs = []
    idx = 0
    while len(pairs) < count:
        pair = [db_name, f'{prefix}{idx}']
        if fit.half_of(pair) == target_half:
            pairs.append(pair)
        idx += 1
    return pairs


def create_toy_db(db_root, db_name='toydb'):
    """Create a made-up SQLite database with single-word, two-word, and duplicate-row tables."""
    db_dir = Path(db_root) / db_name
    db_dir.mkdir(parents=True, exist_ok=True)
    db_path = db_dir / f'{db_name}.sqlite'
    con = sqlite3.connect(str(db_path))
    con.executescript(
        """
        CREATE TABLE people (id INT, name TEXT, city TEXT, age INT, first_name TEXT, home_city TEXT);
        INSERT INTO people VALUES
            (1, 'Ann', 'Rome', 20, 'Ann', 'Rome'),
            (2, 'Bob', 'Rome', 30, 'Bob', 'Rome'),
            (3, 'Cid', 'Oslo', 30, 'Cid', 'Oslo'),
            (4, 'Ann', 'Oslo', 40, 'Ann', 'Oslo'),
            (5, 'Eve', NULL, 30, 'Eve', NULL);
        CREATE TABLE tasks (pid INT, tag TEXT);
        INSERT INTO tasks VALUES
            (1, 'x'),
            (1, 'y'),
            (2, 'x'),
            (3, 'y');
        CREATE TABLE dup_pairs (k TEXT, v INT);
        INSERT INTO dup_pairs VALUES
            ('a', 1),
            ('a', 1),
            ('b', 2),
            ('c', 3);
        """
    )
    con.commit()
    con.close()
    return db_path


def write_dataset(root, db_name, items):
    """Write KEY, ANSWERS, RECORDS, MARKS, GROUPS for a list of item dicts."""
    root = Path(root)
    db_path = create_toy_db(root / 'dbs', db_name)

    key_rows = []
    ans_rows = []
    rec_rows = []
    marks = {}
    groups = {}
    for it in items:
        rid = it['id']
        gold = it['gold']
        ans = it['answer']
        mark = it.get('mark')
        if mark is None:
            mark = bool(GRADE.mark(db_path, gold, ans)['right'])
        key_rows.append(dict(id=rid, db_id=db_name, gold=gold))
        ans_rows.append(dict(id=rid, answer=ans))
        rec_rows.append(dict(id=rid, question=it['question']))
        marks[rid] = mark
        groups[rid] = it['group']

    def dump_jsonl(p, rows):
        p.write_text(''.join(json.dumps(r, sort_keys=True) + '\n' for r in rows), encoding='utf-8')

    kp = root / 'key.jsonl'
    ap = root / 'answers.jsonl'
    rp = root / 'records.jsonl'
    mp = root / 'marks.json'
    gp = root / 'groups.json'
    dump_jsonl(kp, key_rows)
    dump_jsonl(ap, ans_rows)
    dump_jsonl(rp, rec_rows)
    mp.write_text(json.dumps(dict(written=marks), sort_keys=True) + '\n', encoding='utf-8')
    gp.write_text(json.dumps(groups, sort_keys=True) + '\n', encoding='utf-8')
    return kp, root / 'dbs', ap, rp, mp, gp


def make_carryover_and_shuffle_items(db_name='toydb'):
    """Made-up dataset covering carry-over, half-only, breaking-1-right refusal, visible fault, and shuffles."""
    g0 = find_group_pairs(db_name, 0, 24, prefix='h0g')
    g1 = find_group_pairs(db_name, 1, 20, prefix='h1g')
    items = []

    # 1. Carry-over rule: 'dedup' + 'distinct on' repairs 8 key groups in each half (0 harms).
    for k in range(8):
        items.append(dict(
            id=f'H0_DEDUP_{k}',
            gold='SELECT DISTINCT name FROM people',
            answer='SELECT name FROM people',
            question=f'list dedup names batch{k}',
            group=g0[k],
        ))
        items.append(dict(
            id=f'H1_DEDUP_{k}',
            gold='SELECT DISTINCT name FROM people',
            answer='SELECT name FROM people',
            question=f'show dedup names batch{k}',
            group=g1[k],
        ))

    # 2. Right drafts broken by 'distinct on' (8 per half -> C(16,8)=12,870 so shuffles earn <= 0).
    for k in range(8):
        items.append(dict(
            id=f'H0_KEEPDUP_{k}',
            gold='SELECT name FROM people',
            answer='SELECT name FROM people',
            question=f'list allrows names group{k}',
            group=g0[8 + k],
        ))
        items.append(dict(
            id=f'H1_KEEPDUP_{k}',
            gold='SELECT name FROM people',
            answer='SELECT name FROM people',
            question=f'show allrows names group{k}',
            group=g1[8 + k],
        ))

    # 3. Half-0-only rule: 'halfzeroonly' + 'direction' repairs 2 groups in h0, earns 0 on h1.
    for k in range(2):
        items.append(dict(
            id=f'H0_LOCAL_{k}',
            gold='SELECT id FROM people ORDER BY age DESC, id',
            answer='SELECT id FROM people ORDER BY age, id',
            question=f'sort halfzeroonly ids part{k}',
            group=g0[16 + k],
        ))
    items.append(dict(
        id='H0_ORD_OK',
        gold='SELECT id FROM people ORDER BY age, id',
        answer='SELECT id FROM people ORDER BY age, id',
        question='sort plain ids ascending',
        group=g0[18],
    ))

    # 4. Unsafe rule in h0: 'nolimword' + 'no limit' repairs 3 groups BUT breaks 1 right draft -> REFUSED!
    for k in range(3):
        items.append(dict(
            id=f'H0_NOLIM_FIX_{k}',
            gold='SELECT name FROM people ORDER BY id',
            answer='SELECT name FROM people ORDER BY id LIMIT 1',
            question=f'get nolimword roster case{k}',
            group=g0[19 + k],
        ))
    items.append(dict(
        id='H0_NOLIM_BREAK',
        gold='SELECT name FROM people ORDER BY id LIMIT 1',
        answer='SELECT name FROM people ORDER BY id LIMIT 1',
        question='get nolimword roster single',
        group=g0[22],
    ))
    items.append(dict(
        id='H1_NOLIM_TARGET',
        gold='SELECT name FROM people ORDER BY id',
        answer='SELECT name FROM people ORDER BY id LIMIT 1',
        question='get nolimword roster target',
        group=g1[16],
    ))

    # 5. Visible fault (state='nothing'): '=' returns 0 rows, LIKE returns rows.
    items.append(dict(
        id='H1_VIS_LIKE',
        gold="SELECT id FROM people WHERE name LIKE '%n%'",
        answer="SELECT id FROM people WHERE name = 'n'",
        question='find matching person name',
        group=g1[17],
    ))
    return items


def build_table_for_target_net(target_net):
    """Build synthetic outcome table with exact target_net reachable & repaired drafts across halves."""
    n_eval1 = target_net // 2
    n_eval0 = target_net - n_eval1
    kf = {0: [], 1: []}
    mk = {0: {}, 1: {}}
    out = {0: {}, 1: {}}
    any_ed = {0: {}, 1: {}}
    for h, n_rep in ((0, n_eval0), (1, n_eval1)):
        for i in range(n_rep):
            rid = f'H{h}_R{i}'
            kf[h].append(dict(
                id=rid, half=h, key_group=('db', f'g{h}_{i}'), state='rows',
                draft_sql='SELECT a', q_words=frozenset({'magicword', f'u{i}'}),
                d_keywords=frozenset({'select'}), chosen_edits={'bound': f'SELECT b{i}'},
                variant_tries_by_kind={'bound': 2}, variant_queries_run=2, rival3_swap_signal=False,
            ))
            mk[h][rid] = False
            out[h][rid] = {'bound': 1}
            any_ed[h][rid] = (True, True)
        # Equal number of right drafts broken by 'bound' (without 'magicword') so shuffles lose!
        for i in range(n_rep):
            rid = f'H{h}_K{i}'
            kf[h].append(dict(
                id=rid, half=h, key_group=('db', f'k{h}_{i}'), state='rows',
                draft_sql='SELECT a', q_words=frozenset({'otherword', f'v{i}'}),
                d_keywords=frozenset({'select'}), chosen_edits={'bound': f'SELECT c{i}'},
                variant_tries_by_kind={'bound': 1}, variant_queries_run=1, rival3_swap_signal=False,
            ))
            mk[h][rid] = True
            out[h][rid] = {'bound': -1}
            any_ed[h][rid] = (False, False)
        # One right draft touched harmlessly by 'magicword' to test right_drafts_touched / right_key_groups_touched.
        rt_id = f'H{h}_RTOUCH'
        kf[h].append(dict(
            id=rt_id, half=h, key_group=('db', f'rt{h}'), state='rows',
            draft_sql='SELECT a', q_words=frozenset({'magicword', 'neutral'}),
            d_keywords=frozenset({'select'}), chosen_edits={'bound': 'SELECT a'},
            variant_tries_by_kind={'bound': 3}, variant_queries_run=3, rival3_swap_signal=False,
        ))
        mk[h][rt_id] = True
        out[h][rt_id] = {'bound': 0}
        any_ed[h][rt_id] = (False, False)
    return kf, mk, out, any_ed


def test_1_heldout_key_isolation_and_planted_faults():
    """Held-out half keys may be used ONLY for final score; planted faults in edit/rule/order/tie are caught."""
    items = make_carryover_and_shuffle_items()

    def run_inspect(items_list, eval_h=1, fault=None):
        with tempfile.TemporaryDirectory() as tmp:
            kp, dbs, ap, rp, mp, gp = write_dataset(tmp, 'toydb', items_list)
            key_map, db_root, ans_map, rec_map, marks, groups_obj = fit.load_inputs(
                kp, dbs, ap, rp, mp, gp, verify_db_pins=False
            )
            kf_by_half, _, out_by_half, _ = fit.build_outcome_table(
                key_map, db_root, ans_map, rec_map, marks, groups_obj, workers=1
            )
            learn_h = 1 - eval_h
            rules = fit.fit_rules(kf_by_half[learn_h], out_by_half[learn_h])

            chosen_eval = {d['id']: dict(d['chosen_edits']) for d in kf_by_half[eval_h]}
            if fault == 'edit_choice':
                for d in kf_by_half[eval_h]:
                    rid = d['id']
                    for k, o in list(out_by_half[eval_h][rid].items()):
                        if o == 1:
                            chosen_eval[rid][k] = chosen_eval[rid][k] + ' /*peek*/'
            elif fault == 'rule_admission':
                eval_positive = any(
                    o == 1 for d in kf_by_half[eval_h] for o in out_by_half[eval_h][d['id']].values()
                )
                if eval_positive:
                    rules = rules + [('bound', 'q', 'leaked')]
            elif fault == 'rule_order':
                rules = sorted(
                    rules,
                    key=lambda r: (
                        -sum(
                            1
                            for d in kf_by_half[eval_h]
                            if fit.rule_fires(r, d) and out_by_half[eval_h][d['id']].get(r[0], 0) == 1
                        ),
                        r,
                    ),
                )
            elif fault == 'tie_break':
                ev_rep = sum(
                    1
                    for d in kf_by_half[eval_h]
                    for o in out_by_half[eval_h][d['id']].values()
                    if o == 1
                )
                if ev_rep > 0 and len(rules) >= 2:
                    rules = [rules[1], rules[0]] + rules[2:]

            applied_eval = fit.apply_rules(rules, kf_by_half[eval_h])
            return chosen_eval, rules, applied_eval

    def assert_no_heldout_key_leak(fault=None):
        mutated = []
        for it in items:
            it2 = dict(it)
            if fit.half_of(it['group']) == 1:
                it2['gold'] = 'SELECT age FROM people WHERE id = 999'
                it2['mark'] = not (it.get('mark') if it.get('mark') is not None else False)
            mutated.append(it2)
        c_orig, r_orig, a_orig = run_inspect(items, eval_h=1, fault=fault)
        c_mut, r_mut, a_mut = run_inspect(mutated, eval_h=1, fault=fault)
        require(c_orig == c_mut, f'held-out key leaked into edit choice (fault={fault})')
        require(r_orig == r_mut, f'held-out key leaked into rule choice/order/tie (fault={fault})')
        require(a_orig == a_mut, f'held-out key leaked into applied decisions (fault={fault})')

    assert_no_heldout_key_leak(fault=None)
    for fault in ('edit_choice', 'rule_admission', 'rule_order', 'tie_break'):
        expect_raises(AssertionError, assert_no_heldout_key_leak, fault)

    # Key-free edit choice: picks FIRST runnable non-empty variant in variants() order regardless of gold.
    require(GRADE.SECONDS == 30, f'expected grade.SECONDS == 30, got {GRADE.SECONDS}')
    with tempfile.TemporaryDirectory() as tmp:
        db_path = create_toy_db(tmp, 'orderdb')
        sql = 'SELECT COUNT(*) FROM people'
        cols = CEILING.columns(str(db_path), sql)
        v_list, _ = CEILING.variants(sql, cols)
        count_variants = [q for k, q in v_list if k == 'count']
        require(len(count_variants) >= 2, f'expected >=2 count variants, got {count_variants}')
        chosen_sql, _, _, _, int_e = fit.choose_edits_key_free(str(db_path), sql, CEILING, GRADE)
        require(chosen_sql['count'] == count_variants[0] and int_e == 0, 'must pick first runnable variant')

        # Verify interrupted-query counting for BOTH drafts and edits using a tiny timeout on a recursive loop.
        loop_sql = 'WITH RECURSIVE r(x) AS (SELECT 1 UNION ALL SELECT x + 1 FROM r) SELECT x FROM r WHERE x > 0'
        prev_sec = GRADE.SECONDS
        GRADE.SECONDS = 0.01
        try:
            _, st_loop, int_d = fit.extract_draft_sql_and_state(str(db_path), loop_sql, GRADE)
            _, _, _, _, int_ed = fit.choose_edits_key_free(str(db_path), loop_sql, CEILING, GRADE)
        finally:
            GRADE.SECONDS = prev_sec
        require(st_loop == 'fails' and int_d == 1, f'expected interrupted draft count 1: {(st_loop, int_d)}')
        require(int_ed >= 1, f'expected >= 1 interrupted edit query, got {int_ed}')

    print('PASS test_1_heldout_key_isolation_and_planted_faults')


def test_2_first_stage_stops_at_52_goes_on_at_53_and_bounds_learned():
    """Change 1: Stage 1 stops at 52 without rules/shuffles, proceeds at 53, and >= learned repairs."""
    kf52, mk52, out52, any52 = build_table_for_target_net(52)
    res52 = fit.evaluate_from_table(kf52, mk52, out52, any52, shuffles=20)
    require(res52['decision'] == 'STOP' and res52['stage_stopped'] == 'first_stage', f'52 must stop in stage 1: {res52}')
    require(res52['first_stage']['passed'] is False, 'first_stage.passed must be False at 52')
    require(res52['first_stage']['all']['repaired_by_admitted_trigger'] == 52, f'expected 52: {res52["first_stage"]}')
    require(res52['learned'] is None and res52['shuffles'] is None and res52['without_feedback'] is None, 'must skip rules/shuffles at <53')

    kf53, mk53, out53, any53 = build_table_for_target_net(53)
    res53 = fit.evaluate_from_table(kf53, mk53, out53, any53, shuffles=20)
    require(res53['first_stage']['passed'] is True, 'first_stage.passed must be True at 53')
    require(res53['decision'] == 'GO' and res53['stage_stopped'] == 'none', f'53 must GO: {res53["decision"], res53["reasons"]}')
    require(res53['learned']['net'] == 53 and res53['learned']['repairs'] == 53, f'learned: {res53["learned"]}')

    # Funnel monotonicity & upper-bound invariant:
    # wrong >= any_edit >= chosen_edit >= admitted_kind >= admitted_trigger >= learned.repairs
    fs = res53['first_stage']['all']
    require(
        fs['wrong_drafts'] >= fs['repaired_by_any_edit'] >= fs['repaired_by_chosen_edit']
        >= fs['repaired_by_admitted_kind'] >= fs['repaired_by_admitted_trigger'] >= res53['learned']['repairs'],
        f'funnel invariant violated: {fs} vs learned {res53["learned"]}',
    )
    # Check Change 5 counts: 2 right drafts touched (1 per half), 2 right key groups touched, exact edited_queries_run!
    # In build_table_for_target_net(53): 53 wrong drafts (2 tries each = 106) + 2 right touched drafts (3 tries each = 6) = 112 queries!
    require(res53['learned']['right_drafts_touched'] == 2, f'right_drafts_touched: {res53["learned"]}')
    require(res53['learned']['right_key_groups_touched'] == 2, f'right_key_groups_touched: {res53["learned"]}')
    require(res53['learned']['edited_queries_run'] == 53 * 2 + 2 * 3, f'edited_queries_run: {res53["learned"]}')
    require(res53['summary']['edited_queries_run_on_new_drafts'] == 112, f'summary query cost: {res53["summary"]}')

    # Also check Stage-2 bars directly: net=52 -> STOP, net=53 -> GO; lead 10 vs 11; shuffle tie -> STOP.
    d52, r52, _ = fit.evaluate_bars(52, 0, [0] * 20)
    require(d52 == 'STOP' and 'net_below_bar' in r52, 'stage2 bar 52 must STOP')
    d53, _, _ = fit.evaluate_bars(53, 0, [0] * 20)
    require(d53 == 'GO', 'stage2 bar 53 must GO')
    d_l10, _, _ = fit.evaluate_bars(53, 43, [0] * 20)
    require(d_l10 == 'STOP', 'lead 10 must STOP')
    d_l11, _, _ = fit.evaluate_bars(53, 42, [0] * 20)
    require(d_l11 == 'GO', 'lead 11 must GO')
    d_stie, _, _ = fit.evaluate_bars(53, 0, [0] * 19 + [53])
    require(d_stie == 'STOP', 'shuffle tie must STOP')

    print('PASS test_2_first_stage_stops_at_52_goes_on_at_53_and_bounds_learned')


def test_3_whole_half_no_harm_refuses_rule_whose_only_harm_is_covered():
    """Change 2: a rule whose ONLY harm lies on a draft already covered by an earlier rule MUST be refused."""
    # Rule 1 ('distinct on', 'q', 'w1') repairs 3 key groups (G0, G1, G2) and fires neutrally on right draft COV.
    # Candidate Rule 2 ('swap columns', 'q', 'w2') repairs 2 uncovered key groups (G3, G4) with 0 uncovered harms,
    # BUT breaks COV (which Rule 1 already set aside!). Under Change 2, Rule 2 MUST BE REFUSED!
    learn_kf = [
        dict(id='D0', half=0, key_group=('db', 'g0'), state='rows', draft_sql='SELECT a', q_words=frozenset({'w1'}), d_keywords=frozenset(), chosen_edits={'distinct on': 'q'}, variant_tries_by_kind={'distinct on': 1}, variant_queries_run=1),
        dict(id='D1', half=0, key_group=('db', 'g1'), state='rows', draft_sql='SELECT a', q_words=frozenset({'w1'}), d_keywords=frozenset(), chosen_edits={'distinct on': 'q'}, variant_tries_by_kind={'distinct on': 1}, variant_queries_run=1),
        dict(id='D2', half=0, key_group=('db', 'g2'), state='rows', draft_sql='SELECT a', q_words=frozenset({'w1'}), d_keywords=frozenset(), chosen_edits={'distinct on': 'q'}, variant_tries_by_kind={'distinct on': 1}, variant_queries_run=1),
        # COV: covered by Rule 1 (neutral for distinct on), HARMED by swap columns!
        dict(id='COV', half=0, key_group=('db', 'gcov'), state='rows', draft_sql='SELECT a, b', q_words=frozenset({'w1', 'w2'}), d_keywords=frozenset(), chosen_edits={'distinct on': 'q1', 'swap columns': 'q2'}, variant_tries_by_kind={'distinct on': 1, 'swap columns': 1}, variant_queries_run=2),
        # Uncovered drafts repaired by w2 + swap columns (2 distinct key groups):
        dict(id='U0', half=0, key_group=('db', 'g3'), state='rows', draft_sql='SELECT a, b', q_words=frozenset({'w2'}), d_keywords=frozenset(), chosen_edits={'swap columns': 'q2'}, variant_tries_by_kind={'swap columns': 1}, variant_queries_run=1),
        dict(id='U1', half=0, key_group=('db', 'g4'), state='rows', draft_sql='SELECT a, b', q_words=frozenset({'w2'}), d_keywords=frozenset(), chosen_edits={'swap columns': 'q2'}, variant_tries_by_kind={'swap columns': 1}, variant_queries_run=1),
        # Right drafts without w1/w2 so unconditional distinct on and swap columns are refused:
        dict(id='OK', half=0, key_group=('db', 'gok'), state='rows', draft_sql='SELECT a', q_words=frozenset({'plain'}), d_keywords=frozenset(), chosen_edits={'distinct on': 'q1'}, variant_tries_by_kind={'distinct on': 1}, variant_queries_run=1),
        dict(id='OK_SWAP', half=0, key_group=('db', 'gok2'), state='rows', draft_sql='SELECT a, b', q_words=frozenset({'plain'}), d_keywords=frozenset(), chosen_edits={'swap columns': 'q2'}, variant_tries_by_kind={'swap columns': 1}, variant_queries_run=1),
    ]
    learn_out = {
        'D0': {'distinct on': 1},
        'D1': {'distinct on': 1},
        'D2': {'distinct on': 1},
        'COV': {'distinct on': 0, 'swap columns': -1},
        'U0': {'swap columns': 1},
        'U1': {'swap columns': 1},
        'OK': {'distinct on': -1},
        'OK_SWAP': {'swap columns': -1},
    }
    rules = fit.fit_rules(learn_kf, learn_out)
    require(rules == [('distinct on', 'q', 'w1')], f'rule with covered-only harm must be refused; got {rules}')

    # Verify that removing the covered harm on COV (setting swap columns -> 0) allows Rule 2 to be admitted!
    learn_out_safe = dict(learn_out)
    learn_out_safe['COV'] = {'distinct on': 0, 'swap columns': 0}
    rules_safe = fit.fit_rules(learn_kf, learn_out_safe)
    require(rules_safe == [('distinct on', 'q', 'w1'), ('swap columns', 'q', 'w2')], f'expected both rules when safe: {rules_safe}')

    # Also verify that if Rule 1 covers 1 of Rule 2's 2 repaired groups, Rule 2 has only 1 uncovered repaired group -> REFUSED!
    learn_kf_1unc = [dict(d) for d in learn_kf]
    learn_kf_1unc[4] = dict(learn_kf_1unc[4], q_words=frozenset({'w1', 'w2'}), chosen_edits={'distinct on': 'q1', 'swap columns': 'q2'})
    learn_out_1unc = dict(learn_out_safe)
    learn_out_1unc['U0'] = {'distinct on': 0, 'swap columns': 1}
    rules_1unc = fit.fit_rules(learn_kf_1unc, learn_out_1unc)
    require(rules_1unc == [('distinct on', 'q', 'w1')], f'rule with only 1 uncovered repaired group must be refused: {rules_1unc}')

    print('PASS test_3_whole_half_no_harm_refuses_rule_whose_only_harm_is_covered')


def test_4_three_rivals_without_feedback_every_branch():
    """Change 3: test all three rivals and every Rival 3 branch (two-word column name, phrase twice, overlap, non-plain, qualified)."""
    # 1. Outer SELECT two plain column extraction (including qualified & two-word snake_case names):
    p_qual = fit.outer_select_two_plain_col_phrases('SELECT T1.first_name, T1.home_city FROM people AS T1', CEILING)
    require(p_qual == (('first', 'name'), ('home', 'city')), f'qualified two-word cols failed: {p_qual}')
    p_cte = fit.outer_select_two_plain_col_phrases('WITH x AS (SELECT id FROM people) SELECT DISTINCT first_name, home_city FROM people', CEILING)
    require(p_cte == (('first', 'name'), ('home', 'city')), f'CTE + DISTINCT outer select failed: {p_cte}')
    require(fit.outer_select_two_plain_col_phrases('SELECT COUNT(*), name FROM people', CEILING) is None, 'agg expr is not plain')
    require(fit.outer_select_two_plain_col_phrases('SELECT first_name AS fn, home_city FROM people', CEILING) is None, 'alias is not plain')
    require(fit.outer_select_two_plain_col_phrases('SELECT first_name, home_city, age FROM people', CEILING) is None, '3 cols != 2')
    require(fit.outer_select_two_plain_col_phrases('SELECT first_name FROM people', CEILING) is None, '1 col != 2')

    def mk_draft(sql, question, state='rows', kinds=None):
        q_toks = fit.question_token_list(question)
        two = fit.outer_select_two_plain_col_phrases(sql, CEILING)
        sig = (
            state == 'rows'
            and two is not None
            and fit.phrases_stand_once_nonoverlapping_opposite(q_toks, two[0], two[1])
        )
        ch = {k: 'q' for k in (kinds or ('swap columns', 'distinct off', 'distinct on', 'equals or like'))}
        return dict(
            id='X', state=state, q_words=frozenset(q_toks), chosen_edits=ch,
            variant_tries_by_kind={k: 1 for k in ch}, rival3_swap_signal=sig,
        )

    # Branch A: visible fault ('nothing'/'fails') -> Rival 1: None, Rival 2 & 3: 'equals or like' (even if question names cols reversed!)
    d_vis = mk_draft("SELECT first_name, home_city FROM people WHERE name = 'z'", 'show home city and first name', state='nothing')
    require(fit.choose_rival1_no_change(d_vis)[0] is None, 'R1 must do nothing')
    require(fit.choose_rival2_distinct_like(d_vis)[0] == 'equals or like', 'R2 visible fault')
    require(fit.choose_rival3_with_column_swap(d_vis)[0] == 'equals or like', 'R3 visible fault must run LIKE before swap')

    # Branch B: rows + two-word column names ('first_name', 'home_city') in opposite order, each once, non-overlapping -> R3 swaps!
    d_swap = mk_draft('SELECT T1.first_name, T1.home_city FROM people AS T1', 'Show each home city and first name', state='rows')
    require(fit.choose_rival2_distinct_like(d_swap)[0] == 'distinct off', 'R2 toggles distinct')
    require(fit.choose_rival3_with_column_swap(d_swap)[0] == 'swap columns', 'R3 must swap two-word cols in opposite order')

    # Branch C: phrase stands TWICE in question -> R3 must NOT swap, must go on to DISTINCT!
    d_twice = mk_draft('SELECT first_name, home_city FROM people', 'Show home city, then first name, and confirm home city', state='rows')
    require(d_twice['rival3_swap_signal'] is False, 'phrase standing twice must not trigger swap')
    require(fit.choose_rival3_with_column_swap(d_twice)[0] == 'distinct off', 'R3 falls through to distinct off')

    # Branch D: overlapping phrases ('name_code' vs 'first_name' on "first name code") -> R3 must NOT swap!
    d_ov = mk_draft('SELECT name_code, first_name FROM t', 'show unique first name code', state='rows')
    require(d_ov['rival3_swap_signal'] is False, 'overlapping phrases must not trigger swap')
    require(fit.choose_rival3_with_column_swap(d_ov)[0] == 'distinct on', 'R3 falls through to distinct on with unique')

    # Branch E: same order (first_name before home_city) -> R3 must NOT swap, goes on to DISTINCT!
    d_same = mk_draft('SELECT first_name, home_city FROM people', 'show different first name and home city', state='rows')
    require(d_same['rival3_swap_signal'] is False, 'same order must not swap')
    require(fit.choose_rival3_with_column_swap(d_same)[0] == 'distinct on', 'R3 falls through to distinct on')

    # Verify Rival 3 is marked added_after_ceiling_count=True in full output and bar counts from best rival!
    kf53, mk53, out53, any53 = build_table_for_target_net(53)
    res = fit.evaluate_from_table(kf53, mk53, out53, any53, shuffles=4)
    rivals = res['without_feedback']['rivals']
    require(set(rivals) == {'no_change', 'distinct_and_like', 'distinct_like_and_column_swap'}, f'missing rivals: {rivals.keys()}')
    require(rivals['distinct_like_and_column_swap']['added_after_ceiling_count'] is True, 'must flag Rival 3 post-ceiling')
    require(rivals['no_change']['added_after_ceiling_count'] is False, 'R1 not post-ceiling')
    require(rivals['distinct_and_like']['added_after_ceiling_count'] is False, 'R2 not post-ceiling')

    print('PASS test_4_three_rivals_without_feedback_every_branch')


def test_5_whole_key_group_shuffles_matching_and_non_matching():
    """Change 4: whole key groups exchange iff sorted [(state, kinds)] match; non-matching groups NEVER exchange."""
    # G1 and G2 match: each has 2 drafts, one ('rows', ('bound',)) and one ('nothing', ('equals or like',)),
    # stored in OPPOSITE input orders to verify pairing happens in sorted (state, kinds, id) order!
    # G3 has 2 drafts with a different state ('fails' vs 'nothing') -> MUST NEVER exchange.
    # G4 has 1 draft -> MUST NEVER exchange.
    kf = [
        dict(id='G1_A', key_group=('db', 'G1'), state='rows', chosen_edits={'bound': 'q'}),
        dict(id='G1_B', key_group=('db', 'G1'), state='nothing', chosen_edits={'equals or like': 'q'}),
        dict(id='G2_Z', key_group=('db', 'G2'), state='nothing', chosen_edits={'equals or like': 'q'}),
        dict(id='G2_A', key_group=('db', 'G2'), state='rows', chosen_edits={'bound': 'q'}),
        dict(id='G3_A', key_group=('db', 'G3'), state='rows', chosen_edits={'bound': 'q'}),
        dict(id='G3_B', key_group=('db', 'G3'), state='fails', chosen_edits={'equals or like': 'q'}),
        dict(id='G4_A', key_group=('db', 'G4'), state='rows', chosen_edits={'bound': 'q'}),
    ]
    outs = {
        'G1_A': {'bound': 1},
        'G1_B': {'equals or like': 1},
        'G2_A': {'bound': -1},
        'G2_Z': {'equals or like': 0},
        'G3_A': {'bound': 0},
        'G3_B': {'equals or like': -1},
        'G4_A': {'bound': 1},
    }

    saw_swap = False
    for seed in range(1, 21):
        shuf, meta = fit.shuffle_learning_outcomes_by_group(kf, outs, random.Random(seed))
        require(meta['total_groups'] == 4 and meta['movable_groups'] == 2, f'movable count wrong: {meta}')
        # Non-matching groups G3 and G4 MUST NEVER change!
        require(shuf['G3_A'] == outs['G3_A'] and shuf['G3_B'] == outs['G3_B'], f'G3 exchanged on seed {seed}: {shuf}')
        require(shuf['G4_A'] == outs['G4_A'], f'G4 exchanged on seed {seed}: {shuf}')
        # Whole key groups G1 and G2 must stay coupled (either both unchanged, or BOTH drafts swapped together)!
        same_as_orig = (shuf['G1_A'] == outs['G1_A'] and shuf['G1_B'] == outs['G1_B'] and shuf['G2_A'] == outs['G2_A'] and shuf['G2_Z'] == outs['G2_Z'])
        swapped_whole = (shuf['G1_A'] == outs['G2_A'] and shuf['G1_B'] == outs['G2_Z'] and shuf['G2_A'] == outs['G1_A'] and shuf['G2_Z'] == outs['G1_B'])
        require(same_as_orig or swapped_whole, f'partial/corrupt group exchange on seed {seed}: {shuf}')
        if swapped_whole:
            saw_swap = True
            require(meta['outcomes_changed'] == 4 and meta['drafts_outcome_changed'] == 4, f'changed count: {meta}')
        else:
            require(meta['outcomes_changed'] == 0 and meta['drafts_outcome_changed'] == 0, f'unchanged count: {meta}')
    require(saw_swap, 'expected G1 and G2 to exchange on at least one of seeds 1..20')
    print('PASS test_5_whole_key_group_shuffles_matching_and_non_matching')


def test_6_carryover_overlap_undo_pool3_cli_and_no_leaks():
    """End-to-end Pool(3) test: carry-over, half-only, overlap + exact undo, side-by-side CLI, zero leaks."""
    items = make_carryover_and_shuffle_items()
    with tempfile.TemporaryDirectory() as tmp:
        kp, dbs, ap, rp, mp, gp = write_dataset(tmp, 'toydb', items)
        key_map, db_root, ans_map, rec_map, marks, groups_obj = fit.load_inputs(
            kp, dbs, ap, rp, mp, gp, verify_db_pins=False
        )
        kf_by_half, marks_by_half, out_by_half, any_by_half = fit.build_outcome_table(
            key_map, db_root, ans_map, rec_map, marks, groups_obj, workers=3
        )
        rules_h0 = fit.fit_rules(kf_by_half[0], out_by_half[0])
        rules_h1 = fit.fit_rules(kf_by_half[1], out_by_half[1])
        require(('distinct on', 'q', 'dedup') in rules_h0 and ('distinct on', 'q', 'dedup') in rules_h1, 'missing carryover rule')
        require(('direction', 'q', 'halfzeroonly') in rules_h0, 'expected local rule in h0')
        require(all(r[0] != 'no limit' for r in rules_h0), 'unsafe rule admitted')

        # Run Stage 2 with min_net_bar=1 to test Stage 2 mechanics on this small 16-repair DB:
        res = fit.evaluate_from_table(kf_by_half, marks_by_half, out_by_half, any_by_half, shuffles=20, min_net_bar=1)
        require(res['learned']['net'] == 16 and res['learned']['harms'] == 0, f'learned: {res["learned"]}')
        require(res['first_stage']['all']['repaired_by_admitted_trigger'] >= res['learned']['repairs'], 'stage1 < learned')
        require(res['shuffles']['seeds'] == list(range(1, 21)), 'shuffle seeds must be 1..20')
        require(res['shuffles']['max_net'] <= 0, f'shuffles earned positive net: {res["shuffles"]}')
        require(res['summary']['undo_verified'] is True, 'undo failed')

        # Side-by-side CLI with clean env (no PYTHONPATH/REPAIR_LIB_DIR/--lib-dir) & default bar=53 (stops in Stage 1!):
        run_dir = Path(tmp) / 'side_by_side'
        run_dir.mkdir()
        shutil.copy2(HERE / 'fit.py', run_dir / 'fit.py')
        shutil.copy2(Path(CEILING.__file__), run_dir / 'ceiling.py')
        shutil.copy2(Path(GRADE.__file__), run_dir / 'grade.py')
        clean_env = {k: v for k, v in os.environ.items() if k not in ('PYTHONPATH', 'REPAIR_LIB_DIR')}
        cmd = [sys.executable, '-B', str(run_dir / 'fit.py'), str(kp), str(dbs), str(ap), str(rp), str(mp), str(gp), '--skip-db-pins']
        p1 = subprocess.run(cmd, capture_output=True, text=True, check=True, env=clean_env)
        p2 = subprocess.run(cmd, capture_output=True, text=True, check=True, env=clean_env)
        require(p1.stdout == p2.stdout, 'CLI output not deterministic')
        for secret in ('toydb', 'H0_DEDUP_0', 'H1_VIS_LIKE', 'dedup', 'halfzeroonly', 'nolimword', 'SELECT', 'people'):
            require(secret not in p1.stdout, f'CLI stdout leaked {secret!r}')
        cli_json = json.loads(p1.stdout)
        require(cli_json['decision'] == 'STOP' and cli_json['stage_stopped'] == 'first_stage', f'expected stage 1 STOP: {cli_json}')

    # Overlapping rules (first acts) + exact delete+reinsert undo + without_column_swaps:
    db_name = 'overlapdb'
    g0 = find_group_pairs(db_name, 0, 8, prefix='ov0')
    g1 = find_group_pairs(db_name, 1, 4, prefix='ov1')
    ov_items = [
        dict(id=f'OV0_R1_{k}', gold='SELECT DISTINCT k, v FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question=f'bothword query {k}', group=g0[k])
        for k in range(3)
    ] + [
        dict(id='OV0_NODEDUP', gold='SELECT k, v FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question='plain query keep duplicates', group=g0[3]),
    ] + [
        dict(id=f'OV0_R2_{k}', gold='SELECT v, k FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question=f'swapword query {k}', group=g0[4 + k])
        for k in range(2)
    ] + [
        dict(id='OV0_NOSWAP', gold='SELECT k, v FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question='ordered columns plain', group=g0[6]),
        dict(id='OV1_BOTH', gold='SELECT DISTINCT k, v FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question='bothword swapword overlap', group=g1[0]),
        dict(id='OV1_SWAP_ONLY', gold='SELECT v, k FROM dup_pairs', answer='SELECT k, v FROM dup_pairs', question='swapword only', group=g1[1]),
    ]
    with tempfile.TemporaryDirectory() as tmp:
        kp, dbs, ap, rp, mp, gp = write_dataset(tmp, db_name, ov_items)
        key_map, db_root, ans_map, rec_map, marks, groups_obj = fit.load_inputs(
            kp, dbs, ap, rp, mp, gp, verify_db_pins=False
        )
        kf_by_half, mk_by_half, out_by_half, any_by_half = fit.build_outcome_table(
            key_map, db_root, ans_map, rec_map, marks, groups_obj, workers=1
        )
        rules = fit.fit_rules(kf_by_half[0], out_by_half[0])
        require(rules == [('distinct on', 'q', 'bothword'), ('swap columns', 'q', 'swapword')], f'rules: {rules}')
        applied = fit.apply_rules(rules, kf_by_half[1])
        require(applied['OV1_BOTH'] == 'distinct on' and applied['OV1_SWAP_ONLY'] == 'swap columns', f'applied: {applied}')
        orig_ans = fit.apply_rules_answers(rules, kf_by_half[1])
        without0 = fit.delete_rule(rules, 0)
        require(fit.apply_rules_answers(without0, kf_by_half[1])['OV1_BOTH'] != orig_ans['OV1_BOTH'], 'delete must change answer')
        restored = fit.insert_rule(without0, 0, rules[0])
        require(fit.apply_rules_answers(restored, kf_by_half[1]) == orig_ans, 'reinsert must restore every answer')
        res_ov = fit.evaluate_from_table(kf_by_half, mk_by_half, out_by_half, any_by_half, shuffles=4, min_net_bar=1)
        require(res_ov['reported_apart']['without_column_swaps']['by_half']['1']['repairs'] == 1, 'without_column_swaps wrong')
        require(res_ov['first_stage']['without_column_swaps']['by_half']['1']['repaired_by_admitted_trigger'] == 1, 'stage1 noswap wrong')

    print('PASS test_6_carryover_overlap_undo_pool3_cli_and_no_leaks')


def test_7_no_asserts_stdlib_only_and_variants_imported():
    """Verify fit.py has zero asserts, stdlib+ceiling+grade imports only, and imports (never copies) variants()."""
    src = (HERE / 'fit.py').read_text(encoding='utf-8')
    tree = ast.parse(src, filename='fit.py')
    asserts = [node.lineno for node in ast.walk(tree) if isinstance(node, ast.Assert)]
    require(not asserts, f'fit.py contains assert on lines {asserts}')
    defs = {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}
    require('variants' not in defs, 'fit.py must import variants() from ceiling.py, never copy it')
    stdlib = getattr(sys, 'stdlib_module_names', None)
    if stdlib is not None:
        allowed = set(stdlib) | {'ceiling', 'grade'}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    require(alias.name.split('.')[0] in allowed, f'non-stdlib import: {alias.name}')
            elif isinstance(node, ast.ImportFrom) and node.module:
                require(node.module.split('.')[0] in allowed, f'non-stdlib import: {node.module}')
    print('PASS test_7_no_asserts_stdlib_only_and_variants_imported')


def main():
    test_1_heldout_key_isolation_and_planted_faults()
    test_2_first_stage_stops_at_52_goes_on_at_53_and_bounds_learned()
    test_3_whole_half_no_harm_refuses_rule_whose_only_harm_is_covered()
    test_4_three_rivals_without_feedback_every_branch()
    test_5_whole_key_group_shuffles_matching_and_non_matching()
    test_6_carryover_overlap_undo_pool3_cli_and_no_leaks()
    test_7_no_asserts_stdlib_only_and_variants_imported()
    print('OK 7/7 tests passed')


if __name__ == '__main__':
    main()
