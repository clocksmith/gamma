"""PLAN.md's rule. usage: read.py RUN MARKS.json [RUN MARKS.json ...], the steps in order      or  read.py --test

A run is quick.py's folder with a folder for each arm and count.py's counts.json. MARKS is grade.py's {arm: {id: true or false}}.
"""
from hashlib import sha256
import json
from math import comb
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
PROMPTS, STEPS, MATCH, LEAD, GO, SAME = ('fast', 'one', 'fixed'), (32, 64, 128), 2, 8, 2, .10
ASKED = dict(fast='both.jsonl', one='one.jsonl', fixed='told.jsonl', lora='requests.jsonl')
ADAPTER = 'abc595b3adbe5b6480825929c02d70d9cc1a790aae7e188ee8299f4ab8cacce0'  # round 2's
ARMS = (*PROMPTS, 'lora')
CHIP, START = (.032, .25), 3.6  # a graphics chip's seconds for a token read and written, and to start an answer: ../../../NOT_RUN.md


def coin(won, lost):
    """How often a fair coin does as well as `won` of the questions that only one side got right."""
    n = won + lost
    return sum(comb(n, k) for k in range(won, n + 1)) / 2**n


def rule(n, right, only, saving):
    """right: how many each arm got. only: for each prompt, (LoRA alone, prompt alone). saving: for each prompt, the least share that the LoRA saves in any count."""
    if n not in STEPS:
        raise ValueError('not a step')
    lead = {a: right['lora'] - right[a] for a in PROMPTS}
    if any(x < -MATCH for x in lead.values()):
        return 'closed: a prompt gets more right'
    same = [a for a in PROMPTS if a == 'fixed' or saving[a] < SAME]
    if n == 64 and any(lead[a] < GO for a in same):
        return 'closed: a prompt does it for the same price'
    if n < 128:
        return 'go on'
    clear = lambda a: lead[a] >= LEAD and coin(*only[a]) <= .05
    return 'a teacher for cost' if all(map(clear, same)) else 'closed: no clear lead over a prompt of the same price'


def savings(counts, written, read, write, install):
    """The LoRA's saving against each prompt, in six counts. Tables are read once for each database, or for each question."""
    n, tables = len(counts), {x['database']: x['tables'] for x in counts}
    out = {a: {} for a in PROMPTS}
    for name, (r, w), start in (('processor', (read, write), 0), ('chip', CHIP, 0), ('chip, with its start', CHIP, START)):
        for way, table in (('once', sum(tables.values())), ('each time', sum(x['tables'] for x in counts))):
            total = {a: (table + sum(x[a] for x in counts)) * r + written[a] * w + start * n + (install * len(tables) if a == 'lora' else 0) for a in ARMS}
            for a in PROMPTS:
                out[a][f'{name}, tables {way}'] = round(1 - total['lora'] / total[a], 3)
    return out


def read(pairs):
    if len(pairs) > 3:
        raise ValueError('three steps at most')
    pinned, given = (dict(reversed(x.split()) for x in (HERE/name).read_text().splitlines()) for name in ('ANSWERS.sha256', 'ASK.sha256'))
    marks, written, counts, records, receipts, switched = {a: {} for a in ARMS}, dict.fromkeys(ARMS, 0), [], [], [], 0
    for step, (run, file) in enumerate(pairs, 1):
        found, here = json.loads(Path(file).read_text()), json.loads((Path(run)/'counts.json').read_text())
        for a in ARMS:
            path, receipt = Path(run)/a/'answers.jsonl', json.loads((Path(run)/a/'receipt.json').read_text())
            rows, digest = [json.loads(x) for x in path.read_text().splitlines()], sha256(path.read_bytes()).hexdigest()
            if not pinned[f'step-{step}/{a}'] == receipt['answers'] == digest:
                raise ValueError('not the answers whose hashes were published')
            asked = dict(requests=given[f'step-{step}/{ASKED[a]}'], data=given[f'step-{step}/requests.jsonl'], examples=given[f'step-{step}/examples.jsonl'] if a == 'fixed' else None, level='0', prefill=a != 'lora', adapter=ADAPTER if a == 'lora' else None, arm=a, device='cpu')
            if any(receipt[k] != v for k, v in asked.items()) or receipts and any(receipt[k] != receipts[0][k] for k in ('model', 'weights', 'modules', 'tokenizer')):
                raise ValueError(f'step {step} {a}: not asked as planned')
            if len(rows) != (32, 32, 64)[step - 1] or not {r['id'] for r in rows} == set(found[a]) == set(here) or set(found[a]) & set(marks[a]) or a != 'lora' and any(r['think']['started'] for r in rows):
                raise ValueError(f'step {step} {a}: not one whole step, answered as planned')
            marks[a] |= found[a]
            written[a] += sum(r['steps'] for r in rows)
            batches = [json.loads(x) for x in (Path(run)/a/'batches.jsonl').read_text().splitlines()]
            records += batches
            switched += len(batches) if a == 'lora' else 0
            receipts.append(receipt)
        counts += here.values()
    # one price for a token read with others and one for a token written, over all arms, so that no arm pays for how the runner reads
    price = sum(r['prefill_ns'] for r in records) / 1e9 / sum(r['shared_tokens'] for r in receipts), sum(r['decode_ns'] for r in records) / 1e9 / sum(r['steps'] + r['asked'] for r in records)
    install = sum(r['switch_ns'] for r in receipts if r['arm'] == 'lora') / 1e9 / switched  # on and off again, once a batch
    saved = savings(counts, written, *price, install)
    right, only = {a: sum(m.values()) for a, m in marks.items()}, {a: (sum(marks['lora'][i] and not marks[a][i] for i in marks[a]), sum(marks[a][i] and not marks['lora'][i] for i in marks[a])) for a in PROMPTS}
    n, least = len(marks['lora']), {a: min(x.values()) for a, x in saved.items()}
    return dict(questions=n, said=rule(n, right, only, least), right=right, only_lora_only_prompt=only, coin={a: round(coin(*x), 4) for a, x in only.items()},
                least_saving=least, savings=saved, seconds_for_a_token=dict(read=round(price[0], 4), written=round(price[1], 4), install=round(install, 3)), written=written)


def test():
    r = lambda n, lora, fast, one, fixed, only=(12, 4), one_saves=.05, fixed_saves=0.: rule(n, dict(lora=lora, fast=fast, one=one, fixed=fixed), dict.fromkeys(PROMPTS, only), dict(fast=.2, one=one_saves, fixed=fixed_saves))
    assert r(32, 26, 28, 20, 20) == 'go on' and r(32, 26, 29, 20, 20).startswith('closed: a prompt gets') and r(32, 26, 20, 20, 26) == 'go on'
    assert r(64, 52, 54, 50, 50) == 'go on' and r(64, 52, 50, 50, 51).startswith('closed: a prompt does') and r(64, 52, 50, 51, 40).startswith('closed: a prompt does') and r(64, 52, 50, 51, 40, one_saves=.12) == 'go on' and r(64, 52, 50, 50, 51, fixed_saves=.5).startswith('closed: a prompt does')
    assert r(128, 108, 110, 100, 100) == 'a teacher for cost' and r(128, 108, 111, 90, 90).startswith('closed: a prompt gets') and r(128, 108, 104, 101, 90).startswith('closed: no clear') and r(128, 108, 104, 100, 100, (18, 10)).startswith('closed: no clear')
    assert abs(coin(12, 4) - .0384) < 1e-4 and coin(0, 0) == 1
    s = savings([dict(database=0, tables=300, lora=17, fast=170, one=70, fixed=17)] * 2, dict.fromkeys(ARMS, 64), .044, .131, 0)
    assert set(s['fixed'].values()) == {0} and all(0 < s['one'][k] < s['fast'][k] < 1 for k in s['one']) and len(s['one']) == 6
    print('ok')


if __name__ == '__main__':
    a = sys.argv[1:]
    test() if a == ['--test'] else print(json.dumps(read(list(zip(a[::2], a[1::2]))), indent=1))
