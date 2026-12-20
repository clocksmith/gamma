"""The screen's thinking worker with one sentence added to the request, or a lower thought cap. One model load, several arms."""
import argparse
from hashlib import sha256
import os
from pathlib import Path
import resource
import sys
import time

import numpy as np
from tokenizers import Tokenizer
import torch

import cpu
import think
from common import check, clock, inputs, instruction, log, sha, write
from inkling import TOKENIZER, options
from passes import Folded, qualify

ASK = '\nThink in under 30 words.'
# name: (level, most thinking tokens, sentence added to the request)
ARMS = {'full': ('0.2', 400, ''), 'ask': ('0.2', 400, ASK), 'ask0': ('0', 400, ASK), 'cap': ('0.2', 64, '')}


def prepare(tokenizer, rows, arm):
    """think.prepare with the added sentence, and room for it: the pinned loop's 128-token limit is not in Folded."""
    level, _, extra = ARMS[arm]
    done = []
    for row in rows:
        prompt = ('<|message_system|><|content_text|>Thinking effort level: ' + level + think.END
                  + '<|message_user|><|content_text|>' + instruction(row) + extra + think.END + think.MODEL)
        start, tail = (tokenizer.encode(x, add_special_tokens=False).ids for x in (prompt, 'Answer:'))
        check(tokenizer.decode(start, skip_special_tokens=False) == prompt, 'prompt encoding ' + row['id'])
        answer, first = options(tokenizer, row, tail)
        check(len(start) <= 160, 'prompt length ' + row['id'])
        done.append(dict(id=row['id'], start=start, answer=answer, first=first,
                         prompt_sha=sha256(prompt.encode()).hexdigest()))
    return done


@torch.inference_mode()
def execute(args):
    start = clock()
    rows = inputs(args.data)
    model_dir = Path(os.environ['MODEL'])
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    prepared = {arm: prepare(tok, rows, arm) for arm in args.arms}
    if args.count:
        print({arm: max(len(r['start']) for r in p) for arm, p in prepared.items()})
        return
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    args.output.mkdir(mode=0o700)
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    t0 = clock()
    model = Folded(model_dir)
    ready = clock()
    parity = qualify(model, tok, rows)
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', 'parity', parity, flush=True)
    for arm, p in prepared.items():
        out = args.output/arm
        out.mkdir(mode=0o700)
        level, cap, extra = ARMS[arm]
        begin = clock()
        for n in range(0, len(p), think.LANES):
            record = think.serve(model, tok, p[n:n + think.LANES], cap, special, out)
            log(out/'batches.jsonl', record)
            print(arm, 'completed', min(n + think.LANES, len(p)), len(p), 'seconds',
                  round((clock() - begin) / 1e9, 2), 'steps', record['steps'], flush=True)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, python=sys.version.split()[0], torch=torch.__version__,
            numpy=np.__version__, count=len(p), data=sha(args.data), choices=sha(out/'calls.jsonl'), level=level,
            cap=cap, added=extra, lanes=think.LANES, threads=torch.get_num_threads(), parity=parity,
            setup_ns=t0 - start, load_ns=ready - t0, serve_ns=clock() - begin,
            peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, cpu_seconds=time.process_time(),
            expert=sha('expert.so')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--arms', nargs='+', choices=list(ARMS), default=list(ARMS))
    p.add_argument('--count', action='store_true', help='print the longest prompt of each arm and exit without the model')
    execute(p.parse_args())
