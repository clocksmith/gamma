"""PLAN.md's rule. usage: rule.py MARKS.json CHECKS RUN   or   rule.py --chance

MARKS are ../programs/run.mjs's for fresh1, fresh2, told1 and told2. CHECKS is the folder with check.mjs's first.jsonl, fresh1.jsonl, fresh2.jsonl, told1.jsonl and
told2.jsonl. RUN holds the arms' folders. What each way hands in is picked by the one small test alone. No question is named in what it prints.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

LEAST, SHARE, LEAD, START = 4, 4, 3, 8  # mended at least 4 and at least a quarter, ahead by at least 3, and at least 8 failed answers to begin with
ARMS = ('fresh1', 'fresh2', 'told1', 'told2')
PLANNED = dict(level='0.2', window=8192, answer_cap=1000, shown=True, opened=False, thought_cap=3000, lanes=8, threads=6)


def verdict(n, told, branches):
    """`told` and `branches`: how many of the n failed answers each way mended."""
    if n < START:
        return 'not run: too few failed answers'
    enough = max(LEAST, -(-n//SHARE))
    if max(told, branches) < enough:
        return 'neither: a second attempt mends too few'
    if branches >= told + LEAD and branches >= enough:
        return 'branches: test 2 and 4 of them on new tasks'
    if told >= branches + LEAD and told >= enough:
        return 'the message: branches are not worth their cost here'
    return 'no difference that shows: the message stays, because it needs no second lane'


def handed(passes, first, second):
    """The attempt that a way hands in: the first that passes the one test, or else the second."""
    return first if passes[first] else second


def rows(path):
    out = [json.loads(x) for x in Path(path).read_text().splitlines()]
    if len({r['id'] for r in out}) != len(out):
        raise ValueError('a question stands twice in ' + str(path))
    return {r['id']: r for r in out}


def read(marks, checks, run):
    marks, checks, run = json.loads(Path(marks).read_text()), Path(checks), Path(run)
    failed = {i for i, r in rows(checks/'first.jsonl').items() if not r['passes']}
    seen, said, receipts = {}, {}, {}
    for a in ARMS:
        asked = failed if a != 'told2' else {i for i in failed if not seen['told1'][i]['passes']}
        if not asked:  # every told1 passed the one test, so told2 had nothing to do
            seen[a], said[a], marks[a] = {}, {}, {}
            continue
        seen[a], said[a] = rows(checks/f'{a}.jsonl'), rows(run/a/'answers.jsonl')
        r = receipts[a] = json.loads((run/a/'receipt.json').read_text())
        same = lambda *keys: all(r[k] == receipts['fresh1'][k] for k in keys)
        if r['arm'] != a or r['answers'] != sha256((run/a/'answers.jsonl').read_bytes()).hexdigest() or any(r[k] != v for k, v in PLANNED.items()) or not set(said[a]) == set(seen[a]) == set(marks[a]) == asked:
            raise ValueError('answers, receipt, checks and marks do not belong together: ' + a)
        if not same('model', 'tokenizer', 'torch', 'weights', 'modules') or a != 'told2' and not same('data', 'orders'):
            raise ValueError('another model, other code or other questions: ' + a)
    ways = dict(branches=('fresh1', 'fresh2'), told=('told1', 'told2'))
    result = {w: {i: marks[handed({x: i in seen[x] and seen[x][i]['passes'] for x in pair}, *pair)][i]['right'] for i in failed} for w, pair in ways.items()}
    mended = {w: sum(x.values()) for w, x in result.items()}
    total = lambda f: {a: sum(map(f, said[a].values())) for a in ARMS}
    return dict(verdict=verdict(len(failed), mended['told'], mended['branches']), failed=len(failed), mended=mended,
                only_branches=sum(result['branches'][i] and not result['told'][i] for i in failed), only_told=sum(result['told'][i] and not result['branches'][i] for i in failed),
                decides_nothing=dict(
                    asked={a: len(said[a]) for a in ARMS}, right={a: sum(m['right'] for m in marks[a].values()) for a in ARMS}, compiled={a: sum(m['compiled'] for m in marks[a].values()) for a in ARMS},
                    passed_but_wrong={a: sum(seen[a][i]['passes'] and not marks[a][i]['right'] for i in said[a]) for a in ARMS}, written=total(lambda r: r['steps']), read=total(lambda r: r['prompt_tokens']),
                    thoughts_cut=total(lambda r: r['think']['started'] and not r['think']['closed']), answers_cut=total(lambda r: not r['ended'])))


def chance(draws=20000):
    """How often one attempt mends a failed answer is the first two columns. Questions differ: some are nearly always mended and some nearly never, and what is easy
    for one way is easy for the other. Two attempts at one question are independent once its ease is given."""
    rng, spread = random.Random(0), 2
    print('failed   told   fresh   says branches   says message   no difference   neither   mended by told, by branches')
    for n in (10, 14, 20):
        for told, fresh in ((.1, .1), (.2, .2), (.3, .3), (.5, .5), (.2, .4), (.2, .5), (.5, .2)):
            count, mended = dict(branches=0, message=0, no=0, neither=0), [0, 0]
            for _ in range(draws):
                a = b = 0
                for _ in range(n):
                    lift = rng.betavariate(spread*.5, spread*.5)  # the question's ease, from 0 to 1, a half on average
                    ease = lambda p: min(1, 2*p*lift) if p <= .5 else 1 - 2*(1 - p)*(1 - lift)
                    a += rng.random() < 1 - (1 - ease(told))**2
                    b += rng.random() < 1 - (1 - ease(fresh))**2
                said, mended = verdict(n, a, b), [mended[0] + a, mended[1] + b]
                count['message' if said.startswith('the message') else next(k for k in ('branches', 'neither', 'no') if said.startswith(k))] += 1
            print(f'{n:6}   {told:4.0%}   {fresh:5.0%}   ' + '   '.join(f'{count[k]/draws:12.0%}' for k in ('branches', 'message', 'no', 'neither')) + '   ' + ', '.join(f'{x/draws/n:.0%}' for x in mended))


if __name__ == '__main__':
    if sys.argv[1:] == ['--chance']:
        chance()
    else:
        print(json.dumps(read(*sys.argv[1:]), indent=1))
