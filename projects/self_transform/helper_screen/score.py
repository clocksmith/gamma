"""Grade the screen and apply the headroom check. Reads answers only after the workers finish."""
import json
from math import sqrt
from pathlib import Path
import sys


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def votes(requests, key, inkling, helpers):
    """Return {arm: {request id: correct}} with Inkling read after one, two and three passes."""
    options = {r['id']: r['options'] for r in requests}
    if set(options) != set(key):
        raise ValueError('requests and key differ')
    arms = {}
    local = {x['id']: x['choice'] for x in inkling}
    for p, name in enumerate(('inkling-1', 'inkling-2', 'inkling-3')):
        arms[name] = {i: options[i][local[i][p]] == key[i] for i in options}
    for name, calls in helpers.items():
        chosen = {x['id']: x['choice'] for x in calls}
        arms[name] = {i: options[i][chosen[i]] == key[i] for i in options}
    return arms


def margin(arm, base):
    """Paired comparison with the base. One standard error is the root of repairs plus losses."""
    jobs = sorted({i.split('-')[0] for i in base})
    repairs = sum(arm[i] and not base[i] for i in base)
    losses = sum(base[i] and not arm[i] for i in base)
    net = repairs - losses
    per = {j: sum(arm[i] - base[i] for i in base if i.split('-')[0] == j) for j in jobs}
    error = sqrt(repairs + losses)
    return dict(correct=sum(arm.values()), repairs=repairs, losses=losses, net=net,
                errors=round(net / error, 3) if error else 0.0,
                without_one_job=[min(net - d for d in per.values()), max(net - d for d in per.values())],
                jobs=dict(led=sum(d > 0 for d in per.values()), tied=sum(d == 0 for d in per.values()),
                          trailed=sum(d < 0 for d in per.values())))


def grade(requests, key, inkling, helpers):
    arms = votes(requests, key, inkling, helpers)
    base = arms['inkling-3']
    return dict(requests=len(base), base=sum(base.values()),
                arms={name: margin(arm, base) for name, arm in arms.items() if name != 'inkling-3'})


def decide(first, second):
    """A helper or mode passes with three errors on the first set and any lead on the second."""
    return {name: dict(passed=first['arms'][name]['errors'] >= 3 and second['arms'][name]['net'] > 0,
                       first=first['arms'][name]['errors'], second=second['arms'][name]['net'])
            for name in first['arms']}


if __name__ == '__main__':
    requests, key, inkling, *rest = sys.argv[1:]
    helpers = {name: load(path) for name, path in (item.split('=', 1) for item in rest)}
    report = grade(load(requests), json.loads(Path(key).read_text()), load(inkling), helpers)
    print(json.dumps(report, indent=1, sort_keys=True))
