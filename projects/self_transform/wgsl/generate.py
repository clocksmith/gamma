"""Inkling thinks, then writes a whole answer. Greedy, cached, CPU. Each arm is thinking level, pass count and optional notes."""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import resource
import time

from tokenizers import Tokenizer
import torch

import cpu
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER
from long import Long, Plain
from passes import Folded, qualify

WINDOW = 3072  # prompt, thought and answer together
ANSWER = 260
LANES = 12
ASK = ('This WGSL code is broken. It may fail to compile, give wrong results, or both. Task: {spec}\n\n```wgsl\n{code}\n```\n\n'
       'Reply with the complete corrected WGSL in one code block. Keep the function name, parameter types and return type.')


def prompt(tok, row, level, notes):
    text = ('<|message_system|><|content_text|>Thinking effort level: ' + level + think.END
            + '<|message_user|><|content_text|>' + (notes + '\n\n' if notes else '') + ASK.format(**row) + think.END + think.MODEL)
    ids = tok.encode(text, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == text and len(ids) <= 560, 'prompt ' + row['id'])
    return ids


def past_window(model, tok, rows):
    """Cached steps across position 1,024 must reproduce one uncached read under the same rules."""
    ids = [i for r in rows for i in prompt(tok, r, '0.9', '')][:1044]
    check(len(ids) == 1044, 'long check')
    think.HISTORY[0] = Plain()
    try:
        want = model.hidden(ids)[1014:]
    finally:
        think.HISTORY[0] = think.Plain
    cache = Long(1, 1060)
    cache.prefill(0, 1014)
    model.read(ids[:1014], cache)
    got = []
    for i in ids[1014:]:
        cache.step([0])
        got.append(model.read([i], cache))
    got = torch.cat(got)
    gap = float((got - want).abs().max())
    check(gap < 1e-2 and model.top(got) == model.top(want), f'long parity {gap}')
    return gap


def serve(model, tok, batch, special, out):
    opener, end, reply, text, stop = special
    cache = Long(len(batch), WINDOW)
    lanes = []
    for j, (rid, ids) in enumerate(batch):
        timer = clock()
        cache.prefill(j, len(ids))
        first = model.top(model.read(ids, cache)[-1:])[0]
        lane = dict(id=rid, ids=ids, thought=[], answer=[], closed=None, ended=None, steps=0, prefill_ns=clock() - timer)
        # Room left for the thought once the answer and the five format tokens are reserved.
        lane['room'] = WINDOW - len(ids) - ANSWER - 6
        if first == opener:
            lane.update(stage='think', feed=[first])
        else:
            lane.update(stage='open', feed=[text])
        lanes.append(lane)
    timer = clock()
    while live := [j for j, x in enumerate(lanes) if x['stage'] != 'done']:
        cache.step(live)
        h = model.read([lanes[j]['feed'].pop(0) for j in live], cache)
        tops = model.top(h)
        for j, token in zip(live, tops):
            x = lanes[j]
            x['steps'] += 1
            if x['feed']:
                continue
            if x['stage'] == 'think':
                if token == end or len(x['thought']) == x['room']:
                    x.update(closed=token == end, stage='open', feed=[end, reply, text])
                else:
                    x['thought'].append(token)
                    x['feed'] = [token]
            elif token in (end, stop) or len(x['answer']) == ANSWER:
                x.update(ended=token in (end, stop), stage='done')
            else:
                x['answer'].append(token)
                x['feed'] = [token]
    wall = clock() - timer
    steps = sum(x['steps'] for x in lanes)
    for x in lanes:
        log(out/'private.jsonl', dict(id=x['id'], text=tok.decode(x['thought'], skip_special_tokens=False)))
        log(out/'answers.jsonl', dict(
            id=x['id'], answer=tok.decode(x['answer'], skip_special_tokens=False), ended=x['ended'], answer_tokens=len(x['answer']),
            prompt_tokens=len(x['ids']), prompt_sha=sha256(str(x['ids']).encode()).hexdigest(),
            think=dict(started=x['closed'] is not None, closed=bool(x['closed']), tokens=len(x['thought']), room=x['room']),
            steps=x['steps'], wall_ns=x['prefill_ns'] + wall * x['steps'] // steps))
    return dict(requests=len(lanes), steps=steps, decode_ns=wall, prefill_ns=sum(x['prefill_ns'] for x in lanes))


@torch.inference_mode()
def execute(args):
    start = clock()
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, '<|content_model_end_sampling|>')]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.data.read_text().splitlines()]
    notes = args.notes.read_text().strip()
    arms = []
    for spec in args.arms:  # such as t0.9-p3 or t0.9-p3-notes
        level, passes, *extra = spec.split('-')
        check(level[0] == 't' and level[1:] in think.LEVELS and passes[0] == 'p' and extra in ([], ['notes']), 'arm ' + spec)
        arms.append((spec, level[1:], int(passes[1:]), [(r['id'], prompt(tok, r, level[1:], notes if extra else '')) for r in rows]))
    print('prompt tokens', {a[0]: max(len(p[1]) for p in a[3]) for a in arms}, flush=True)
    if args.count:
        return
    args.output.mkdir(mode=0o700)
    model = Folded(root)
    ready = clock()
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', flush=True)
    check_rows = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    for spec, level, passes, prepared in arms:
        out = args.output/spec
        out.mkdir(mode=0o700)
        model.passes = passes
        parity = qualify(model, tok, check_rows)
        long_gap = past_window(model, tok, rows)
        print(spec, 'parity', parity, 'past 1,024', long_gap, flush=True)
        begin = clock()
        for n in range(0, len(prepared), LANES):
            record = serve(model, tok, prepared[n:n + LANES], special, out)
            log(out/'batches.jsonl', record)
            print(spec, 'completed', min(n + LANES, len(rows)), len(rows), 'seconds', round((clock() - begin) / 1e9, 2),
                  'steps', record['steps'], flush=True)
        write(out/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=spec, level=level, passes=passes, window=WINDOW,
            answer_cap=ANSWER, count=len(rows), data=sha(args.data), notes=sha(args.notes), answers=sha(out/'answers.jsonl'),
            worker=sha(__file__), threads=6, lanes=LANES, parity=parity, long_parity=long_gap, load_ns=ready - start, serve_ns=clock() - begin,
            peak_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--notes', type=Path, required=True)
    p.add_argument('--arms', nargs='+', required=True)
    p.add_argument('--count', action='store_true', help='print prompt sizes and exit without the model')
    execute(p.parse_args())
