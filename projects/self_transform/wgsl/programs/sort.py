"""PLAN.md's rule. usage: sort.py MARKS.json RUN. MARKS are run.mjs's, RUN is whole.py's folder. No question is named in what it prints."""
from hashlib import sha256
import json
from pathlib import Path
import sys

COUNT, DROP, ROOM, TEACH, CHOOSE, CUT = 32, 26, 22, 6, 8, 8
PLANNED = dict(arm='think', level='0.2', window=5120, answer_cap=1000, count=COUNT, shown=True, opened=False, thought_cap=5120, lanes=12, threads=6)


def kind(mark, said):
    """How an answer ended: right, cut before its end, broken (it doesn't compile) or wrong."""
    cut = not said['ended'] or said['think']['started'] and not said['think']['closed']
    return 'right' if mark['right'] else 'cut' if cut else 'wrong' if mark['compiled'] else 'broken'


def verdict(right, cut, broken, wrong):
    if right + cut + broken + wrong != COUNT:
        raise ValueError('32 answers')
    if right >= DROP:
        return ['dropped: a prompt is enough']
    if cut >= CUT:
        return ['nothing follows: the window is the limit']
    if right > ROOM:
        return ['nothing follows: too little room']
    return ['a skill to teach']*(broken >= TEACH) + ['mistakes of reasoning']*(wrong >= CHOOSE) or ['nothing follows: too mixed']


def read(marks, run):
    marks, run = json.loads(Path(marks).read_text())['think'], Path(run)/'think'
    raw, receipt = (run/'answers.jsonl').read_bytes(), json.loads((run/'receipt.json').read_text())
    said = {r['id']: r for r in map(json.loads, raw.splitlines())}
    if receipt['answers'] != sha256(raw).hexdigest() or len(raw.splitlines()) != len(said) or set(said) != set(marks) or any(receipt[k] != v for k, v in PLANNED.items()):
        raise ValueError('answers, receipt and marks do not belong together')
    ends = [kind(marks[i], r) for i, r in said.items()]
    count = {k: ends.count(k) for k in ('right', 'cut', 'broken', 'wrong')}
    total = lambda f: sum(map(f, said.values()))
    return dict(verdict=verdict(**count), **count, written=total(lambda r: r['steps']), read=total(lambda r: r['prompt_tokens']), thought=total(lambda r: r['think']['tokens']), seconds=round(receipt['serve_ns']/1e9))


if __name__ == '__main__':
    print(json.dumps(read(*sys.argv[1:]), indent=1))
