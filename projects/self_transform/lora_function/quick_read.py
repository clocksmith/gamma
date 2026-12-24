"""Sort one skill by QUICK.md's table. It claims nothing: a quick round only says what to try next.

usage: quick_read.py RUN MARKS.json PINS.sha256
RUN is the folder quick.py wrote. MARKS.json is the skill's own grader's output: for each arm of the round, true or false for every question id.
PINS.sha256 was published before the run. It names the questions, the examples, the LoRA's two files and every module of ours that the run
loads, and no other .py or .so. The skill's grader is pinned apart.
"""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import random
import sys

HERE = Path(__file__).resolve().parent
LANES, ARMS = 12, ['stock', 'strong', 'few', 'lora']  # in the order the arms take turns. A round leaves out `strong` or `few`, or neither
SHOWN = 'strong', 'few'  # stock with the solved examples
KEEP = {32: 6, 64: 8, 128: 12}  # questions in the round: the lead that keeps a LoRA
TIE = {32: 2, 64: 4, 128: 6}  # and the lead that earns it a larger round
LUCK = 0.05  # a lead also has to be this unlikely if each question on which the arms differ were a coin toss
LOCKED = json.loads((HERE/'state'/'evidence'/'stage2'/'stock-0.1'/'receipt.json').read_text())  # the same model as every bin run


def interval(gaps, draws=10_000):
    """The middle 95% of the mean step gap a question, over resamples of the questions."""
    rng = random.Random(0)
    means = sorted(sum(rng.choices(gaps, k=len(gaps))) / len(gaps) for _ in range(draws))
    return means[int(0.025 * draws)], means[int(0.975 * draws) - 1]


def luck(gained, lost):
    """How often a coin toss for each differing question gives the LoRA at least this many of them (McNemar's exact test, one side)."""
    differ = gained + lost
    return sum(comb(differ, k) for k in range(gained, differ + 1)) / 2**differ


def verdict(gained, lost, count, cheaper):
    """QUICK.md's rows, top to bottom."""
    if count not in KEEP:
        raise ValueError(f'{count} questions is not a round')
    lead = gained - lost
    if lead >= KEEP[count] and luck(gained, lost) <= LUCK:
        return 'keep'
    if lead >= -1 and cheaper:
        return 'keep, for cost'
    if lead >= TIE[count]:
        return f'tie: go to {count * 2}' if count * 2 in KEEP else 'tie at 128: the owner decides'
    return 'drop'


def load(folder, arm, arms, pins):
    """One arm's receipt and answers, once they are shown to be a whole run of the pinned files."""
    receipt = json.loads((folder/arm/'receipt.json').read_text())
    raw = (folder/arm/'answers.jsonl').read_bytes()
    lines = [json.loads(x) for x in raw.decode().splitlines()]
    said = {r['id']: r for r in lines}
    if (sha256(raw).hexdigest() != receipt['answers'] or not len(said) == len(lines) == receipt['count'] or sum(r['steps'] for r in lines) != receipt['steps']
            or sha256((folder/arm/'batches.jsonl').read_bytes()).hexdigest() != receipt['batches']):
        raise ValueError('the answers are not the ones this run recorded: ' + arm)
    parity = receipt['parity']
    want = dict(arm=arm, orders=[arms[n % len(arms):] + arms[:n % len(arms)] for n in range(-(-receipt['count'] // LANES))], lanes=LANES, threads=6, data=pins['requests.jsonl'],
                examples=pins['examples.jsonl'] if arm in SHOWN else None,
                adapter=pins['lora/adapter_model.safetensors'] if arm == 'lora' else None, adapter_config=pins['lora/adapter_config.json'] if arm == 'lora' else None,
                modules={k: v for k, v in pins.items() if k.endswith(('.py', '.so'))}, **{k: LOCKED[k] for k in ('model', 'tokenizer', 'torch')})
    wrong = [k for k, v in want.items() if receipt[k] != v]
    if type(parity['three_pass']) is not float or parity['three_pass'] != 0 or type(parity['cached']) is not float or not 0 < parity['cached'] < 1e-2 or (parity['lanes'], parity['positions']) != (2, 6):
        wrong.append('parity')
    if any(type(receipt[k]) is not int for k in ('steps', 'serve_ns', 'switch_ns')) or not 0 <= receipt['switch_ns'] < receipt['serve_ns']:
        wrong.append('time')
    gap, once = receipt.get('shared_gap'), receipt.get('shared_tokens')  # quick.py --share; a receipt from before it has neither
    if (type(gap) is not float or not 0 <= gap < 1e-2 or type(once) is not int or once < 1) if receipt.get('share') else (gap, once) != (None, None):
        wrong.append('shared')
    if wrong:
        raise ValueError(f"{arm} is not the pinned round: {', '.join(wrong)}")
    return receipt, said


def read(folder, marks, pins):
    # An arm that ran but has no marks is refused too, because the receipts name every arm in `orders`.
    arms = [a for a in ARMS if a in marks]
    if set(marks) != set(arms) or not {'stock', 'lora'} < set(arms):
        raise ValueError('a round needs stock, the LoRA and an arm with examples')
    receipts, said = {}, {}
    for arm in arms:
        receipts[arm], said[arm] = load(folder, arm, arms, pins)
    stock, lora = receipts['stock'], receipts['lora']
    alike = dict(lora=('prompts', 'level', 'prefill', 'window'), few=('level', 'prefill'), strong=())
    if (len({frozenset(x) for x in said.values()}) > 1 or any(stock[k] != receipts[a][k] for a in arms[1:] for k in alike[a])
            or any(len({json.dumps(r.get(k)) for r in receipts.values()}) > 1 for k in ('weights', 'answer_cap', 'count', 'share'))
            or any(receipts[a]['prompts'] == stock['prompts'] or receipts[a]['window'] <= stock['window'] for a in arms if a in SHOWN)
            or 'strong' in arms and (receipts['strong']['prefill'] is not False or float(receipts['strong']['level']) <= float(stock['level']))):
        raise ValueError('the arms are not one round')
    ids = set(said['stock'])
    if any(set(m) != ids or any(type(v) is not bool for v in m.values()) for m in marks.values()):
        raise ValueError('every question needs one true or false for each arm')

    def against(other):
        gained = sorted(i for i in ids if marks['lora'][i] and not marks[other][i])
        lost = sorted(i for i in ids if marks[other][i] and not marks['lora'][i])
        low, high = interval([said['lora'][i]['steps'] - said[other][i]['steps'] for i in sorted(ids)])
        cheaper = (2 * sum(marks['lora'].values()) >= len(ids) and high < 0 and lora['steps'] < receipts[other]['steps'] and lora['serve_ns'] < receipts[other]['serve_ns'])
        return dict(lead=len(gained) - len(lost), luck=luck(len(gained), len(lost)), gained=gained, lost=lost, step_gap=[low, high], cheaper=cheaper)
    # The rival is the best of the stock arms: more right, then fewer seconds. To be kept for cost, the LoRA must be cheaper than
    # each stock arm at most 1 behind the rival, or it could lose to plain stock and still pass because strong stock got one more right.
    right = {a: sum(m.values()) for a, m in marks.items()}
    others = [a for a in arms if a != 'lora']
    rival = max(others, key=lambda a: (right[a], -receipts[a]['serve_ns']))
    gaps = {a: against(a) for a in others}
    cheaper = all(gaps[a]['cheaper'] for a in gaps if right[rival] - right[a] <= 1)
    table = {a: dict(right=right[a], steps=r['steps'], seconds=round(r['serve_ns'] / 1e9, 1), switch_seconds=round(r['switch_ns'] / 1e9, 1),
                    thoughts=sum(x['think']['started'] for x in said[a].values()), cut_thoughts=sum(x['think']['started'] and not x['think']['closed'] for x in said[a].values()),
                    unfinished=sum(not x['ended'] for x in said[a].values())) for a, r in receipts.items()}
    best = gaps[rival]
    return dict(verdict=verdict(len(best['gained']), len(best['lost']), len(ids), cheaper), rival=rival, cheaper=cheaper, questions=len(ids), against=gaps, arms=table)


if __name__ == '__main__':
    pinned = {name.strip(): digest for digest, name in (line.split(maxsplit=1) for line in Path(sys.argv[3]).read_text().splitlines())}
    print(json.dumps(read(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()), pinned), indent=1))
