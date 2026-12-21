"""Two solved ledgers for the prompt, from a fresh draw: the first with an answer and the first without, in file order.

usage: shots.py REQUESTS.jsonl KEY.json SHOTS.jsonl
Each row keeps the drawn request and adds its correct reply in the two-line form the questions ask for.
"""
import json
from pathlib import Path
import sys


def reply(case):
    return f'ANSWER: {case["answer"]}\nEVIDENCE: ' + (', '.join(case['evidence']) if case['answer'] != 'U' else 'NONE')


def pick(rows, key):
    first = [next(r for r in rows if key[r['id']]['answerable'] is want) for want in (True, False)]
    return [dict(id=r['id'], ask=r['ask'], reply=reply(key[r['id']])) for r in first]


if __name__ == '__main__':
    rows = [json.loads(x) for x in Path(sys.argv[1]).read_text().splitlines()]
    key = json.loads(Path(sys.argv[2]).read_text())
    Path(sys.argv[3]).write_text(''.join(json.dumps(r) + '\n' for r in pick(rows, key)))
