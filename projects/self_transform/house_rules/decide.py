"""Checks the runs against each other and applies PLAN.md's rules for the LoRA. usage: decide.py AUTHOR KEY.json ANSWERS HASHES

ANSWERS holds step-1/once, step-1/lora-once and step-1/thinks, and later step-2 and step-3 with lora-once and thinks each. HASHES is
ANSWERS.sha256, published before. read.py marks one run and checks it against itself: it takes any adapter and any set of arms.
This adds what one run can't show: the arms each run has to hold, one model and runner in all of them, one trained adapter whose
hash was published, stock's answers asked again, which arm is the bar, and the rule. It prints counts, never which message was right.
"""
from contextlib import redirect_stdout
from io import StringIO
import json
from math import comb
from pathlib import Path
import sys

import read
from read import SIZES, hashes, marked, need

FIRST, AGAIN, THINKS = ('facts', 'lora', 'rules', 'rules_shown', 'short', 'short_shown'), ('lora', 'rules', 'short'), ('rules_shown_thinks', 'short_shown_thinks')
ONCE, LEVEL, SQL, TRAINED = 'short_shown', 'short_shown_thinks', 'abc595b3', 'lora-train/trained/lora/'  # RESULT.md: which arms go on when two are level


def rule(size, lora, bar, once):
    """PLAN.md, step 3, after `size` messages. Each argument is the set of messages that arm got right; `once` is the best prompt at once.

    The LoRA is clearly ahead when it has at least 8 more right and a coin toss does as well at most 1 time in 20: of the messages
    that only one of the two got right, the LoRA's share is as large by chance at most that often (exact, one-sided).
    """
    wins, losses = len(lora - once), len(once - lora)
    chance = sum(comb(wins + losses, k) for k in range(wins, wins + losses + 1)) / 2 ** (wins + losses)
    if len(bar) - len(lora) > 2:
        said = 'closed: more than 2 behind the bar'
    elif size < 128:
        said = 'go on'
    else:
        said = 'holds: a LoRA worth replacing' if wins - losses >= 8 and chance <= .05 else 'closed: not clearly ahead of the best prompt at once'
    return dict(said=said, wins=wins, losses=losses, chance=round(chance, 4))


def main(author, key, root, published):
    sys.path.insert(0, str(author))
    import desk
    pinned, answer, seen, base = hashes(published), json.loads(key.read_text()), {}, []

    def load(name, arms, sql):
        """One run: exactly these arms, read.py's own checks and marks, the first run's model and runner, and the right LoRA."""
        need((root/name).is_dir() and sorted(x.name for x in (root/name).iterdir() if x.is_dir()) == sorted(arms), f'{name}: its arms are not {sorted(arms)}')
        with redirect_stdout(StringIO()) as printed:
            read.main(author, key, root/name, published)
        table = json.loads(printed.getvalue())
        for a in arms:
            receipt = json.loads((root/name/a/'receipt.json').read_text())
            base.append(receipt)
            need(all(receipt[k] == base[0][k] for k in ('model', 'weights', 'modules', 'tokenizer')), f'{name}/{a}: another model or runner than the first run')
            rows = {r['id']: r for r in map(json.loads, (root/name/a/'answers.jsonl').read_text().splitlines())}
            right = {i for i, r in rows.items() if marked(desk, a, r['answer']) == answer[i]}
            need(a not in table or table[a]['right'] == len(right), f'{name}/{a}: read.py counts otherwise')
            seen[name, a] = receipt, rows, right
        receipt = seen[name, 'lora'][0]
        if sql:
            need(receipt['adapter'].startswith(SQL), f'{name}: its LoRA is not the one for SQL')
        else:
            need(receipt['adapter'] == pinned.get(TRAINED + 'adapter_model.safetensors') and receipt['adapter_config'] == pinned.get(TRAINED + 'adapter_config.json'),
                 f'{name}: not the trained LoRA whose hash was published')

    def cost(names):
        """What the arm wrote, and what it read: each message's own part, and the part that all its messages share, read once in every run."""
        rows = [r for n in names for r in seen[n][1].values()]
        return dict(written=sum(r['steps'] for r in rows), read_each=sum(r['prompt_tokens'] - r['shared_tokens'] for r in rows), read_once=sum(seen[n][0]['shared_tokens'] for n in names))

    load('step-1/once', FIRST, True)
    load('step-1/lora-once', AGAIN, False)
    plain = lambda row: {k: v for k, v in row.items() if k != 'wall_ns'}  # every field but the time it took
    for a in ('rules', 'short'):
        old, new = seen['step-1/once', a][1], seen['step-1/lora-once', a][1]
        need(old.keys() == new.keys(), f'{a}: asked other messages again')
        other = sum(plain(old[i]) != plain(new[i]) for i in old)
        need(not other, f'{a}: {other} of 32 answers came out otherwise than in step 1, so the runs cannot be compared')
    out, got, bar, size = dict(after={}), {a: set() for a in ('lora', 'bar', ONCE, 'facts')}, None, 0
    used = {a: [] for a in got}
    for step, more in SIZES.items():
        here = f'{step}/once' if step == 'step-1' else f'{step}/lora-once'
        if step != 'step-1':
            if not (root/step/'lora-once').exists():
                break
            load(here, (ONCE, 'facts', 'lora'), False)
        for a, name in (('lora', f'{step}/lora-once'), (ONCE, here), ('facts', here)):
            got[a] |= seen[name, a][2]
            used[a].append((name, a))
        size += more
        if not (root/step/'thinks').exists():
            out['after'][size] = dict(lora=len(got['lora']), short_shown=len(got[ONCE]), facts=len(got['facts']), said='the bar is not read yet')
            break
        load(f'{step}/thinks', (*THINKS, 'lora') if step == 'step-1' else (bar, 'stock', 'lora'), True)
        if step == 'step-1':
            right = {a: len(seen['step-1/thinks', a][2]) for a in THINKS}
            bar = LEVEL if len(set(right.values())) == 1 else max(right, key=right.get)
            out['thoughts'], out['bar_arm'] = right, bar
        got['bar'] |= seen[f'{step}/thinks', bar][2]
        used['bar'].append((f'{step}/thinks', bar))
        out['after'][size] = dict(lora=len(got['lora']), bar=len(got['bar']), short_shown=len(got[ONCE]), facts=len(got['facts']),
                                  no_better_than_facts=len(got['lora']) <= len(got['facts']), **rule(size, got['lora'], got['bar'], got[ONCE]))
        if out['after'][size]['said'] != 'go on':
            break
    thought = [r for n in used['bar'] for r in seen[n][1].values()]
    out['bar_thoughts'] = dict(started=sum(r['think']['started'] for r in thought), unclosed=sum(r['think']['started'] and not r['think']['closed'] for r in thought), cut=sum(not r['ended'] for r in thought))
    out['cost'] = {a: cost(names) for a, names in used.items() if names}
    out['checked'] = f'{len(base)} receipts: one model and runner, the published trained LoRA, and short and rules answered as in step 1'
    print(json.dumps(out, indent=1))


if __name__ == '__main__':
    main(*(Path(x).resolve() for x in sys.argv[1:]))
