"""G3-SCREEN.md's step 0, on answers that exist. Prints counts, never an id, a message or an answer. It runs no model.
usage: g3_count.py AUTHOR SEED MADE LESSONS ONCE HASHES

AUTHOR holds desk.py, SEED is the file with the secret word, MADE is build.py's folder with key.json, and LESSONS lessons.py's with train.jsonl. ONCE is quick.py's folder step-1/once with short_shown and facts. HASHES is the published ANSWERS.sha256.
The program is three decision trees, one for each value of the answer, grown on checked answers alone. Nobody writes a rule for it.
Its lessons are the LoRA's 1,200, or 300 or 100 of them, with their true facts. The trees decide the test from Inkling's readings.
"""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import build
from read import facts, hashes, marked, need, sha

HERE = Path(__file__).resolve().parent
KEYS = ('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price')
NUMBERS, VALUES = dict(days=14, price=60), ('action', 'fee', 'sign')
LESSONS, LIBRARIES, ENOUGH = 300, 100, 20  # what the rule reads
ALL, HELD = 1200, 32  # lessons.py's COUNT and HELD
BESIDE = {100: 100, ALL: 1}  # lessons: libraries. Reported, and decides nothing


def hit(test, case):
    key, limit = test
    value = case[key]
    return value is None if limit is None else value is not None and (value <= limit if key in NUMBERS else value == limit)


def grow(cases, answers):
    """A plain tree: always the split that leaves the least mixture, until every leaf holds one answer. No setting is tuned."""
    count, size, best = Counter(answers), len(answers), None
    if len(count) == 1:
        return answers[0]
    mixed = lambda c, n: n - sum(x*x for x in c.values())/n
    for key in KEYS:
        seen = {c[key] for c in cases}
        known = sorted(seen - {None})
        limits = [(a + b)/2 for a, b in zip(known, known[1:])] if key in NUMBERS else known
        for limit in [None]*(None in seen) + limits:
            part = Counter(a for c, a in zip(cases, answers) if hit((key, limit), c))
            n = sum(part.values())
            if 0 < n < size:
                left = mixed(part, n) + mixed(count - part, size - n)
                if best is None or left < best[0] - 1e-9:
                    best = left, (key, limit)
    if best is None:
        return count.most_common(1)[0][0]
    test = best[1]
    sides = [[(c, a) for c, a in zip(cases, answers) if hit(test, c) == yes] for yes in (True, False)]
    return (test, *(grow([c for c, _ in s], [a for _, a in s]) for s in sides))


def decide(tree, case):
    while type(tree) is tuple:
        tree = tree[1] if hit(tree[0], case) else tree[2]
    return tree


def apart(a, b):
    """How far two cases are from each other: 1 for each fact that differs, less for close numbers."""
    return sum((a[k] is None) != (b[k] is None) or (k in NUMBERS and a[k] is not None and min(1, abs(a[k] - b[k])/NUMBERS[k])) or (k not in NUMBERS and a[k] != b[k]) for k in KEYS)


def clean(found):
    """Inkling's reading of a message if every value has a type that SCHEMA.md allows, or None."""
    if not found:
        return None
    good = lambda k, v: v is None or (type(v) in (int, float) if k in NUMBERS else type(v) is bool if k in ('receipt', 'member', 'used', 'box') else type(v) is str)
    return found if all(good(k, v) for k, v in found.items()) else None


def lessons(desk, seed, made, taught):
    """The LoRA's 1,200 lessons with their facts, by lessons.py's own draws, and only if they give the test and the lessons that were built. No case of the test or of the solved messages is among them, and none twice."""
    secret, seen = seed.read_text().strip(), set()
    rng = lambda name: random.Random(sha256(f'{secret}/{name}'.encode()).hexdigest())
    ask = lambda c: build.BARE + build.MARK + c['message'] + build.END
    build.cases(desk, rng('solved'), 'A', build.SOLVED, seen, spread=True)
    tested = build.cases(desk, rng('test'), 'B', sum(build.STEPS), seen)
    asked = [json.loads(x) for n in (1, 2, 3) for x in (made/f'step-{n}/requests.jsonl').read_text().splitlines()]
    need([ask(c) for c in tested] == [r['messages'][0]['content'] for r in asked], 'not the test that was built')
    found = build.cases(desk, rng('lessons'), 'A', ALL + HELD, seen)[HELD:]
    rows = [json.loads(x) for x in taught.read_text().splitlines()]
    need([(ask(c), build.line(c['right'])) for c in found] == [(r['ask'], r['answer']) for r in rows], 'not the lessons that were built')
    nine = lambda c: tuple(c['facts'][k] for k in KEYS)
    need(len({nine(c) for c in found}) == ALL and not {nine(c) for c in found} & {nine(c) for c in tested}, 'a case occurs twice')
    return [c['facts'] for c in found], [c['right'] for c in found]


def learned(taught, count, libraries, readings, key):
    """Right answers of 32, as means over the libraries: the program's, and the nearest lesson's if it is copied. A library is `count` different ones of the lessons taught."""
    program = nearest = 0
    for n in range(libraries):
        cases, answers = zip(*random.Random(f'g3/{count}/{n}').sample(list(zip(*taught)), count))
        trees = {v: grow(cases, [a[v] for a in answers]) for v in VALUES}
        for i, r in readings.items():
            if r:
                program += {v: decide(trees[v], r) for v in VALUES} == key[i]
                nearest += answers[min(range(count), key=lambda j: apart(cases[j], r))] == key[i]
    return dict(program=program/libraries, nearest_lesson_copied=nearest/libraries)


def main(author, seed, folder, given, once, published):
    sys.path.insert(0, str(author))
    import desk
    made, pinned, key = hashes(HERE/'MADE.sha256'), hashes(published), folder/'key.json'
    need(sha(key) == made['key.json'] and sha(author/'desk.py') == made['author/desk.py'], 'another key or judge')
    ids, whole, rows = [f'desk-{i:03}' for i in range(32)], json.loads(key.read_text()), {}
    key = {i: whole[i] for i in ids}
    for arm in ('short_shown', 'facts'):
        file = once/arm/'answers.jsonl'
        need(pinned[f'step-1/once/{arm}'] == sha(file), f'{arm}: not the answers whose hash was published')
        rows[arm] = {r['id']: r['answer'] for r in map(json.loads, file.read_text().splitlines())}
        need(set(rows[arm]) == set(ids), f'{arm}: other messages')
    for n in (1, 2, 3):
        need(sha(folder/f'step-{n}/requests.jsonl') == made[f'step-{n}/requests.jsonl'], 'other requests')
    need(sha(given/'train.jsonl') == made['lora-train/data/train.jsonl'], 'other lessons')
    taught = lessons(desk, seed, folder, given/'train.jsonl')
    readings = {i: clean(facts(rows['facts'][i])) for i in ids}
    table = {n: learned(taught, n, k, readings, key) for n, k in sorted({LESSONS: LIBRARIES, **BESIDE}.items())}
    out = dict(right_of_32={a: sum(marked(desk, a, r[i]) == key[i] for i in ids) for a, r in rows.items()}, readings_used=sum(bool(r) for r in readings.values()),
               learned_from={n: {k: round(v, 2) for k, v in t.items()} for n, t in table.items()},
               said='stop: we decline to spend an hour on this design here' if table[LESSONS]['program'] >= ENOUGH else 'go on to step 1')
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
