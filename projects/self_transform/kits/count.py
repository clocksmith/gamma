"""How many of Inkling's tokens the shortest table takes that still answers every request. usage: count.py CATALOG.json TOKENIZER.json   (needs tokenizers)

Every table here is checked: it is read back and has to give the same catalog. Withdrawn kits are replaced by their successors first, because no answer
names one. `joined` tables have one block for each machine, `separate` ones four tables. A table that fits shows that the catalog isn't too large. One that
doesn't shows it for that table alone. The kits' numbers alone are a floor for every table that writes them in digits, but not for one in another code.
"""
from itertools import product
import json
from pathlib import Path
import sys

from tokenizers import Tokenizer

import words

WINDOW = 8192


def settled(catalog):
    """The same catalog without withdrawn kits, which is all that an answer needs."""
    new = lambda k: catalog['withdrawn'].get(k, k)
    return [dict(name=m['name'], sold_as=m['sold_as'], plate=m['plate'], revisions=[dict(first_serial=r['first_serial'], kits={j: new(k) for j, k in r['kits'].items()}) for r in m['revisions']],
                 exceptions=sorted(([e['job'], e['option'], new(e['kit'])] for e in m['exceptions']))) for m in catalog['machines']]


def table(machines, mark, end, wide, order):
    """One block for each machine: its three names, then its first revision's eight kits in a fixed order, then for each later one its first serial number and the
    kits that change, each behind the letter of its job, then the exceptions. `mark` parts two fields, `end` two machines, and `wide` two kits in a row."""
    letter, sign = dict(zip(words.JOBS, 'abcdefgh')), dict(zip(words.OPTIONS, 'wxyz'))
    out = []
    for m in sorted(machines, key=lambda m: m[order]):
        first, *later = m['revisions']
        parts = [m['name'], m['sold_as'], m['plate'], wide.join(first['kits'].values())]
        kits = first['kits']
        for r in later:
            parts.append(str(r['first_serial']//100) + ''.join(letter[j] + r['kits'][j] for j in words.JOBS if r['kits'][j] != kits[j]))
            kits = r['kits']
        out.append(mark.join(parts + [sign[o] + letter[j] + k for j, o, k in m['exceptions']]))
    return end.join(out)


def back(text, mark, end, wide):
    """Reads such a table. The first serial number of the first revision is left out, because no request has a smaller one."""
    job, option, machines = dict(zip('abcdefgh', words.JOBS)), dict(zip('wxyz', words.OPTIONS)), []
    for block in text.split(end):
        name, sold, plate, first, *rest = block.split(mark)
        first = first.split(wide) if wide else [first[i:i + 9] for i in range(0, len(first), 9)]
        kits = dict(zip(words.JOBS, first))
        m = dict(name=name, sold_as=sold, plate=plate, revisions=[dict(first_serial=None, kits=kits)], exceptions=[])
        for x in rest:
            if x[0] in option:
                m['exceptions'].append([job[x[1]], option[x[0]], x[2:]])
                continue
            at = next(i for i, c in enumerate(x) if c in job)
            kits = kits | {job[x[i]]: x[i + 1:i + 10] for i in range(at, len(x), 10)}
            m['revisions'].append(dict(first_serial=int(x[:at])*100, kits=kits))
        machines.append(m)
    return machines


def separate(machines, mark, end, part, order):
    """Four tables, and a machine is its line number in the first: names; first serial numbers; for each job the kits by revision, empty where nothing changes; exceptions."""
    rows = sorted(machines, key=lambda m: m[order])
    names = [mark.join((m['name'], m['sold_as'], m['plate'])) for m in rows]
    serials = [mark.join(str(r['first_serial']//100) for r in m['revisions'][1:]) for m in rows]
    jobs = [[mark.join(k if not n or k != m['revisions'][n - 1]['kits'][j] else '' for n, r in enumerate(m['revisions']) for k in [r['kits'][j]]) for m in rows] for j in words.JOBS]
    odd = [mark.join((str(n), str(words.JOBS.index(j)), str(words.OPTIONS.index(o)), k)) for n, m in enumerate(rows) for j, o, k in m['exceptions']]
    return part.join(end.join(t) for t in (names, serials, *jobs, odd))


def whole(text, mark, end, part):
    """Reads the four tables."""
    names, serials, *jobs, odd = [t.split(end) for t in text.split(part)]
    machines = []
    for n, line in enumerate(names):
        name, sold, plate = line.split(mark)
        starts, kits, revisions = [None] + [int(x)*100 for x in serials[n].split(mark)], {}, []
        for r, start in enumerate(starts):
            kits = kits | {j: t[n].split(mark)[r] for j, t in zip(words.JOBS, jobs) if t[n].split(mark)[r]}
            revisions.append(dict(first_serial=start, kits=kits))
        machines.append(dict(name=name, sold_as=sold, plate=plate, revisions=revisions, exceptions=[]))
    for line in odd:
        n, j, o, k = line.split(mark)
        machines[int(n)]['exceptions'].append([words.JOBS[int(j)], words.OPTIONS[int(o)], k])
    return machines


def plain(m):
    return dict(m, revisions=[dict(r, first_serial=r['first_serial'] if n else None) for n, r in enumerate(m['revisions'])])


def main(catalog, tokenizer):
    machines, tok = settled(json.loads(Path(catalog).read_text())), Tokenizer.from_file(tokenizer)
    size = lambda text: len(tok.encode(text, add_special_tokens=False).ids)
    found = []
    for mark, end, wide, order in product((',', ' ,', ';', '|', '\t', '\n'), ('\n', '\n\n', ';', '|', '#'), ('', ' ', ',', '-'), ('name', 'sold_as', 'plate')):
        if len({mark, end, wide}) == 3 and mark.strip(' ') != end and not (wide == ',' and ',' in mark):
            text = table(machines, mark, end, wide, order)
            if [plain(m) for m in sorted(machines, key=lambda m: m[order])] != back(text, mark, end, wide):
                raise SystemExit(f'a table that does not read back: {mark!r} {end!r} {wide!r}')
            found.append((size(text), 'joined', repr(mark), repr(end), repr(wide), order))
    for mark, end, part, order in product((',', ' ,', ';', '|', '\t'), ('\n', '/', '#'), ('\n\n\n', '@', '##'), ('name', 'sold_as', 'plate')):
        if end[0] != part[0] or part == '\n\n\n' and end != '\n':
            text = separate(machines, mark, end, part, order)
            if [plain(m) for m in sorted(machines, key=lambda m: m[order])] != whole(text, mark, end, part):
                raise SystemExit(f'separate tables that do not read back: {mark!r} {end!r} {part!r}')
            found.append((size(text), 'separate', repr(mark), repr(end), repr(part), order))
    kits = {k for m in machines for r in m['revisions'] for k in r['kits'].values()} | {e[2] for m in machines for e in m['exceptions']}
    floor = sum(map(size, kits))
    print('tables that read back, in tokens, with their separators and order. The shortest three of each kind:')
    for kind in ('joined', 'separate'):
        for x in sorted(x for x in found if x[1] == kind)[:3]:
            print(*x, 'of', sum(x[1] == kind for x in found))
    print('the numbers of the', len(kits), 'kits alone:', floor)
    print(f'the window is {WINDOW}:', 'none fits' if min(found)[0] > WINDOW else 'IT FITS. The target is dropped')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
