"""Checks made after grading. They use the keys, so they are exploratory and decide nothing."""
import json
from math import exp
from pathlib import Path
import sys

from score import load


def gap(scores):
    best, second = sorted(scores, reverse=True)[:2]
    return best - second


def soft(scores):
    weights = [exp(v - max(scores)) for v in scores]
    return [w / sum(weights) for w in weights]


def rows(evidence, name):
    inkling = {x['id']: x for x in load(evidence/'run/inkling/local.jsonl')}
    helper = {x['id']: x['choice'] for x in load(evidence/'run/q38/calls.jsonl')}
    key = json.loads((evidence/name/'key.json').read_text())
    return [dict(answer=r['options'].index(key[r['id']]), options=len(r['options']), helper=helper[r['id']],
                 scores=inkling[r['id']]['scores'], choice=inkling[r['id']]['choice'])
            for r in load(evidence/name/'requests.jsonl')]


def third_pass(data):
    """What the third pass changed, and whether the second pass beat a random other option where the third failed."""
    lost = [r for r in data if r['choice'][1] == r['answer'] != r['choice'][2]]
    differ = [r for r in data if r['choice'][2] != r['answer'] and r['choice'][1] != r['choice'][2]]
    chance = [1 / (r['options'] - 1) for r in differ]
    return dict(repaired=sum(r['choice'][2] == r['answer'] != r['choice'][1] for r in data), destroyed=len(lost),
                destroyed_and_helper_wrong=sum(r['helper'] != r['answer'] for r in lost),
                third_wrong_second_differs=len(differ), second_right_there=len(lost),
                random_other_option=round(sum(chance), 1),
                random_spread=round(sum(p * (1 - p) for p in chance) ** .5, 1))


def stability(data):
    """How often the third pass changed the second pass's choice, and whether earlier agreement predicted it."""
    changed = [r for r in data if r['choice'][1] != r['choice'][2]]
    agreed = [r for r in data if r['choice'][0] == r['choice'][1]]
    return dict(unchanged=len(data) - len(changed), changed=len(changed),
                changed_wrong_to_wrong=sum(r['answer'] not in r['choice'][1:] for r in changed),
                first_two_agreed=len(agreed), changed_where_agreed=sum(r['choice'][1] != r['choice'][2] for r in agreed),
                changed_where_differed=sum(r['choice'][0] != r['choice'][1] for r in changed))


def choose_pass(data):
    """Ways to choose between the second and third pass answers without the key."""
    def pick(r, rule):
        second, third = r['scores'][1], r['scores'][2]
        if rule == 'larger margin':
            return r['choice'][2] if gap(third) >= gap(second) else r['choice'][1]
        if rule == 'larger top probability':
            return r['choice'][2] if max(soft(third)) >= max(soft(second)) else r['choice'][1]
        if rule == 'mean score':
            total = [a + b for a, b in zip(second, third)]
        else:
            total = [a + b for a, b in zip(soft(second), soft(third))]
        return total.index(max(total))
    out = {'third pass': sum(r['choice'][2] == r['answer'] for r in data),
           'either pass, with the key': sum(r['answer'] in r['choice'][1:] for r in data)}
    for rule in ('larger margin', 'larger top probability', 'mean score', 'mean probability'):
        out[rule] = sum(pick(r, rule) == r['answer'] for r in data)
    return out


def route(data, limit):
    """Ask the helper when Inkling's margin is under the limit."""
    return dict(right=sum((r['helper'] if gap(r['scores'][2]) < limit else r['choice'][2]) == r['answer'] for r in data),
                calls=sum(gap(r['scores'][2]) < limit for r in data))


def routing(first, second):
    limits = sorted({gap(r['scores'][2]) for r in first}) + [float('inf')]
    limit = max(limits, key=lambda t: (route(first, t)['right'], -route(first, t)['calls']))
    always = dict(first=sum(r['helper'] == r['answer'] for r in first), second=sum(r['helper'] == r['answer'] for r in second))
    return dict(limit=round(limit, 3), first=route(first, limit), second=route(second, limit), helper_always=always)


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    a, b = rows(folder, 'a'), rows(folder, 'b')
    print(json.dumps(dict(third_pass=dict(a=third_pass(a), b=third_pass(b)),
                          choose_pass=dict(a=choose_pass(a), b=choose_pass(b)),
                          third_pass_stability=dict(a=stability(a), b=stability(b)),
                          route_by_margin_fit_on_a=routing(a, b)), indent=1, sort_keys=True))
