"""One resident, pinned Inkling CPU model. Private token artifacts stay in the run folder."""
from collections import defaultdict
import contextlib
import hashlib
import json
import os
from pathlib import Path
import sys
import time

import torch as t
from common import HERE, MANIFEST, NAMES, SHAPES, check, emit, raw, sha

BASE = 'db5164e8ccda3779561ba5ad76cc63f262c00b8a346c5c282b3c816ffe896a3b'
PROBES = '1d71fc86783e4a2802809948aee26ff880505c4f451467cbce625623786b307d'
check(len(BASE) == len(PROBES) == 64, 'truncated digest')
LIMIT = 96
SYS = Path(os.environ['IW12_SERVICE']).resolve()
MODEL = Path(os.environ['MODEL']).resolve()
DATA = HERE.parent / 'data'
ts = time.perf_counter


def read(file):
    return json.loads(file.read_bytes())


def write(file, obj):
    with file.open('x') as out:
        json.dump(obj, out, allow_nan=False, sort_keys=True)
        out.write('\n')


def attach():
    for line in (HERE / 'SERVICE.sha256').read_text().splitlines():
        expected, filename = line.split()
        check(sha((SYS / filename).read_bytes()) == expected, filename)
    check(sha((MODEL / 'manifest.json').read_bytes()) == MANIFEST, 'checkpoint')
    os.chdir(SYS)
    sys.path.insert(0, str(SYS))
    os.environ['LIFT'] = str(SYS / 'libdeskrank.so')
    os.environ['ROUTED'] = str(SYS / 'routed.so')
    import run
    import corpus
    check(sha((MODEL / 'tokenizer.json').read_bytes()) == corpus.TK, 'tokenizer')
    return run.tokenizer


def packet(label, answers=False):
    suffix = 'answers' if answers else 'prompts'
    file = DATA / f'{label}-{suffix}.json'
    hashes = {line.split()[1]: line.split()[0] for line in (HERE / 'TASKS.sha256').read_text().splitlines()}
    check(sha(file.read_bytes()) == hashes[file.name], file.name)
    return read(file)


def rows(tok, label, shots=False):
    from corpus import PREFACE, USER, END, MODEL as REPLY, STOP
    encode = lambda s: tok.encode(s, add_special_tokens=False).ids
    prefix = PREFACE
    if shots:
        examples = packet('train', True)
        prefix += ''.join(USER + q['prompt'] + END + REPLY + examples[q['id']] + END
                          for q in packet('train')[:4])
    goals = packet(label, True) if label in ('train', 'validation') else None
    items = []
    for row in packet(label):
        ids = encode(prefix + USER + row['prompt'] + END + REPLY)
        check(len(ids)+LIMIT <= 1024, 'prompt length')
        item = dict(case=row['id'], ids=ids)
        if goals:
            g = encode(goals[row['id']] + END)
            check(len(g) <= LIMIT and g[-1] == STOP and STOP not in g[:-1], 'target')
            item['goal'] = g
        items.append(item)
    return items


def groups(items, cap=8):
    # Limit distinct trie nodes, not just average prompt length.
    batch = {}
    prefixes = set()
    for r in sorted(items, key=lambda q: (len(q['ids']), q['case'])):
        ids = r['ids']
        p = {tuple(ids[:i]) for i in range(1, len(ids)+1)}
        if batch and (len(batch) >= cap or len(prefixes | p) > 880):
            yield batch
            batch, prefixes = {}, set()
        batch[r['case']] = ids
        prefixes |= p
        check(len(prefixes) <= 880, 'prefill too large')
    if batch:
        yield batch


def preflight(tok):
    for name in ('train', 'validation', 'dev', 'shots'):
        items = rows(tok, 'dev' if name == 'shots' else name, name == 'shots')
        emit(event='inputs', split=name, count=len(items), longest=max(len(i['ids']) for i in items),
             batches=[len(g) for g in groups(items)])


class Resident:
    def __init__(self, tok):
        from run import initialize, model
        from run_policy import PolicyStream
        import learn_seq
        import measure
        t.set_grad_enabled(False)
        self.tok = tok
        self.model = initialize()
        rt = learn_seq.setup(self.model, model, os.environ['LIFT'])
        self.serve = PolicyStream(self.model, model, rt)
        self.keep = measure.keep(tok)
        self.weights = []
        for i, layer in enumerate(self.model.layers):
            for name, shape in zip(NAMES, SHAPES, strict=True):
                x = layer[name]
                check(tuple(x.shape) == shape and x.dtype == t.float32 and x.is_contiguous()
                      and x is self.model.d[f'model.layers.{i}.{name}'], 'site binding')
                self.weights.append(x)
        check(len(self.weights) == 96 and learn_seq.stamp(self.model) == BASE, 'model digest')
        self.ref = self.probe()
        check(sha(raw(self.ref)) == PROBES, 'base logits')
        self.keys = t.tensor([q[-1][0] for q in self.keep])
        self.correct = self.ref.argmax(1) == self.keys
        check(int(self.correct.sum()) == 15, 'factual reference')
        emit(event='open', model=BASE, logits=PROBES, words=sum(x.numel() for x in self.weights))

    def probe(self):
        return self.serve.full([q[2] for q in self.keep], [])

    def facts(self):
        z = self.probe()
        top = z.argmax(1)
        lost = [q[1] for i, q in enumerate(self.keep) if self.correct[i] and top[i] != self.keys[i]]
        return dict(kept=15-len(lost), lost=lost, sha=sha(raw(z)),
                    rms=float((z-self.ref).square().mean().sqrt()), top=top.tolist())

    def verify(self, label, full=False):
        import learn_seq
        check(sha(raw(self.probe())) == PROBES, 'restored probes')
        if full:
            check(learn_seq.stamp(self.model) == BASE, 'whole model changed')
        emit(event='restored', arm=label, sha=PROBES, model=BASE if full else None)

    def decode(self, items, label, out):
        from corpus import STOP
        start = ts()
        pred = {}
        info = []
        for idx, b in enumerate(groups(items)):
            body, cost = self.serve.generate(b, limit=LIMIT)
            for k, v in body.items():
                ended = v[-1] == STOP
                check(v and (ended or len(v) == LIMIT) and STOP not in v[:-1], 'stop')
                pred[k] = dict(text=self.tok.decode(v[:-1] if ended else v, skip_special_tokens=False),
                               tokens=len(v), ended=ended)
            info.append({k: cost[k] for k in ('nodes', 'prefix', 'emitted', 'cache_bytes', 'prefill_s',
                                             'decode_s', 'output_ids', 'first_logits')})
            emit(event='batch', arm=label, index=idx, elapsed=round(ts()-start, 2), n=len(b), **info[-1])
        check(len(pred) == len(items), 'incomplete decode')
        file = out / (label + '.predictions')
        write(file, pred)
        emit(event='decode', arm=label, count=len(pred), seconds=ts()-start, sha=sha(file.read_bytes()),
             tokens=sum(v['emitted'] for v in info), cache=max(v['cache_bytes'] for v in info),
             prefill=sum(v['prefill_s'] for v in info), decode=sum(v['decode_s'] for v in info))

    @contextlib.contextmanager
    def teacher(self):
        try:
            report = self.serve.attach_public('hemlang')
            emit(event='teacher', size=report['info']['payload_bytes'], sha=report['info']['sha'])
            yield self.serve.public
        finally:
            self.serve.release()

    def capture(self, split, out):
        """Exactly six positions per target on every traversal of the actual teacher."""
        from target_loss import trace
        from torch.nn.functional import cross_entropy
        import measure
        features = defaultdict(list)
        items = rows(self.tok, split)
        for start in range(0, len(items), 4):
            batch = items[start:start+4]
            tree, targets, total = trace(batch)
            select, offset = [], 0
            for row in batch:
                n = len(row['goal'])
                select.extend(tree.ends[offset + j*(n-1)//5] for j in range(6))
                offset += n
            self.serve.set([], False)
            try:
                m = self.model
                m.dist, m.conv = tree.dist, tree.conv
                products = m.attention
                check(isinstance(products, measure.Products), 'not a teacher')
                original = products.read
                def tap(x, i, name):
                    if name in NAMES[:3]:
                        features[4*i + NAMES.index(name)].append(x[select].clone())
                    return original(x, i, name)
                products.read = tap
                z = self.serve.forward(tree.ids, tree.ends)
                emit(event='capture', split=split, batch=start//4, tokens=total,
                     nll=float(cross_entropy(z, targets)), hits=int((z.argmax(1) == targets).sum()))
                del z
            finally:
                self.serve.clear()
                products.read = original
        for s, blocks in features.items():
            check(len(blocks) == len(items)//4*(3 if 6 <= s//4 < 18 else 1), 'missing recurrence')
            a, b = self.serve.public.attn[(s//4, NAMES[s%4])]
            x = t.cat(blocks)
            target = (x @ a.T) @ b.T
            check(bool(t.isfinite(target).all()) and float(target.norm()) > 0, 'target')
            file = out / f'{split}-{s}.pt'
            t.save((x, target), file)
            emit(event='target', split=split, site=s, rows=len(x), sha=sha(file.read_bytes()),
                 x=sha(raw(x)), delta=sha(raw(target)), energy=float(target.square().sum()))
        check(len(features) == 72, 'missing sites')
