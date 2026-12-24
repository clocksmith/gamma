"""Development evidence only. Which signals that were saved with written answers point at the wrong ones?

The first character draw (char/RESULT.md), answered by stock Inkling after a thought: 240 answers, 41 wrong. No token scores were saved, so
this covers only the length of the thought, whether it was cut off, and whether the answer given at once was the same. No model is run.
usage: python3 saved_written.py LORA_FUNCTION_FOLDER KEY.json
"""
import json
import sys
from pathlib import Path

import numpy as np

from compare import cross, report

sys.path.insert(0, sys.argv[1] + '/char')
import grade  # noqa: E402

lines = lambda p: [json.loads(x) for x in Path(p).read_text().splitlines()]
key = json.loads(Path(sys.argv[2]).read_text())
folder = Path(sys.argv[1])/'char/evidence/stock1'
after, once = lines(folder/'think/answers.jsonl'), {r['id']: r for r in lines(folder/'direct/answers.jsonl')}


def value(text):
    try:
        v = json.loads(text)
    except ValueError:
        return text.strip()
    return next(iter(v.values())) if isinstance(v, dict) and len(v) == 1 else v


wrong = np.array([not grade.right(r['answer'], key[r['id']]['answer'])[0] for r in after])
thought = np.array([r['think']['tokens'] for r in after], float)
cut = np.array([not r['think']['closed'] for r in after])
other = np.array([str(value(once[r['id']]['answer'])) != str(value(r['answer'])) for r in after])
op, size, kind = zip(*(r['id'].rsplit('-', 2) for r in after))
size, op = np.array(size, float), np.array(op)
cells = np.array([f'{a}-{int(b)}' for a, b in zip(op, size)])
length = np.array([r['answer_tokens'] for r in after], float)
if __name__ == '__main__':
    print('right', int((~wrong).sum()), 'cut thoughts', int(cut.sum()), 'of them wrong', int((cut & wrong).sum()))
    ordinary = np.c_[np.log1p(thought), cut, length, size]
    report('characters after a thought', wrong, cells, {
        'text length alone': size, 'thought length': thought, 'cut, then thought length': cut*1e6 + thought,
        'differs from the answer at once, then thought length': other*1e4 + thought,
        'thought length and simple counts, fitted': cross(ordinary, wrong, op),
    }, 'thought length')
