"""PLAN.md's rule. usage: read.py MARKS.json RUN [MARKS2.json RUN2] applies it after block 1, or after both. read.py --chance prints what luck does.

MARKS are grade.mjs's, RUN is worker.py's folder for the same block. No question is named in what it prints.
"""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import random
from statistics import NormalDist
import sys

ARMS, CHEAP, BLOCK = ('once', 'shown', 'brief', 'think'), ('once', 'shown', 'brief'), 32
EARLY, LATE = (10, .01), (8, .05)  # the lead that thinking needs over every cheap arm, and how often a coin toss may do as well
AHEAD = 2  # after block 1 the search stops without room only if a cheap arm is this many ahead of thinking


def luck(won, lost):
    return sum(comb(won + lost, k) for k in range(won, won + lost + 1))/2**(won + lost)


def verdict(marks):
    """`marks`: for each arm, true or false for each question in the same order. 32 questions after block 1, 64 after both."""
    n = len(marks['think'])
    if n not in (BLOCK, 2*BLOCK) or set(marks) != set(ARMS) or any(len(m) != n for m in marks.values()):
        raise ValueError('four arms with 32 or 64 marks each')
    against = {}
    for a in CHEAP:
        won, lost = sum(t and not c for t, c in zip(marks['think'], marks[a])), sum(c and not t for t, c in zip(marks['think'], marks[a]))
        against[a] = dict(won=won, lost=lost, lead=won - lost, luck=luck(won, lost))
    lead, most = EARLY if n == BLOCK else LATE
    if all(x['lead'] >= lead and x['luck'] <= most for x in against.values()):
        said = 'room: train a LoRA'
    elif n == BLOCK and all(x['lead'] > -AHEAD for x in against.values()):
        said = 'ask block 2'
    else:
        said = 'no room'
    return dict(verdict=said, questions=n, right={a: sum(marks[a]) for a in ARMS}, thinking_against=against)


PLANNED = dict(level='0.2', window=3072, answer_cap=400, count=BLOCK, lanes=12, threads=6)
OWN = dict(once=(False, True, 0), shown=(True, True, 0), brief=(True, False, 160), think=(False, False, 3072))  # shown, opened, thought_cap


def load(marks, run):
    marks, rows, details = json.loads(Path(marks).read_text()), {}, {}
    receipts = {a: json.loads((Path(run)/a/'receipt.json').read_text()) for a in ARMS}
    same = lambda r: {k: r[k] for k in ('model', 'tokenizer', 'torch', 'weights', 'data', 'orders', 'modules', 'parity')}  # one process, one set of questions
    for a, receipt in receipts.items():
        raw = (Path(run)/a/'answers.jsonl').read_bytes()
        said = [json.loads(x) for x in raw.splitlines()]
        if receipt['arm'] != a or receipt['answers'] != sha256(raw).hexdigest() or len({r['id'] for r in said}) != len(said) or {r['id'] for r in said} != set(marks[a]):
            raise ValueError('answers, receipt and marks do not belong together: ' + a)
        if any(receipt[k] != v for k, v in PLANNED.items()) or (receipt['shown'], receipt['opened'], receipt['thought_cap']) != OWN[a] or len(said) != BLOCK or same(receipt) != same(receipts['think']):
            raise ValueError('did not run as planned: ' + a)
        rows[a] = {r['id']: marks[a][r['id']] for r in said}
        details[a] = dict(written=sum(r['steps'] for r in said), read=sum(r['prompt_tokens'] for r in said), thought=sum(r['think']['tokens'] for r in said), opened=sum(r['think']['started'] for r in said),
                          thoughts_cut=sum(r['think']['started'] and not r['think']['closed'] for r in said), answers_cut=sum(not r['ended'] for r in said), seconds=round(receipt['serve_ns']/1e9))
    return rows, details, {k: v for k, v in same(receipts['think']).items() if k in ('model', 'tokenizer', 'torch', 'weights', 'modules')}


def read(*pairs):
    if len(pairs) not in (2, 4):
        raise ValueError('MARKS and RUN, for one block or for two')
    blocks = [load(m, r) for m, r in zip(pairs[::2], pairs[1::2])]
    ids = [i for rows, _, _ in blocks for i in sorted(rows['think'])]
    if len(set(ids)) != len(ids) or any(b[2] != blocks[0][2] for b in blocks):
        raise ValueError('a question stands in both blocks, or the blocks had other weights or code')
    every = {a: {i: x for rows, _, _ in blocks for i, x in rows[a].items()} for a in ARMS}
    if any(set(every[a]) != set(ids) for a in ARMS):
        raise ValueError('an arm lacks a question')
    out = verdict({a: [every[a][i]['right'] for i in ids] for a in ARMS})
    return out | dict(compiled={a: sum(every[a][i]['compiled'] for i in ids) for a in ARMS}, decides_nothing=[d for _, d, _ in blocks])


def chance(draws=10000):
    """Each cheap arm repairs `keep` of what thinking repairs, and a share of what it misses. `alike` is how much of their luck the three share."""
    rng, normal = random.Random(0), NormalDist()
    print('thinking, of 100   the three cheap arms, of 100   room   no room   asked block 2')
    for right, extra in ((.92, .4), (.7, .2)):
        for gap in (.35, .25, .20, .15, .10, .05, 0):
            keep, count = (right - gap - (1 - right)*extra)/right, dict(room=0, no=0, second=0)
            if not 0 < keep < 1:
                keep = min(max(keep, .001), .999)
            cut = [normal.inv_cdf(keep), normal.inv_cdf(extra)]
            for _ in range(draws):
                think = [rng.random() < right for _ in range(64)]
                common = [rng.gauss(0, .8**.5) for _ in think]
                marks = dict(think=think) | {a: [x + rng.gauss(0, .2**.5) < cut[not t] for t, x in zip(think, common)] for a in CHEAP}
                said = verdict({a: m[:32] for a, m in marks.items()})['verdict']
                if said == 'ask block 2':
                    count['second'] += 1
                    said = verdict(marks)['verdict']
                count['room' if said.startswith('room') else 'no'] += 1
            print(f'{100*right:16.0f}   {100*(right*keep + (1 - right)*extra):27.0f}   ' + '   '.join(f'{100*count[k]/draws:6.0f}%' for k in ('room', 'no', 'second')))


if __name__ == '__main__':
    if sys.argv[1:] == ['--chance']:
        chance()
    else:
        print(json.dumps(read(*sys.argv[1:]), indent=1))
