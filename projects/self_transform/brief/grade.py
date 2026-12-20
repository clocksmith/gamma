"""Grade the four arms against the key and apply the plan's rule. Usage: grade.py evidence"""
import json
from pathlib import Path
import sys

ARMS = ('full', 'ask', 'ask0', 'cap')


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def grade(requests, key, runs):
    options = {r['id']: r['options'] for r in requests}
    right, steps, table = {}, {}, {}
    for arm, calls in runs.items():
        if [c['id'] for c in calls] != [r['id'] for r in requests]:
            raise ValueError('requests of ' + arm)
        right[arm] = {c['id'] for c in calls if options[c['id']][c['choice']] == key[c['id']]}
        steps[arm] = sum(c['steps'] for c in calls)
        table[arm] = dict(right=len(right[arm]), steps=steps[arm],
                          thought_tokens=sum(c['think']['tokens'] for c in calls),
                          cut=sum(c['think']['started'] and not c['think']['closed'] for c in calls),
                          seconds=round(sum(c['wall_ns'] for c in calls) / 1e9, 1))
    for arm in runs:
        repairs, losses = len(right[arm] - right['full']), len(right['full'] - right[arm])
        table[arm].update(repairs=repairs, losses=losses, passed=arm != 'full' and losses - repairs <= 5
                          and 2 * steps[arm] <= steps['full'])
    passed = [a for a in runs if table[a]['passed']]
    return dict(arms=table, bar=min(passed, key=steps.get) if passed else 'full', requests=len(requests))


if __name__ == '__main__':
    folder = Path(sys.argv[1])
    print(json.dumps(grade(load(folder/'requests.jsonl'), json.loads((folder/'key.json').read_text()),
                           {a: load(folder/'run'/a/'calls.jsonl') for a in ARMS}), indent=1, sort_keys=True))
