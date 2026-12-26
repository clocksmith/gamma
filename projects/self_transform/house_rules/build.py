"""PLAN.md's requests. usage: build.py AUTHOR SEED OUT      AUTHOR holds the author's desk.py, RULES.md and SHORT.md. SEED is a file with a secret word

128 test messages in the B wordings, in steps of 32, 32 and 64, and 12 solved ones in the A wordings for the prompts. No case occurs twice, and no answer enters a request.
OUT/step-N gets the files that quick.py reads, and OUT/key.json the right answers, which stay away from the computer that runs the model.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

STEPS, SOLVED = (32, 32, 64), 12
MARK, END = '\n\nMessage: ', '\n\nAnswer with the JSON object only.'
BARE = 'You are the clerk at the returns desk of Bramble & Bit. Answer the message by the rules of the shop.'
line = lambda x: json.dumps(x, separators=(',', ':'))


def cases(desk, rng, bank, count, seen, spread=False):
    """`spread` takes a case only if its right answer is new, so that the solved ones show as many different answers as possible."""
    found, answers = [], set()
    while len(found) < count:
        facts = desk.draw(rng)
        right, name = desk.decide(facts), line(facts)
        if name in seen or spread and line(right) in answers:
            continue
        seen.add(name)
        answers.add(line(right))
        found.append(dict(message=desk.write(facts, rng, bank), right=right))
    return found


def main(author, seed, out):
    sys.path.insert(0, str(author))
    import desk
    secret, seen = seed.read_text().strip(), set()
    draw = lambda name, *a, **k: cases(desk, random.Random(sha256(f'{secret}/{name}'.encode()).hexdigest()), *a, seen, **k)
    solved, tested = draw('solved', 'A', SOLVED, spread=True), draw('test', 'B', sum(STEPS))
    rules, short = (f'{BARE}\n\n{(author/name).read_text().strip()}' for name in ('RULES.md', 'SHORT.md'))
    shown = '\n\nSolved messages:' + ''.join(f"\n\nReceived: {c['message']}\nAnswer: {line(c['right'])}" for c in solved)
    openings = dict(requests=BARE, rules=rules, short=short, rules_shown=rules + shown, short_shown=short + shown)
    at_once = {a: dict(requests=a + '.jsonl', level='none', examples=False, prefill=True, room=0) for a in openings if a != 'requests'}
    out.mkdir()
    n = 0
    for step, size in enumerate(STEPS, 1):
        part = out/f'step-{step}'
        part.mkdir()
        for name, opening in openings.items():
            (part/f'{name}.jsonl').write_text(''.join(json.dumps(dict(id=f'desk-{i:03}', messages=[dict(role='user', content=opening + MARK + tested[i]['message'] + END)])) + '\n' for i in range(n, n + size)))
        (part/'examples.jsonl').write_text(json.dumps(dict(question='What is 2 + 2?', thought=None, answer='4')) + '\n')  # quick.py wants the file. No arm is shown it
        (part/'arms.json').write_text(json.dumps(at_once, indent=1) + '\n')
        n += size
    (out/'key.json').write_text(json.dumps({f'desk-{i:03}': c['right'] for i, c in enumerate(tested)}, indent=0) + '\n')
    print(len(tested), 'messages,', len({line(c['right']) for c in tested}), 'different right answers')


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
