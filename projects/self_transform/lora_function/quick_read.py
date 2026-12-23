"""Sort one skill by QUICK.md's table. It claims nothing: a quick round only says what to try next.

usage: quick_read.py RUN MARKS.json
RUN is the folder quick.py wrote. MARKS.json is the skill's own grader's output: for each arm, true or false for every question id.
"""
from hashlib import sha256
import json
from pathlib import Path
import random
import sys

KEEP = {32: 6, 64: 8, 128: 12}  # questions: the lead that a LoRA no better than stock reaches at most about 4% of the time, if they differ on a quarter
TIE = {32: 2, 64: 4, 128: 6}


def interval(gaps, draws=10_000):
    """The middle 95% of the mean step gap a question, over resamples of the questions."""
    rng = random.Random(0)
    means = sorted(sum(rng.choices(gaps, k=len(gaps))) / len(gaps) for _ in range(draws))
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def verdict(lead, count, cheaper):
    """QUICK.md's rows, top to bottom."""
    if count not in KEEP:
        raise ValueError(f'{count} questions is not a round')
    if lead >= KEEP[count]:
        return 'keep'
    if lead >= -1 and cheaper:
        return 'keep, for cost'
    if lead >= TIE[count]:
        return f'tie: go to {count * 2}' if count * 2 in KEEP else 'tie at 128: the owner decides'
    return 'drop'


def load(folder, arm):
    receipt = json.loads((folder/arm/'receipt.json').read_text())
    raw = (folder/arm/'answers.jsonl').read_bytes()
    said = {r['id']: r for r in map(json.loads, raw.decode().splitlines())}
    if sha256(raw).hexdigest() != receipt['answers'] or len(said) != receipt['count'] or sum(r['steps'] for r in said.values()) != receipt['steps']:
        raise ValueError('the answers are not the ones this run recorded: ' + arm)
    return receipt, said


def read(folder, marks):
    (stock, a), (lora, b) = load(folder, 'stock'), load(folder, 'lora')
    same = ('data', 'prompts', 'weights', 'level', 'window', 'answer_cap', 'count', 'orders', 'worker', 'decoder', 'installer', 'model')
    if stock['adapter'] is not None or not lora['adapter'] or any(stock[k] != lora[k] for k in same):
        raise ValueError('the arms are not one round')
    if set(marks) != {'stock', 'lora'} or any(set(m) != set(a) or any(type(v) is not bool for v in m.values()) for m in marks.values()) or set(a) != set(b):
        raise ValueError('every question needs one true or false for each arm')
    gained = sorted(i for i in a if marks['lora'][i] and not marks['stock'][i])
    lost = sorted(i for i in a if marks['stock'][i] and not marks['lora'][i])
    low, high = interval([b[i]['steps'] - a[i]['steps'] for i in sorted(a)])
    lead = len(gained) - len(lost)
    arms = {n: dict(right=sum(marks[n].values()), steps=r['steps'], seconds=round(r['serve_ns'] / 1e9, 1), thoughts=sum(x['think']['started'] for x in said.values()),
                    unfinished=sum(not x['ended'] for x in said.values())) for n, r, said in (('stock', stock, a), ('lora', lora, b))}
    return dict(verdict=verdict(lead, len(a), high < 0), questions=len(a), lead=lead, gained=gained, lost=lost, step_gap=[low, high], arms=arms)


if __name__ == '__main__':
    print(json.dumps(read(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text())), indent=1))
