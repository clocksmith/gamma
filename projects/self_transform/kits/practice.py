"""How the cheap solvers do on 40 draws that anyone may see. usage: practice.py   (about two minutes)

The solvers and wordings were written before this ran and weren't changed after it. `links` is lookup's score if it were told the trouble and the options and
only had to find the machine, the revision and the kit: what is left to reading the message is the rest.
"""
from collections import Counter

import catalog
import lookup
import mark
import nearest
import words

DRAWS = 40


def told(shop, test):
    """The same requests with the trouble and the options in the plainest words of set A."""
    plain = {b: words.A[k][0] for k in words.JOBS for b in words.B[k]} | {b: words.A[o][n][0] for o in words.OPTIONS for n in (0, 1) for b in words.B[o][n]}
    for t in test:
        message = t['message']
        for b, a in plain.items():
            message = message.replace(b, a)
        yield lookup.solve(shop, message) == t['kit']


def main():
    scores = {'lookup': [], 'links': [], 'nearest': []}
    kinds = Counter()
    for n in range(DRAWS):
        shop, test, solved = catalog.make(f'practice-{n}')
        right = [lookup.solve(shop, t['message']) == t['kit'] for t in test]
        kinds.update((t['kind'], r) for t, r in zip(test, right))
        found = nearest.index(solved)
        for name, got in (('lookup', right), ('links', told(shop, test)), ('nearest', (nearest.nearest(solved, found, t['message']) == t['kit'] for t in test))):
            scores[name].append(sum(got))
    print(f'{DRAWS} draws of 32 | mean right | fewest | most | draws with {mark.STOP} or more')
    for name, got in scores.items():
        print(name, '|', round(sum(got)/DRAWS, 1), '|', min(got), '|', max(got), '|', sum(g >= mark.STOP for g in got))
    print('lookup by the fact that differs:', ', '.join(f'{k} {kinds[k, True]} of {kinds[k, True] + kinds[k, False]}' for k in catalog.KINDS))


if __name__ == '__main__':
    main()
