"""Answers to the ledger questions with the WGSL worker's decoder. usage: ask.py OUT ARM... [--adapter FOLDER] [--masks 111 110 ...]

Arms: direct (no thought, short ledgers), long (no thought, padded ledgers), think (level 0.2, short ledgers). A mask says on which of the
three passes through blocks 6 to 17 the adapter is on. 111 is the adapter installed the ordinary way. Outer blocks always keep it.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import resource
import time

from tokenizers import Tokenizer
import torch

import adapter
import cpu
import generate
import passes
import switch
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER, encode

# arm: questions, thinking level written in the prompt, and the most positions for prompt, thought and answer together
ARMS = {'direct': ('short.jsonl', '0', 1200), 'long': ('long.jsonl', '0', 3072), 'think': ('short.jsonl', '0.2', 3072)}
ANSWER = 96
SITES = [s for s in adapter.SITES if s != 'o_proj.gate_proj']


def prompt(tok, row, level, window):
    text = ('<|message_system|><|content_text|>Thinking effort level: ' + level + think.END
            + '<|message_user|><|content_text|>' + row['ask'] + think.END + think.MODEL)
    ids = tok.encode(text, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == text and len(ids) + ANSWER + 6 <= window, 'prompt ' + row['id'])
    return ids


@contextmanager
def condition(model, pairs, mask):
    """Stock, the adapter everywhere, or the adapter off on some passes."""
    if mask is None:
        yield
    elif mask == '111':
        with adapter.Installed(model.layers, pairs):
            yield
    else:
        model.switch(pairs, mask)
        try:
            yield
        finally:
            model.clear()


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    ready = {}
    for arm in args.arms:
        data, level, window = ARMS[arm]
        ready[arm] = [(r['id'], prompt(tok, r, level, window)) for r in map(json.loads, Path(data).read_text().splitlines())]
        print(arm, len(ready[arm]), 'questions, longest prompt', max(len(p) for _, p in ready[arm]), flush=True)
    if args.count:
        return
    check(bool(args.adapter) == bool(args.masks) and len(set(args.masks)) == len(args.masks), 'adapter and masks go together')
    cpu.guard(60)
    pairs = adapter.load(args.adapter, SITES) if args.adapter else None
    args.output.mkdir(mode=0o700)
    model = switch.Switched(root)
    stock = [dict(x) for x in model.layers]
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    texts = [encode(tok, r)[0] for r in checks]
    proof = dict(stock=passes.qualify(model, tok, checks))
    if pairs:
        with adapter.Installed(model.layers, pairs):
            proof['adapter'] = passes.qualify(model, tok, checks)
        mixed = [m for m in args.masks if m != '111']
        if mixed:
            proof['switch'] = switch.verify(model, pairs, texts) | {m: switch.cached(model, pairs, m, texts) for m in mixed}
    write(args.output/'checks.json', proof)
    print('checks', json.dumps(proof), flush=True)
    generate.ANSWER = ANSWER
    for mask in args.masks or [None]:
        for arm, prepared in ready.items():
            data, level, generate.WINDOW = ARMS[arm]
            # No token equals -1, so without a thought no lane enters the thinking stage.
            marks = special if arm == 'think' else [-1, *special[1:]]
            name = arm + (f'-{mask}' if mask else '')
            out = args.output/name
            out.mkdir(mode=0o700)
            begin = clock()
            with condition(model, pairs, mask):
                for n in range(0, len(prepared), generate.LANES):
                    record = generate.serve(model, tok, prepared[n:n + generate.LANES], marks, out)
                    log(out/'batches.jsonl', record)
                    print(name, 'completed', min(n + generate.LANES, len(prepared)), len(prepared), 'seconds',
                          round((clock() - begin) / 1e9, 2), 'steps', record['steps'], flush=True)
            check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo ' + name)
            write(out/'receipt.json', dict(
                model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=arm, mask=mask, level=level, window=generate.WINDOW,
                answer_cap=ANSWER, adapter=sha(args.adapter/'adapter_model.safetensors') if pairs else None, count=len(prepared),
                data=sha(data), answers=sha(out/'answers.jsonl'), worker=sha(__file__), decoder=sha(generate.__file__),
                switch=sha(switch.__file__), threads=6, lanes=generate.LANES, serve_ns=clock() - begin,
                peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('output', type=Path)
    p.add_argument('arms', nargs='+', choices=ARMS)
    p.add_argument('--adapter', type=Path)
    p.add_argument('--masks', nargs='+', default=[], choices=['111', '110', '101', '011', '100', '010', '001', '000'])
    p.add_argument('--count', action='store_true', help='print prompt sizes and exit without the model')
    execute(p.parse_args())
