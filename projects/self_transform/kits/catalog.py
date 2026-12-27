"""Draws the made-up catalog, the test and the solved cases of STEP0.md. usage: catalog.py SEED OUT   (SEED is any text and has no default)

OUT gets catalog.json, what the seller knows; examples.jsonl, solved cases in wording A for every answer the catalog holds; requests.jsonl, 16 pairs in
wording B; and key.json, their right kits. It prints counts and hashes, and no request.
A machine has a name, the name it was sold under earlier, and a plate code. Its serial number says which revision it is. Every revision has a kit for each job.
An exception gives another kit for one job where an option is fitted, whatever the revision. A withdrawn kit has a successor.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

import words

MACHINES, PAIRS, EACH = 200, 16, 2  # how often examples.jsonl solves each case
KINDS = 'serial', 'option', 'machine', 'job'  # the one fact that differs in a pair


def distance(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        last, row[0] = row[0], i
        for j, y in enumerate(b, 1):
            last, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, last + (x != y))
    return row[-1]


def names(rng, count):
    """Words that lie three letters or more apart, so that a slip of two neighbouring letters still leaves one nearest."""
    found = []
    while len(found) < count:
        word = rng.choice('B C D F G K L M N P R S T V Br Dr Gl Kr Pl St Tr'.split()) + rng.choice('aeiou') + rng.choice('b d f g l m n r s t v nd rk lm st'.split())
        word += rng.choice('aeiou') + rng.choice('l n r s x m nt rd'.split())
        if all(distance(word.lower(), x.lower()) > 2 for x in found):
            found.append(word)
    return found


def draw(rng):
    """The catalog."""
    families, used = names(rng, 110), set()

    def number(low, high):
        while (n := rng.randint(low, high)) in used:
            pass
        used.add(n)
        return n
    kit = lambda: str(number(10**8, 10**9 - 1))
    machines, family = [], 0
    while len(machines) < MACHINES:  # a family has four models whose names differ by a digit or a letter
        base = rng.randint(2, 9)
        for tail in rng.sample([f'{base}', f'{base}0', f'{base}00', f'{base}s', f'{base}x', f'{base}5'], 4):
            machines.append(dict(name=f'{families[family]} {tail}'))
        family += 1
    old = [f'{f} {n}' for f in families[family:] for n in rng.sample(range(11, 99), 4)]
    rng.shuffle(old)
    for m, before in zip(machines, old, strict=False):
        first = rng.randint(100, 300)*100
        m |= dict(sold_as=before, plate=rng.choice('BCDFGHJKLMNPQRSTVWXZ') + rng.choice('BCDFGHJKLMNPQRSTVWXZ') + str(number(100, 999)))
        starts = [first] + sorted(rng.sample(range(first + 3000, 99000, 100), rng.randint(1, 3)))
        kits = {j: kit() for j in words.JOBS}
        m['revisions'] = [dict(first_serial=starts[0], kits=dict(kits))]
        for s in starts[1:]:
            for j in rng.sample(words.JOBS, rng.randint(2, 4)):  # a revision changes some kits and keeps the others
                kits[j] = kit()
            m['revisions'].append(dict(first_serial=s, kits=dict(kits)))
        m['exceptions'] = [dict(job=j, option=rng.choice(words.OPTIONS), kit=kit()) for j in rng.sample(words.JOBS, rng.randint(0, 2))]
    every = sorted({k for m in machines for k in kits_of(m)})
    withdrawn = {k: kit() for k in rng.sample(every, len(every)//20)}
    rng.shuffle(machines)
    return dict(machines=machines, withdrawn=withdrawn)


def kits_of(m):
    return [k for r in m['revisions'] for k in r['kits'].values()] + [e['kit'] for e in m['exceptions']]


def right(catalog, case):
    """The kit for a case: machine, serial number, job, and which options are fitted."""
    m = next(m for m in catalog['machines'] if m['name'] == case['machine'])
    k = [r for r in m['revisions'] if r['first_serial'] <= case['serial']][-1]['kits'][case['job']]
    for e in m['exceptions']:
        if e['job'] == case['job'] and case['fitted'].get(e['option']):
            k = e['kit']
    return catalog['withdrawn'].get(k, k)


def serial(rng, m, r):
    last = m['revisions'][r + 1]['first_serial'] - 1 if r + 1 < len(m['revisions']) else 99999
    return rng.randint(m['revisions'][r]['first_serial'], last)


def slip(rng, text):
    """How a customer writes a name: as it is, in small letters, without the space, or with two neighbouring letters swapped."""
    how = rng.randrange(6)
    if how == 1:
        return text.lower()
    if how == 2:
        return text.replace(' ', '')
    if how == 3 and ' ' in text:
        k = rng.randint(1, text.index(' ') - 2)
        return text[:k] + text[k + 1] + text[k] + text[k + 2:]
    return text


def write(catalog, case, style, seed):
    """The message for a case. The same seed makes the same choices, so two cases that differ in one fact differ in the text only there."""
    rng = random.Random(seed)
    m = next(m for m in catalog['machines'] if m['name'] == case['machine'])
    way, how = rng.choice(('name', 'name', 'sold_as', 'plate')), rng.getrandbits(64)
    other = rng.choice([x for x in catalog['machines'] if x['name'].split()[0] != m['name'].split()[0]])
    frame, pick, tell, year, number, some = rng.choice(style['frame']), rng.random(), rng.random(), rng.randint(2009, 2025), rng.randint(1000, 9999), rng.random()
    option = ''.join(style[o][0 if on else 1][int(tell*2)] + ' ' for o, on in case['fitted'].items())
    aside = rng.choice(style['aside']).format(year=year, number=number, other=other['name']) + ' ' if some < .6 else ''
    text = frame.format(machine=slip(random.Random(how), m[case.get('way', way)]), serial=case['serial'], trouble=style[case['job']][int(pick*4)], option=option, aside=aside)
    return ' '.join(text.split())


def case_of(rng, m, r, job, on=None):
    """A full case. An option that matters is always told, and sometimes one that doesn't."""
    tied = [e['option'] for e in m['exceptions'] if e['job'] == job]
    fitted = {tied[0]: rng.random() < .5 if on is None else on} if tied else {rng.choice(words.OPTIONS): rng.random() < .5} if rng.random() < .3 else {}
    return dict(machine=m['name'], serial=serial(rng, m, r), job=job, fitted=fitted)


def pair(rng, catalog, kind):
    """Two cases that differ in one fact and need different kits."""
    while True:
        m = rng.choice(catalog['machines'])
        r, job = rng.randrange(len(m['revisions'])), rng.choice(words.JOBS)
        tied = [e['job'] for e in m['exceptions']]
        if kind == 'option':
            if not tied:
                continue
            job = rng.choice(tied)
        one = case_of(rng, m, r, job, False if kind != 'option' else True)
        two = dict(one)
        if kind == 'option':
            two['fitted'] = {o: False for o in one['fitted']}
        elif kind == 'serial':
            two['serial'] = serial(rng, m, rng.choice([x for x in range(len(m['revisions'])) if x != r]))
        elif kind == 'job':
            two['job'] = rng.choice([j for j in words.JOBS if j != job])
        else:
            kin = [x for x in catalog['machines'] if x is not m and x['name'].split()[0] == m['name'].split()[0] and x['revisions'][0]['first_serial'] <= one['serial']]
            if not kin:
                continue
            two['machine'] = rng.choice(kin)['name']
            one['way'] = two['way'] = 'name'  # the names of one family are the ones that look alike
        told = lambda c: all(e['option'] in c['fitted'] for x in catalog['machines'] if x['name'] == c['machine'] for e in x['exceptions'] if e['job'] == c['job'])
        if told(one) and told(two) and right(catalog, one) != right(catalog, two):
            return one, two


def make(seed):
    rng = lambda what: random.Random(sha256(f'{seed}/{what}'.encode()).hexdigest())
    catalog = draw(rng('catalog'))
    find, test = rng('test'), []
    for n in range(PAIRS):
        same = find.getrandbits(64)
        test += [dict(pair=n, kind=KINDS[n % 4], message=write(catalog, c, words.B, same), kit=right(catalog, c)) for c in pair(find, catalog, KINDS[n % 4])]
    find.shuffle(test)
    find, solved = rng('examples'), []
    for m in catalog['machines']:
        for r in range(len(m['revisions'])):
            for job in words.JOBS:
                for on in (True, False) if any(e['job'] == job for e in m['exceptions']) else (None,):
                    for _ in range(EACH):
                        c = case_of(find, m, r, job, on)
                        solved.append(dict(message=write(catalog, c, words.A, find.getrandbits(64)), kit=right(catalog, c)))
    find.shuffle(solved)
    return catalog, test, solved


def main(seed, out):
    catalog, test, solved = make(seed)
    out = Path(out)
    out.mkdir()
    lines = lambda rows: ''.join(json.dumps(r) + '\n' for r in rows)
    ids = [f'kit-{n:02}' for n in range(len(test))]
    files = {'catalog.json': json.dumps(catalog, indent=1) + '\n', 'examples.jsonl': lines(solved), 'requests.jsonl': lines(dict(id=i, message=t['message']) for i, t in zip(ids, test)),
             'key.json': json.dumps({i: dict(kit=t['kit'], pair=t['pair'], kind=t['kind']) for i, t in zip(ids, test)}, indent=1) + '\n'}
    for name, text in files.items():
        (out/name).write_text(text)
        print(sha256(text.encode()).hexdigest(), name)
    print(len(catalog['machines']), 'machines,', sum(len(m['revisions']) for m in catalog['machines']), 'revisions,', len({k for m in catalog['machines'] for k in kits_of(m)}), 'kits,',
          sum(len(m['exceptions']) for m in catalog['machines']), 'exceptions,', len(catalog['withdrawn']), 'withdrawn;', len(solved), 'solved cases,', len(test), 'requests')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
