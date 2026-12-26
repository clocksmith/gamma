"""PLAN.md's reading of the odd-one-out run. usage: read.py RUN      with RUN/direct/calls.jsonl and RUN/think/calls.jsonl

Written before any answer was looked at. The hashes of both files stand in ANSWERS.sha256, which has to be pushed first.
"""
from hashlib import sha256
import json
from math import sqrt
from pathlib import Path
import sys

HERE = Path(__file__).parent


def lines(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()]


def reading(sets):
    """`sets` holds, for C and D, each arm's marks. Returns the plan's reading. A leads where direct answering or the thought is right and the other isn't."""
    lead = {}
    for name, arms in sets.items():
        repairs = sum(t and not d for d, t in zip(arms['direct'], arms['think']))
        losses = sum(d and not t for d, t in zip(arms['direct'], arms['think']))
        lead[name] = (repairs - losses, sqrt(repairs + losses))
    quality = all(10 * (len(a['think']) - sum(a['think'])) >= len(a['think']) for a in sets.values())
    cost = lead['c'][0] >= 3 * lead['c'][1] > 0 and lead['d'][0] > 0
    return dict(quality_room=quality, cost_room=cost, neither=not (quality or cost)), {n: dict(net=x, error=round(e, 2)) for n, (x, e) in lead.items()}


if __name__ == '__main__':
    run, sets, told = Path(sys.argv[1]), {}, {}
    pinned = dict(reversed(x.split()) for x in (HERE/'ANSWERS.sha256').read_text().splitlines())
    calls = {}
    for arm in ('direct', 'think'):
        path = run/arm/'calls.jsonl'
        if pinned[f'{arm}/calls.jsonl'] != sha256(path.read_bytes()).hexdigest():
            raise ValueError('not the answers whose hashes were published')
        calls[arm] = {r['id']: r for r in lines(path)}
    for name in ('c', 'd'):
        rows, key = lines(HERE/'evidence'/name/'requests.jsonl'), json.loads((HERE/'evidence'/name/'key.json').read_text())
        sets[name] = {a: [r['options'][calls[a][r['id']]['choice']] == key[r['id']] for r in rows] for a in calls}
        told[name] = {a: dict(right=sum(sets[name][a]), of=len(rows), thoughts=sum(calls[a][r['id']]['think']['started'] for r in rows), cut=sum(calls[a][r['id']]['think']['started'] and not calls[a][r['id']]['think']['closed'] for r in rows),
                              steps=sum(calls[a][r['id']]['steps'] for r in rows)) for a in calls}
    verdict, lead = reading(sets)
    print(json.dumps(dict(verdict=verdict, think_over_direct=lead, sets=told), indent=1))
