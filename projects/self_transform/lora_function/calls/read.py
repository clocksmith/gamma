"""PLAN.md's rule on the marks. No model. usage: read.py RUN MARKS_FOLDER, which holds one ARM.json from grade.mjs for each arm."""
import json
from pathlib import Path
import sys

AT_ONCE = ('bare', 'three', 'short', 'short3', 'full3')
ARMS = (*AT_ONCE, 'think')


def verdict(right, thought):
    """`thought` is all the thinking tokens of the arm that thinks. It counts as cheap at 30 a request or fewer."""
    cheap = AT_ONCE + (('think',) if thought <= 30 * 48 else ())
    best, most = max(right.values()), max(right[a] for a in cheap)
    if most >= 43 and most >= best - 2:
        return 'stop: stock already does the job'
    if best < 36:
        return 'look at the questions first'
    return 'there is room: ask the owner whether to train'


def table(run, marks):
    out = {}
    for a in ARMS:
        got, receipt = json.loads((marks/f'{a}.json').read_text()), json.loads((run/a/'receipt.json').read_text())
        rows = [json.loads(x) for x in (run/a/'answers.jsonl').read_text().splitlines()]
        if len(got) != 48 or {r['id'] for r in rows} != set(got) or receipt['count'] != 48:
            raise ValueError('not the 48 questions: ' + a)
        out[a] = dict(right=sum(m['right'] for m in got.values()), steps=sum(r['steps'] for r in rows), thought=sum(r['thought_tokens'] for r in rows), written=sum(r['answer_tokens'] for r in rows),
                      cut=sum(not r['ended'] for r in rows), seconds=round(receipt['serve_ns']/1e9), opening_tokens=receipt['opening_tokens'], opening_seconds=round(receipt['opening_ns']/1e9), opening_bytes=receipt['opening_bytes'])
    return out


if __name__ == '__main__':
    found = table(Path(sys.argv[1]), Path(sys.argv[2]))
    print(json.dumps(dict(arms=found, verdict=verdict({a: r['right'] for a, r in found.items()}, found['think']['thought'])), indent=1))
