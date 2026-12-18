"""Descriptive accounting for the frozen evaluation. The keys never change a policy."""
from collections import Counter
from math import comb
import json
from pathlib import Path
import sys

from common import check, write


def intervals(outcomes, width=20, budget=5):
    # Coefficient of x^budget in the product of (1 + x y^value) for each batch,
    # followed by exact discrete convolution. Negative values are allowed.
    check(len(outcomes) % width == 0 and 0 < budget <= width, 'batch count')
    dist = Counter({0: 1})
    for i in range(0, len(outcomes), width):
        use = [Counter({0: 1})] + [Counter() for _ in range(budget)]
        for v in outcomes[i:i+width]:
            for n in range(budget, 0, -1):
                for x, count in use[n-1].items():
                    use[n][x+v] += count
        new = Counter()
        for a, count in dist.items():
            for b, weight in use[-1].items():
                new[a+b] += count*weight
        dist = new
    total = sum(dist.values())
    numerator = sum(k*v for k, v in dist.items())
    check(total == comb(width, budget)**(len(outcomes)//width), 'random router mass')
    check(numerator*width == total*sum(outcomes)*budget, 'random router mean')

    def percentile(n):
        count = 0
        for value, mass in sorted(dist.items()):
            count += mass
            if 40*count >= n*total:
                return value
    return dict(mean=numerator/total, interval=[percentile(1), percentile(39)])


def compare(rows, effects, rival):
    name, mode = rival.split('-')
    groups = {k: [] for k in ['added', 'dropped', 'shared', 'neither']}
    for row, delta in zip(rows, effects, strict=True):
        mine = row['selected']['FC']
        theirs = row['selected'][name]
        k = ('shared' if theirs else 'added') if mine else ('dropped' if theirs else 'neither')
        first = int(mine and row['adopt']['FC'])
        second = int(theirs and (mode == 'always' or row['adopt'][name]))
        groups[k].append((delta, delta*first, delta*second))

    def summarize(g):
        return dict(items=len(g), available_repairs=sum(d == 1 for d, x, y in g),
                    possible_losses=sum(d == -1 for d, x, y in g),
                    fc_net=sum(x for d, x, y in g), rival_net=sum(y for d, x, y in g),
                    fc_wins=sum(x > y for d, x, y in g), rival_wins=sum(x < y for d, x, y in g),
                    difference=sum(x-y for d, x, y in g))
    return {k: summarize(g) for k, g in groups.items()}


def analyze(rows, key, report):
    y = [int(key[r['id']] == 'Yes') for r in rows]
    errors = [int(r['local'] != t) for r, t in zip(rows, y, strict=True)]
    effects = [int(r['peer'] == t) - int(r['local'] == t) for r, t in zip(rows, y, strict=True)]
    shared = [int(e == 1 and d == 0) for e, d in zip(errors, effects, strict=True)]
    uniform = dict(errors=intervals(errors), repairs=intervals([max(d, 0) for d in effects]),
                   losses=intervals([max(-d, 0) for d in effects]), net=intervals(effects))
    changes = {}
    for rival in ('F0-gated', 'A-always', 'A-gated'):
        groups = compare(rows, effects, rival)
        for row, column in [('net', 'difference'), ('wins', 'fc_wins'), ('losses', 'rival_wins')]:
            check(sum(g[column] for g in groups.values()) == report['comparisons'][rival][row],
                  'decomposition')
        changes[rival] = groups
    detail = {}
    for m, r in report['summary']['methods'].items():
        used = [i for i, row in enumerate(rows) if row['selected'][m]]
        both_wrong = sum(shared[i] for i in used)
        repairs = sum(effects[i] == 1 for i in used)
        losses = sum(effects[i] == -1 for i in used)
        check(repairs == r['possible_repairs'] and losses == r['possible_losses'] and
              repairs+both_wrong == r['local_errors_touched'], 'coverage')
        detail[m] = dict(both_wrong=both_wrong, missed_errors=sum(errors)-repairs-both_wrong,
                         correct_flagged=len(used)-repairs-both_wrong,
                         repairs_skipped=effects.count(1)-repairs,
                         repairs_refused=repairs-r['gated']['repairs'],
                         losses_prevented=losses-r['gated']['losses'])
        check(detail[m]['repairs_refused']+detail[m]['losses_prevented'] == r['declined'], 'gate')
    return dict(uniform=uniform, both_wrong=sum(shared), choices=changes, breakdown=detail)


if __name__ == '__main__':
    root = Path(sys.argv[1])
    values = [json.loads((root/(k+'.json')).read_bytes()) for k in ('decisions', 'test', 'report')]
    write(sys.argv[2], analyze(*values))
