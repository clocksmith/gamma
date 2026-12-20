"""Grade the adapter arms against the locked stock run. Usage: grade.py RUN > evidence/grade.json"""
import json
from pathlib import Path
import sys

BRIEF = Path(__file__).resolve().parents[2]/'brief'/'evidence'


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def grade(requests, key, stock, arms):
    options = {r['id']: r['options'] for r in requests}

    def right(calls):
        if [c['id'] for c in calls] != [r['id'] for r in requests]:
            raise ValueError('requests differ')
        return {c['id'] for c in calls if options[c['id']][c['choice']] == key[c['id']]}

    base, spent = right(stock), sum(c['steps'] for c in stock)
    table = {}
    for arm, calls in {'stock': stock, **arms}.items():
        good, steps = right(calls), sum(c['steps'] for c in calls)
        new, lost = len(good - base), len(base - good)
        table[arm] = dict(right=len(good), new=new, lost=lost, steps=steps, share=round(steps / spent, 3),
                          thought_tokens=sum(c['think']['tokens'] for c in calls),
                          cut=sum(c['think']['started'] and not c['think']['closed'] for c in calls),
                          seconds=round(sum(c['wall_ns'] for c in calls) / 1e9, 1))
        if arm != 'stock':
            table[arm]['qualifies'] = lost - new <= 5 and 4 * steps <= 3 * spent
    return table


if __name__ == '__main__':
    run = Path(sys.argv[1])
    print(json.dumps(grade(load(BRIEF/'requests.jsonl'), json.loads((BRIEF/'key.json').read_text()),
                           load(BRIEF/'run'/'full'/'calls.jsonl'),
                           {a: load(run/a/'calls.jsonl') for a in ('r32', 'r4')}), indent=1, sort_keys=True))
