"""Counts what the cheap solvers got right, and applies STEP0.md's stop. usage: mark.py KEY.json ANSWERS.json [ANSWERS.json ...]

Prints totals only: no request, no kit and no single mark.
"""
import json
from pathlib import Path
import sys

STOP = 30  # of 32: within two of everything, so an adapter could match and never win


def main(key, *answers):
    key, best = json.loads(Path(key).read_text()), 0
    kinds = list(dict.fromkeys(k['kind'] for k in sorted(key.values(), key=lambda k: k['pair'])))
    print('solver | right | both of a pair | right by the fact that differs:', ', '.join(kinds))
    for file in answers:
        said = json.loads(Path(file).read_text())
        if set(said) != set(key):
            raise SystemExit(f'{file} answers other requests')
        right = {i: said[i] == k['kit'] for i, k in key.items()}
        pairs = {k['pair']: all(right[i] for i, x in key.items() if x['pair'] == k['pair']) for k in key.values()}
        print(Path(file).stem, '|', sum(right.values()), 'of', len(key), '|', sum(pairs.values()), 'of', len(pairs), '|', ', '.join(str(sum(right[i] for i, k in key.items() if k['kind'] == x)) for x in kinds))
        best = max(best, sum(right.values()))
    print('stop: the target is dropped and no model runs' if best >= STOP else 'go on: the screen with the model gets a page')


if __name__ == '__main__':
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(*sys.argv[1:])
