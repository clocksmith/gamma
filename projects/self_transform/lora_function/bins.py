"""The bin questions of state/PLAN.md, several arms taking turns batch by batch in one process, as in cost.py.

usage: bins.py OUT REQUESTS.jsonl ARM... --adapter FOLDER --window N --answer N [--count]
An arm is an effort level, an optional sentence added to the question, and whether the #3 adapter is in. The prompt is the one the
author's chat template renders: their system message, then the effort level, then the question. The order of the arms turns by one each
batch. Runs from the folder that holds cost.py and ceam/ask.py.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import adapter
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from cost import BRIEF, marks, rotation
from inkling import TOKENIZER

SITES = [s for s in adapter.SITES if s != 'o_proj.gate_proj']
# name: (effort level written in the prompt, sentence added to the question, adapter in)
ARMS = {'stock-0': ('0', '', False), 'stock-0.1': ('0.1', '', False), 'stock-0.2': ('0.2', '', False), 'state-0.1': ('0.1', '', True),
        'stock-brief': ('0.1', BRIEF, False), 'stock-0.05': ('0.05', '', False)}


def text(row, arm):
    level, extra, _ = ARMS[arm]
    system, user = row['messages']
    check(system['role'] == 'system' and user['role'] == 'user', 'roles ' + row['id'])
    return ('<|message_system|><|content_text|>' + system['content'] + think.END
            + '<|message_system|><|content_text|>Thinking effort level: ' + level + think.END
            + '<|message_user|><|content_text|>' + user['content'] + extra + think.END + think.MODEL)


def prompt(tok, row, arm, window, most):
    words = text(row, arm)
    ids = tok.encode(words, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == words and len(ids) + most + 6 <= window, 'prompt ' + row['id'])
    return ids


class Turn:
    """The whole adapter in for one batch and out after, timed."""

    def __init__(self, layers, pairs, on):
        self.layers, self.pairs, self.on, self.ns = layers, pairs, on, 0

    def __enter__(self):
        if self.on:
            begin = clock()
            self.installed = adapter.Installed(self.layers, self.pairs)
            self.installed.__enter__()
            self.ns += clock() - begin
        return self

    def __exit__(self, *exc):
        if self.on:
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
    rows = [json.loads(x) for x in args.requests.read_text().splitlines()]
    prepared = {a: [(r['id'], prompt(tok, r, a, args.window, args.answer)) for r in rows] for a in args.arms}
    for a in args.arms:
        print(a, len(rows), 'questions, longest prompt', max(len(p) for _, p in prepared[a]), flush=True)
    if args.count:
        return
    pairs = adapter.load(args.adapter, SITES)
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    turns = {a: Turn(model.layers, pairs, ARMS[a][2]) for a in args.arms}
    parity = {}
    for a in args.arms:
        (args.output/a).mkdir(mode=0o700)
        with Turn(model.layers, pairs, ARMS[a][2]):
            parity[a] = passes.qualify(model, tok, checks)
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo after the check ' + a)
    spent, orders = dict.fromkeys(args.arms, 0), []
    for n in range(0, len(rows), generate.LANES):
        orders.append(rotation(args.arms, n // generate.LANES))
        for a in orders[-1]:
            begin = clock()
            with turns[a]:
                record = generate.serve(model, tok, prepared[a][n:n + generate.LANES], marks(special, ARMS[a][0]), args.output/a)
            spent[a] += clock() - begin
            check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo ' + a)
            log(args.output/a/'batches.jsonl', record)
            print(a, 'completed', min(n + generate.LANES, len(rows)), len(rows), 'seconds', round(spent[a] / 1e9, 2), 'steps', record['steps'],
                  flush=True)
    for a in args.arms:
        level, extra, on = ARMS[a]
        out = args.output/a
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=level, added=extra, adapter_in=on,
            adapter=sha(args.adapter/'adapter_model.safetensors') if on else None, window=args.window, answer_cap=args.answer, count=len(rows),
            data=sha(args.requests), answers=sha(out/'answers.jsonl'), worker=sha(__file__), decoder=sha(generate.__file__), threads=6,
            lanes=generate.LANES, parity=parity[a], serve_ns=spent[a], switch_ns=turns[a].ns, cpu_seconds=time.process_time(), orders=orders,
            prompts=sha256(''.join(map(str, (p for _, p in prepared[a]))).encode()).hexdigest()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('arms', nargs='+')
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--count', action='store_true')
    execute(p.parse_args())
