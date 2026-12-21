"""Swift rank 4 as compact files written into Inkling's stored weights, on questions rank 4 has already answered.

usage: write.py REQUESTS.jsonl OUT EDIT.stlr... --adapter FOLDER --count N
Runs from a copy of Swift's worker folder that also holds compact.py. For each batch of 12, every file is written in, answers and is
taken out, with the order turning by one each batch. Nothing of the adapter is loaded for a file: the file is the whole change. On
the first batch stock and rank 4 also run, as more.py ran them, to show this runner gives their locked replies. After each file,
every matrix it names must hold its bits from before, and at the end one hash over all 96 matrices must match the one at the start.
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
from brief import prepare
import compact
import cpu
from common import check, clock, inputs, log, sha, write
from inkling import TOKENIZER
from passes import Folded, qualify
import think

CAP = 400
SITES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear', 'o_proj.linear')


def same_objects(layers, stock):
    return all(x[k] is stock[i][k] for i, x in enumerate(layers) for k in x) and all(len(x) == len(stock[i]) for i, x in enumerate(layers))


def every(layers):
    """One hash over the bytes of all 96 matrices rank 4 touches."""
    h = sha256()
    for block in range(24):
        for site in SITES:
            h.update(layers[block][f'self_attn.{site}.weight'].contiguous().view(torch.int32).numpy().tobytes())
    return h.hexdigest()


class Written:
    """A compact file as a context: written in on entry, taken out on exit, its bits checked and both moves timed."""

    def __init__(self, layers, edit):
        self.layers, self.edit, self.ns, self.moved = layers, edit, 0, None

    def __enter__(self):
        self.before = compact.fingerprint(self.layers, self.edit)
        begin = clock()
        self.moved = compact.apply(self.layers, self.edit, +1)
        self.ns += clock() - begin
        installed = compact.fingerprint(self.layers, self.edit)
        self.unchanged = sum(installed[k] == self.before[k] for k in self.edit)
        check(self.moved['moved'] > 0 and self.unchanged < len(self.edit), 'the file changed nothing')
        return self

    def __exit__(self, *_):
        begin = clock()
        compact.apply(self.layers, self.edit, -1)
        self.ns += clock() - begin
        after = compact.fingerprint(self.layers, self.edit)
        check(all(after[k] == self.before[k] for k in self.edit), 'edit bits after undo')


class Teacher:
    """Rank 4 as more.py installs it."""

    def __init__(self, layers, pairs):
        self.change = adapter.Installed(layers, pairs)

    def __enter__(self):
        self.change.__enter__()
        return self

    def __exit__(self, *exc):
        self.change.__exit__(*exc)


class Nothing:
    def __enter__(self):
        return self

    def __exit__(self, *_):
        pass


@torch.inference_mode()
def execute(args):
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    rows = inputs(args.requests)[:args.count]
    check(len(rows) == args.count, 'count')
    prepared = prepare(tok, rows, 'full')
    edits = {p.stem: (p, compact.unpack(p.read_bytes())) for p in args.edits}
    check(len(edits) == len(args.edits) and not {'stock', 'r4'} & set(edits), 'edit names')
    check(all(site in SITES for e in edits.values() for _, site in e[1]), 'a file names a matrix rank 4 does not touch')
    args.output.mkdir(mode=0o700)
    model = Folded(root)
    stock = [dict(x) for x in model.layers]
    start = every(model.layers)
    pairs = adapter.load(args.adapter, 4)
    turns = {name: Written(model.layers, edit) for name, (_, edit) in edits.items()}
    parity = {'stock': qualify(model, tok, rows)}
    for name in edits:
        with Written(model.layers, edits[name][1]):
            parity[name] = qualify(model, tok, rows)
        check(same_objects(model.layers, stock) and every(model.layers) == start, 'undo after the check ' + name)
    for name in (*edits, 'stock', 'r4'):
        (args.output/name).mkdir(mode=0o700)
    names, spent, orders = list(edits), dict.fromkeys(edits, 0), []
    for turn, n in enumerate(range(0, len(prepared), think.LANES)):
        batch = prepared[n:n + think.LANES]
        k = turn % len(names)
        orders.append(names[k:] + names[:k])
        for name in orders[-1]:
            begin = clock()
            with turns[name]:
                record = think.serve(model, tok, batch, CAP, special, args.output/name)
            spent[name] += clock() - begin
            check(same_objects(model.layers, stock), 'undo ' + name)
            log(args.output/name/'batches.jsonl', record)
            print(name, 'completed', n + len(batch), len(prepared), 'steps', record['steps'], flush=True)
        if turn == 0:
            for name, change in (('stock', Nothing()), ('r4', Teacher(model.layers, pairs))):
                with change:
                    log(args.output/name/'batches.jsonl', think.serve(model, tok, batch, CAP, special, args.output/name))
                check(same_objects(model.layers, stock), 'undo ' + name)
                print(name, 'replayed the first batch', flush=True)
    check(every(model.layers) == start, 'bytes after undo')
    for name, (path, edit) in edits.items():
        write(args.output/name/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=name, level='0.2', cap=CAP, lanes=think.LANES, threads=6,
            count=len(rows), data=sha(args.requests), calls=sha(args.output/name/'calls.jsonl'), worker=sha(__file__),
            compact=sha(compact.__file__), decoder=sha(think.__file__), edit_sha=sha256(path.read_bytes()).hexdigest(),
            edit_bytes=path.stat().st_size, matrices=len(edit), directions=sum(len(v[0]) for v in edit.values()),
            weights_moved=turns[name].moved['moved'], weights_left_off_grid=turns[name].moved['off_grid'], unchanged=turns[name].unchanged,
            parity=parity[name],
            serve_ns=spent[name], switch_ns=turns[name].ns, orders=orders, weights=start, cpu_seconds=time.process_time()))
    write(args.output/'receipt.json', dict(
        stock_parity=parity['stock'], adapter=sha(args.adapter/'adapter_model.safetensors'), weights=start, worker=sha(__file__),
        files={str(p.relative_to(args.output)): sha(p) for p in sorted(args.output.rglob('*.jsonl')) if p.name != 'private.jsonl'}))
    print('done: every matrix holds its original bytes', flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('requests', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('edits', nargs='+', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--count', type=int, required=True)
    execute(p.parse_args())
