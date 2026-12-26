"""Freezes the blind orders without showing them. usage: CMU=cmudict.dict blind.py DATA OUT ORDERS.json...      DATA holds the training rows and the tested requests; OUT gets blind-32.jsonl, blind-64.jsonl and blind-128.jsonl, each with only the orders that its step adds"""
import json
import os
from pathlib import Path
import sys

import build


def main(data, out, *orders):
    lines = lambda name: [json.loads(x) for x in (data/name).read_text().splitlines()]
    known = {r['ask'] for name in ('train.jsonl', 'held.jsonl') for r in lines(name)} | {r['ask'] for r in lines('tested.jsonl') if r['arm'] == 'once'} | {s['question'] for r in lines('tested.jsonl') for s in r['shown']}
    spoken = {x.split()[0] for x in Path(os.environ['CMU']).read_text().splitlines() if x}
    asks = sorted((build.ask(o) for p in orders for o in json.loads(p.read_text())['orders']), key=lambda q: build.draw('blind', q))
    close = lambda a, b: build.word(a) == build.word(b) or len(build.about(a) & build.about(b)) >= 2
    lacks = [q for q in asks if q.split('Use the word "')[1].split('"')[0].lower() not in spoken]
    asks = [q for q in asks if q not in lacks]
    near = [q for q in asks if any(close(q, k) for k in known)]
    left = []
    for q in asks:
        if q not in near and not any(close(q, k) for k in left):
            left.append(q)
    scheme = lambda q: q.split('scheme is ')[1].split('.')[0]
    groups = {}
    for q in left:
        groups.setdefault(scheme(q), []).append(q)
    counts = {s: len(g) for s, g in sorted(groups.items())}
    print(len(asks) + len(lacks), 'orders;', len(lacks), 'left out because the dictionary lacks the word,', len(near), 'left out because they come near a known one,', len(asks) - len(near) - len(left), 'near each other; left', counts)
    if len(groups) != 8 or min(counts.values()) < 16:
        sys.exit('fewer than 16 orders for some scheme')
    out.mkdir(exist_ok=True)
    # every step holds the eight schemes equally often: 4, 4 and 8 orders each
    for step, first, last in ((32, 0, 4), (64, 4, 8), (128, 8, 16)):
        part = sorted((q for g in groups.values() for q in g[first:last]), key=lambda q: build.draw('blind', q))
        (out/f'blind-{step}.jsonl').write_text(''.join(json.dumps(dict(id=f'blind-{step}-{j:02d}', messages=[dict(role='user', content=q)])) + '\n' for j, q in enumerate(part, 1)))


if __name__ == '__main__':
    main(*map(Path, sys.argv[1:]))
