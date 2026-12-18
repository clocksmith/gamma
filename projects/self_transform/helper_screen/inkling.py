"""Plain Inkling on CPU. One closed-set answer per request, read after one, two and three passes."""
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

from common import check, clock, inputs, instruction, log, sha, write
from cpu import Model, PIN, guard, mix, rms

TOKENIZER = 'b38a350492a8ec121a43b25603167867a2d739eab41c143220be0f1ad7c7de04'


def encode(tokenizer, row):
    sys_msg = '<|message_system|><|content_text|>Thinking effort level: 0<|end_message|>'
    user = '<|message_user|><|content_text|>' + instruction(row) + '<|end_message|>'
    reply = '<|message_model|><|content_text|>Answer:'
    prompt = sys_msg + user + reply
    ids = tokenizer.encode(prompt, add_special_tokens=False).ids
    check(tokenizer.decode(ids, skip_special_tokens=False) == prompt, 'prompt encoding ' + row['id'])
    ids, first = options(tokenizer, row, ids)
    check(len(ids) <= 128, 'prompt length ' + row['id'])
    return ids, sha256(prompt.encode()).hexdigest(), first


def options(tokenizer, row, ids):
    # Force the tokens every option shares, then require one distinct next token per option.
    parts = [tokenizer.encode(' ' + o, add_special_tokens=False).ids for o in row['options']]
    shared = 0
    while all(len(p) > shared + 1 for p in parts) and len({p[shared] for p in parts}) == 1:
        shared += 1
    first = [p[shared] for p in parts]
    check(len(set(first)) == len(first), 'options share a token ' + row['id'])
    return ids + parts[0][:shared], first


class Reader(Model):
    def block(self, i, h, states, msg):
        h = super().block(i, h, states, msg)
        if i == 17:
            check(len(states) == 3, 'unexpected depth')
            self.taps.append((*states, h))
        return h

    def run(self, tokens):
        self.taps = []
        hidden = self.hidden(tokens)
        check(len(self.taps) == 3, 'pass count')
        return hidden

    def coda(self, tap):
        # The six final layers applied to the state after an earlier pass.
        emb, stem, left, h = tap
        states = [emb, stem, left]
        for k in range(18, 24):
            h = super().block(k, h, states, None)
        return rms(mix(states + [h], self.d['model.final_input.query'])[0]) * self.d['model.norm.weight']


@torch.inference_mode()
def execute(args):
    start = clock()
    guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    model_dir = Path(os.environ['MODEL'])
    out = args.output
    out.mkdir(mode=0o700)
    rows = inputs(args.data)
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    prepared = [encode(tok, r) for r in rows]
    if args.count:
        for r, (ids, _, first) in zip(rows, prepared):
            print(r['id'], len(ids), first, flush=True)
        return
    t0 = clock()
    reader = Reader(model_dir)
    head = reader.d['lm_head.weight']
    ready = clock()
    print('Inkling loaded', PIN, len(rows), 'inputs', flush=True)
    for i, (row, (ids, digest, first)) in enumerate(zip(rows, prepared)):
        begin = clock()
        h = reader.run(ids)
        w = head[first].float()

        def scores(x):
            s = 30 * torch.tanh((w @ x[-1]) / 30)
            check(torch.isfinite(s).all(), 'nonfinite output')
            return [float(v) for v in s]

        final = scores(h)
        local_done = clock()
        top = int(reader.logits(h[-1:]).argmax())
        top_done = clock()
        early, times = [], []
        for p in (0, 1):
            timer = clock()
            early.append(scores(reader.coda(reader.taps[p])))
            times.append(clock() - timer)
        if i in (0, len(rows) - 1):
            check(torch.equal(reader.coda(reader.taps[2]), h), 'final pass parity')
        reader.taps = []
        table = [early[0], early[1], final]
        log(out/'local.jsonl', dict(
            id=row['id'], tokens=len(ids), prompt_sha=digest, scores=table,
            choice=[int(np.argmax(s)) for s in table], top=top, top_in_set=top in first,
            ns=dict(original=local_done-begin, top=top_done-local_done, passes=times, worker=clock()-begin),
            peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024))
        if i % 5 == 0 or i + 1 == len(rows):
            print('completed', i + 1, len(rows), 'seconds', round((clock() - ready) / 1e9, 2),
                  'last_tokens', len(ids), flush=True)
    end = clock()
    write(out/'receipt.json', dict(
        model=PIN, tokenizer=TOKENIZER, python=sys.version.split()[0], torch=torch.__version__,
        numpy=np.__version__, count=len(rows), data=sha(args.data), choices=sha(out/'local.jsonl'),
        setup_ns=t0-start, load_ns=ready-t0, elapsed_ns=end-start,
        peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        cpu_seconds=time.process_time(), expert=sha('expert.so')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--count', action='store_true', help='print token counts and exit without the model')
    execute(p.parse_args())
