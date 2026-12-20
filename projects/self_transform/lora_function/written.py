"""Answers at once with a compact edit written into the stored weights, then takes it out and checks every bit came back.

usage: written.py OUT QUESTIONS.jsonl EDIT.stlr... --window N --answer N. Runs from the folder that holds ceam/ask.py and compact.py.
Each edit runs alone, in the order given. Nothing of the adapter is loaded: the file is the whole change.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import ask
import compact
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER


def same_objects(layers, stock):
    """Every stored tensor is still the one that was loaded: an edit writes in place and never swaps a matrix."""
    return all(x[k] is stock[i][k] for i, x in enumerate(layers) for k in x) and all(len(x) == len(stock[i]) for i, x in enumerate(layers))


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    marks = [-1, *(tok.token_to_id(x) for x in (think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>'))]
    check(all(x is not None for x in marks), 'special tokens')
    prepared = [(r['id'], ask.prompt(tok, r, '0', args.window, args.answer)) for r in map(json.loads, args.questions.read_text().splitlines())]
    blobs = [(p, p.read_bytes()) for p in args.edits]
    edits = [(p, compact.unpack(b)) for p, b in blobs]
    check(len({p.name for p, _ in edits}) == len(edits), 'edit names')
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    for (path, edit), (_, blob) in zip(edits, blobs):
        out = args.output/path.stem
        out.mkdir(mode=0o700)
        before = compact.fingerprint(model.layers, edit)
        moved = compact.apply(model.layers, edit, +1)
        installed = compact.fingerprint(model.layers, edit)
        check(moved['moved'] > 0 and sum(installed[k] != before[k] for k in edit) > 0, 'the edit changed nothing ' + path.name)
        try:
            parity = passes.qualify(model, tok, checks)
            begin = clock()
            for n in range(0, len(prepared), generate.LANES):
                record = generate.serve(model, tok, prepared[n:n + generate.LANES], marks, out)
                log(out/'batches.jsonl', record)
                print(path.stem, 'completed', min(n + generate.LANES, len(prepared)), len(prepared), 'seconds', round((clock() - begin) / 1e9, 2),
                      'steps', record['steps'], flush=True)
            serve_ns = clock() - begin
        finally:
            undo_begin = clock()
            compact.apply(model.layers, edit, -1)
            undo_ns = clock() - undo_begin
        after = compact.fingerprint(model.layers, edit)
        restored = sum(after[k] == before[k] for k in edit)
        check(restored == len(edit) and same_objects(model.layers, stock), 'undo ' + path.name)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, edit=path.name, edit_sha=sha256(blob).hexdigest(), edit_bytes=len(blob),
            matrices=len(edit), changed_matrices=sum(installed[k] != before[k] for k in edit), weights_moved=moved['moved'],
            weights_left_off_grid=moved['off_grid'], restored_matrices=restored, level='0', window=args.window, answer_cap=args.answer,
            count=len(prepared), data=sha(args.questions), answers=sha(out/'answers.jsonl'), worker=sha(__file__), compact=sha(compact.__file__),
            decoder=sha(generate.__file__), threads=6, lanes=generate.LANES, parity=parity, serve_ns=serve_ns, undo_ns=undo_ns,
            cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('edits', nargs='+', type=Path)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    execute(p.parse_args())
