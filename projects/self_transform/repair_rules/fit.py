"""Fit and evaluate draft-triggered SQL repair rules from FIT-SPEC.md.

usage: fit.py KEY.jsonl DATABASES ANSWERS.jsonl RECORDS.jsonl MARKS.json GROUPS.json

Imports variants(), columns(), same(), TOK, and KEY from ceiling.py and SQLite helpers
from grade.py (never copies or modifies variants()). Grades each chosen edit once across
a 3-worker pool (5s query limit), caches the pure outcome table, runs Stage 1 reachability
(stopping early under 53 without fitting rules or shuffles), and if Stage 1 clears 53 runs
Stage 2: cross-half greedy rule learning (whole-half no-harm, >=2 uncovered repaired key
groups), three fixed no-feedback rivals, 20 whole-key-group stratified shuffles (seeds 1..20),
exact undo checks, and reported-apart breakdowns strictly from the cached table.

Held-out half keys/marks are structurally isolated from edit selection, rule admission,
rule ordering, and tie-breaking, and are read only for final scoring.

Prints counts only as JSON (never questions, queries, rule words, database names, or IDs).
"""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from multiprocessing import Pool
import os
from pathlib import Path
import random
import re
import sqlite3
import sys

# Configurable spec parameters (kept together so rule tweaks are single-line edits).
QUERY_SECONDS = 30
DEFAULT_WORKERS = 3
DEFAULT_SHUFFLES = 20
MAX_RULES = 12
MIN_REPAIRED_GROUPS = 2
MIN_NET_BAR = 53
MIN_LEAD_NO_FEEDBACK_BAR = 11
DISTINCT_WORDS = frozenset({'different', 'distinct', 'unique'})
SWAP_COLUMNS_KIND = 'swap columns'
WORD_RE = re.compile(r'[a-z0-9]+')
SET_OPS = frozenset({'UNION', 'INTERSECT', 'EXCEPT'})

_CEILING = None
_GRADE = None


def check(condition, reason):
    if not condition:
        raise ValueError(reason)


def load_libs(lib_dir=None):
    """Import sibling/PYTHONPATH ceiling.py and grade.py without copying variants()."""
    global _CEILING, _GRADE
    if lib_dir is not None:
        lib_str = str(Path(lib_dir).resolve())
        if lib_str not in sys.path:
            sys.path.insert(0, lib_str)
    if _CEILING is None or _GRADE is None:
        import grade as grade_mod
        import ceiling as ceiling_mod
        grade_mod.SECONDS = QUERY_SECONDS
        _GRADE = grade_mod
        _CEILING = ceiling_mod
    else:
        _GRADE.SECONDS = QUERY_SECONDS
    return _CEILING, _GRADE


def half_of(group_pair):
    """Match ceiling.py half() bit-for-bit, keeping key groups whole."""
    check(isinstance(group_pair, (list, tuple)) and len(group_pair) == 2, f'invalid group pair: {group_pair!r}')
    return hashlib.sha256(('fold|' + '|'.join(group_pair)).encode()).digest()[0] & 1


def question_token_list(question):
    """Ordered lower-case runs of a to z and 0 to 9."""
    return tuple(WORD_RE.findall(question.lower()))


def question_words(question):
    """Set of lower-case runs of a to z and 0 to 9."""
    return frozenset(WORD_RE.findall(question.lower()))


def draft_keywords(draft_sql, ceiling_mod):
    """Lower-case SQL keywords from ceiling.KEY present in draft_sql (ignoring string literals)."""
    return frozenset(t.lower() for t in ceiling_mod.TOK.findall(draft_sql) if t.upper() in ceiling_mod.KEY)


def _strip_quotes(ident):
    if len(ident) >= 2 and ident[0] == ident[-1] and ident[0] in ('"', '`'):
        return ident[1:-1]
    return ident


def _plain_col_last_name(tokens, ceiling_mod):
    """If tokens is a plain column (qualifier fine, no alias/expr/star/literal), return its last name; else None."""
    if len(tokens) == 1:
        tok = tokens[0]
        if not tok or tok[0] == "'" or tok[0].isdigit() or tok == '*' or tok.endswith('.*'):
            return None
        # Single quoted column name like "first_name" or `first_name`
        if tok[0] in ('"', '`') and tok[-1] == tok[0] and len(tok) >= 2:
            name = tok[1:-1]
            return name if (name and name != '*') else None
        # Unquoted identifier or qualified identifier like T1.first_name or T1."first_name"
        if '.' in tok:
            _, rhs = tok.rsplit('.', 1)
            name = _strip_quotes(rhs)
            return name if (name and name != '*') else None
        if tok.upper() in ceiling_mod.KEY:
            return None
        if not re.match(r'^[A-Za-z_]\w*$', tok):
            return None
        return tok
    if len(tokens) == 3 and tokens[1] == '.':
        qual, _, col = tokens
        if not qual or qual[0] == "'" or qual[0].isdigit() or qual == '*':
            return None
        if not col or col[0] == "'" or col[0].isdigit() or col == '*':
            return None
        name = _strip_quotes(col)
        if col[0] not in ('"', '`') and (col.upper() in ceiling_mod.KEY or not re.match(r'^[A-Za-z_]\w*$', col)):
            return None
        return name if (name and name != '*') else None
    return None


def outer_select_two_plain_col_phrases(draft_sql, ceiling_mod):
    """If outer SELECT has exactly two plain columns (qualifier fine), return (phrase1, phrase2) of [a-z0-9]+ tuples."""
    if not draft_sql:
        return None
    toks = ceiling_mod.TOK.findall(draft_sql)
    upper = [x.upper() for x in toks]
    n = len(toks)
    dep = []
    d = 0
    for x in toks:
        if x == ')':
            d -= 1
        dep.append(d)
        if x == '(':
            d += 1

    # Outer SELECT is the first SELECT at parenthesis depth 0 (skips CTE subqueries).
    sel_idx = next((i for i in range(n) if dep[i] == 0 and upper[i] == 'SELECT'), None)
    if sel_idx is None:
        return None
    a = sel_idx + 2 if (sel_idx + 1 < n and upper[sel_idx + 1] == 'DISTINCT') else sel_idx + 1
    if a >= n:
        return None
    stop = SET_OPS | {'FROM'}
    b = n
    for j in range(a, n):
        if dep[j] < 0 or (dep[j] == 0 and upper[j] in stop):
            b = j
            break

    cuts = [a - 1] + [j for j in range(a, b) if toks[j] == ',' and dep[j] == 0] + [b]
    cols = [toks[x + 1:y] for x, y in zip(cuts, cuts[1:])]
    if len(cols) != 2:
        return None
    name1 = _plain_col_last_name(cols[0], ceiling_mod)
    name2 = _plain_col_last_name(cols[1], ceiling_mod)
    if not name1 or not name2:
        return None
    p1 = tuple(WORD_RE.findall(name1.lower()))
    p2 = tuple(WORD_RE.findall(name2.lower()))
    if not p1 or not p2:
        return None
    return p1, p2


def phrases_stand_once_nonoverlapping_opposite(q_tokens, phrase1, phrase2):
    """Return True iff phrase1 and phrase2 each occur exactly once in q_tokens, without overlap, with phrase2 before phrase1."""
    n = len(q_tokens)
    l1, l2 = len(phrase1), len(phrase2)
    occ1 = [i for i in range(n - l1 + 1) if q_tokens[i:i + l1] == phrase1]
    if len(occ1) != 1:
        return False
    occ2 = [i for i in range(n - l2 + 1) if q_tokens[i:i + l2] == phrase2]
    if len(occ2) != 1:
        return False
    s1 = occ1[0]
    s2 = occ2[0]
    # Opposite order (phrase2 before phrase1) and no overlap: end of phrase2 <= start of phrase1.
    return (s2 + l2) <= s1


def _is_interrupted(err):
    """Return True iff SQLite raised an OperationalError from grade.rows()'s progress-handler timeout."""
    return isinstance(err, sqlite3.OperationalError) and 'interrupted' in str(err).lower()


def extract_draft_sql_and_state(db_path, reply, grade_mod):
    """Extract draft SQL (key-free, matching grade.mark's non-NOT_SQL skip) and return (sql, state, interrupted_count)."""
    first_sql = None
    interrupted = 0
    for sql in grade_mod.queries(reply):
        if first_sql is None:
            first_sql = sql
        try:
            got = grade_mod.rows(db_path, sql)
        except (sqlite3.Error, ValueError, OverflowError) as err:
            if _is_interrupted(err):
                interrupted += 1
            if grade_mod.NOT_SQL.search(str(err)):
                continue
            return sql, 'fails', interrupted
        return sql, ('rows' if got else 'nothing'), interrupted
    return (first_sql or ''), 'fails', interrupted


def choose_edits_key_free(db_path, draft_sql, ceiling_mod, grade_mod):
    """Choose at most one edit per kind WITHOUT the key: first variant in variants() order that runs and returns rows.

    Returns (chosen_edits_sql, chosen_edits_rows, variant_tries_by_kind, unchecked_variants_by_kind, interrupted_edits).
    """
    if not draft_sql:
        return {}, {}, {}, {}, 0
    try:
        cols = ceiling_mod.columns(db_path, draft_sql)
    except (sqlite3.Error, ValueError, OverflowError):
        cols = set()
    variants_list, _ = ceiling_mod.variants(draft_sql, cols)

    by_kind = {}
    kind_order = []
    for kind, query in variants_list:
        if kind not in by_kind:
            by_kind[kind] = []
            kind_order.append(kind)
        by_kind[kind].append(query)

    chosen_sql = {}
    chosen_rows = {}
    tries_by_kind = {}
    unchecked_by_kind = {}
    interrupted_edits = 0
    for kind in kind_order:
        queries = by_kind[kind]
        tries = 0
        found_at = None
        for idx, query in enumerate(queries):
            tries += 1
            try:
                got = grade_mod.rows(db_path, query)
            except (sqlite3.Error, ValueError, OverflowError) as err:
                if _is_interrupted(err):
                    interrupted_edits += 1
                continue
            if got:
                chosen_sql[kind] = query
                chosen_rows[kind] = got
                found_at = idx
                break
        tries_by_kind[kind] = tries
        if found_at is not None and found_at + 1 < len(queries):
            unchecked_by_kind[kind] = queries[found_at + 1:]
        else:
            unchecked_by_kind[kind] = []
    return chosen_sql, chosen_rows, tries_by_kind, unchecked_by_kind, interrupted_edits


def grade_chosen_edits(db_path, gold_sql, base_mark, chosen_rows, unchecked_by_kind, ceiling_mod, grade_mod):
    """Grade each chosen edit once against gold, plus Step-1 'any edit' diagnostic flags for wrong drafts.

    Returns (outcomes, any_edit_repairs, any_edit_repairs_noswap, interrupted_any_edit).
    """
    mark = bool(base_mark)
    need_gold = bool(chosen_rows) or (not mark and any(unchecked_by_kind.values()))
    if not need_gold:
        return {}, False, False, 0

    gold_rows = grade_mod.rows(db_path, gold_sql)

    outcomes = {}
    for kind, got in chosen_rows.items():
        edit_right = bool(ceiling_mod.same(gold_sql, gold_rows, got))
        if (not mark) and edit_right:
            outcomes[kind] = 1
        elif mark and (not edit_right):
            outcomes[kind] = -1
        else:
            outcomes[kind] = 0

    if mark:
        return outcomes, False, False, 0

    # Diagnostic Step-1 funnel flags ("repaired by any edit", with and without column swaps).
    any_rep = any(o == 1 for o in outcomes.values())
    any_rep_ns = any(o == 1 and k != SWAP_COLUMNS_KIND for k, o in outcomes.items())
    interrupted_any = 0

    if not any_rep_ns:
        for kind, queries in unchecked_by_kind.items():
            if not queries:
                continue
            if any_rep and kind == SWAP_COLUMNS_KIND:
                continue
            for query in queries:
                try:
                    got = grade_mod.rows(db_path, query)
                except (sqlite3.Error, ValueError, OverflowError) as err:
                    if _is_interrupted(err):
                        interrupted_any += 1
                    continue
                if ceiling_mod.same(gold_sql, gold_rows, got):
                    any_rep = True
                    if kind != SWAP_COLUMNS_KIND:
                        any_rep_ns = True
                    break
            if any_rep and any_rep_ns:
                break

    return outcomes, any_rep, any_rep_ns, interrupted_any


def _init_worker(lib_dir):
    load_libs(lib_dir)


def _worker_prepare_draft(task):
    """Worker: run key-free edit choice first, then grade chosen edits once against gold."""
    rid, db_path, answer, question, group_pair, gold_sql, base_mark = task
    ceiling_mod, grade_mod = load_libs()
    draft_sql, state, int_draft = extract_draft_sql_and_state(db_path, answer, grade_mod)
    chosen_sql, chosen_rows, tries_by_kind, unchecked_by_kind, int_edits = choose_edits_key_free(
        db_path, draft_sql, ceiling_mod, grade_mod
    )
    outcomes, any_rep, any_rep_ns, int_any = grade_chosen_edits(
        db_path, gold_sql, base_mark, chosen_rows, unchecked_by_kind, ceiling_mod, grade_mod
    )
    q_toks = question_token_list(question)
    two_cols = outer_select_two_plain_col_phrases(draft_sql, ceiling_mod)
    swap_signal = (
        state == 'rows'
        and two_cols is not None
        and phrases_stand_once_nonoverlapping_opposite(q_toks, two_cols[0], two_cols[1])
    )
    key_free = dict(
        id=rid,
        half=half_of(group_pair),
        key_group=tuple(group_pair),
        state=state,
        draft_sql=draft_sql,
        q_words=frozenset(q_toks),
        d_keywords=draft_keywords(draft_sql, ceiling_mod),
        chosen_edits=chosen_sql,
        variant_tries_by_kind=tries_by_kind,
        variant_queries_run=sum(tries_by_kind.values()),
        rival3_swap_signal=swap_signal,
        interrupted_draft_queries=int_draft,
        interrupted_edit_queries=int_edits,
        interrupted_any_edit_queries=int_any,
    )
    return key_free, bool(base_mark), outcomes, any_rep, any_rep_ns


def load_inputs(key_path, db_dir, answers_path, records_path, marks_path, groups_path, *, verify_db_pins=True, lib_dir=None):
    """Load and strictly validate all six inputs."""
    _, grade_mod = load_libs(lib_dir)
    key_rows = grade_mod.lines(key_path)
    ans_rows = grade_mod.lines(answers_path)
    rec_rows = grade_mod.lines(records_path)
    marks_obj = json.loads(Path(marks_path).read_text(encoding='utf-8'))
    groups_obj = json.loads(Path(groups_path).read_text(encoding='utf-8'))

    check(isinstance(marks_obj, dict) and isinstance(marks_obj.get('written'), dict), 'MARKS.json must contain {"written": {...}}')
    check(isinstance(groups_obj, dict), 'GROUPS.json must be a JSON object')
    marks = marks_obj['written']

    key_map = {}
    for idx, r in enumerate(key_rows):
        check(isinstance(r, dict) and {'id', 'db_id', 'gold'} <= set(r), f'KEY row {idx} missing id/db_id/gold')
        rid = r['id']
        check(isinstance(rid, str) and bool(rid.strip()), f'KEY row {idx} empty id')
        check(rid not in key_map, f'repeated id in KEY: {rid}')
        check(isinstance(r['db_id'], str) and bool(r['db_id'].strip()), f'KEY row {rid} empty db_id')
        check(isinstance(r['gold'], str) and bool(r['gold'].strip()), f'KEY row {rid} empty gold')
        key_map[rid] = r

    ans_map = {}
    for idx, r in enumerate(ans_rows):
        check(isinstance(r, dict) and {'id', 'answer'} <= set(r), f'ANSWERS row {idx} missing id/answer')
        rid = r['id']
        check(rid not in ans_map, f'repeated id in ANSWERS: {rid}')
        check(isinstance(r['answer'], str), f'ANSWERS row {rid} non-string answer')
        ans_map[rid] = r['answer']

    rec_map = {}
    for idx, r in enumerate(rec_rows):
        check(isinstance(r, dict) and {'id', 'question'} <= set(r), f'RECORDS row {idx} missing id/question')
        rid = r['id']
        check(rid not in rec_map, f'repeated id in RECORDS: {rid}')
        check(isinstance(r['question'], str), f'RECORDS row {rid} non-string question')
        rec_map[rid] = r['question']

    check(len(key_map) > 0, 'empty dataset')
    id_set = set(key_map)
    check(set(ans_map) == id_set, 'ANSWERS ids differ from KEY ids')
    check(set(rec_map) == id_set, 'RECORDS ids differ from KEY ids')
    check(set(marks) == id_set, 'MARKS written ids differ from KEY ids')
    check(set(groups_obj) == id_set, 'GROUPS ids differ from KEY ids')

    for rid in id_set:
        check(isinstance(marks[rid], bool), f'non-boolean mark for {rid}')
        g = groups_obj[rid]
        check(
            isinstance(g, list) and len(g) == 2 and all(isinstance(x, str) and bool(x.strip()) for x in g),
            f'invalid group pair for {rid}',
        )

    db_root = Path(db_dir)
    db_names = {r['db_id'] for r in key_map.values()}
    for name in sorted(db_names):
        sqlite_path = db_root / name / f'{name}.sqlite'
        check(sqlite_path.is_file(), f'missing sqlite database for {name}')

    pins_file = Path(grade_mod.__file__).with_name('DATABASES.sha256')
    if verify_db_pins and pins_file.is_file():
        grade_mod.pinned(db_root, db_names, pins=pins_file)

    return key_map, db_root, ans_map, rec_map, marks, groups_obj


def build_outcome_table(
    key_map,
    db_root,
    ans_map,
    rec_map,
    marks,
    groups_obj,
    *,
    workers=DEFAULT_WORKERS,
    lib_dir=None,
):
    """Grade every chosen edit once (parallelized across workers) and split into key-free records + outcomes."""
    check(type(workers) is int and workers >= 1, f'invalid workers: {workers!r}')
    ordered_ids = sorted(key_map)
    tasks = [
        (
            rid,
            str(db_root / key_map[rid]['db_id'] / f"{key_map[rid]['db_id']}.sqlite"),
            ans_map[rid],
            rec_map[rid],
            groups_obj[rid],
            key_map[rid]['gold'],
            marks[rid],
        )
        for rid in ordered_ids
    ]

    ceiling_mod, _ = load_libs(lib_dir)
    resolved_lib_dir = str(Path(lib_dir).resolve()) if lib_dir is not None else str(Path(ceiling_mod.__file__).resolve().parent)

    if workers == 1 or len(tasks) <= 1:
        results = [_worker_prepare_draft(t) for t in tasks]
    else:
        with Pool(workers, initializer=_init_worker, initargs=(resolved_lib_dir,)) as pool:
            results = pool.map(_worker_prepare_draft, tasks, 4)

    key_free_by_half = {0: [], 1: []}
    marks_by_half = {0: {}, 1: {}}
    outcomes_by_half = {0: {}, 1: {}}
    any_edit_by_half = {0: {}, 1: {}}
    for key_free, mark_val, outcomes, any_rep, any_rep_ns in results:
        h = key_free['half']
        rid = key_free['id']
        key_free_by_half[h].append(key_free)
        marks_by_half[h][rid] = mark_val
        outcomes_by_half[h][rid] = outcomes
        any_edit_by_half[h][rid] = (any_rep, any_rep_ns)
    return key_free_by_half, marks_by_half, outcomes_by_half, any_edit_by_half


def trigger_text_matches(rule, draft):
    """Return True iff the cheap text trigger (scope, word) matches draft (before checking DB variants)."""
    _, scope, word = rule
    if scope == '':
        return True
    if scope == 'q':
        return word in draft['q_words']
    if scope == 'd':
        return word in draft['d_keywords']
    raise ValueError(f'unknown rule scope: {scope!r}')


def rule_fires(rule, draft):
    """Return True iff rule=(kind, scope, word) fires on key-free draft."""
    return (rule[0] in draft['chosen_edits']) and trigger_text_matches(rule, draft)


def _index_learning_half(learn_key_free, learn_outcomes, *, excluded_kinds=frozenset()):
    """Build postings and identify whole-half safe triggers in learn_key_free."""
    postings = defaultdict(list)
    outcomes_by_idx = []
    groups_by_idx = []
    repaired_triggers_by_idx = []

    for idx, draft in enumerate(learn_key_free):
        rid = draft['id']
        outs = learn_outcomes[rid]
        outcomes_by_idx.append(outs)
        groups_by_idx.append(draft['key_group'])
        q_words = draft['q_words']
        d_keywords = draft['d_keywords']
        rep_trigs = []
        for kind in draft['chosen_edits']:
            if kind in excluded_kinds:
                continue
            r_any = (kind, '', '')
            postings[r_any].append(idx)
            is_rep = outs.get(kind, 0) == 1
            if is_rep:
                rep_trigs.append(r_any)
            for w in q_words:
                r_q = (kind, 'q', w)
                postings[r_q].append(idx)
                if is_rep:
                    rep_trigs.append(r_q)
            for kw in d_keywords:
                r_d = (kind, 'd', kw)
                postings[r_d].append(idx)
                if is_rep:
                    rep_trigs.append(r_d)
        repaired_triggers_by_idx.append(rep_trigs)

    # Pre-filter whole-half safety: a rule may break NO draft in the WHOLE learning half (covered or not).
    safe_rules = set()
    for rule, idxs in postings.items():
        kind = rule[0]
        if all(outcomes_by_idx[i].get(kind, 0) != -1 for i in idxs):
            safe_rules.add(rule)

    return postings, outcomes_by_idx, groups_by_idx, repaired_triggers_by_idx, safe_rules


def find_admissible_triggers(
    learn_key_free,
    learn_outcomes,
    *,
    min_repaired_groups=MIN_REPAIRED_GROUPS,
    excluded_kinds=frozenset(),
):
    """Return all triggers admissible on the whole learning half (0 harms anywhere, >= min_repaired_groups repaired)."""
    postings, outcomes_by_idx, groups_by_idx, _, safe_rules = _index_learning_half(
        learn_key_free, learn_outcomes, excluded_kinds=excluded_kinds
    )
    admissible = set()
    for rule in safe_rules:
        kind = rule[0]
        rep_groups = {groups_by_idx[i] for i in postings[rule] if outcomes_by_idx[i].get(kind, 0) == 1}
        if len(rep_groups) >= min_repaired_groups:
            admissible.add(rule)
    return admissible


def compute_first_stage(
    key_free_by_half,
    marks_by_half,
    outcomes_by_half,
    any_edit_by_half,
    *,
    min_repaired_groups=MIN_REPAIRED_GROUPS,
    min_net_bar=MIN_NET_BAR,
):
    """Stage 1 reachability funnel on held-out wrong drafts (all edits and without column swaps)."""
    def run_variant(excluded_kinds, use_noswap_any):
        by_half = {}
        totals = dict(
            wrong_drafts=0,
            repaired_by_any_edit=0,
            repaired_by_chosen_edit=0,
            repaired_by_admitted_kind=0,
            repaired_by_admitted_trigger=0,
            admissible_triggers=0,
            admitted_kinds=0,
        )
        for eval_h in (0, 1):
            learn_h = 1 - eval_h
            admissible = find_admissible_triggers(
                key_free_by_half[learn_h],
                outcomes_by_half[learn_h],
                min_repaired_groups=min_repaired_groups,
                excluded_kinds=excluded_kinds,
            )
            by_kind = defaultdict(list)
            for rule in admissible:
                by_kind[rule[0]].append(rule)
            admitted_kinds = set(by_kind)

            wrong_n = 0
            any_n = 0
            chosen_n = 0
            kind_n = 0
            trig_n = 0
            for draft in key_free_by_half[eval_h]:
                rid = draft['id']
                if marks_by_half[eval_h][rid]:
                    continue
                wrong_n += 1
                any_pair = any_edit_by_half[eval_h].get(rid) if any_edit_by_half is not None else None
                outs = outcomes_by_half[eval_h][rid]
                repaired_kinds = [k for k, o in outs.items() if o == 1 and k not in excluded_kinds]
                has_chosen = bool(repaired_kinds)
                if any_pair is not None:
                    has_any = bool(any_pair[1] if use_noswap_any else any_pair[0]) or has_chosen
                else:
                    has_any = has_chosen
                has_kind = any(k in admitted_kinds for k in repaired_kinds)
                has_trig = has_kind and any(
                    rule_fires(rule, draft)
                    for k in repaired_kinds
                    for rule in by_kind.get(k, ())
                )
                if has_any:
                    any_n += 1
                if has_chosen:
                    chosen_n += 1
                if has_kind:
                    kind_n += 1
                if has_trig:
                    trig_n += 1

            by_half[str(eval_h)] = dict(
                eval_half=eval_h,
                learn_half=learn_h,
                wrong_drafts=wrong_n,
                repaired_by_any_edit=any_n,
                repaired_by_chosen_edit=chosen_n,
                repaired_by_admitted_kind=kind_n,
                repaired_by_admitted_trigger=trig_n,
                admissible_triggers=len(admissible),
                admitted_kinds=len(admitted_kinds),
            )
            totals['wrong_drafts'] += wrong_n
            totals['repaired_by_any_edit'] += any_n
            totals['repaired_by_chosen_edit'] += chosen_n
            totals['repaired_by_admitted_kind'] += kind_n
            totals['repaired_by_admitted_trigger'] += trig_n
            totals['admissible_triggers'] += len(admissible)
            totals['admitted_kinds'] += len(admitted_kinds)

        return dict(**totals, by_half=by_half)

    all_funnel = run_variant(frozenset(), False)
    noswap_funnel = run_variant(frozenset({SWAP_COLUMNS_KIND}), True)
    passed = all_funnel['repaired_by_admitted_trigger'] >= min_net_bar
    return dict(
        min_bar=min_net_bar,
        passed=passed,
        all=all_funnel,
        without_column_swaps=noswap_funnel,
    )


def fit_rules(
    learn_key_free,
    learn_outcomes,
    *,
    max_rules=MAX_RULES,
    min_repaired_groups=MIN_REPAIRED_GROUPS,
    excluded_kinds=frozenset(),
):
    """Greedily fit up to max_rules ordered rules using ONLY learn_key_free and learn_outcomes.

    Admission: >= min_repaired_groups uncovered key groups repaired, AND 0 harms in the WHOLE learning half.
    Order: uncovered repairs desc, uncovered fired desc, kind asc, word asc, scope asc ('' < 'd' < 'q').
    """
    n = len(learn_key_free)
    if n == 0 or max_rules <= 0:
        return []

    postings, outcomes_by_idx, groups_by_idx, repaired_triggers_by_idx, safe_rules = _index_learning_half(
        learn_key_free, learn_outcomes, excluded_kinds=excluded_kinds
    )
    if not safe_rules:
        return []

    remaining = set(range(n))
    selected = []

    for _ in range(max_rules):
        cand_rules = set()
        for idx in remaining:
            for rule in repaired_triggers_by_idx[idx]:
                if rule in safe_rules:
                    cand_rules.add(rule)
        if not cand_rules:
            break

        best_key = None
        best_rule = None
        best_fired = None

        for rule in cand_rules:
            kind, scope, word = rule
            fired = [idx for idx in postings[rule] if idx in remaining]
            if not fired:
                continue
            repairs = 0
            rep_groups = set()
            for idx in fired:
                if outcomes_by_idx[idx].get(kind, 0) == 1:
                    repairs += 1
                    rep_groups.add(groups_by_idx[idx])
            if len(rep_groups) < min_repaired_groups:
                continue
            sort_key = (-repairs, -len(fired), kind, word, scope)
            if best_key is None or sort_key < best_key:
                best_key = sort_key
                best_rule = rule
                best_fired = fired

        if best_rule is None:
            break
        selected.append(best_rule)
        remaining.difference_update(best_fired)
        if not remaining:
            break

    return selected


def apply_rules_with_query_cost(rules, eval_key_free):
    """Apply ordered rules lazily; return ({id: kind_or_None}, edited_queries_run_failed_included)."""
    applied = {}
    edited_queries_run = 0
    for draft in eval_key_free:
        chosen_kind = None
        checked_kinds = set()
        tries_map = draft.get('variant_tries_by_kind')
        for rule in rules:
            if not trigger_text_matches(rule, draft):
                continue
            kind = rule[0]
            if kind not in checked_kinds:
                checked_kinds.add(kind)
                if tries_map is not None:
                    edited_queries_run += tries_map.get(kind, 0)
                elif kind in draft['chosen_edits']:
                    edited_queries_run += 1
            if kind in draft['chosen_edits']:
                chosen_kind = kind
                break
        applied[draft['id']] = chosen_kind
    return applied, edited_queries_run


def apply_rules(rules, eval_key_free):
    """Apply ordered rules to key-free eval drafts (first matching rule acts). Returns {id: kind_or_None}."""
    applied, _ = apply_rules_with_query_cost(rules, eval_key_free)
    return applied


def apply_rules_answers(rules, eval_key_free):
    """Return exact resulting SQL string per draft id after applying ordered rules (for undo verification)."""
    applied = apply_rules(rules, eval_key_free)
    answers = {}
    for draft in eval_key_free:
        rid = draft['id']
        kind = applied[rid]
        answers[rid] = draft['chosen_edits'][kind] if kind is not None else draft['draft_sql']
    return answers


def delete_rule(rules, index):
    """Return a new ordered rule list with the rule at index removed."""
    check(0 <= index < len(rules), f'rule index out of range: {index}')
    return list(rules[:index]) + list(rules[index + 1:])


def insert_rule(rules, index, rule):
    """Return a new ordered rule list with rule inserted at index."""
    check(0 <= index <= len(rules), f'insert index out of range: {index}')
    return list(rules[:index]) + [rule] + list(rules[index:])


def verify_exact_undo(rules, eval_key_free):
    """Verify that deleting each rule one at a time and putting it back restores every answer identically."""
    orig_answers = apply_rules_answers(rules, eval_key_free)
    for idx, rule in enumerate(rules):
        without = delete_rule(rules, idx)
        _ = apply_rules_answers(without, eval_key_free)
        restored = insert_rule(without, idx, rule)
        restored_answers = apply_rules_answers(restored, eval_key_free)
        if restored_answers != orig_answers:
            return False
    return True


def _try_kind_cost(draft, kind):
    tries_map = draft.get('variant_tries_by_kind')
    if tries_map is not None:
        return tries_map.get(kind, 0)
    return 1 if kind in draft['chosen_edits'] else 0


def choose_rival1_no_change(draft):
    """Rival 1: no change."""
    return None, 0


def choose_rival2_distinct_like(draft):
    """Rival 2: visible fault -> equals or like; else DISTINCT on/off by question words."""
    kinds = draft['chosen_edits']
    if draft['state'] in ('fails', 'nothing'):
        cost = _try_kind_cost(draft, 'equals or like')
        return ('equals or like' if 'equals or like' in kinds else None), cost
    target = 'distinct on' if (draft['q_words'] & DISTINCT_WORDS) else 'distinct off'
    cost = _try_kind_cost(draft, target)
    return (target if target in kinds else None), cost


def choose_rival3_with_column_swap(draft):
    """Rival 3: Rival 2 with opposite-order two-plain-column swap between visible fault and DISTINCT."""
    kinds = draft['chosen_edits']
    if draft['state'] in ('fails', 'nothing'):
        cost = _try_kind_cost(draft, 'equals or like')
        return ('equals or like' if 'equals or like' in kinds else None), cost
    cost = 0
    if draft.get('rival3_swap_signal'):
        cost += _try_kind_cost(draft, SWAP_COLUMNS_KIND)
        if SWAP_COLUMNS_KIND in kinds:
            return SWAP_COLUMNS_KIND, cost
    target = 'distinct on' if (draft['q_words'] & DISTINCT_WORDS) else 'distinct off'
    cost += _try_kind_cost(draft, target)
    return (target if target in kinds else None), cost


def choose_no_feedback_kind(draft):
    """Compatibility helper returning Rival 2's chosen kind."""
    kind, _ = choose_rival2_distinct_like(draft)
    return kind


def apply_rival(chooser_fn, eval_key_free):
    applied = {}
    edited_queries_run = 0
    for draft in eval_key_free:
        kind, cost = chooser_fn(draft)
        applied[draft['id']] = kind
        edited_queries_run += cost
    return applied, edited_queries_run


def score_applied(applied_map, eval_key_free, eval_marks, eval_outcomes, *, edited_queries_run=0):
    """Score applied edits strictly on eval_marks/eval_outcomes; include touched right drafts/groups & query cost."""
    repairs = 0
    harms = 0
    fired = 0
    right_touched_drafts = 0
    right_touched_groups = set()
    vis = dict(drafts=0, repairs=0, harms=0, fired=0)
    rest = dict(drafts=0, repairs=0, harms=0, fired=0)
    by_kind = defaultdict(lambda: dict(repairs=0, harms=0, fired=0))

    for draft in eval_key_free:
        rid = draft['id']
        bucket = vis if draft['state'] in ('fails', 'nothing') else rest
        bucket['drafts'] += 1
        kind = applied_map[rid]
        if kind is None:
            continue
        fired += 1
        bucket['fired'] += 1
        if eval_marks[rid]:
            right_touched_drafts += 1
            right_touched_groups.add(draft['key_group'])
        o = eval_outcomes[rid].get(kind, 0)
        bk = by_kind[kind]
        bk['fired'] += 1
        if o == 1:
            repairs += 1
            bucket['repairs'] += 1
            bk['repairs'] += 1
        elif o == -1:
            harms += 1
            bucket['harms'] += 1
            bk['harms'] += 1

    vis['net'] = vis['repairs'] - vis['harms']
    rest['net'] = rest['repairs'] - rest['harms']
    by_kind_out = {
        k: dict(net=v['repairs'] - v['harms'], repairs=v['repairs'], harms=v['harms'], fired=v['fired'])
        for k, v in sorted(by_kind.items())
    }
    return dict(
        net=repairs - harms,
        repairs=repairs,
        harms=harms,
        fired=fired,
        right_drafts_touched=right_touched_drafts,
        right_key_groups_touched=len(right_touched_groups),
        edited_queries_run=edited_queries_run,
        visible_faults=vis,
        rest=rest,
        by_kind=by_kind_out,
    )


def shuffle_learning_outcomes_by_group(learn_key_free, learn_outcomes, rng):
    """Exchange full outcome lists among whole key groups with equal sorted [(state, kinds)] signatures.

    Drafts within each key group are paired in sorted (state, kinds, id) order.
    Returns (shuffled_outcomes, meta) where meta reports total_groups, movable_groups,
    outcomes_changed, and drafts_outcome_changed.
    """
    by_group = defaultdict(list)
    for draft in learn_key_free:
        by_group[draft['key_group']].append(draft)

    sorted_drafts = {}
    strata = defaultdict(list)
    for g, drafts in by_group.items():
        ordered = sorted(drafts, key=lambda d: (d['state'], tuple(sorted(d['chosen_edits'])), d['id']))
        sorted_drafts[g] = ordered
        sig = tuple((d['state'], tuple(sorted(d['chosen_edits']))) for d in ordered)
        strata[sig].append(g)

    movable_groups = 0
    shuffled = {}
    for sig in sorted(strata):
        g_keys = sorted(strata[sig])
        bundles = [[learn_outcomes[d['id']] for d in sorted_drafts[g]] for g in g_keys]
        if len(g_keys) >= 2:
            movable_groups += len(g_keys)
            rng.shuffle(bundles)
        for g, bundle in zip(g_keys, bundles):
            for d, out_dict in zip(sorted_drafts[g], bundle):
                shuffled[d['id']] = out_dict

    outcomes_changed = 0
    drafts_changed = 0
    for draft in learn_key_free:
        rid = draft['id']
        orig = learn_outcomes[rid]
        new = shuffled[rid]
        diff = sum(1 for k in orig if new.get(k) != orig[k])
        if diff > 0:
            outcomes_changed += diff
            drafts_changed += 1

    meta = dict(
        total_groups=len(by_group),
        movable_groups=movable_groups,
        outcomes_changed=outcomes_changed,
        drafts_outcome_changed=drafts_changed,
    )
    return shuffled, meta


def _merge_bucket(b0, b1):
    rep = b0['repairs'] + b1['repairs']
    hrm = b0['harms'] + b1['harms']
    return dict(
        drafts=b0['drafts'] + b1['drafts'],
        net=rep - hrm,
        repairs=rep,
        harms=hrm,
        fired=b0['fired'] + b1['fired'],
    )


def _merge_by_kind(k0, k1):
    all_kinds = sorted(set(k0) | set(k1))
    out = {}
    for k in all_kinds:
        v0 = k0.get(k, dict(net=0, repairs=0, harms=0, fired=0))
        v1 = k1.get(k, dict(net=0, repairs=0, harms=0, fired=0))
        rep = v0['repairs'] + v1['repairs']
        hrm = v0['harms'] + v1['harms']
        out[k] = dict(
            net=rep - hrm,
            repairs=rep,
            harms=hrm,
            fired=v0['fired'] + v1['fired'],
            by_half={'0': dict(v0), '1': dict(v1)},
        )
    return out


def _summarize_rival(name, scores_by_eval, *, added_after_ceiling_count=False):
    s0, s1 = scores_by_eval[0], scores_by_eval[1]
    out = dict(
        name=name,
        added_after_ceiling_count=added_after_ceiling_count,
        net=s0['net'] + s1['net'],
        repairs=s0['repairs'] + s1['repairs'],
        harms=s0['harms'] + s1['harms'],
        fired=s0['fired'] + s1['fired'],
        right_drafts_touched=s0['right_drafts_touched'] + s1['right_drafts_touched'],
        right_key_groups_touched=s0['right_key_groups_touched'] + s1['right_key_groups_touched'],
        edited_queries_run=s0['edited_queries_run'] + s1['edited_queries_run'],
        by_half={
            str(h): dict(
                eval_half=h,
                net=scores_by_eval[h]['net'],
                repairs=scores_by_eval[h]['repairs'],
                harms=scores_by_eval[h]['harms'],
                fired=scores_by_eval[h]['fired'],
                right_drafts_touched=scores_by_eval[h]['right_drafts_touched'],
                right_key_groups_touched=scores_by_eval[h]['right_key_groups_touched'],
                edited_queries_run=scores_by_eval[h]['edited_queries_run'],
            )
            for h in (0, 1)
        },
        visible_faults=_merge_bucket(s0['visible_faults'], s1['visible_faults']),
        rest=_merge_bucket(s0['rest'], s1['rest']),
        by_kind=_merge_by_kind(s0['by_kind'], s1['by_kind']),
    )
    return out


def evaluate_bars(
    learned_net,
    best_no_feedback_net,
    shuffle_nets,
    *,
    min_net=MIN_NET_BAR,
    min_lead_no_feedback=MIN_LEAD_NO_FEEDBACK_BAR,
):
    """Apply FIT-SPEC.md GO/STOP decision bars."""
    net_ok = learned_net >= min_net
    lead_nf = learned_net - best_no_feedback_net
    lead_nf_ok = lead_nf >= min_lead_no_feedback
    max_shuf = max(shuffle_nets) if shuffle_nets else None
    beats_all_shuffles = (len(shuffle_nets) > 0) and (learned_net > max_shuf)

    reasons = []
    if not net_ok:
        reasons.append('net_below_bar')
    if not lead_nf_ok:
        reasons.append('lead_over_without_feedback_below_bar')
    if not beats_all_shuffles:
        reasons.append('did_not_beat_all_shuffles')

    decision = 'GO' if (net_ok and lead_nf_ok and beats_all_shuffles) else 'STOP'
    if decision == 'GO':
        reasons = ['all_bars_passed']

    bars = dict(
        min_net=min_net,
        min_lead_without_feedback=min_lead_no_feedback,
        best_without_feedback_net=best_no_feedback_net,
        shuffles_count=len(shuffle_nets),
        net_ok=net_ok,
        lead_without_feedback=lead_nf,
        lead_without_feedback_ok=lead_nf_ok,
        max_shuffle_net=max_shuf,
        beats_all_shuffles=beats_all_shuffles,
    )
    return decision, reasons, bars


def evaluate_from_table(
    key_free_by_half,
    marks_by_half,
    outcomes_by_half,
    any_edit_by_half=None,
    *,
    shuffles=DEFAULT_SHUFFLES,
    max_rules=MAX_RULES,
    min_repaired_groups=MIN_REPAIRED_GROUPS,
    min_net_bar=MIN_NET_BAR,
    min_lead_no_feedback_bar=MIN_LEAD_NO_FEEDBACK_BAR,
):
    """Run Stage 1 reachability first; if < min_net_bar stop without rules or shuffles; else run Stage 2."""
    check(type(shuffles) is int and shuffles >= 0, f'invalid shuffles: {shuffles!r}')

    all_kf = key_free_by_half[0] + key_free_by_half[1]
    state_counts = Counter(d['state'] for d in all_kf)
    extra_checked_by_half = {
        str(h): sum(len(outcomes_by_half[h][d['id']]) for d in key_free_by_half[h])
        for h in (0, 1)
    }
    halves_summary = {}
    for h in (0, 1):
        kf_h = key_free_by_half[h]
        right_h = sum(1 for d in kf_h if marks_by_half[h][d['id']])
        halves_summary[str(h)] = dict(
            drafts=len(kf_h),
            base_right=right_h,
            base_wrong=len(kf_h) - right_h,
            key_groups=len({d['key_group'] for d in kf_h}),
        )
    total_right = halves_summary['0']['base_right'] + halves_summary['1']['base_right']
    all_kinds_variant_queries = sum(d['variant_queries_run'] for d in all_kf)

    interrupted_by_half = {}
    for h in (0, 1):
        kf_h = key_free_by_half[h]
        interrupted_by_half[str(h)] = dict(
            drafts=sum(d.get('interrupted_draft_queries', 0) for d in kf_h),
            edits=sum(d.get('interrupted_edit_queries', 0) for d in kf_h),
            any_edit_funnel=sum(d.get('interrupted_any_edit_queries', 0) for d in kf_h),
        )

    base_summary = dict(
        query_seconds_limit=QUERY_SECONDS,
        total_drafts=len(all_kf),
        base_right=total_right,
        base_wrong=len(all_kf) - total_right,
        halves=halves_summary,
        states=dict(
            fails=state_counts.get('fails', 0),
            nothing=state_counts.get('nothing', 0),
            rows=state_counts.get('rows', 0),
        ),
        visible_faults=state_counts.get('fails', 0) + state_counts.get('nothing', 0),
        rest=state_counts.get('rows', 0),
        extra_checked_queries=extra_checked_by_half['0'] + extra_checked_by_half['1'],
        extra_checked_queries_by_half=extra_checked_by_half,
        variant_queries_run=all_kinds_variant_queries,
        interrupted_queries=dict(
            drafts=interrupted_by_half['0']['drafts'] + interrupted_by_half['1']['drafts'],
            edits=interrupted_by_half['0']['edits'] + interrupted_by_half['1']['edits'],
            any_edit_funnel=interrupted_by_half['0']['any_edit_funnel'] + interrupted_by_half['1']['any_edit_funnel'],
            by_half=interrupted_by_half,
        ),
    )

    # Stage 1: Reachability funnel before any rule or shuffle.
    first_stage = compute_first_stage(
        key_free_by_half,
        marks_by_half,
        outcomes_by_half,
        any_edit_by_half,
        min_repaired_groups=min_repaired_groups,
        min_net_bar=min_net_bar,
    )
    if not first_stage['passed']:
        return dict(
            decision='STOP',
            stage_stopped='first_stage',
            reasons=['first_stage_below_bar'],
            first_stage=first_stage,
            summary=dict(base_summary, undo_verified=None),
            learned=None,
            without_feedback=None,
            shuffles=None,
            reported_apart=None,
        )

    # Stage 2.1: Learned rules (each half learned ONLY from the other half).
    learned_rules_by_eval = {}
    learned_scores_by_eval = {}
    undo_ok = True
    for eval_h in (0, 1):
        learn_h = 1 - eval_h
        rules = fit_rules(
            key_free_by_half[learn_h],
            outcomes_by_half[learn_h],
            max_rules=max_rules,
            min_repaired_groups=min_repaired_groups,
        )
        learned_rules_by_eval[eval_h] = rules
        applied, q_cost = apply_rules_with_query_cost(rules, key_free_by_half[eval_h])
        learned_scores_by_eval[eval_h] = score_applied(
            applied, key_free_by_half[eval_h], marks_by_half[eval_h], outcomes_by_half[eval_h],
            edited_queries_run=q_cost,
        )
        if not verify_exact_undo(rules, key_free_by_half[eval_h]):
            undo_ok = False
    check(undo_ok, 'exact undo verification failed for learned rules')

    # Stage 2.2: Three fixed rivals without feedback.
    rival_specs = (
        ('no_change', choose_rival1_no_change, False),
        ('distinct_and_like', choose_rival2_distinct_like, False),
        ('distinct_like_and_column_swap', choose_rival3_with_column_swap, True),
    )
    rivals_out = {}
    for rname, chooser_fn, post_ceiling in rival_specs:
        r_by_eval = {}
        for eval_h in (0, 1):
            applied_r, q_cost_r = apply_rival(chooser_fn, key_free_by_half[eval_h])
            r_by_eval[eval_h] = score_applied(
                applied_r, key_free_by_half[eval_h], marks_by_half[eval_h], outcomes_by_half[eval_h],
                edited_queries_run=q_cost_r,
            )
        rivals_out[rname] = _summarize_rival(rname, r_by_eval, added_after_ceiling_count=post_ceiling)

    best_rival_name = max(
        (r[0] for r in rival_specs),
        key=lambda nm: (rivals_out[nm]['net'], nm),
    )
    best_nf_net = rivals_out[best_rival_name]['net']

    # Stage 2.3: Without column swaps (refit excluding 'swap columns').
    noswap_rules_by_eval = {}
    noswap_scores_by_eval = {}
    noswap_undo_ok = True
    for eval_h in (0, 1):
        learn_h = 1 - eval_h
        rules_ns = fit_rules(
            key_free_by_half[learn_h],
            outcomes_by_half[learn_h],
            max_rules=max_rules,
            min_repaired_groups=min_repaired_groups,
            excluded_kinds=frozenset({SWAP_COLUMNS_KIND}),
        )
        noswap_rules_by_eval[eval_h] = rules_ns
        applied_ns, q_cost_ns = apply_rules_with_query_cost(rules_ns, key_free_by_half[eval_h])
        noswap_scores_by_eval[eval_h] = score_applied(
            applied_ns, key_free_by_half[eval_h], marks_by_half[eval_h], outcomes_by_half[eval_h],
            edited_queries_run=q_cost_ns,
        )
        if not verify_exact_undo(rules_ns, key_free_by_half[eval_h]):
            noswap_undo_ok = False
    check(noswap_undo_ok, 'exact undo verification failed for without_column_swaps rules')

    # Stage 2.4: 20 whole-key-group stratified shuffles, seeds 1..shuffles.
    shuffle_runs = []
    movable_by_learn_half = {}
    for seed in range(1, shuffles + 1):
        rng = random.Random(seed)
        shuf_by_half = {}
        tot_rep = 0
        tot_hrm = 0
        tot_fired = 0
        tot_rules = 0
        tot_outcomes_changed = 0
        tot_drafts_changed = 0
        for eval_h in (0, 1):
            learn_h = 1 - eval_h
            shuf_outcomes, meta = shuffle_learning_outcomes_by_group(
                key_free_by_half[learn_h], outcomes_by_half[learn_h], rng
            )
            movable_by_learn_half[str(learn_h)] = dict(
                total_groups=meta['total_groups'],
                movable_groups=meta['movable_groups'],
            )
            rules_s = fit_rules(
                key_free_by_half[learn_h],
                shuf_outcomes,
                max_rules=max_rules,
                min_repaired_groups=min_repaired_groups,
            )
            applied_s, q_cost_s = apply_rules_with_query_cost(rules_s, key_free_by_half[eval_h])
            sc_s = score_applied(
                applied_s, key_free_by_half[eval_h], marks_by_half[eval_h], outcomes_by_half[eval_h],
                edited_queries_run=q_cost_s,
            )
            shuf_by_half[str(eval_h)] = dict(
                eval_half=eval_h,
                learn_half=learn_h,
                rules_count=len(rules_s),
                net=sc_s['net'],
                repairs=sc_s['repairs'],
                harms=sc_s['harms'],
                fired=sc_s['fired'],
                outcomes_changed=meta['outcomes_changed'],
                drafts_outcome_changed=meta['drafts_outcome_changed'],
            )
            tot_rep += sc_s['repairs']
            tot_hrm += sc_s['harms']
            tot_fired += sc_s['fired']
            tot_rules += len(rules_s)
            tot_outcomes_changed += meta['outcomes_changed']
            tot_drafts_changed += meta['drafts_outcome_changed']
        shuffle_runs.append(
            dict(
                seed=seed,
                net=tot_rep - tot_hrm,
                repairs=tot_rep,
                harms=tot_hrm,
                fired=tot_fired,
                rules_count=tot_rules,
                outcomes_changed=tot_outcomes_changed,
                drafts_outcome_changed=tot_drafts_changed,
                by_half=shuf_by_half,
            )
        )

    # If shuffles==0, still report movable_groups cleanly.
    if not movable_by_learn_half:
        dummy_rng = random.Random(1)
        for learn_h in (0, 1):
            _, meta = shuffle_learning_outcomes_by_group(
                key_free_by_half[learn_h], outcomes_by_half[learn_h], dummy_rng
            )
            movable_by_learn_half[str(learn_h)] = dict(
                total_groups=meta['total_groups'],
                movable_groups=meta['movable_groups'],
            )

    l0, l1 = learned_scores_by_eval[0], learned_scores_by_eval[1]
    learned_net = l0['net'] + l1['net']
    learned_rep = l0['repairs'] + l1['repairs']
    learned_hrm = l0['harms'] + l1['harms']
    learned_fired = l0['fired'] + l1['fired']

    ns0, ns1 = noswap_scores_by_eval[0], noswap_scores_by_eval[1]
    ns_net = ns0['net'] + ns1['net']
    ns_rep = ns0['repairs'] + ns1['repairs']
    ns_hrm = ns0['harms'] + ns1['harms']
    ns_fired = ns0['fired'] + ns1['fired']

    shuffle_nets = [r['net'] for r in shuffle_runs]
    decision, reasons, bars = evaluate_bars(
        learned_net,
        best_nf_net,
        shuffle_nets,
        min_net=min_net_bar,
        min_lead_no_feedback=min_lead_no_feedback_bar,
    )
    bars['best_without_feedback_rival'] = best_rival_name

    return dict(
        decision=decision,
        stage_stopped=('none' if decision == 'GO' else 'second_stage'),
        reasons=reasons,
        bars=bars,
        first_stage=first_stage,
        summary=dict(
            base_summary,
            undo_verified=undo_ok,
            edited_queries_run_on_new_drafts=l0['edited_queries_run'] + l1['edited_queries_run'],
            edited_queries_run_on_new_drafts_by_half={'0': l0['edited_queries_run'], '1': l1['edited_queries_run']},
            all_kinds_variant_queries_on_new_drafts=all_kinds_variant_queries,
        ),
        learned=dict(
            net=learned_net,
            repairs=learned_rep,
            harms=learned_hrm,
            fired=learned_fired,
            rules_count=len(learned_rules_by_eval[0]) + len(learned_rules_by_eval[1]),
            right_drafts_touched=l0['right_drafts_touched'] + l1['right_drafts_touched'],
            right_key_groups_touched=l0['right_key_groups_touched'] + l1['right_key_groups_touched'],
            edited_queries_run=l0['edited_queries_run'] + l1['edited_queries_run'],
            by_half={
                str(h): dict(
                    eval_half=h,
                    learn_half=1 - h,
                    rules_count=len(learned_rules_by_eval[h]),
                    net=learned_scores_by_eval[h]['net'],
                    repairs=learned_scores_by_eval[h]['repairs'],
                    harms=learned_scores_by_eval[h]['harms'],
                    fired=learned_scores_by_eval[h]['fired'],
                    right_drafts_touched=learned_scores_by_eval[h]['right_drafts_touched'],
                    right_key_groups_touched=learned_scores_by_eval[h]['right_key_groups_touched'],
                    edited_queries_run=learned_scores_by_eval[h]['edited_queries_run'],
                )
                for h in (0, 1)
            },
        ),
        without_feedback=dict(
            best_rival=best_rival_name,
            best_net=best_nf_net,
            rivals=rivals_out,
        ),
        shuffles=dict(
            count=shuffles,
            seeds=list(range(1, shuffles + 1)),
            total_groups=movable_by_learn_half['0']['total_groups'] + movable_by_learn_half['1']['total_groups'],
            movable_groups=movable_by_learn_half['0']['movable_groups'] + movable_by_learn_half['1']['movable_groups'],
            movable_by_learn_half=movable_by_learn_half,
            max_net=max(shuffle_nets) if shuffle_nets else None,
            min_net=min(shuffle_nets) if shuffle_nets else None,
            exceeded_or_tied=sum(1 for x in shuffle_nets if x >= learned_net),
            runs=shuffle_runs,
        ),
        reported_apart=dict(
            visible_faults_vs_rest=dict(
                learned=dict(
                    visible_faults=_merge_bucket(l0['visible_faults'], l1['visible_faults']),
                    rest=_merge_bucket(l0['rest'], l1['rest']),
                    by_half={
                        '0': dict(visible_faults=l0['visible_faults'], rest=l0['rest']),
                        '1': dict(visible_faults=l1['visible_faults'], rest=l1['rest']),
                    },
                ),
                without_feedback={
                    nm: dict(
                        visible_faults=rivals_out[nm]['visible_faults'],
                        rest=rivals_out[nm]['rest'],
                    )
                    for nm in rivals_out
                },
            ),
            by_kind=dict(
                learned=_merge_by_kind(l0['by_kind'], l1['by_kind']),
                without_feedback={nm: rivals_out[nm]['by_kind'] for nm in rivals_out},
            ),
            without_column_swaps=dict(
                net=ns_net,
                repairs=ns_rep,
                harms=ns_hrm,
                fired=ns_fired,
                rules_count=len(noswap_rules_by_eval[0]) + len(noswap_rules_by_eval[1]),
                right_drafts_touched=ns0['right_drafts_touched'] + ns1['right_drafts_touched'],
                right_key_groups_touched=ns0['right_key_groups_touched'] + ns1['right_key_groups_touched'],
                edited_queries_run=ns0['edited_queries_run'] + ns1['edited_queries_run'],
                undo_verified=noswap_undo_ok,
                by_half={
                    str(h): dict(
                        eval_half=h,
                        learn_half=1 - h,
                        rules_count=len(noswap_rules_by_eval[h]),
                        net=noswap_scores_by_eval[h]['net'],
                        repairs=noswap_scores_by_eval[h]['repairs'],
                        harms=noswap_scores_by_eval[h]['harms'],
                        fired=noswap_scores_by_eval[h]['fired'],
                        right_drafts_touched=noswap_scores_by_eval[h]['right_drafts_touched'],
                        right_key_groups_touched=noswap_scores_by_eval[h]['right_key_groups_touched'],
                        edited_queries_run=noswap_scores_by_eval[h]['edited_queries_run'],
                    )
                    for h in (0, 1)
                },
                visible_faults=_merge_bucket(ns0['visible_faults'], ns1['visible_faults']),
                rest=_merge_bucket(ns0['rest'], ns1['rest']),
                by_kind=_merge_by_kind(ns0['by_kind'], ns1['by_kind']),
            ),
        ),
    )


def run_fit(
    key_path,
    db_dir,
    answers_path,
    records_path,
    marks_path,
    groups_path,
    *,
    workers=DEFAULT_WORKERS,
    shuffles=DEFAULT_SHUFFLES,
    min_net_bar=MIN_NET_BAR,
    min_lead_no_feedback_bar=MIN_LEAD_NO_FEEDBACK_BAR,
    verify_db_pins=True,
    lib_dir=None,
):
    key_map, db_root, ans_map, rec_map, marks, groups_obj = load_inputs(
        key_path,
        db_dir,
        answers_path,
        records_path,
        marks_path,
        groups_path,
        verify_db_pins=verify_db_pins,
        lib_dir=lib_dir,
    )
    kf_by_half, marks_by_half, outcomes_by_half, any_edit_by_half = build_outcome_table(
        key_map,
        db_root,
        ans_map,
        rec_map,
        marks,
        groups_obj,
        workers=workers,
        lib_dir=lib_dir,
    )
    return evaluate_from_table(
        kf_by_half,
        marks_by_half,
        outcomes_by_half,
        any_edit_by_half,
        shuffles=shuffles,
        min_net_bar=min_net_bar,
        min_lead_no_feedback_bar=min_lead_no_feedback_bar,
    )


def parse_args(argv=None):
    p = argparse.ArgumentParser(description='Fit draft-triggered SQL repair rules from FIT-SPEC.md.')
    p.add_argument('key', type=Path, help='KEY.jsonl ({id, db_id, gold})')
    p.add_argument('databases', type=Path, help='DATABASES directory')
    p.add_argument('answers', type=Path, help='ANSWERS.jsonl ({id, answer})')
    p.add_argument('records', type=Path, help='RECORDS.jsonl ({id, question})')
    p.add_argument('marks', type=Path, help='MARKS.json ({"written": {id: bool}})')
    p.add_argument('groups', type=Path, help='GROUPS.json ({id: [database, key_group]})')
    p.add_argument('--workers', type=int, default=DEFAULT_WORKERS, help='Worker processes (default: 3)')
    p.add_argument('--shuffles', type=int, default=DEFAULT_SHUFFLES, help='Stratified shuffles (default: 20)')
    p.add_argument('--lib-dir', type=Path, default=None, help='Optional directory holding ceiling.py and grade.py')
    p.add_argument('--skip-db-pins', action='store_true', help='Skip DATABASES.sha256 pin check (for made-up DB tests)')
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    lib_dir = str(args.lib_dir) if args.lib_dir is not None else os.environ.get('REPAIR_LIB_DIR')
    result = run_fit(
        args.key,
        args.databases,
        args.answers,
        args.records,
        args.marks,
        args.groups,
        workers=args.workers,
        shuffles=args.shuffles,
        verify_db_pins=not args.skip_db_pins,
        lib_dir=lib_dir,
    )
    print(json.dumps(result, allow_nan=False, indent=2, sort_keys=True))


if __name__ == '__main__':
    main()
