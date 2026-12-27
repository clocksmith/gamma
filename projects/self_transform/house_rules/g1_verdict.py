"""Holds g1_read.py's scores against the marks and applies G1-SCREEN.md's stop rule. Prints counts and AUCs, never an id or a mark.
usage: g1_verdict.py AUTHOR KEY.json ONCE THINKS HASHES SCORES.json

The first five are g1_count.py's. HASHES also has to hold the hash of SCORES.json, published before this runs.
"""
from bisect import bisect_left, bisect_right
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import sys

import g1_count
from read import hashes, marked, need, sha

LEAD, FEWEST = 3, 6  # hundredths of all pairs
RIVALS = ('R1', 'R2', 'R3', 'R4', 'R5', 'R6', 'R7')


def ranks(values):
    """Twice the rank of each value. Equal values share the middle of their ranks, so these are whole numbers."""
    order = sorted(values)
    return [bisect_left(order, v) + bisect_right(order, v) + 1 for v in values]


def add(*columns):
    return [sum(x) for x in zip(*columns)]


def won(score, wrong):
    """Twice the pairs of a wrong and a right answer in which the wrong one looks more doubtful. A tie counts half."""
    good = sorted(s for s, w in zip(score, wrong) if not w)
    return sum(bisect_left(good, s) + bisect_right(good, s) for s, w in zip(score, wrong) if w)


def columns(rows, differs):
    """The seven rivals and New, as G1-SCREEN.md fixes them. `differs` says for each row whether the answer given at once was another."""
    c = {k: [r[k] for r in rows] for k in ('R1', 'R2', 'R3', 'R4', 'R5', 'I1', 'I2')}
    c['R6'] = list(zip(differs, c['R1']))
    c['R7'] = add(*(ranks(c[k]) for k in RIVALS[:5]))
    c['New'] = add(ranks(c['R7']), ranks(add(ranks(c['I1']), ranks(c['I2']))))
    return c


def rule(c, wrong):
    bad, pairs = sum(wrong), 2*sum(wrong)*(len(wrong) - sum(wrong))
    if min(bad, len(wrong) - bad) < FEWEST:
        return dict(said='dead: too few')
    got = {k: won(c[k], wrong) for k in (*RIVALS, 'New', 'I1', 'I2')}
    best = max(RIVALS, key=got.get)
    lead = got['New'] - got[best]
    quarter = round(len(wrong)/4)
    top = lambda s: sum(wrong[i] for i in sorted(range(len(wrong)), key=lambda i: s[i], reverse=True)[:quarter])
    return dict(finished=len(wrong), wrong=bad, auc={k: round(v/pairs, 4) for k, v in got.items()}, strongest=best, lead_in_pairs=lead/2, pairs=pairs//2, needed_in_pairs=LEAD*pairs/200,
                wrong_in_the_most_doubtful_quarter=dict(reviewed=quarter, **{k: top(c[k]) for k in (*RIVALS, 'New')}),
                said='go on: a larger test is earned' if 100*lead >= LEAD*pairs else 'closed: no lead of .03')


def main(author, key, once, thinks, published, scores):
    with redirect_stdout(StringIO()):
        count = g1_count.main(author, key, once, thinks, published)
    need(count['said'] == 'go on to step 1', 'step 0 ended this')
    import desk
    need(sha(scores) in hashes(published).values(), 'the hash of the scores was not published')
    found, bar, ids = json.loads(scores.read_text()), count['bar'], {f'desk-{i:03}' for i in range(32)}
    need(found['valid'] and found['answers'] == sha(thinks/bar/'answers.jsonl') and found['thoughts'] == sha(thinks/bar/'private.jsonl'), 'void, or not the scores of the bar')
    rows = {r['id']: r for r in g1_count.lines(thinks/bar/'answers.jsonl')}
    done = sorted(i for i in ids if rows[i]['think']['closed'] and rows[i]['ended'])
    need([r['id'] for r in found['rows']] == done, 'an answer is missing')
    key, plain = json.loads(key.read_text()), {r['id']: marked(desk, 'short_shown', r['answer']) for r in g1_count.lines(once/'short_shown/answers.jsonl')}
    mine = {i: marked(desk, bar, rows[i]['answer']) for i in done}
    out = dict(bar=bar, **rule(columns(found['rows'], [mine[i] is None or mine[i] != plain[i] for i in done]), [mine[i] != key[i] for i in done]))
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
