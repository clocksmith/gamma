"""Grade the fresh-question run. usage: grade.py KEY.json REQUESTS.jsonl SETTINGS.json RUN"""
import json
from pathlib import Path
import random
import sys


def load(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()]


def spread(a, b):
    """Steps of a minus steps of b, a question: the middle 95% when the question types are drawn again with replacement."""
    kinds = {}
    for i in b:
        kinds.setdefault(i.split('-')[0], []).append(a[i] - b[i])
    pick, names, means = random.Random(1), sorted(kinds), []
    for _ in range(10000):
        drawn = [d for k in pick.choices(names, k=len(names)) for d in kinds[k]]
        means.append(sum(drawn) / len(drawn))
    means.sort()
    return [round(means[250], 2), round(means[9749], 2)]


def grade(key, options, arms):
    """arms: name -> calls. The first is stock and the second is rank 4; the rest are rivals."""
    right, steps = {}, {}
    for name, calls in arms.items():
        if len(calls) != len(key) or {c['id'] for c in calls} != set(key):
            raise ValueError('questions differ in ' + name)
        right[name] = {c['id'] for c in calls if options[c['id']][c['choice']] == key[c['id']]}
        steps[name] = {c['id']: c['steps'] for c in calls}
    (stock, swift), table = list(arms)[:2], {}
    for name in arms:
        lost, new = len(right[stock] - right[name]), len(right[name] - right[stock])
        table[name] = dict(right=len(right[name]), new=new, lost=lost, steps=sum(steps[name].values()), close=lost - new <= 5)
    rivals = [n for n in list(arms)[2:] if table[n]['close']]
    best = min(rivals, key=lambda n: table[n]['steps']) if rivals else stock
    if table[stock]['steps'] < table[best]['steps']:
        best = stock
    gap = {n: spread(steps[swift], steps[n]) for n in {stock, best}}
    # Reported beside the rule: settings with no arm both at least as right and at most as long, one of the two strictly.
    score = {n: (table[n]['right'], -table[n]['steps']) for n in arms}
    frontier = [n for n in arms if not any(score[m] != score[n] and score[m][0] >= score[n][0] and score[m][1] >= score[n][1] for m in arms)]
    as_right = [n for n in list(arms)[2:] if table[n]['right'] >= table[swift]['right']]
    cheapest = min(as_right, key=lambda n: table[n]['steps']) if as_right else None
    return dict(arms=table, best_simple=best, fewer_steps_than=gap, frontier=frontier, cheapest_at_least_as_right=cheapest,
                swift_against_best=dict(new=len(right[swift] - right[best]), lost=len(right[best] - right[swift])),
                goes_on=table[swift]['close'] and all(high < 0 for _, high in gap.values()))


def costs(run):
    """Seconds, measured directly. `batch` is twelve at a time, `single` one at a time."""
    out, stock, swift = {}, load(run/'stock'/'batches.jsonl'), load(run/'r4'/'batches.jsonl')
    one, two = load(run/'single-stock'/'batches.jsonl'), load(run/'single-r4'/'batches.jsonl')
    for name, a, b in (('batch', stock, swift), ('single', one, two)):
        many = sum(x['requests'] for x in a)
        out[name] = dict(stock=round(sum(x['run_ns'] for x in a) / many / 1e9, 2), r4=round(sum(x['run_ns'] for x in b) / many / 1e9, 2))
    both = swift + two
    out['install'], out['undo'] = (round(sum(x[k] for x in both) / len(both) / 1e9, 3) for k in ('install_ns', 'undo_ns'))
    out['peak_bytes'] = dict(stock=max(x['VmHWM'] for x in stock), r4=max(x['VmHWM'] for x in swift))
    out['steady_bytes'] = dict(stock=max(x['VmRSS'] for x in stock), r4=max(x['steady'] for x in swift))
    return out


if __name__ == '__main__':
    key, requests, tuned, run = (Path(x) for x in sys.argv[1:])
    settings = json.loads(tuned.read_text())
    names = [f'cap-{c}' for c in settings['caps']] + [f'push-{b}' for b in settings['pushes']]
    arms = {'stock': load(run/'stock'/'calls.jsonl'), 'r4': load(run/'r4'/'calls.jsonl'),
            **{n: load(run/'rivals'/(n + '.jsonl')) for n in names}}
    # A push that would skip a thought at its opening cannot be read from stock's thoughts, so it leaves the comparison.
    dropped = [n for n in names if any(c.get('opening_flip') for c in arms[n])]
    for n in dropped:
        del arms[n]
    print(json.dumps(dict(dropped=dropped, **grade(json.loads(key.read_text()), {r['id']: r['options'] for r in load(requests)}, arms),
                          live=load(run/'live'/'checks.jsonl'), reread=sum(r['same'] for r in load(run/'rivals'/'checks.jsonl')), costs=costs(run)), indent=1))
