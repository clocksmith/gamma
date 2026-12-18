"""Descriptive comparison with random lists preserving each round's local Yes/No counts."""
from collections import Counter
from fractions import Fraction
import json
from math import comb
from pathlib import Path
import sys

from common import check, order, write
from policy import ARMS


def matched(groups):
    """Distribution of the sum of signed outcomes under independent within-group draws."""
    mass = Counter({0: 1})
    size = 1
    expected = Fraction()
    for pool, n in groups:
        counts = Counter(pool)
        check(set(counts) <= {-1, 0, 1} and 0 <= n <= len(pool), 'bad sample')
        if not n:
            continue
        step = Counter()
        for gains in range(min(n, counts[1])+1):
            for losses in range(min(n-gains, counts[-1])+1):
                unchanged = n-gains-losses
                if unchanged <= counts[0]:
                    step[gains-losses] += (comb(counts[1], gains) * comb(counts[-1], losses)
                                            * comb(counts[0], unchanged))
        updated = Counter()
        for first, a in mass.items():
            for second, b in step.items():
                updated[first+second] += a*b
        mass = updated
        size *= comb(len(pool), n)
        expected += Fraction(n*sum(pool), len(pool))
    check(sum(mass.values()) == size and sum(v*p for v, p in mass.items()) == size*expected,
          'conditional distribution')

    def quantile(numerator):
        total = 0
        for value, weight in sorted(mass.items()):
            total += weight
            if total*40 >= size*numerator:
                return value
    return dict(mean=float(expected), interval=[quantile(1), quantile(39)])


def breakdown(rows, key):
    ids = order()['test']
    check([r['id'] for r in rows] == ids and set(key) == set(ids), 'ordering')
    check(set(key.values()) == {'No', 'Yes'}, 'labels')
    groups = {}
    for i, row in enumerate(rows):
        vote = row['local']
        check(vote in (0, 1) and row['peer'] in (0, 1), 'vote')
        check(set(row['selected']) == set(ARMS) and set(row['selected'].values()) <= {0, 1}, 'flags')
        target = key[row['id']] == 'Yes'
        error = int(vote != target)
        net = error - int(row['peer'] != target)
        groups.setdefault((i//20, vote), []).append((row['selected'], error, net))

    def summarize(pairs):
        return dict(items=len(pairs), wrong=sum(e for _, e, _ in pairs),
                    repairs=sum(d == 1 for _, _, d in pairs), losses=sum(d == -1 for _, _, d in pairs),
                    net=sum(d for _, _, d in pairs))

    all_items = {label: summarize([r for (_, val), g in groups.items() if val == vote for r in g])
                 for vote, label in enumerate(('No', 'Yes'))}
    arms = {}
    for arm in ARMS:
        selections = {g: [r for r in batch if r[0][arm]] for g, batch in groups.items()}
        check(all(sum(len(selections.get((i, v), [])) for v in (0, 1)) == 5
                  for i in range(12)), 'selection count')
        by_answer = {label: summarize([r for (_, val), g in selections.items() if val == vote for r in g])
                     for vote, label in enumerate(('No', 'Yes'))}
        for field, index in [('errors', 1), ('net', 2)]:
            by_answer['matched_'+field] = matched(
                ([r[index] for r in batch], len(selections[g])) for g, batch in groups.items())
        arms[arm] = by_answer
    return dict(all_items=all_items, by_arm=arms)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    write(sys.argv[2], breakdown(*(json.loads((root/name).read_bytes())
                                  for name in ('decisions.json', 'test.json'))))
