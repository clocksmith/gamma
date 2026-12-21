"""Several ways to answer the same ledgers, taking turns batch by batch in one process, so their serving seconds share the same hours.

usage: cost.py OUT QUESTIONS.jsonl ARM... --adapter FOLDER [--shots SHOTS.jsonl] --window N --answer N
An arm is a thinking level, an optional sentence added to the request, optional solved ledgers placed before it, and an optional part of
the adapter (as parts.py names them). For every batch of 12 each arm answers in turn; a part goes in before its batch and comes out after,
and its install and removal are timed and charged to it. The order of the arms turns by one each batch, so no arm always goes first.
Runs from the folder that holds ceam/ask.py.
"""
import argparse
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import adapter
import ask
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER
from parts import keep, select

BRIEF = '\nThink in under 30 words.'
# name: (thinking level, sentence added to the request, solved ledgers first, part of the adapter installed)
ARMS = {'stock-think': ('0.2', '', False, None), 'core-think': ('0.2', '', False, 'core'), 'stock-0.1': ('0.1', '', False, None),
        'stock-brief': ('0.2', BRIEF, False, None), 'fewshot': ('0', '', True, None)}


def shown(shots):
    """The solved ledgers as text placed before the question, each with its correct reply."""
    parts = [f'Solved example {n}:\n\n{s["ask"]}\n\nCorrect reply:\n{s["reply"]}' for n, s in enumerate(shots, 1)]
    return 'Solved examples come first, then the ledger to answer.\n\n' + '\n\n'.join(parts) + '\n\nNow answer this ledger:\n\n'


def request(row, arm, shots):
    level, extra, solved, _ = ARMS[arm]
    return dict(row, ask=(shown(shots) if solved else '') + row['ask'] + extra), level


def rotation(arms, batch):
    """The arms in the order they answer this batch: the list turned left by the batch number."""
    k = batch % len(arms)
    return list(arms[k:]) + list(arms[:k])


def marks(special, level):
    """No token equals -1, so at level 0 no lane enters the thinking stage."""
    return special if level != '0' else [-1, *special[1:]]


class Turn:
    """Install a part for one batch and take it out after, timing both."""

    def __init__(self, layers, pairs, part):
        self.layers, self.pairs, self.part, self.ns = layers, pairs, part, 0

    def __enter__(self):
        if self.part:
            begin = clock()
            self.installed = adapter.Installed(self.layers, self.pairs, keep(self.part))
            self.installed.__enter__()
            self.ns += clock() - begin
        return self

    def __exit__(self, *exc):
        if self.part:
            begin = clock()
            self.installed.__exit__(*exc)
            self.ns += clock() - begin


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    check(len(set(args.arms)) == len(args.arms) and set(args.arms) <= set(ARMS), 'arms')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.questions.read_text().splitlines()]
    shots = [json.loads(x) for x in args.shots.read_text().splitlines()] if args.shots else []
    check(not any(ARMS[a][2] for a in args.arms) or len(shots) > 0, 'solved ledgers')
    prepared = {}
    for arm in args.arms:
        prepared[arm] = [(r['id'], ask.prompt(tok, *request(r, arm, shots), args.window, args.answer)) for r in rows]
        print(arm, len(rows), 'questions, longest prompt', max(len(p) for _, p in prepared[arm]), flush=True)
    if args.count:
        return
    pairs = adapter.load(args.adapter, ask.SITES)
    parts = sorted({ARMS[a][3] for a in args.arms if ARMS[a][3]})
    kept = select(parts, pairs) if parts else {}
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    turns = {a: Turn(model.layers, pairs, ARMS[a][3]) for a in args.arms}
    parity = {}
    for arm in args.arms:
        (args.output/arm).mkdir(mode=0o700)
        with Turn(model.layers, pairs, ARMS[arm][3]):
            parity[arm] = passes.qualify(model, tok, checks)
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo after the check ' + arm)
    spent = dict.fromkeys(args.arms, 0)
    orders = []
    for n in range(0, len(rows), generate.LANES):
        orders.append(rotation(args.arms, n // generate.LANES))
        for arm in orders[-1]:
            begin = clock()
            with turns[arm]:
                record = generate.serve(model, tok, prepared[arm][n:n + generate.LANES], marks(special, ARMS[arm][0]), args.output/arm)
            spent[arm] += clock() - begin
            check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo ' + arm)
            log(args.output/arm/'batches.jsonl', record)
            print(arm, 'completed', min(n + generate.LANES, len(rows)), len(rows), 'seconds', round(spent[arm] / 1e9, 2), 'steps', record['steps'],
                  flush=True)
    for arm in args.arms:
        level, extra, solved, part = ARMS[arm]
        out = args.output/arm
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=arm, level=level, added=extra, solved=len(shots) if solved else 0,
            shots=sha(args.shots) if solved else None, part=part, pairs=len(kept[part]) if part else 0, of=len(pairs),
            adapter=sha(args.adapter/'adapter_model.safetensors') if part else None, window=args.window, answer_cap=args.answer,
            count=len(rows), data=sha(args.questions), answers=sha(out/'answers.jsonl'), worker=sha(__file__), decoder=sha(generate.__file__),
            threads=6, lanes=generate.LANES, parity=parity[arm], serve_ns=spent[arm], switch_ns=turns[arm].ns, cpu_seconds=time.process_time(),
            orders=orders))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('arms', nargs='+')
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--shots', type=Path)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--count', action='store_true')
    execute(p.parse_args())
