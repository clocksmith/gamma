"""Write each query at once and keep what Inkling knew while it wrote. Then ask it once whether the query is right.

usage: record.py OUT REQUESTS.jsonl EXAMPLES.jsonl --answer N [--lanes N] [--again] [--device cuda --saved SAVED.pt [--gigabytes N]] [--count]
Runs from the runner's folder, beside quick.py, shared.py and device.py, and changes none of them. The prompts are quick.py's with the solved
examples, effort 'none' and the answer opened, so there is no thought. Decoding is greedy. No key enters this process.

Nothing here adds a model step to an answer. The two early readings use the output head twice more for each token, which costs seconds. For every token written it keeps the token's log-probability, its lead over the runner-up and the
entropy; the same token's log-probability read straight from the state after passes 1 and 2; and how far the ninth expert was behind the eighth.
For every answer it keeps 16 states: after passes 1, 2, 3 and at the end, each at the first and the last step and averaged over all tokens and
over the tokens that name something. The question afterwards costs its own tokens and is counted apart.
--again reads every finished answer once more in one piece. What it shows has to be what was seen while writing. That is for the practice run.
OUT gets answers.jsonl for the grader, records.jsonl, states.f16 with one row of 4 x 4 x WIDTH half floats for each record, and receipt.json.
"""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import resource
import sys

import torch

import shared
from common import check, clock, log

MARK = '\n\nQuestion: '
ASK = 'Does this query return exactly what the question asks for? Answer Yes or No.'
END_OF_PASS = 17  # the last of the twelve blocks that run three times
SITES, POOLS = ('pass 1', 'pass 2', 'pass 3', 'end'), ('first', 'last', 'all', 'names')
LANE = 393216  # bytes of the cache for one position of one lane
PARTS = ((0, 6), (6, 18), (18, 30), (30, 42), (42, 48))  # block visits: stem, passes 1 to 3, coda
SQL = set('select from where group by order having limit join on as and or not in like between is null distinct count sum avg min max asc desc union intersect '
          'except all exists case when then else end inner left right outer cast with sql sqlite'.split())


def names(piece):
    """Does this token name a table, column or value, or part of one? SQL's own words and signs do not."""
    word = piece.strip().lower()
    return bool(re.search(r'\w', word)) and word not in SQL


class Watch(shared.Picks):
    """For the step just read: the state after each pass, and the lead of the eighth expert over the ninth at each of the 48 visits."""

    def fresh(self):
        self.ends, self.leads = [], []

    def argsort(self, score, **how):
        order = torch.argsort(score, **how)
        edge = score.gather(1, order[:, 7:9])
        self.leads.append(edge[:, 0] - edge[:, 1])
        return order

    @contextmanager
    def on(self, model):
        plain = model.block

        def block(i, h, states, msg):
            out = plain(i, h, states, msg)
            if i == END_OF_PASS:
                self.ends.append(out)
            return out
        self.fresh()
        model.block = block
        try:
            with self.watch(model):
                yield self
        finally:
            del model.block


def rms(x):
    return x * torch.rsqrt(x.square().mean(-1, keepdim=True) + 1e-6)


def look(model, h, ends, leads):
    """What one step shows about the token it chooses, for each lane, and the scores of all tokens."""
    check(len(ends) == 3 and len(leads) == PARTS[-1][1], 'three passes and 48 visits')
    if not hasattr(model, 'head'):
        model.top(h[:1])  # makes the float copy of the head
    raw = h @ model.head.T
    token, score = raw.argmax(1), 30*torch.tanh(raw/30)
    logp, two = score.log_softmax(1), score.topk(2, 1).values
    out = dict(token=token, logp=logp.gather(1, token[:, None])[:, 0], margin=two[:, 0] - two[:, 1], entropy=-(logp.exp()*logp).sum(1))
    for n, state in enumerate(ends[:2], 1):
        early = 30*torch.tanh(((rms(state)*model.d['model.norm.weight']) @ model.head.T)/30)
        out[f'pass{n}'] = early.log_softmax(1).gather(1, token[:, None])[:, 0]
        out[f'same{n}'] = (early.argmax(1) == token).float()
    lead = torch.stack(leads)
    for n, (a, b) in enumerate(PARTS):
        out[f'lead{n}'] = lead[a:b].min(0).values
    check(all(bool(torch.isfinite(v).all()) for v in out.values()), 'a signal that is not finite')
    states = torch.stack([*ends, h], 1)
    states = states/states.norm(dim=-1, keepdim=True).clamp(min=1e-6)
    return {k: v.tolist() for k, v in out.items()}, states, score


class Pool:
    """The four averages of an answer's states."""

    def __init__(self, first):
        self.first, self.last, self.all, self.names, self.n, self.m = first, first, torch.zeros_like(first), torch.zeros_like(first), 0, 0

    def add(self, state, named):
        self.last, self.all, self.n = state, self.all + state, self.n + 1
        if named:
            self.names, self.m = self.names + state, self.m + 1

    def rows(self):
        return torch.stack([self.first, self.last, self.all/max(self.n, 1), self.names/self.m if self.m else self.all/max(self.n, 1)])


def serve(model, watch, tok, batch, shelf, marks, window, most, question=(), votes=None):
    """Answers as shared.serve writes them with the answer opened, and what was seen on the way. `question` is asked after each answer."""
    end, text, stop = marks
    begin = clock()
    starts = shelf.take(model, batch)
    cache, rows = shared.room(model, starts, window), []
    for start, (rid, ids) in zip(starts, batch):
        rows.append(dict(id=rid, stage='write', feed=[*ids[start.length:], text], answer=[], seen=[], pool=None, ended=None, sure=None, prompt_tokens=len(ids),
                         read_alone=len(ids) - start.length, steps=0, asked=0))
    timer = clock()
    while live := [j for j, x in enumerate(rows) if x['stage'] != 'done']:
        cache.step(live)
        watch.fresh()
        h = model.read([rows[j]['feed'].pop(0) for j in live], cache)
        for j in live:
            rows[j]['asked' if rows[j]['stage'] == 'ask' else 'steps'] += 1
        ready = [k for k, j in enumerate(live) if not rows[j]['feed']]
        if not ready:
            continue
        found, states, score = look(model, h[ready], [x[ready] for x in watch.ends], [x[ready] for x in watch.leads])
        for n, k in enumerate(ready):
            x = rows[live[k]]
            if x['stage'] == 'ask':
                x.update(sure=float(score[n, votes[0]] - score[n, votes[1]]), stage='done')
                continue
            one = {key: v[n] for key, v in found.items()}
            over = one['token'] in (end, stop)
            one['names'] = not over and names(tok.decode([one['token']], skip_special_tokens=False))
            x['pool'] = x['pool'] or Pool(states[n])
            if over or len(x['answer']) < most:  # the token that a full answer has no room for is not part of it
                x['seen'].append(one)
                x['pool'].add(states[n], one['names'])
            if over or len(x['answer']) == most:
                x.update(ended=over, stage='ask' if question else 'done', feed=[end, *question] if question else [])
            else:
                x['answer'].append(one['token'])
                x['feed'] = [one['token']]
    wall = clock() - timer
    kept = torch.stack([x['pool'].rows() for x in rows]).to(torch.float16).cpu()
    out = [dict(id=x['id'], answer=tok.decode(x['answer'], skip_special_tokens=False), ended=x['ended'], answer_tokens=len(x['answer']), prompt_tokens=x['prompt_tokens'],
                sure=x['sure'], steps=x['steps'] - x['read_alone'], read_alone=x['read_alone'], asked=x['asked'],
                seen={k: [round(float(s[k]), 5) for s in x['seen']] for k in x['seen'][0]}) for x in rows]
    return out, kept, dict(requests=len(rows), decode_ns=wall, prefill_ns=timer - begin)


def compare(model, watch, ready, found, states, text):
    """Read each prompt with its answer in one piece. How often does it show another token, another score or another state?

    A few may differ, because two experts can score so alike that rounding picks between them, and one such pick moves every later token.
    """
    tokens, scores, turned = [], [], []
    for (_, ids), r, kept in zip(ready, found, states, strict=True):
        wrote = [int(t) for t in r['seen']['token']]
        whole = [*ids, text, *wrote[:-1]]
        cache = shared.Long(1, len(whole))  # without it the reader takes at most 1,024 tokens and never drops one from view
        cache.prefill(0, len(whole))
        watch.fresh()
        h, at = model.read(whole, cache), slice(len(ids), None)
        one, every, _ = look(model, h[at], [x[at] for x in watch.ends], [x[at] for x in watch.leads])
        check(len(one['token']) == len(wrote), 'the length of a second reading')
        tokens += [a == b for a, b in zip(one['token'], wrote)]
        scores += [abs(a - b) for key in ('logp', 'pass1', 'pass2') for a, b in zip(one[key], r['seen'][key])]
        pool = Pool(every[0])
        for state, named in zip(every, r['seen']['names']):
            pool.add(state, named)
        turned += (1 - torch.nn.functional.cosine_similarity(pool.rows().float(), kept.to(h.device).float(), dim=-1)).flatten().tolist()
    share = lambda x: round(sum(x)/len(x), 4)
    out = dict(tokens=len(tokens), same_token=share(tokens), score_within_a_twentieth=share([x < .05 for x in scores]), widest_score=round(max(scores), 4),
               state_within_a_thousandth=share([x < 1e-3 for x in turned]), widest_state=round(max(turned), 5))
    return out | dict(passed=min(out['same_token'], out['score_within_a_twentieth'], out['state_within_a_thousandth']) >= .98)


@torch.inference_mode()
def execute(args):
    from tokenizers import Tokenizer
    import cpu
    import passes
    import quick
    import think
    from common import sha, write
    from inkling import TOKENIZER
    gpu, root = args.device == 'cuda', Path(os.environ['MODEL'])
    check((gpu or torch.get_num_threads() == 6) and gpu == bool(args.saved) and 0 < args.lanes <= 12, 'worker configuration')
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    code = lambda words: tok.encode(words, add_special_tokens=False).ids
    marks = [tok.token_to_id(x) for x in (think.END, think.TEXT, quick.STOP)]
    votes = [code(x) for x in ('Yes', 'No')]
    check(None not in marks and all(len(v) == 1 for v in votes), 'special tokens')
    question = code(quick.STOP + '<|message_user|>' + think.TEXT + ASK + think.END + think.MODEL + think.TEXT)
    rows, shown = ([json.loads(x) for x in p.read_text().splitlines()] for p in (args.requests, args.examples))
    check(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'messages'} for r in rows), 'requests hold an id and messages')
    rows, group = shared.grouped(rows, MARK)
    ready = [(r['id'], quick.prompt(tok, r, quick.LEVELS['none'], 8192, args.answer + len(question), shown)) for r in rows]
    asks, longest = {r['id']: r['messages'][-1]['content'].rsplit(MARK, 1)[1] for r in rows}, max(len(p) for _, p in ready)
    window = longest + args.answer + len(question) + 8  # the longest prompt, its opened answer, and the question afterwards
    # On the CPU: 28 GB is what small runs reached, then one batch with its whole window and up to three openings. Row 49's round fits this too.
    most = args.gigabytes if gpu else round(28 + (args.lanes*window + 3*longest)*LANE/1e9, 1)
    shelf = shared.Shelf(ready, group)
    print(len(rows), 'questions, longest prompt', longest, 'positions', window, 'largest memory in GB', most, 'read once', sum(shelf.cut.values()), 'read alone', sum(len(p) - shelf.cut[group[i]] for i, p in ready),
          'asked after each', len(question) + 1, flush=True)
    if args.count:
        return
    data, examples = sha(args.requests), sha(args.examples)
    cpu.guard(max(60, (most + 35)/1.0737))  # what it may take, and what cpu.py wants free while it reads, 32 GiB. Loading wants 60 GiB
    args.output.mkdir(mode=0o700)
    if gpu:
        import device
        saved = torch.load(args.saved, map_location='cpu')
        check(saved['pin'] == cpu.PIN, 'the saved readings')
        torch.cuda.set_per_process_memory_fraction(args.gigabytes*1e9/torch.cuda.get_device_properties(0).total_memory)
        torch.set_default_device(args.device)
    model = device.Reader(root, args.device) if gpu else passes.Folded(root)
    parity = shared.qualify(model, tok, [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]])
    parity |= dict(cpu=quick.reads(model, saved, 'stock')) if gpu else {}
    parity['shared'] = shared.warm(model, shared.Shelf(ready, group), shared.ends(ready, group))
    totals, watch, batches = dict(decode_ns=0, prefill_ns=0), Watch(), []
    steps = 0
    with watch.on(model), (args.output/'states.f16').open('wb') as raw:
        for n in range(0, len(ready), args.lanes):
            if gpu:
                torch.cuda.empty_cache()  # as quick.py does, so that every batch finds the same room
            found, states, cost = serve(model, watch, tok, ready[n:n + args.lanes], shelf, marks, window, args.answer, question, [v[0] for v in votes])
            raw.write(states.numpy().tobytes())
            if args.again:
                batches.append(compare(model, watch, ready[n:n + args.lanes], found, states, marks[1]))
                print('read again', batches[-1], flush=True)
            for r in found:
                log(args.output/'records.jsonl', r | dict(question=asks[r['id']]))
                log(args.output/'answers.jsonl', dict(id=r['id'], answer=r['answer']))
            totals = {k: v + cost[k] for k, v in totals.items()}
            steps += sum(r['steps'] + r['read_alone'] + r['asked'] for r in found)
            print(min(n + args.lanes, len(ready)), '/', len(ready), flush=True)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform == 'darwin' else 1024)/1e9
    print('largest memory in GB', round(peak, 1), 'seconds', {k: round(v/1e9) for k, v in totals.items()}, 'steps', steps, flush=True)
    check((data, examples) == (sha(args.requests), sha(args.examples)), 'a file changed during the run')
    write(args.output/'receipt.json', dict(model=cpu.PIN, count=len(rows), requests=data, examples=examples, ask=ASK, parity=parity, device=args.device, lanes=args.lanes,
                                           window=window, answer_cap=args.answer, again=batches, largest_memory_gb=round(peak, 1), read_once=shelf.read_tokens, **totals, modules=quick.engine(),
                                           **{f.split('.')[0]: sha(args.output/f) for f in ('answers.jsonl', 'records.jsonl', 'states.f16')}))
    check(all(b['passed'] for b in batches), 'a second reading differs from what was seen while writing')


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('examples', type=Path)
    p.add_argument('--answer', type=int, required=True)
    p.add_argument('--lanes', type=int, default=12)
    p.add_argument('--again', action='store_true')
    p.add_argument('--device', choices=('cpu', 'cuda'), default='cpu')
    p.add_argument('--saved', type=Path)
    p.add_argument('--gigabytes', type=float, default=34)
    p.add_argument('--count', action='store_true')
    execute(p.parse_args())
