"""Stock, the adapter and each compact file answer the same questions in one process and the same batches.

usage: one_runner.py OUT QUESTIONS.jsonl ADAPTER_FOLDER EDIT.stlr... --window N --answer N
Runs from the folder that holds written.py. Written trial2 found replies that loop with the files and not with the adapter, but
the adapter's replies came from another runner and other batches of 12. Here every arm shares the model object, the decoder, the
prompts and the batches, so a loop that only the files show is the files' own. The adapter goes in as ask.py's installer puts it,
and each file as written.py writes it. After every arm each stored tensor must be the one loaded, and after each file every matrix
it names must hold its bits from before.
"""
import argparse
from contextlib import nullcontext
from hashlib import sha256
import json
import os
from pathlib import Path
import time

from tokenizers import Tokenizer
import torch

import adapter
import ask
import compact
import cpu
import generate
import passes
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER
from written import same_objects


class Written:
    """A compact file as a context: written in on entry, taken out on exit, and its bits checked."""

    def __init__(self, layers, edit):
        self.layers, self.edit = layers, edit

    def __enter__(self):
        self.before = compact.fingerprint(self.layers, self.edit)
        self.moved = compact.apply(self.layers, self.edit, +1)
        installed = compact.fingerprint(self.layers, self.edit)
        check(self.moved['moved'] > 0 and any(installed[k] != self.before[k] for k in self.edit), 'the edit changed nothing')
        return self

    def __exit__(self, *_):
        compact.apply(self.layers, self.edit, -1)
        after = compact.fingerprint(self.layers, self.edit)
        check(all(after[k] == self.before[k] for k in self.edit), 'edit bits after undo')


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    marks = [-1, *(tok.token_to_id(x) for x in (think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>'))]
    check(all(x is not None for x in marks), 'special tokens')
    prepared = [(r['id'], ask.prompt(tok, r, '0', args.window, args.answer)) for r in map(json.loads, args.questions.read_text().splitlines())]
    pairs = adapter.load(args.adapter, list(adapter.SITES))
    edits = [(p.stem, p, compact.unpack(p.read_bytes())) for p in args.edits]
    check(len({n for n, _, _ in edits}) == len(edits), 'edit names')
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    arms = [('stock', None, lambda: nullcontext()), ('adapter', None, lambda: adapter.Installed(model.layers, pairs)),
            *((name, path, lambda e=edit: Written(model.layers, e)) for name, path, edit in edits)]
    for name, path, make in arms:
        out = args.output/name
        out.mkdir(mode=0o700)
        begin = clock()
        with make() as change:
            parity = passes.qualify(model, tok, checks)
            for n in range(0, len(prepared), generate.LANES):
                log(out/'batches.jsonl', generate.serve(model, tok, prepared[n:n + generate.LANES], marks, out))
            print(name, 'completed', len(prepared), 'seconds', round((clock() - begin) / 1e9, 2), flush=True)
        check(same_objects(model.layers, stock), 'undo ' + name)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=name, level='0', window=args.window, answer_cap=args.answer,
            count=len(prepared), data=sha(args.questions), answers=sha(out/'answers.jsonl'), worker=sha(__file__), asker=sha(ask.__file__),
            installer=sha(adapter.__file__), compact=sha(compact.__file__), decoder=sha(generate.__file__), threads=6, lanes=generate.LANES, parity=parity,
            adapter=sha(args.adapter/'adapter_model.safetensors') if name == 'adapter' else None,
            edit_sha=sha256(path.read_bytes()).hexdigest() if path else None,
            weights_moved=change.moved['moved'] if path else None, weights_left_off_grid=change.moved['off_grid'] if path else None,
            serve_ns=clock() - begin, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('adapter', type=Path)
    p.add_argument('edits', nargs='+', type=Path)
    p.add_argument('--window', type=int, required=True)
    p.add_argument('--answer', type=int, required=True)
    execute(p.parse_args())
