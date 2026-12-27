"""Step 1's 32 test cases again, worded as the LoRA's lessons were. usage: reworded.py AUTHOR SEED MADE LESSONS OUT

Added after the LoRA's first 32 answers were read, so it decides nothing: PLAN.md's rules stand as they were.
The test's messages use the B wordings and the lessons the A wordings. This writes each of the 32 cases once more in the A wordings, with the same facts, id and right answer.
MADE is build.py's folder and LESSONS lessons.py's. OUT gets the files that quick.py reads, with step 1's openings. paired.py marks the round.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import build

lines = lambda path: [json.loads(x) for x in path.read_text().splitlines()]


def main(author, seed, made, lessons, out):
    sys.path.insert(0, str(author))
    import desk
    secret, seen = seed.read_text().strip(), set()
    rng = lambda name: random.Random(sha256(f'{secret}/{name}'.encode()).hexdigest())
    ask = lambda message: build.BARE + build.MARK + message + build.END
    # the same draws as build.py's
    build.cases(desk, rng('solved'), 'A', build.SOLVED, seen, spread=True)
    tested = build.cases(desk, rng('test'), 'B', sum(build.STEPS), seen)[:build.STEPS[0]]
    key, old = json.loads((made/'key.json').read_text()), lines(made/'step-1/requests.jsonl')
    if [ask(c['message']) for c in tested] != [r['messages'][0]['content'] for r in old] or any(key[r['id']] != c['right'] for r, c in zip(old, tested)):
        raise SystemExit('not the test that was built')
    again = rng('reworded')
    new = [desk.write(c['facts'], again, 'A') for c in tested]
    taught = {r['ask'] for name in ('held.jsonl', 'train.jsonl') for r in lines(lessons/name)}
    if len(set(new)) != len(new) or {ask(m) for m in new} & taught or set(new) & {c['message'] for c in tested}:
        raise SystemExit('a reworded message is a lesson or a test message')
    out.mkdir()
    for path in sorted((made/'step-1').iterdir()):
        if path.suffix != '.jsonl' or path.name == 'examples.jsonl':
            (out/path.name).write_bytes(path.read_bytes())
            continue
        rows = lines(path)
        ends = [build.MARK + c['message'] + build.END for c in tested]
        openings = {r['messages'][0]['content'].removesuffix(e) for r, e in zip(rows, ends)}
        if len(openings) != 1 or not all(r['messages'][0]['content'].endswith(e) for r, e in zip(rows, ends)):
            raise SystemExit(f'{path.name}: not one opening before the message')
        (out/path.name).write_text(''.join(json.dumps(dict(id=r['id'], messages=[dict(role='user', content=min(openings) + build.MARK + m + build.END)])) + '\n' for r, m in zip(rows, new)))
    print(len(new), 'messages reworded;', len({build.line(c['right']) for c in tested}), 'different right answers')


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
