"""The bin questions of state/PLAN.md, several arms taking turns batch by batch in one process, as in cost.py.

usage: bins.py OUT REQUESTS.jsonl ARM... --adapter FOLDER --window N --answer N [--swift FOLDER] [--file EDIT.stlr] [--count]
An arm is an effort level, an optional sentence added to the question, and what is in the weights: nothing, the #3 adapter, Swift
rank 4, or a compact file written into the stored weights. The prompt is the one the author's chat template renders: their system
message, then the effort level, then the question. The order of the arms turns by one each batch. Runs from the folder that holds
cost.py and ceam/ask.py, with compact.py and Swift's adapter.py as swift_adapter.py.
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
import compact
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from cost import BRIEF, marks, rotation
from inkling import TOKENIZER

SITES = [s for s in adapter.SITES if s != 'o_proj.gate_proj']
# name: (effort level written in the prompt, sentence added to the question, what is in the weights)
ARMS = {'stock-0': ('0', '', None), 'stock-0.1': ('0.1', '', None), 'stock-0.2': ('0.2', '', None), 'state-0.1': ('0.1', '', 'state'),
        'stock-brief': ('0.1', BRIEF, None), 'stock-0.05': ('0.05', '', None), 'swift-0.1': ('0.1', '', 'swift'),
        'file-0.1': ('0.1', '', 'file')}
# Swift's short names to the engine weights.
SWIFT = {'wq_du': 'q_proj.linear', 'wk_dv': 'k_proj.linear', 'wv_dv': 'v_proj.linear', 'wo_ud': 'o_proj.linear'}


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


def swift_pairs(folder):
    import swift_adapter
    return {(block, SWIFT[site]): v for (block, site), v in swift_adapter.load(folder, 4).items()}


class Written:
    """A compact file written into the stored weights on entry and taken out on exit, its bits checked."""

    def __init__(self, layers, edit):
        self.layers, self.edit, self.moved = layers, edit, None

    def __enter__(self):
        self.before = compact.fingerprint(self.layers, self.edit)
        self.moved = compact.apply(self.layers, self.edit, +1)
        installed = compact.fingerprint(self.layers, self.edit)
        check(self.moved['moved'] > 0 and any(installed[k] != self.before[k] for k in self.edit), 'the file changed nothing')
        return self

    def __exit__(self, *_):
        compact.apply(self.layers, self.edit, -1)
        after = compact.fingerprint(self.layers, self.edit)
        check(all(after[k] == self.before[k] for k in self.edit), 'edit bits after undo')


def every(layers):
    """One hash over the bytes of every attention matrix any arm can touch."""
    h = sha256()
    for block in range(24):
        for site in SITES:
            h.update(layers[block][f'self_attn.{site}.weight'].contiguous().view(torch.int32).numpy().tobytes())
    return h.hexdigest()


class Turn:
    """One arm's change in for one batch and out after, timed. `make` builds the change, or is None for stock."""

    def __init__(self, make):
        self.make, self.ns, self.moved = make, 0, None

    def __enter__(self):
        if self.make:
            begin = clock()
            self.change = self.make()
            self.change.__enter__()
            self.ns += clock() - begin
        return self

    def __exit__(self, *exc):
        if self.make:
            begin = clock()
            self.change.__exit__(*exc)
            self.ns += clock() - begin
            self.moved = getattr(self.change, 'moved', None)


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
    kinds = {ARMS[a][2] for a in args.arms}
    check(('swift' in kinds) == bool(args.swift) and ('file' in kinds) == bool(args.file), 'an arm and its weights go together')
    pairs = adapter.load(args.adapter, SITES)
    teacher = swift_pairs(args.swift) if args.swift else None
    edit = compact.unpack(args.file.read_bytes()) if args.file else None
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    start = every(model.layers)
    makers = {None: None, 'state': lambda: adapter.Installed(model.layers, pairs), 'swift': lambda: adapter.Installed(model.layers, teacher),
              'file': lambda: Written(model.layers, edit)}
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    turns = {a: Turn(makers[ARMS[a][2]]) for a in args.arms}
    parity = {}
    for a in args.arms:
        (args.output/a).mkdir(mode=0o700)
        with Turn(makers[ARMS[a][2]]):
            parity[a] = passes.qualify(model, tok, checks)
        check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x) and every(model.layers) == start, 'undo after the check ' + a)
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
    check(every(model.layers) == start, 'bytes after undo')
    for a in args.arms:
        level, extra, on = ARMS[a]
        out = args.output/a
        source = {'state': args.adapter/'adapter_model.safetensors', 'swift': args.swift and args.swift/'adapter_model.safetensors', 'file': args.file}.get(on)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, level=level, added=extra, adapter_in=on,
            adapter=sha(source) if on else None, weights_moved=turns[a].moved, weights=start, window=args.window, answer_cap=args.answer, count=len(rows),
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
    p.add_argument('--swift', type=Path)
    p.add_argument('--file', type=Path)
    p.add_argument('--count', action='store_true')
    execute(p.parse_args())
