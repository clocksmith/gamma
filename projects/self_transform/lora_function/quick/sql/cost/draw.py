"""PLAN.md's questions: the next 128 of the same draw as round 1, in steps of 32, 32 and 64, with the prompts of each arm. It runs where Spider is, and the key stays there.

usage: draw.py OUT      from a folder that holds build.py, build2.py, hf/ and spider_raw/, and used.txt with the ids that any test has asked
The order is round 1's: SHA-256 of its salt and the row's id. A question is skipped if its query on the same database was drawn before.
"""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sys
import tempfile

import build
import build2

STEPS, SHOWN = (32, 32, 64), '\n\nQ: '


def nearest(row):
    """build2's prompt with three looked-up examples, cut to the closest one, which stands last."""
    system, user = row['messages']
    head, *shown = user['content'].split(SHOWN)
    assert len(shown) == 3
    return dict(row, messages=[system, dict(user, content=head + SHOWN + shown[-1])])


def main(out):
    out.mkdir()
    dev = build.lines(build.HF/'spider_dev.jsonl')
    raw = json.loads((build.RAW/'dev.json').read_text())
    assert len(dev) == len(raw) == 1034 and all(d['question'] == build.user(r['db_id'], r['question']) and d['answer'] == build.flat(r['query']) for d, r in zip(dev, raw))
    query = lambda d: (d['db_id'], build.flat(d['answer']).lower().rstrip(';'))
    used = set((build.HERE/'used.txt').read_text().split())
    assert len(used) >= 128 and used <= {d['id'] for d in dev}
    seen, new = {query(d) for d in dev if d['id'] in used}, []
    for d in sorted(dev, key=lambda d: build.place(d['id'])):
        if query(d) not in seen:
            seen.add(query(d))
            new.append(d)
    print(len(new), 'unused queries,', sum(STEPS), 'drawn')
    text = lambda rows: ''.join(json.dumps(r, ensure_ascii=False) + '\n' for r in rows)
    ask = lambda d: dict(id=d['id'], messages=[dict(role='system', content=build.SYSTEM), dict(role='user', content=d['question'])])
    for n, size in enumerate(STEPS, 1):
        rows, part = new[sum(STEPS[:n - 1]):sum(STEPS[:n])], out/f'step-{n}'
        part.mkdir()
        (part/'requests.jsonl').write_text(text(map(ask, rows)))
        with tempfile.TemporaryDirectory() as t:
            build2.IN = Path(t)
            shutil.copy(part/'requests.jsonl', t)
            (Path(t)/'hf').symlink_to(build.HF.resolve())
            made = build2.build()
        for name in ('told.jsonl', 'both.jsonl'):
            (part/name).write_text(made[name])
        (part/'one.jsonl').write_text(text(nearest(json.loads(x)) for x in made['both.jsonl'].splitlines()))
        arm = lambda file, examples: dict(requests=file, level='none', examples=examples, prefill=True, room=0)
        (part/'arms.json').write_text(json.dumps(dict(fast=arm('both.jsonl', False), one=arm('one.jsonl', False), fixed=arm('told.jsonl', True)), indent=1) + '\n')
        shutil.copy(build.HERE/'examples.jsonl', part)
        (part/'MADE.sha256').write_text(''.join(f'{sha256(f.read_bytes()).hexdigest()}  {f.name}\n' for f in sorted(part.iterdir())))
        (out/f'key-{n}.jsonl').write_text(text(dict(id=d['id'], db_id=d['db_id'], gold=d['answer']) for d in rows))
        print('step', n, len(rows), 'questions on', len({d['db_id'] for d in rows}), 'databases')


if __name__ == '__main__':
    main(Path(sys.argv[1]).resolve())
