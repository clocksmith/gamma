"""PLAN.md's rule for the 12 requests. usage: rule.py ANSWERS.jsonl MARKS.json, or rule.py --chance for the table of made-up draws

ANSWERS is change.py's. MARKS holds true or false for each id: does the commit's test pass with the reply's function? It prints counts only.
"""
import json
from pathlib import Path
import random
import sys

COUNT, WRONG, RIGHT, CUT = 12, 3, 3, 3  # requests, the fewest finished wrong and finished right ones to go on, and the most cut ones
DRAWS = 20000


def verdict(right, wrong, cut):
    """`cut` counts the wrong ones whose thought or answer hit a limit. `right` and `wrong` count finished ones only."""
    if cut > CUT:
        return 'no verdict: the limits cut too many'
    if wrong < WRONG:
        return 'stop: too few finished wrong'
    if right < RIGHT:
        return 'stop: too few finished right'
    return 'go on: the full screen is earned, on other items'


def main(answers, marks):
    rows, marks = [json.loads(x) for x in Path(answers).read_text().splitlines()], json.loads(Path(marks).read_text())
    if len(rows) != COUNT or len({r['id'] for r in rows}) != COUNT or {r['id'] for r in rows} != set(marks) or not all(type(x) is bool for x in marks.values()):
        raise SystemExit('answers and marks differ')
    whole = lambda r: r['ended'] and (r['think']['closed'] or not r['think']['started'])
    n = dict(right=sum(marks[r['id']] and whole(r) for r in rows), wrong=sum(not marks[r['id']] and whole(r) for r in rows), cut=sum(not marks[r['id']] and not whole(r) for r in rows))
    out = dict(n, right_after_a_cut=sum(marks[r['id']] and not whole(r) for r in rows), without_a_thought=sum(not r['think']['started'] for r in rows), said=verdict(**n))
    print(json.dumps(out, indent=1))
    return out


def chance():
    rng = random.Random(20261227)
    print('true share finished wrong, true share cut | go on | stop: too few wrong | stop: too few right | no verdict')
    for cut in (0, .1, .25):
        for wrong in (.05, .1, .2, .25, 1/3, .5, 2/3, .8, .9):
            if wrong + cut > 1:
                continue
            said = []
            for _ in range(DRAWS):
                x = [rng.random() for _ in range(COUNT)]
                w, c = sum(v < wrong for v in x), sum(wrong <= v < wrong + cut for v in x)
                said.append(verdict(COUNT - w - c, w, c))
            print(f'{wrong:.2f} {cut:.2f} |', ' | '.join(f'{sum(s.startswith(k) for s in said)/DRAWS:4.0%}' for k in ('go on', 'stop: too few finished wrong', 'stop: too few finished right', 'no verdict')))


if __name__ == '__main__':
    chance() if sys.argv[1:] == ['--chance'] else main(*sys.argv[1:])
