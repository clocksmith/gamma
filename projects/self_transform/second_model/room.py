"""How much more could a perfect choice between two saved answers get right than the best simple way? It runs no model: it reads marks that are published here.

usage: python3 -B second_model/room.py, in projects/self_transform. The simple way is the best of three: always the first answer, always the second,
or the second wherever the first is most in doubt. How many that is gets picked in hindsight, which makes the simple way look a little better.
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
load = lambda p: json.loads((ROOT/p).read_text())
lines = lambda p: [json.loads(x) for x in (ROOT/p).read_text().splitlines()]


def room(name, first, second, doubt, other=0):
    n, a, b, perfect = len(first), sum(first), sum(second), sum(x or y for x, y in zip(first, second))
    simple = run = a
    for i in sorted(range(n), key=lambda i: -doubt[i]):
        run += second[i] - first[i]
        simple = max(simple, run)
    simple = max(simple, other)
    print(f'{name:60} {n:5} {a:5} {b:5} {perfect:8} {simple:7} {perfect - simple:5} {100*(perfect - simple)/n:6.1f}%')


def margin(scores):
    one, two = sorted(scores, reverse=True)[:2]
    return two - one


print(f"{'':60} {'of':>5} {'1st':>5} {'2nd':>5} {'perfect':>8} {'simple':>7} {'room':>5}")
key, rows = load('readouts/evidence/judge/labels.json'), load('readouts/evidence/decisions.json')
truth = [int(key[r['id']] == 'Yes') for r in rows]
room('yes or no: Inkling at once, Qwen 35B at once', *([r[k] == t for r, t in zip(rows, truth)] for k in ('local', 'peer')), [-abs(r['gap']) for r in rows])
key, rows = load('coda_skip/evidence/judge/labels.json'), lines('coda_skip/evidence/decisions.jsonl')  # - marks the opposite question
truth = [int((key[r['id'][:-1]] == 'Yes') == (r['id'][-1] == '+')) for r in rows]
room('yes or no, second set: the same two', *([r[k] == t for r, t in zip(rows, truth)] for k in ('local', 'peer')), [-abs(r['gap']) for r in rows], 370)  # 370: its local rewrite

run = 'helper_screen/evidence/run/'
key = load('helper_screen/evidence/a/key.json') | load('helper_screen/evidence/b/key.json')
options = {r['id']: r['options'] for r in lines('helper_screen/evidence/all.jsonl')}
right = lambda rows, pick: [options[i][pick(rows[i])] == key[i] for i in sorted(key)]
calls = lambda arm: {r['id']: r for r in lines(f'{run}{arm}/calls.jsonl')}
once, thought = {r['id']: r for r in lines(run + 'inkling/local.jsonl')}, calls('inkling-t0')
for arm, name in dict(q36='Qwen 35B at once', q38='Qwen 27B at once', q36t='Qwen 35B after a thought', q38t='Qwen 27B after a thought').items():
    helper = right(calls(arm), lambda r: r['choice'])
    room(f'counting: Inkling at once, {name}', right(once, lambda r: r['choice'][2]), helper, [margin(once[i]['scores'][2]) for i in sorted(key)])
    room(f'counting: Inkling after a thought, {name}', right(thought, lambda r: r['choice']), helper, [margin(thought[i]['scores']) for i in sorted(key)])
