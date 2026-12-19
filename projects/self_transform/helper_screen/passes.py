"""Inkling thinking with its middle blocks run fewer or more than three times. Written after the first grades: exploratory."""
import argparse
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
from common import check, clock, inputs, log, sha, write
from incremental import Cache
from inkling import TOKENIZER, encode


class Folded(think.Decoder):
    passes = 3

    def hidden(self, ids):
        """The pinned loop with the twelve middle blocks run `passes` times. Every token uses the same count."""
        m = self.d
        h = cpu.rms(m['model.embed_tokens.weight'][ids].float()) * m['model.embed_tokens.embed_norm.weight']
        states = []
        qm = m['model.message_input.qm_query'].view(12, 2, 2304)
        kv = m['model.message_input.kv_query'].view(12, 2, 2304)
        for i in range(6):
            h = self.block(i, h, states, None)
        anchor = (h, states.copy())
        prev = None
        for p in range(self.passes):
            if p:
                # Every later pass restarts from the stem and reads messages from the pass before it.
                prev = states[len(anchor[1]) + 1:] + [h]
                h, states = anchor[0], anchor[1].copy()
            for i in range(6, 18):
                j = i - 6
                msg = None if prev is None else cpu.mix(prev, torch.cat([qm[j, :1], kv[j], qm[j, 1:]]))
                h = self.block(i, h, states, msg)
        for i in range(18, 24):
            h = self.block(i, h, states, None)
        check(len(states) == 4 and torch.isfinite(h).all(), 'unexpected depth')
        return cpu.rms(cpu.mix(states + [h], m['model.final_input.query'])[0]) * m['model.norm.weight']

    def read(self, ids, cache=None):
        think.HISTORY[0] = cache or think.Plain
        try:
            h = self.hidden(ids)
        finally:
            think.HISTORY[0] = think.Plain
        calls = 12 + 12 * self.passes
        check(cache is None or (cache.k, cache.c) == (calls, 4 * calls), 'cache count')
        return h

    def pinned(self, ids):
        self.__class__ = cpu.Model
        try:
            return self.hidden(ids)
        finally:
            self.__class__ = Folded


def qualify(model, tokenizer, rows):
    """Three passes must reproduce the pinned reader. The cache must reproduce the chosen loop run without it."""
    base = [encode(tokenizer, r)[0] for r in rows[:2]]
    chosen, model.passes = model.passes, 3
    three = max(float((model.read(ids) - model.pinned(ids)).abs().max()) for ids in base)
    model.passes = chosen
    wanted = [model.read(ids) for ids in base]
    cache = Cache(len(base), max(map(len, base)) + 1)
    seen = [[] for _ in base]
    for j, ids in enumerate(base):
        cache.prefill(j, len(ids) - 6)
        seen[j].append(model.read(ids[:-6], cache))
    for k in range(6, 0, -1):
        cache.step(list(range(len(base))))
        h = model.read([ids[-k] for ids in base], cache)
        for j in range(len(base)):
            seen[j].append(h[j:j + 1])
    got = [torch.cat(s) for s in seen]
    gap = max(float((g - w).abs().max()) for g, w in zip(got, wanted))
    same = all(model.top(g[-6:]) == model.top(w[-6:]) for g, w in zip(got, wanted))
    check(three < 1e-4 and gap < 1e-2 and same, f'parity {three} {gap} {same}')
    return dict(three_pass=three, cached=gap, positions=6, lanes=len(base))


@torch.inference_mode()
def execute(args):
    start = clock()
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    check(args.level in think.LEVELS and 0 <= args.cap <= 400, 'arm')
    check(args.passes and len(set(args.passes)) == len(args.passes) and all(1 <= p <= 6 for p in args.passes), 'passes')
    model_dir = Path(os.environ['MODEL'])
    args.output.mkdir(mode=0o700)
    rows = inputs(args.data)
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    prepared = [think.prepare(tok, r, args.level) for r in rows]
    t0 = clock()
    model = Folded(model_dir)
    ready = clock()
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', flush=True)
    for passes in args.passes:
        out = args.output/f'p{passes}'
        out.mkdir(mode=0o700)
        model.passes = passes
        begin = clock()
        parity = qualify(model, tok, rows)
        served = clock()
        for n in range(0, len(prepared), think.LANES):
            record = think.serve(model, tok, prepared[n:n + think.LANES], args.cap, special, out)
            log(out/'batches.jsonl', record)
            print('passes', passes, 'completed', min(n + think.LANES, len(rows)), len(rows), 'seconds',
                  round((clock() - served) / 1e9, 2), 'steps', record['steps'], flush=True)
        end = clock()
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, python=sys.version.split()[0], torch=torch.__version__,
            numpy=np.__version__, count=len(rows), data=sha(args.data), choices=sha(out/'calls.jsonl'),
            level=args.level, cap=args.cap, passes=passes, block_calls=12 + 12 * passes, lanes=think.LANES,
            threads=torch.get_num_threads(), parity=parity, setup_ns=t0 - start, load_ns=ready - t0,
            qualify_ns=served - begin, serve_ns=end - served,
            peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
            cpu_seconds=time.process_time(), expert=sha('expert.so')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--level', required=True, help='the number written after "Thinking effort level:"')
    p.add_argument('--cap', type=int, required=True, help='most thinking tokens; 0 forbids thinking')
    p.add_argument('--passes', type=int, nargs='+', required=True, help='times the middle blocks run, one arm each')
    execute(p.parse_args())
