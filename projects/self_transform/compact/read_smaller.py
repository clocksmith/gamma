"""Apply PLAN.md's rule. usage: read_smaller.py RUN MARKS.json REQUESTS.jsonl   MARKS.json is grade.py's."""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

STEPS, BEHIND = (32, 64, 128), 2
ARMS = {'experts', 'attention', 'head', 'all'}


def refuse(wrong, why):
    if wrong:
        raise ValueError(why)


def luck(won, lost):
    """How often a coin toss for each question on which the two differ puts a version at least this far behind."""
    return sum(comb(won + lost, k) for k in range(lost, won + lost + 1)) / 2**(won + lost)


def verdict(marks, order):
    """A version passes if it is at most BEHIND questions behind the original after each of STEPS, in the file's order."""
    out = {}
    for a in marks:
        if a != 'stock':
            leads = [sum(marks[a][i] - marks['stock'][i] for i in order[:n]) for n in STEPS]
            won, lost = (sum(marks[x][i] and not marks[y][i] for i in order) for x, y in ((a, 'stock'), ('stock', a)))
            out[a] = dict(right=sum(marks[a].values()), leads=leads, won=won, lost=lost, luck=round(luck(won, lost), 3), passes=min(leads) >= -BEHIND)
    return dict(original=sum(marks['stock'].values()), versions=out)


def main(run, marks, requests):
    receipt, marks = json.loads((run/'receipt.json').read_text()), json.loads(marks.read_text())
    order = [json.loads(x)['id'] for x in requests.read_text().splitlines()]
    refuse(receipt['data']['requests'] != sha256(requests.read_bytes()).hexdigest(), 'other questions')
    refuse(len(order) != STEPS[-1] or set(marks) != set(receipt['arms']) or 'stock' not in marks or set(receipt['arms']) | set(receipt['dropped']) != ARMS | {'stock'}, 'arms or count')
    texts = json.loads((run/'texts.json').read_text())
    refuse(any(sha256((run/a/'answers.jsonl').read_bytes()).hexdigest() != h for a, h in receipt['answers'].items()), 'answers changed after the run')
    refuse(any(set(m) != set(order) or any(type(v) is not bool for v in m.values()) for m in marks.values()), 'one mark for each question')
    refuse(texts['fault']['share'] <= receipt['limit'], 'the planted fault was not caught')
    rows = {a: [json.loads(x) for x in (run/a/'answers.jsonl').read_text().splitlines()] for a in marks}
    refuse(any(sorted(r['id'] for r in x) != sorted(order) for x in rows.values()), 'one answer for each question')
    said = {a: {r['id']: r['answer'] for r in x} for a, x in rows.items()}
    out = verdict(marks, order)
    for a, x in out['versions'].items():
        x.update(other_answers=sum(said[a][i] != said['stock'][i] for i in order))
    return out | dict(dropped_as_broken=receipt['dropped'], same_text=texts)


if __name__ == '__main__':
    print(json.dumps(main(*map(Path, sys.argv[1:])), indent=1))
