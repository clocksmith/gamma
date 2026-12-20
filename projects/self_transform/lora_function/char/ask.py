"""Free answers to the string questions with the WGSL worker's decoder. usage: ask.py REQUESTS OUT {direct,think} [--adapter FOLDER]"""
import argparse
from contextlib import nullcontext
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
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER

# arm: thinking level written in the prompt, and the most positions for prompt, thought and answer together
ARMS = {'direct': ('0', 512), 'think': ('0.2', 2048)}
ANSWER = 160


def prompt(tok, row, level):
    text = ('<|message_system|><|content_text|>Thinking effort level: ' + level + think.END
            + '<|message_user|><|content_text|>' + row['ask'] + think.END + think.MODEL)
    ids = tok.encode(text, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == text and len(ids) <= 256, 'prompt ' + row['id'])
    return ids


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.data.read_text().splitlines()]
    ready = {arm: [(r['id'], prompt(tok, r, ARMS[arm][0])) for r in rows] for arm in args.arms}
    print('longest prompt', max(len(p) for x in ready.values() for _, p in x), flush=True)
    if args.count:
        return
    cpu.guard(60)
    pairs = adapter.load(args.adapter, list(adapter.SITES)) if args.adapter else None
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    stock = [dict(x) for x in model.layers]
    with adapter.Installed(model.layers, pairs) if pairs else nullcontext():
        for arm, prepared in ready.items():
            level, generate.WINDOW = ARMS[arm]
            generate.ANSWER = ANSWER
            # No token equals -1, so without a thought no lane enters the thinking stage.
            marks = special if arm == 'think' else [-1, *special[1:]]
            out = args.output/arm
            out.mkdir(mode=0o700)
            parity = passes.qualify(model, tok, checks)
            begin = clock()
            for n in range(0, len(prepared), generate.LANES):
                record = generate.serve(model, tok, prepared[n:n + generate.LANES], marks, out)
                log(out/'batches.jsonl', record)
                print(arm, 'completed', min(n + generate.LANES, len(rows)), len(rows), 'seconds', round((clock() - begin) / 1e9, 2),
                      'steps', record['steps'], flush=True)
            write(out/'receipt.json', dict(
                model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=arm, level=level, window=generate.WINDOW, answer_cap=ANSWER,
                adapter=sha(args.adapter/'adapter_model.safetensors') if pairs else None, count=len(rows), data=sha(args.data),
                answers=sha(out/'answers.jsonl'), worker=sha(__file__), decoder=sha(generate.__file__), threads=6, lanes=generate.LANES,
                parity=parity, serve_ns=clock() - begin, peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
                cpu_seconds=time.process_time()))
    check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('arms', nargs='+', choices=ARMS)
    p.add_argument('--adapter', type=Path)
    p.add_argument('--count', action='store_true', help='print the longest prompt and exit without the model')
    execute(p.parse_args())
