"""Does asking twice find far more wrong queries than ordinary confidence, on databases without a record?

usage: twice.py before FIRST PUBLISHED.json          the strongest rival's count, from G1's files alone. Run it before the second answers exist
       twice.py read FIRST SECOND PUBLISHED.json     the verdict, and what is reported beside it
FIRST is G1's development folder. SECOND holds second.py's answers.jsonl, records.jsonl and receipt.json, pairs.json from pairs.py and marks.json from
grade.py with one arm called `second`. PUBLISHED is G1's evidence/development.json: `words` has to come out as published, or nothing is read.
It needs G1's error_signals folder on the path and changes nothing in it.

`words` is G1's: the scores of the tokens, the Yes or No, counts, words of the question and the query. `twice` is the same fit with six more columns
from the second answer. Every score puts the first queries that fail or return nothing on top. The rule reads `verdict` alone.
"""
from hashlib import sha256
import json
from pathlib import Path
import sys

import numpy as np

from compare import auc, spread
from hours import AHEAD
import read_g1
import rule
import signals

SHARE = rule.SHARE
NEW = ('the same rows in the same order', 'the same rows in any order', 'the second query fails or returns nothing', 'its mean log-probability', 'its sum', 'its lowest')
# Which columns each fit gets: G1's 28, and of the six above. `words` and `fitted` are G1's rivals
FITS = {'twice': ((0, 1, 2, 3, 4, 5), True), 'words': ((), True), 'fitted': ((), False), "words and the second answer's scores, rows not compared": ((3, 4, 5), True)}
ALONE = 'agreement, then log-probability'
MINE = ('twice', "words and the second answer's scores, rows not compared", ALONE)  # what needs a second answer. All others are rivals


def again(folder, ids, dead, marked=True):
    """The second answers: their six columns, their records and their marks, in the order of `ids`."""
    lines = lambda f: [json.loads(x) for x in (folder/f).read_text().splitlines()]
    receipt = json.loads((folder/'receipt.json').read_text())
    if any(sha256((folder/f).read_bytes()).hexdigest() != receipt[f.split('.')[0]] for f in ('answers.jsonl', 'records.jsonl')):
        raise ValueError('not the files of the receipt')
    rows = lines('records.jsonl')
    if len(rows) != receipt['count'] or [(r['id'], r['answer']) for r in rows] != [(r['id'], r['answer']) for r in lines('answers.jsonl')]:
        raise ValueError('the marked answers are not the recorded ones')
    by, pairs = {r['id']: r for r in rows}, json.loads((folder/'pairs.json').read_text())
    marks = json.loads((folder/'marks.json').read_text())['second'] if marked else dict.fromkeys(ids, False)
    if len(by) != len(rows) or not set(ids) == set(by) == set(pairs) == set(marks):
        raise ValueError('the second answers are for other questions')
    fails, nothing, same, loose = np.array([pairs[i] for i in ids], bool).T
    right, gone = np.array([marks[i] for i in ids]), fails | nothing
    if (loose & (dead | gone)).any() or (same & ~loose).any() or (right & gone).any():
        raise ValueError('pairs, runs and marks contradict each other')
    x = np.column_stack([same, loose, gone, [signals.ordinary(by[i])[:3] for i in ids]]).astype(float)
    if not np.isfinite(x).all():
        raise ValueError('a score that is not finite')
    return x, [by[i] for i in ids], right


def score(old, new, by, wide):
    """Every score for `new` from the marked answers `old`, made as signals.score makes G1's. `wide` is how many columns were G1's."""
    known, history = by == 'query', np.zeros(len(old))
    for a, b in signals.parts(old, by, 10) if known else ():
        history[b] = signals.past(old.at(a), old.database[b])
    later = signals.past(old, new.database) if known else np.zeros(len(new))
    live = np.flatnonzero(~old.dead)
    old, history = old.at(live), history[live]
    text, out = signals.probe(signals.Words, old, new, by), {}
    for name, (extra, words) in FITS.items():
        if wide + len(NEW) > new.ordinary.shape[1] and extra:
            continue  # before the second answers exist
        use = [*range(wide), *(wide + k for k in extra)]
        x, z = (np.column_stack([r.ordinary[:, use], h, *([w] if words else [])]) for r, h, w in ((old, history, text[0]), (new, later, text[1])))
        out[name] = signals.fit(x, old.wrong, getattr(old, by)).predict_proba(z)[:, 1]
    out |= {k: sign*new.ordinary[:, at] for k, (at, sign) in signals.SIMPLE.items()}
    if new.ordinary.shape[1] > wide:
        out[ALONE] = 1e3*(1 - new.ordinary[:, wide]) - new.ordinary[:, 1]
    return {k: v + 1e6*new.dead for k, v in out.items()}


def cross(rows, by, wide, folds=10):
    """Every answer scored by fits that saw no answer on its database (by='database') or none to its key query (by='query')."""
    out = {}
    for a, b in signals.parts(rows, by, folds):
        for k, v in score(rows.at(a), rows.at(b), by, wide).items():
            out.setdefault(k, np.empty(len(rows)))[b] = v
    return out


def found(scores, ids, wrong, share=SHARE):
    return {k: int((rule.reviewed(v, ids, share) & wrong).sum()) for k, v in scores.items()}


def each(scores, ids, rows):
    """G1's second reading: a quarter reviewed on each database by itself."""
    ids, places = np.array(ids), [np.flatnonzero(rows.database == d) for d in np.unique(rows.database)]
    return {k: sum(int((rule.reviewed(v[at], ids[at]) & rows.wrong[at]).sum()) for at in places) for k, v in scores.items()}


def rivals(counts):
    return {k: v for k, v in counts.items() if k not in MINE}


def same_as_published(published, new, known=None):
    want = published['new_databases']['found']['words'], published['beside']['found']['words']['0.25']
    if new['words'] != want[0] or known and known['words'] != want[1]:
        raise ValueError(f"`words` finds {new['words']} and {known and known['words']}, and G1 published {want}. So this is not G1's rival")


def verdict(counts):
    """The rule, fixed before any second answer: one list of the most doubtful quarter of all answers, scored by fits without the answer's database."""
    rival = rule.strongest(rivals(counts), 'words')
    lead = counts['twice'] - counts[rival]
    return dict(rival_is=rival, twice_finds=counts['twice'], rival_finds=counts[rival], lead=lead, needed=AHEAD, opens=bool(lead >= AHEAD))


def before(first, published):
    ids, rows, _ = read_g1.load(first)
    scores = cross(rows, 'database', rows.ordinary.shape[1])
    by = each(scores, ids, rows)
    same_as_published(published, by)
    one = found(scores, ids, rows.wrong)
    rival = rule.strongest(one, 'words')
    return dict(rival_is=rival, rival_finds=one[rival], twice_has_to_find=one[rival] + AHEAD, reviewed=round(SHARE*len(ids)), one_list=one, a_quarter_of_each_database=by)


def read(first, second, published):
    ids, rows, records = read_g1.load(first)
    wide = rows.ordinary.shape[1]
    extra, others, right = again(second, ids, rows.dead)
    if (extra[:, 0].astype(bool) & (right == rows.wrong)).any():
        raise ValueError('two queries with the same rows have different marks')
    rows.ordinary = np.hstack([rows.ordinary, extra])
    scores, known = cross(rows, 'database', wide), cross(rows, 'query', wide)
    by, record = each(scores, ids, rows), found(known, ids, rows.wrong)
    same_as_published(published, by, record)
    one = found(scores, ids, rows.wrong)
    out = verdict(one)
    wrong, live, same, loose = rows.wrong, ~rows.dead, *extra[:, :2].astype(bool).T
    split = lambda agree: {name: dict(differ=int((side & live & ~agree).sum()), of=int((side & live).sum())) for name, side in (('wrong', wrong), ('right', ~wrong))}
    half = np.where(rule.reviewed(scores['words'], ids, .5), 1 + scores['twice'], 0) + 1e-3*scores['words']
    pick = {k: rule.reviewed(scores[k], ids) for k in ('twice', out['rival_is'])}
    ordinary = [r['ended'] for r in others]
    return dict(verdict=out, beside=dict(
        one_list={str(s): found(scores, ids, wrong, s) for s in (.1, SHARE, .5)}, auc_of_live={k: round(auc(v[live], wrong[live]), 4) for k, v in scores.items()},
        against_the_rival=rule.against(pick['twice'], pick[out['rival_is']], wrong, rows.database, rows.query), databases_drawn_again=spread(scores['twice'], scores[out['rival_is']], wrong, rows.database, SHARE),
        second_answers_for_the_more_doubtful_half_only=int((rule.reviewed(half, ids) & wrong).sum()),
        a_quarter_of_each_database=by, with_a_record={str(s): found(known, ids, wrong, s) for s in (.1, SHARE, .5)},
        agreement_alone=dict(same_order=split(same), any_order=split(loose), auc_of_live=round(auc(~same[live], wrong[live]), 4)),
        second_answers=dict(right=int(right.sum()), first_right=int((~wrong).sum()), fail_or_empty=int(extra[:, 2].sum()), not_ended=ordinary.count(False),
                            taken_when_the_first_fails=dict(first_fails=int(rows.dead.sum()), second_right=int((right & rows.dead).sum()), second_runs=int((rows.dead & (extra[:, 2] == 0)).sum())),
                            always_taken=dict(won=int((right & wrong).sum()), lost=int((~right & ~wrong).sum())))),
        cost={k: sum(r[k] for r in others) for k in ('steps', 'read_alone', 'asked')})


if __name__ == '__main__':
    what, *where, published = sys.argv[1:]
    print(json.dumps(dict(before=before, read=read)[what](*map(Path, where), json.loads(Path(published).read_text())), indent=1))
