"""G3-SCREEN.md's step 0, on answers that exist. Prints counts, never an id, a message or an answer. It runs no model.
usage: g3_count.py AUTHOR KEY.json ONCE HASHES

AUTHOR holds desk.py. ONCE is quick.py's folder step-1/once with short_shown and facts. HASHES is the published ANSWERS.sha256.
The program is three decision trees, one for each value of the answer, grown on checked answers alone. Nobody writes a rule for it.
"""
from collections import Counter
import json
from pathlib import Path
import random
import sys

from build import line
from read import facts, hashes, marked, need, sha

HERE = Path(__file__).resolve().parent
KEYS = ('days', 'channel', 'receipt', 'member', 'handoff', 'used', 'box', 'kind', 'price')
NUMBERS, VALUES = dict(days=14, price=60), ('action', 'fee', 'sign')
LESSONS, LIBRARIES, ENOUGH = 300, 100, 20  # what the rule reads
BESIDE = {100: 100, 1200: 10}  # lessons: libraries. Reported, and decides nothing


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


def learned(desk, count, libraries, readings, key):
    """Right answers of 32, as means over the libraries: the program's, and the nearest lesson's if it is copied."""
    program = nearest = 0
    met = {line(r) for r in readings.values() if r}
    for n in range(libraries):
        rng, cases = random.Random(f'g3/{count}/{n}'), []
        while len(cases) < count:
            case = desk.draw(rng)
            if line({k: case[k] for k in KEYS}) not in met:  # no lesson is a case of the test
                cases.append(case)
        answers = [desk.decide(c) for c in cases]
        trees = {v: grow(cases, [a[v] for a in answers]) for v in VALUES}
        for i, r in readings.items():
            if r:
                program += {v: decide(trees[v], r) for v in VALUES} == key[i]
                nearest += answers[min(range(count), key=lambda j: apart(cases[j], r))] == key[i]
    return dict(program=program/libraries, nearest_lesson_copied=nearest/libraries)


def main(author, key, once, published):
    sys.path.insert(0, str(author))
    import desk
    made, pinned = hashes(HERE/'MADE.sha256'), hashes(published)
    need(sha(key) == made['key.json'] and sha(author/'desk.py') == made['author/desk.py'], 'another key or judge')
    ids, whole, rows = [f'desk-{i:03}' for i in range(32)], json.loads(key.read_text()), {}
    key = {i: whole[i] for i in ids}
    for arm in ('short_shown', 'facts'):
        file = once/arm/'answers.jsonl'
        need(pinned[f'step-1/once/{arm}'] == sha(file), f'{arm}: not the answers whose hash was published')
        rows[arm] = {r['id']: r['answer'] for r in map(json.loads, file.read_text().splitlines())}
        need(set(rows[arm]) == set(ids), f'{arm}: other messages')
    readings = {i: clean(facts(rows['facts'][i])) for i in ids}
    table = {n: learned(desk, n, k, readings, key) for n, k in sorted({LESSONS: LIBRARIES, **BESIDE}.items())}
    out = dict(right_of_32={a: sum(marked(desk, a, r[i]) == key[i] for i in ids) for a, r in rows.items()}, readings_used=sum(bool(r) for r in readings.values()),
               learned_from={n: {k: round(v, 2) for k, v in t.items()} for n, t in table.items()},
               said='dead: a program learned from the same lessons already does too well' if table[LESSONS]['program'] >= ENOUGH else 'go on to step 1')
    print(json.dumps(out, indent=1))
    return out


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
