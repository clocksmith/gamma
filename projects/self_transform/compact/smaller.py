"""Does Inkling answer as well with 4-bit weights? PLAN.md's trial, on the processor, in one process that holds the original.

usage: smaller.py OUT TEXTS.jsonl REQUESTS.jsonl --dense FOLDER --experts FOLDER [--window N] [--answer N] [--count]
FOLDERs are make_dense.mjs's and make_experts.py's. The changed weights stand beside the original, which is never written to.
TEXTS are chats that the original wrote (pick_texts.py), each an id, its messages, a thought or null, and an answer. Every version reads the same tokens, and we
compare its next token with the original's at every place where the original wrote one. REQUESTS are questions, each an id and its messages. Every
version answers them with the answer opened, so without a thought. Runs from round 2's folder (quick.py). No answer key enters this process.
"""
import argparse
from hashlib import sha256
import inspect
import json
import os
from pathlib import Path
import textwrap
import time

import numpy as np
from tokenizers import Tokenizer
import torch

import cpu
import generate
import passes
import quick
import shared
import think
from common import check, clock, log, sha, write
from cost import marks, rotation
from inkling import TOKENIZER
from long import Long

SITES = ('q_proj.linear', 'k_proj.linear', 'v_proj.linear', 'o_proj.linear', 'o_proj.gate_proj')
HEAD, WORDS = 'lm_head.weight', 'model.embed_tokens.weight'
ARMS = dict(stock=(), experts=('experts',), attention=('attention',), head=('head',), all=('experts', 'attention', 'head', 'words'))
MARK, LIMIT = '\n\nQuestion: ', .10  # a version whose next token differs more often than LIMIT is broken, and answers no question


def patched():
    source = textwrap.dedent(inspect.getsource(cpu.Model.moe))
    check(source.count('i < 20') == 4, 'reader source')
    scope = {}
    exec(compile(source.replace('i < 20', 'i in self.four'), 'moe', 'exec'), vars(cpu), scope)  # with cpu.py's own globals, so that shared.Picks still sees every choice
    return scope['moe']


class Smaller(passes.Folded):
    """The reader of round 2. `four` names the layers whose experts are NVFP4."""
    four = frozenset(range(20))
    moe = patched()

    def pinned(self, ids):
        self.__class__ = cpu.Model
        try:
            return self.hidden(ids)
        finally:
            self.__class__ = Smaller


def q4k(raw, rows, cols):
    """Doppler's reading of its Q4_K bytes, 144 for each 256 weights. test_smaller.py holds it against Doppler's own."""
    b = raw.reshape(-1, 144)
    h, p = b[:, :4].copy().view('<f2').astype(np.float32), b[:, 4:16]
    high = lambda v: ((v >> 6) & 3) << 4
    s = np.concatenate([p[:, :4] & 63, high(p[:, :4]) | p[:, 8:] & 15], 1).astype(np.float32)
    m = np.concatenate([p[:, 4:8] & 63, high(p[:, 4:8]) | p[:, 8:] >> 4], 1).astype(np.float32)
    n = b[:, 16:].reshape(-1, 4, 1, 32)
    codes = np.concatenate([n & 15, n >> 4], 2).reshape(-1, 8, 32)
    out = (h[:, :1] * s)[:, :, None].astype(np.float64) * codes - (h[:, 1:] * m)[:, :, None]
    return out.astype(np.float32).reshape(rows, cols)


def load_dense(folder, name, index):
    raw = np.fromfile(folder/(name + '.q4k'), np.uint8)
    rows, cols = index['tensors'][name]['shape']
    check(sha256(raw).hexdigest() == index['tensors'][name]['sha256'] and len(raw) == rows * cols // 256 * 144, 'bytes of ' + name)
    out, step = torch.empty(rows, cols), 4096
    for r in range(0, rows, step):
        n = min(step, rows - r)
        out[r:r + n] = torch.from_numpy(q4k(raw[r * cols // 256 * 144:(r + n) * cols // 256 * 144], n, cols))
    check(bool(torch.isfinite(out).all()), 'nonfinite ' + name)
    return out


def load_experts(folder, index):
    parts = {}
    for name, x in index['tensors'].items():
        layer, part = int(name.split('.')[2]), name.rsplit('.', 1)[1]
        cols = 2304 if part == 'gate_up_proj' else 1152
        check(all(sha(folder/f) == h for f, h in x['sha256'].items()), 'bytes of ' + name)
        read = lambda end, kind, *shape: torch.from_numpy(np.fromfile(folder/f'{name}{end}.bin', kind)).view(shape)
        parts.setdefault(layer, {}).update({
            f'mlp.experts.{part}': read('', np.uint8, 128, 2304, cols // 2), f'mlp.experts.{part}_scale': read('_scale', np.uint8, 128, 2304, cols // 16),
            f'mlp.experts.{part}_amax': read('_amax', np.float32, 128), f'mlp.experts.{part}_outer_scale_denominator': torch.tensor([x['denominator']])})
    check(set(parts) == set(range(20, 24)) and all(len(p) == 8 for p in parts.values()), 'experts')
    return parts


class Versions:
    """Puts one version's weights in place of the original's. Leaving puts the original's own tensors back."""

    def __init__(self, model, dense, experts):
        self.model, self.stock, self.words = model, model.layers, model.d[WORDS]
        self.head = model.d[HEAD].float()
        small, big = (json.loads((f/'index.json').read_text()) for f in (dense, experts))
        self.parts = dict(experts=load_experts(experts, big), head=load_dense(dense, HEAD, small), words=load_dense(dense, WORDS, small),
                          attention={i: {f'self_attn.{s}.weight': load_dense(dense, f'model.layers.{i}.self_attn.{s}.weight', small) for s in SITES} for i in range(24)})
        for i, layer in self.parts['attention'].items():
            check(all(x.shape == self.stock[i][k].shape and self.stock[i][k].dtype == torch.float32 for k, x in layer.items()), f'attention {i}')
        self.leave()

    def enter(self, arm):
        what, m = ARMS[arm], self.model
        m.layers = [{**x, **(self.parts['attention'][i] if 'attention' in what else {}), **(self.parts['experts'].get(i, {}) if 'experts' in what else {})}
                    for i, x in enumerate(self.stock)]
        m.four = frozenset(range(24 if 'experts' in what else 20))
        m.head = self.parts['head'] if 'head' in what else self.head
        m.d[WORDS] = self.parts['words'] if 'words' in what else self.words

    def leave(self):
        self.enter('stock')
        check(all(x[k] is self.stock[i][k] for i, x in enumerate(self.model.layers) for k in x) and self.model.head is self.head and self.model.d[WORDS] is self.words and self.model.four == frozenset(range(20)), 'undo')


def written(tok, row):
    """The whole chat as tokens, and where the original's own words begin."""
    asked = quick.text(row, '0')
    start = tok.encode(asked, add_special_tokens=False).ids
    own = (think.THINK + row['thought'] + think.END + think.MODEL if row['thought'] else '') + think.TEXT + row['answer'] + think.END
    ids = start + tok.encode(own, add_special_tokens=False).ids
    check(tok.decode(ids, skip_special_tokens=False) == asked + own, 'encoding ' + row['id'])
    return ids, len(start)


def states(model, batch):
    """The last states that predict each token the original wrote. All chats of a batch are read side by side."""
    cache = Long(len(batch), max(len(ids) for ids, _ in batch) + 1)
    kept = []
    for j, (ids, start) in enumerate(batch):
        cache.prefill(j, start)
        kept.append([model.read(ids[:start], cache)[-1:].clone()])
    for at in range(max(len(ids) - start for ids, start in batch) - 1):
        live = [j for j, (ids, start) in enumerate(batch) if start + at < len(ids) - 1]
        cache.step(live)
        for j, h in zip(live, model.read([batch[j][0][batch[j][1] + at] for j in live], cache)):
            kept[j].append(h[None].clone())
    return [torch.cat(x) for x in kept]


def compare(mine, my_head, theirs, their_head, picks):
    """At each place: is the first choice the same, how far do the probabilities move (KL, in nats), and the loss on the token really written."""
    same, moved, loss = [], [], []
    for a, b, p in zip(mine.split(128), theirs.split(128), picks.split(128)):
        x, y = (torch.log_softmax(30 * torch.tanh(h @ w.T / 30), 1) for h, w in ((a, my_head), (b, their_head)))
        same += (x.argmax(1) == y.argmax(1)).tolist()
        moved += (y.exp() * (y - x)).sum(1).tolist()
        loss += (y.gather(1, p[:, None]) - x.gather(1, p[:, None]))[:, 0].tolist()
    return dict(places=len(same), other=len(same) - sum(same), moved=float(np.mean(moved)), loss=float(np.mean(loss)))


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
    check(all(x is not None for x in special), 'special tokens')
    texts, rows = ([json.loads(x) for x in f.read_text().splitlines()] for f in (args.texts, args.requests))
    check(all(set(r) == {'id', 'messages', 'thought', 'answer'} for r in texts) and all(set(r) == {'id', 'messages'} for r in rows)
          and len({r['id'] for r in texts}) == len(texts) and len({r['id'] for r in rows}) == len(rows), 'fields')
    chats = [written(tok, r) for r in texts]
    rows, group = shared.grouped(rows, MARK)
    ready = [(r['id'], quick.prompt(tok, r, '0', args.window, args.answer)) for r in rows]
    print(len(texts), 'texts with', sum(len(i) - s for i, s in chats), 'written tokens, longest', max(len(i) for i, _ in chats), '|', len(rows), 'questions, longest', max(len(p) for _, p in ready), flush=True)
    if args.count:
        return
    cpu.guard(60)
    made = {k: sha(f/'index.json') for k, f in (('dense', args.dense), ('experts', args.experts))}
    data, modules = {k: sha(f) for k, f in (('texts', args.texts), ('requests', args.requests))}, quick.engine()
    args.output.mkdir(mode=0o700)
    model = Smaller(root)
    before = quick.every(model.layers)
    generate.ANSWER, generate.WINDOW = args.answer, args.window
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    parity = shared.qualify(model, tok, checks)
    versions = Versions(model, args.dense, args.experts)
    print('the original equals the pinned reader', parity, flush=True)

    # 1. The same text. A planted fault has to be caught: in every expert of layers 20 to 23, the rows of one matrix are shifted by one.
    totals = {a: dict(places=0, other=0, moved=0., loss=0.) for a in (*ARMS, 'fault') if a != 'stock'}
    spent = dict.fromkeys(ARMS, 0)
    for n in range(0, len(chats), think.LANES):
        batch = chats[n:n + think.LANES]
        base = states(model, batch)
        for a in totals:
            if a == 'fault' and n:
                continue
            begin = clock()
            versions.enter('experts' if a == 'fault' else a)
            if a == 'fault':
                for i in range(20, 24):
                    model.layers[i]['mlp.experts.down_proj'] = model.layers[i]['mlp.experts.down_proj'].roll(1, 1)
            for j, h in enumerate(base if a == 'head' else states(model, batch)):  # another head changes no state before it
                ids, start = batch[j]
                got = compare(h, model.head, base[j], versions.head, torch.tensor(ids[start:]))
                log(args.output/'texts.jsonl', dict(id=texts[n + j]['id'], arm=a, **got))
                for k in ('places', 'other'):
                    totals[a][k] += got[k]
                for k in ('moved', 'loss'):
                    totals[a][k] += got[k] * got['places']
            versions.leave()
            if a in spent:
                spent[a] += clock() - begin
            print('text', a, min(n + think.LANES, len(chats)), '/', len(chats), flush=True)
    for x in totals.values():
        x.update(share=x['other'] / x['places'], moved=x['moved'] / x['places'], loss=x['loss'] / x['places'])
    write(args.output/'texts.json', totals)
    check(totals['fault']['share'] > LIMIT, 'the planted fault was not caught')
    check(all(x['moved'] > 1e-7 for x in totals.values()), 'a version reads exactly like the original, so its weights were not swapped in')
    arms = ['stock', *(a for a in ARMS if a != 'stock' and totals[a]['share'] <= LIMIT)]
    print('going on with', arms, {a: round(x['share'], 4) for a, x in totals.items()}, flush=True)

    # 2. The same questions. If every version is broken there is nothing to compare, and the run ends here.
    if arms == ['stock']:
        return
    shelf, gaps, steps, served, orders = {a: shared.Shelf(ready, group) for a in arms}, {}, dict.fromkeys(arms, 0), dict.fromkeys(arms, 0), []
    for a in arms:
        (args.output/a).mkdir(mode=0o700)
        versions.enter(a)
        gaps[a] = shared.warm(model, shared.Shelf(ready, group), shared.ends(ready, group))
        versions.leave()
    for n in range(0, len(ready), think.LANES):
        orders.append(rotation(arms, n // think.LANES))
        for a in orders[-1]:
            versions.enter(a)
            begin = clock()
            record = shared.serve(model, tok, ready[n:n + think.LANES], shelf[a], marks(special, '0'), args.output/a)
            served[a] += clock() - begin
            versions.leave()
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + think.LANES, len(ready)), '/', len(ready), 'steps', steps[a], flush=True)
    check(quick.every(model.layers) == before, 'bytes after undo')
    check(data == {k: sha(f) for k, f in (('texts', args.texts), ('requests', args.requests))} and modules.items() <= quick.engine().items(), 'a file changed during the run')
    write(args.output/'receipt.json', dict(
        model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arms=arms, dropped=sorted(set(ARMS) - set(arms)), limit=LIMIT, weights=before, made=made, data=data, modules=modules,
        parity=parity, shared_gap=gaps, answers={a: sha(args.output/a/'answers.jsonl') for a in arms}, texts=sha(args.output/'texts.jsonl'), steps=steps, serve_ns=served, text_ns=spent,
        orders=orders, window=args.window, answer_cap=args.answer, count=len(ready), cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('texts', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('--dense', type=Path, required=True)
    p.add_argument('--experts', type=Path, required=True)
    p.add_argument('--window', type=int, default=2048)
    p.add_argument('--answer', type=int, default=300)
    p.add_argument('--count', action='store_true', help='print the sizes and stop before the model loads')
    execute(p.parse_args())
