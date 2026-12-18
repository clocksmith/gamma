"""One teaching file per job. The learner sees six feedback items and no future prompts."""
import json
import math
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'readouts'))
from common import check, compact, order
from policy import apply, fit

METHODS = ('A', 'B', 'AB')


def series(phase):
    ids = order()
    return ids['test'] if phase == 'evaluation' else ids['lens'] + ids['learn']


def by_job(seq):
    result = {}
    for rid in seq:
        result.setdefault(rid[:3], []).append(rid)
    return result


def options(lessons):
    check(len(lessons) == 6 and len({v['id'] for v in lessons}) == 6, 'support')
    check(all(v['label'] in ('Yes', 'No') and math.isfinite(v['gap']) for v in lessons), 'feedback')
    right, wrong = [], []
    for item in lessons:
        bucket = right if (item['label'] == 'Yes') == (item['gap'] > 0) else wrong
        bucket.append(item)
    last = lessons[-1]
    c, h = (wrong or [last])[-1], (right or [last])[-1]
    x = [len(wrong)/6, sum(1 if v['label'] == 'Yes' else -1 for v in lessons)/6,
         abs(math.tanh(.5*c['gap'])), abs(math.tanh(.5*h['gap']))]
    return dict(correction=c['id'], confirmation=h['id'], last=last['id']), x


def fit_strategies(feedback, counts, keys=METHODS):
    groups = order()
    check(set(feedback) == set(by_job(series('teaching'))), 'wrong teaching groups')
    learned = {}
    for key, seq in [('A', groups['lens']), ('B', groups['learn']), ('AB', series('teaching'))]:
        if key not in keys:
            continue
        x, y = [], []
        for j in by_job(seq):
            ids, row = options(feedback[j])
            if ids['correction'] != ids['confirmation']:
                x.append(row)
                y.append((counts[j]['correction']-counts[j]['confirmation'])/6)
        learned[key] = dict(weights=fit(x, y) if x else None, jobs=len(x))
    return learned


def decide(feedback, model):
    check(model and set(model) <= set(METHODS), 'policies')
    policies = {}
    for j, lessons in feedback.items():
        ids, x = options(lessons)
        choices = {}
        for k in model:
            w = model[k]['weights']
            prediction = 0 if w is None else apply(w, x)
            choices[k] = ids['correction' if prediction > 0 else 'confirmation' if prediction < 0 else 'last']
        policies[j] = choices
    return policies


def nearest(support, item):
    def words(text):
        return set(re.findall('[a-z0-9]+', text.lower()))
    target = words(item)

    def priority(rec):
        candidate = words(rec['item'])
        return len(candidate & target) / max(len(candidate | target), 1)
    return max(reversed(support), key=priority)['id']


def routes(feedback, request, evaluation, choices=None):
    options_by_name, _ = options(feedback)
    if choices is not None:
        check(set(choices) == set(METHODS) and set(choices.values()) <= set(options_by_name.values()),
              'invalid strategy choice')
        options_by_name.update(choices)
    result = {m: (v,) for m, v in options_by_name.items()}
    if evaluation:
        result['nearest'] = (nearest(feedback, request['item']),)
        result['all'] = tuple(r['id'] for r in feedback)
    return result


def serialize(support, ids):
    pack = [{k: v[k] for k in ('id', 'item', 'label')} for v in support if v['id'] in ids]
    check([p['id'] for p in pack] == list(ids), 'lesson order')
    return compact(pack).encode()


def decode(data, job):
    lessons = json.loads(data)
    check(all(v['id'][:3] == job and v['label'] in ('Yes', 'No') and
              set(v) == {'id', 'item', 'label'} for v in lessons), 'wrong lesson')
    check(len(lessons) in (1, 6) and len({x['id'] for x in lessons}) == len(lessons), 'wrong count')
    return lessons
