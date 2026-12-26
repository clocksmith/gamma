"""Turns the authors' poems into training rows. usage: build.py SET.json... -o FOLDER      writes train.jsonl, held.jsonl, requests.jsonl and examples.jsonl

TESTED.jsonl beside FOLDER's files is what `verse.mjs --make` prints: the tested requests, without marks.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HELD, FEW = 32, set('about when after every some a an the of for to who is at in on and that with from by it its his her their one two'.split())
draw = lambda *x: sha256('/'.join(map(str, x)).encode()).hexdigest()
about = lambda ask: {w.rstrip('s') for w in re.search(r'lines (.*?)\. The rhyme', ask)[1].lower().split()} - FEW
word = lambda ask: re.search(r'the word "(\w+)"', ask)[1].lower().rstrip('s')


def ask(p):
    return (f"Write a poem of {p['lines']} lines {p['about']}. The rhyme scheme is {p['scheme']}. Each line has {p['low']} to {p['high']} syllables. "
            f"Use the word \"{p['word']}\" in it. No two lines end in the same word. Reply with the poem only.")


def main(files, out):
    made = [json.loads(x) for x in (out/'tested.jsonl').read_text().splitlines()]
    tested = {r['id']: r['ask'] for r in made if r['arm'] == 'once'}
    shown = next(r['shown'] for r in made if r['arm'] == 'shown')
    assert len(tested) == 24 and len(shown) == 2
    away = [*tested.values(), *(s['question'] for s in shown)]
    kept, left = [], Counter()
    for n, f in enumerate(files, 1):
        for i, p in enumerate(json.loads(Path(f).read_text())['poems'], 1):
            q = ask(p)
            if any(word(q) == word(a) or len(about(q) & about(a)) >= 2 for a in away):
                left['near a tested one'] += 1
            elif any(p['word'] == k['word'] and len(about(q) & about(k['ask'])) >= 1 or about(q) == about(k['ask']) for k in kept):
                left['near an earlier one'] += 1
            else:
                kept.append(dict(case=f's{n}-{i:02d}', ask=q, answer='\n'.join(x.strip() for x in p['poem'].strip().split('\n')), scheme=p['scheme'], word=p['word']))
    kept.sort(key=lambda p: draw('verse-held', p['case']))
    row = lambda p, **more: json.dumps(dict(case=p['case'], ask=p['ask'], answer=p['answer'], **more)) + '\n'
    (out/'held.jsonl').write_text(''.join(row(p) for p in kept[:HELD]))
    (out/'train.jsonl').write_text(''.join(row(p, epoch=e) for e in (1, 2) for p in kept[HELD:]))
    (out/'requests.jsonl').write_text(''.join(json.dumps(dict(id=i, messages=[dict(role='user', content=a)])) + '\n' for i, a in tested.items()))
    (out/'examples.jsonl').write_text(''.join(json.dumps(s) + '\n' for s in shown))
    print(len(kept), 'poems kept, left out:', dict(left), '; held', HELD, '; schemes', dict(Counter(p['scheme'] for p in kept)))


if __name__ == '__main__':
    at = sys.argv.index('-o')
    main(sys.argv[1:at], Path(sys.argv[at + 1]))
