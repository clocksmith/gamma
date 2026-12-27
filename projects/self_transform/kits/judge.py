"""Marks the reader's kits and applies SCREEN.md's stop. usage: judge.py KEY.json READER.json LOOKUP.json

READER.json is behind.py's, LOOKUP.json the answers of `lookup` alone to the same requests, for comparison only. Prints totals and no single mark.
"""
import json
from pathlib import Path
import sys

import catalog

STOP, ASKED = 30, 2*catalog.PAIRS


def main(*files):
    key, reader, alone = (json.loads(Path(f).read_text()) for f in files)
    if not len(key) == ASKED or not set(key) == set(reader) == set(alone):
        raise SystemExit('the files answer other requests')
    print('who | right | both of a pair | right by the fact that differs:', ', '.join(catalog.KINDS))
    marks = []
    for name, said in (('Inkling, then the program', reader), ('lookup alone', alone)):
        right = {i for i, k in key.items() if said[i] == k['kit']}
        marks.append(right)
        whole = sum({i for i, k in key.items() if k['pair'] == n} <= right for n in range(catalog.PAIRS))
        print(name, '|', len(right), 'of', ASKED, '|', whole, 'of', catalog.PAIRS, '|', ', '.join(str(sum(key[i]['kind'] == x for i in right)) for x in catalog.KINDS))
    a, b = marks
    print(f'both right {len(a & b)}, only Inkling with the program {len(a - b)}, only lookup {len(b - a)}, neither {ASKED - len(a | b)}')
    print('stop: the catalog is dropped and nothing is trained' if len(a) >= STOP else 'go on: the arms with looked-up passages get their own page')


if __name__ == '__main__':
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
