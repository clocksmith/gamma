"""Inkling with its own thinking on CPU. Cached greedy decoding, then the closed-set read of the base arm."""
import argparse
from hashlib import sha256
import inspect
import os
from pathlib import Path
import resource
import sys
import textwrap
import time

import numpy as np
from tokenizers import Tokenizer
import torch

import cpu
from common import check, clock, inputs, instruction, log, sha, write
from incremental import Cache, direct
from inkling import TOKENIZER, encode, options

LANES = 12
LEVELS = ('0', '0.1', '0.2', '0.7', '0.9', '0.99')
THINK, END, MODEL, TEXT = '<|content_thinking|>', '<|end_message|>', '<|message_model|>', '<|content_text|>'


class Plain:
    """No cache. The same arithmetic as the pinned reader."""
    conv = staticmethod(cpu.conv)
    mix = staticmethod(direct)


HISTORY = [Plain]


def cached_block():
    # The pinned block with its attention and its four convolutions sent through HISTORY.
    source = textwrap.dedent(inspect.getsource(cpu.Model.block))
    first, last = '    dist = t.arange(n)', '    attn = (heads *'
    check(source.count(first) == 1 and source.count(last) == 1 and source.count('conv(') == 4, 'reader source')
    start, end = source.index(first), source.index(last)
    check(source[start:end].count('sink_proj.weight') == 1 and source[start:end].count('heads = ') == 1,
          'reader attention')
    hook = ('    heads = HISTORY[0].mix(queries, keys, vals, bias, att(rel + "proj"), '
            'q @ att("sink_proj.weight").T)\n')
    scope = dict(vars(cpu), HISTORY=HISTORY)
    scope['conv'] = lambda x, w, dynamic=None: HISTORY[0].conv(x, w, dynamic)
    exec(compile(source[:start] + hook + source[end:], 'cached_block', 'exec'), scope)
    return scope['block']


class Decoder(cpu.Model):
    block = cached_block()

    def read(self, ids, cache=None):
        HISTORY[0] = cache or Plain
        try:
            h = self.hidden(ids)
        finally:
            HISTORY[0] = Plain
        if cache:
            cache.verify()
        return h

    def top(self, h):
        # The greedy token. The head's bound is monotonic, so the raw product picks the same one.
        # One float copy of the head replaces a conversion of all of it on every step.
        if not hasattr(self, 'head'):
            self.head = self.d['lm_head.weight'].float()
        return (h @ self.head.T).argmax(1).tolist()

    def pinned(self, ids):
        # The untouched reader, for the equality checks.
        self.__class__ = cpu.Model
        try:
            return self.hidden(ids)
        finally:
            self.__class__ = Decoder


def prepare(tokenizer, row, level):
    def ids(text):
        return tokenizer.encode(text, add_special_tokens=False).ids

    system = '<|message_system|><|content_text|>Thinking effort level: ' + level + END
    prompt = system + '<|message_user|><|content_text|>' + instruction(row) + END + MODEL
    start = ids(prompt)
    check(tokenizer.decode(start, skip_special_tokens=False) == prompt, 'prompt encoding ' + row['id'])
    answer, first = options(tokenizer, row, ids('Answer:'))
    check(ids(prompt + TEXT + 'Answer:') + answer[len(ids('Answer:')):] == start + ids(TEXT) + answer,
          'answer encoding ' + row['id'])
    check(len(start) <= 128, 'prompt length ' + row['id'])
    return dict(id=row['id'], start=start, answer=answer, first=first,
                prompt_sha=sha256(prompt.encode()).hexdigest())


def qualify(model, tokenizer, rows):
    """The cached path must reproduce the pinned reader on the base prompt of the first two requests."""
    base = [encode(tokenizer, r)[0] for r in rows[:2]]
    wanted = [model.pinned(ids) for ids in base]
    plain = max(float((model.read(ids) - w).abs().max()) for ids, w in zip(base, wanted))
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
    same = all(model.top(g[-6:]) == model.logits(w[-6:]).argmax(1).tolist() for g, w in zip(got, wanted))
    check(plain < 1e-4 and gap < 1e-2 and same, f'cache parity {plain} {gap} {same}')
    return dict(plain=plain, cached=gap, positions=6, lanes=len(base))


def serve(model, tokenizer, batch, cap, special, out):
    head = model.d['lm_head.weight']
    think, end, reply, text = special
    cache = Cache(len(batch), max(len(r['start']) + len(r['answer']) for r in batch) + cap + 6)
    lanes = []
    for j, r in enumerate(batch):
        timer = clock()
        cache.prefill(j, len(r['start']))
        h = model.read(r['start'], cache)
        opening = model.top(h[-1:])[0]
        lane = dict(r=r, opening=opening, thought=[], closed=None, steps=0, prefill_ns=clock() - timer)
        if opening == think and cap:
            lane['next'] = opening
        else:
            lane['queue'] = [text] + r['answer']
        lanes.append(lane)
    timer = clock()
    size = cache.bytes()
    while True:
        active = [j for j, lane in enumerate(lanes) if 'scores' not in lane]
        if not active:
            break
        feed = [lanes[j]['next'] if 'next' in lanes[j] else lanes[j]['queue'].pop(0) for j in active]
        cache.step(active)
        h = model.read(feed, cache)
        busy = [k for k, j in enumerate(active) if 'next' in lanes[j]]
        chosen = dict(zip(busy, model.top(h[busy]))) if busy else {}
        for k, j in enumerate(active):
            lane = lanes[j]
            lane['steps'] += 1
            if 'next' in lane:
                token = chosen[k]
                if token == end or len(lane['thought']) + 1 == cap:
                    lane['closed'] = token == end
                    if token != end:
                        lane['thought'].append(token)
                    del lane['next']
                    lane['queue'] = ([] if token == end else [token]) + [end, reply, text] + lane['r']['answer']
                else:
                    lane['thought'].append(token)
                    lane['next'] = token
            elif not lane['queue']:
                s = 30 * torch.tanh((head[lane['r']['first']].float() @ h[k]) / 30)
                check(torch.isfinite(s).all(), 'nonfinite output')
                lane['scores'] = [float(v) for v in s]
                lane['top'] = model.top(h[k:k + 1])[0]
    wall = clock() - timer
    steps = sum(lane['steps'] for lane in lanes)
    for lane in lanes:
        r = lane['r']
        log(out/'private.jsonl', dict(id=r['id'], text=tokenizer.decode(lane['thought'], skip_special_tokens=False)))
        log(out/'calls.jsonl', dict(
            id=r['id'], tokens=len(r['start']), prompt_sha=r['prompt_sha'], opening=lane['opening'],
            think=dict(started=lane['closed'] is not None, closed=bool(lane['closed']),
                       tokens=len(lane['thought']), sha=sha256(str(lane['thought']).encode()).hexdigest()),
            scores=lane['scores'], choice=int(np.argmax(lane['scores'])), top=lane['top'],
            top_in_set=lane['top'] in r['first'], steps=lane['steps'],
            wall_ns=lane['prefill_ns'] + wall * lane['steps'] // steps))
    return dict(requests=len(lanes), steps=steps, decode_ns=wall, cache_bytes=size,
                prefill_ns=sum(lane['prefill_ns'] for lane in lanes))


@torch.inference_mode()
def execute(args):
    start = clock()
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    check(args.level in LEVELS and 0 <= args.cap <= 400, 'arm')
    model_dir = Path(os.environ['MODEL'])
    out = args.output
    out.mkdir(mode=0o700)
    rows = inputs(args.data)
    check(sha(model_dir/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(model_dir/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (THINK, END, MODEL, TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    prepared = [prepare(tok, r, args.level) for r in rows]
    t0 = clock()
    model = Decoder(model_dir)
    ready = clock()
    parity = qualify(model, tok, rows)
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', 'parity', parity, flush=True)
    begin = clock()
    for n in range(0, len(prepared), LANES):
        record = serve(model, tok, prepared[n:n + LANES], args.cap, special, out)
        log(out/'batches.jsonl', record)
        print('completed', min(n + LANES, len(rows)), len(rows), 'seconds', round((clock() - begin) / 1e9, 2),
              'steps', record['steps'], flush=True)
    end = clock()
    write(out/'receipt.json', dict(
        model=cpu.PIN, tokenizer=TOKENIZER, python=sys.version.split()[0], torch=torch.__version__,
        numpy=np.__version__, count=len(rows), data=sha(args.data), choices=sha(out/'calls.jsonl'),
        level=args.level, cap=args.cap, lanes=LANES, threads=torch.get_num_threads(), parity=parity,
        setup_ns=t0 - start, load_ns=ready - t0, qualify_ns=begin - ready, serve_ns=end - begin,
        elapsed_ns=end - start, peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        cpu_seconds=time.process_time(), expert=sha('expert.so')))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--level', required=True, help='the number written after "Thinking effort level:"')
    p.add_argument('--cap', type=int, required=True, help='most thinking tokens; 0 forbids thinking')
    execute(p.parse_args())
