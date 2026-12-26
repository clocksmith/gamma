"""The LoRA's lessons for PLAN.md's step 3: messages in the A wordings with their right answers. usage: lessons.py AUTHOR SEED MADE OUT COUNT HELD

No case of the test or of the prompts' solved messages is used, and no lesson names a rule.
"""
import json
from hashlib import sha256
from pathlib import Path
import random
import sys

import build


def main(author, seed, made, out, count, held):
    sys.path.insert(0, str(author))
    import desk
    secret, seen = seed.read_text().strip(), set()
    rng = lambda name: random.Random(sha256(f'{secret}/{name}'.encode()).hexdigest())
    # the same draws as build.py's, so that their cases are left out
    build.cases(desk, rng('solved'), 'A', build.SOLVED, seen, spread=True)
    tested = build.cases(desk, rng('test'), 'B', sum(build.STEPS), seen)
    asked = [json.loads(x) for n in (1, 2, 3) for x in (made/f'step-{n}/requests.jsonl').read_text().splitlines()]
    if [build.BARE + build.MARK + c['message'] + build.END for c in tested] != [r['messages'][0]['content'] for r in asked]:
        raise SystemExit('not the test that was built')
    found = build.cases(desk, rng('lessons'), 'A', count + held, seen)
    rows = [dict(case=f'lesson-{i:04}', epoch=int(i >= held), ask=build.BARE + build.MARK + c['message'] + build.END, answer=build.line(c['right'])) for i, c in enumerate(found)]
    out.mkdir()
    for name, part in (('held.jsonl', rows[:held]), ('train.jsonl', rows[held:])):
        (out/name).write_text(''.join(json.dumps(r) + '\n' for r in part))
    print(len(rows) - held, 'lessons and', held, 'held back;', len({r['answer'] for r in rows}), 'different answers')


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:5]), *map(int, sys.argv[5:]))
