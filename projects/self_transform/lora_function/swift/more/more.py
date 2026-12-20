"""Stock, Swift rank 4 and two one-number rivals on fresh questions, with every cost of switching timed apart.

Stock and rank 4 really run, batch by batch, taking turns to go first. Each rival's thought is a stretch of stock's, so only its
forced answer is read; both are run live on the first batch to prove it.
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
import cpu
from common import check, clock, inputs, log, sha, write
from incremental import Cache
from inkling import TOKENIZER
from passes import Folded, qualify
import simple
import think

CAP = 400


class Ids:
    """The tokenizer, keeping the thought tokens think.serve hands it."""

    def __init__(self, tokenizer):
        self.tokenizer, self.seen = tokenizer, []

    def decode(self, ids, **how):
        self.seen.append(list(ids))
        return self.tokenizer.decode(ids, **how)


def memory():
    text = Path('/proc/self/status').read_text()
    return {name: int(text.split(name + ':')[1].split()[0]) * 1024 for name in ('VmRSS', 'VmHWM')}


def fresh_peak():
    Path('/proc/self/clear_refs').write_text('5')


def weights(layers, pairs):
    """One hash over the bytes of every matrix the adapter touches."""
    h = sha256()
    for block, site in sorted(pairs):
        h.update(layers[block][f'self_attn.{adapter.SITES[site][0]}.linear.weight'].contiguous().numpy())
    return h.hexdigest()


def timed(act):
    begin = clock()
    value = act()
    return value, clock() - begin


@torch.inference_mode()
def execute(args):
    cpu.guard(60)
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT)]
    check(all(x is not None for x in special), 'special tokens')
    rows = inputs(args.data)
    prepared = prepare(tok, rows, 'full')
    tuned = json.loads(args.tuned.read_text())
    args.output.mkdir(mode=0o700)
    model, load_ns = timed(lambda: Folded(root))
    stock = [dict(x) for x in model.layers]
    pairs, read_ns = timed(lambda: adapter.load(args.adapter, 4))
    before = weights(model.layers, pairs)
    parity = {'stock': qualify(model, tok, rows)}
    with adapter.Installed(model.layers, pairs):
        parity['r4'] = qualify(model, tok, rows)
    print('Inkling loaded', cpu.PIN, len(rows), 'inputs', parity, flush=True)
    for arm in ('stock', 'r4', 'live', 'single-stock', 'single-r4'):
        (args.output/arm).mkdir(mode=0o700)
    (args.output/'rivals').mkdir(mode=0o700)

    def run(arm, batch, into=None):
        """One batch under one arm. Installing, running and taking out are timed apart."""
        ids, cost = Ids(tok), {}
        if arm == 'stock':
            fresh_peak()
            record, cost['run_ns'] = timed(lambda: think.serve(model, ids, batch, CAP, special, args.output/(into or arm)))
        else:
            change = adapter.Installed(model.layers, pairs)
            fresh_peak()
            _, cost['install_ns'] = timed(change.__enter__)
            try:
                record, cost['run_ns'] = timed(lambda: think.serve(model, ids, batch, CAP, special, args.output/(into or arm)))
                cost['steady'] = memory()['VmRSS']
            finally:
                _, cost['undo_ns'] = timed(lambda: change.__exit__(None, None, None))
            check(all(x[k] is stock[i][k] for i, x in enumerate(model.layers) for k in x), 'undo')
        cost.update(memory())
        log(args.output/(into or arm)/'batches.jsonl', dict(record, **cost))
        return ids.seen

    names = {f'cap-{c}': ('cap', c) for c in tuned['caps']} | {f'push-{b}': ('push', b) for b in tuned['pushes']}

    def rivals(batch, thoughts, watched):
        """Every rival on one batch, from stock's thoughts. Stock's own length is read again as a check on the shortcut."""
        calls = [json.loads(x) for x in (args.output/'stock'/'calls.jsonl').read_text().splitlines()][-len(batch):]
        closed = [c['think']['closed'] for c in calls]
        check(all(c['think']['started'] for c in calls), 'a request without a thought')
        gaps, end = watched.gaps([len(t) + c for t, c in zip(thoughts, closed)], [c['steps'] for c in calls]), special[1]
        for g, t, shut, opening in zip(gaps, thoughts, closed, watched.openings):
            # With no push the records must give back stock's own thought and opening.
            check(len(g) == len(t) + shut and simple.kept(g, 0.0, end) == len(t) and not simple.stops(opening, 0.0, end), 'margins')
        # A push that would choose the end token at the opening skips the thought; stock's thoughts cannot show that, so it is marked.
        cuts = [{n: min(len(t), v) if kind == 'cap' else None if simple.stops(opening, v, end) else simple.kept(g, v, end)
                 for n, (kind, v) in names.items()} for t, g, opening in zip(thoughts, gaps, watched.openings)]
        room = max(len(r['start']) + len(t) + len(r['answer']) for r, t in zip(batch, thoughts)) + 6
        read = simple.branches(Cache, room, model, batch, special, thoughts,
                               [[*(x for x in cut.values() if x is not None), len(t)] for cut, t in zip(cuts, thoughts)])
        for row, t, cut, scores, call in zip(batch, thoughts, cuts, read, calls):
            pick = {n: max(range(len(s)), key=s.__getitem__) for n, s in scores.items()}
            log(args.output/'rivals'/'checks.jsonl', dict(id=row['id'], same=pick[len(t)] == call['choice'],
                                                          gap=max(abs(a - b) for a, b in zip(scores[len(t)], call['scores']))))
            for n, length in cut.items():
                log(args.output/'rivals'/(n + '.jsonl'), dict(id=row['id'], opening_flip=True, thought_tokens=None, sha=None, steps=None,
                                                              choice=None) if length is None else
                    dict(id=row['id'], thought_tokens=length, sha=simple.digest(t[:length]), steps=simple.steps(length, row), choice=pick[length]))

    begin = clock()
    for turn, n in enumerate(range(0, len(prepared), think.LANES)):
        batch = prepared[n:n + think.LANES]
        for arm in ('stock', 'r4')[::-1 if turn % 2 else 1]:
            with simple.Watched(model, special[1]) as seen:  # on both arms, so both pay for it
                thoughts = run(arm, batch)
            if arm == 'stock':
                own = thoughts, seen
        timer = clock()
        rivals(batch, *own)
        print('completed', n + len(batch), len(rows), 'seconds', round((clock() - begin) / 1e9, 1), 'rivals',
              round((clock() - timer) / 1e9, 1), flush=True)
    # Both rivals for real on the first batch: the same thoughts and choices, or the shortcut is wrong.
    first = prepared[:think.LANES]
    # The push run live is the first one that skips no thought at any opening; a push that does is dropped from the comparison.
    cap, push = tuned['caps'][0], next((b for b in tuned['pushes'] if not flipped(args.output, f'push-{b}')), None)
    for name, act in ((f'cap-{cap}', lambda ids, out: think.serve(model, ids, first, cap, special, out)),
                      *([(f'push-{push}', lambda ids, out: pushed_run(model, special, push, ids, first, out))] if push is not None else [])):
        out = args.output/'live'/name
        out.mkdir(mode=0o700)
        act(Ids(tok), out)
        live = [json.loads(x) for x in (out/'calls.jsonl').read_text().splitlines()]
        read = [json.loads(x) for x in (args.output/'rivals'/(name + '.jsonl')).read_text().splitlines()][:len(first)]
        same = [(a['id'], a['think']['sha'], a['choice'], a['steps']) == (b['id'], b['sha'], b['choice'], b['steps'])
                for a, b in zip(live, read, strict=True)]
        log(args.output/'live'/'checks.jsonl', dict(rival=name, same=sum(same), of=len(same)))
        print('live', name, sum(same), 'of', len(same), flush=True)
    # One request at a time, as a chat would see it.
    for turn, row in enumerate(prepared[:args.single]):
        for arm in ('stock', 'r4')[::-1 if turn % 2 else 1]:
            run(arm, [row], 'single-' + arm)
    check(weights(model.layers, pairs) == before, 'bytes after undo')
    write(args.output/'receipt.json', dict(
        model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, count=len(rows), cap=CAP, lanes=think.LANES, threads=6,
        data=sha(args.data), tuned=sha(args.tuned), adapter=sha(args.adapter/'adapter_model.safetensors'),
        adapter_bytes=(args.adapter/'adapter_model.safetensors').stat().st_size, worker=sha(__file__), simple=sha(simple.__file__),
        installer=sha(adapter.__file__), parity=parity, weights=before, model_load_ns=load_ns, adapter_read_ns=read_ns,
        dense_copy_bytes=sum(a.shape[1] * b.shape[0] * 4 for a, b in pairs.values()),
        files={str(p.relative_to(args.output)): sha(p) for p in sorted(args.output.rglob('*.jsonl')) if p.name != 'private.jsonl'},
        serve_ns=clock() - begin, cpu_seconds=time.process_time()))
    print('done: every matrix holds its original bytes', flush=True)


def flipped(output, name):
    return any(json.loads(x).get('opening_flip') for x in (output/'rivals'/(name + '.jsonl')).read_text().splitlines())


def pushed_run(model, special, push, ids, batch, out):
    with simple.Pushed(model, special[1], push):
        return think.serve(model, ids, batch, CAP, special, out)


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('data', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--tuned', type=Path, required=True, help='settings.json: caps and pushes, the one matched to rank 4 first')
    p.add_argument('--single', type=int, default=12)
    execute(p.parse_args())
