"""G1-SCREEN.md's step 1: read finished answers once more and write down how doubtful each looks. It knows no key and prints no text.

usage: g1_read.py read OUT.json REQUESTS.jsonl ARM [--count]
       g1_read.py write ARM REQUESTS.jsonl --level LEVEL --window N --answer N        made-up messages only, for the practice run
ARM is one arm's folder from quick.py, with answers.jsonl, private.jsonl and receipt.json. REQUESTS is the file that this arm was asked.
Runs from the folder that G1-PINS.sha256 describes, on the processor. g1_read.sh starts it. Prompt, thought and answer go through stock Inkling in
one piece, then the question whether the answer is right. Every score is for the token that was written. Higher means more doubtful.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import resource
import sys

from tokenizers import Tokenizer
import torch

import cpu
import long
import passes
import quick
import record
import shared
import think
from common import check, clock, log, sha, write
from inkling import TOKENIZER

ASK = 'Does this answer follow from the rules of the shop? Answer Yes or No.'
VALUE = re.compile(r'"(?:action|fee|sign)"\s*:\s*"([^"]*)"')
RATE, MOST = .024, 3600  # seconds a token, and the seconds that the plan allows
SAME = .98  # the least share of the written tokens that Inkling has to choose again
ROWS = 256  # tokens whose attention and scores are worked out together
ENGINE = ('common.py', 'cpu.py', 'expert.so', 'incremental.py', 'inkling.py', 'long.py', 'passes.py', 'think.py')  # what decides Inkling's numbers
lines = lambda path: [json.loads(x) for x in Path(path).read_text().splitlines()]


class Whole(long.Plain):
    """long.py's attention for a text read in one piece, a few rows at a time and without the places a row can't see. The same sums, less memory."""

    def __init__(self):
        super().__init__()
        self.c = 0

    def conv(self, x, w, dynamic=None):
        self.c += 1
        return super().conv(x, w, dynamic)

    def mix(self, q, k, v, bias, proj, sink):
        self.k += 1
        full, out = self.k % 6 == 0, []
        for a in range(0, len(q), ROWS):
            b = min(a + ROWS, len(q))
            first = 0 if full else max(0, a - long.EXTENT + 1)
            dist = torch.arange(a, b)[:, None] - torch.arange(first, b)[None, :]
            scores = torch.einsum('thd,shd->ths', q[a:b], k[first:b]) / 128**.5
            scores = long.bias_and_mask(scores, bias[a:b], proj, dist, full)
            share = torch.cat([scores, sink[a:b].unsqueeze(-1)], 2).softmax(2)[:, :, :-1]
            out.append(torch.einsum('ths,shd->thd', share, v[first:b]).reshape(b - a, -1))
        return torch.cat(out)


class Text:
    """The tokenizer, and the tokens that quick.py's runner puts around a thought and an answer."""

    def __init__(self, root):
        check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
        self.tok = Tokenizer.from_file(str(root/'tokenizer.json'))
        self.special = [self.tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
        votes = [self.code(x) for x in ('Yes', 'No')]
        check(None not in self.special and all(len(v) == 1 for v in votes), 'special tokens')
        self.votes = [v[0] for v in votes]
        self.question = self.code(quick.STOP + '<|message_user|>' + think.TEXT + ASK + think.END + think.MODEL + think.TEXT)

    def code(self, words):
        return self.tok.encode(words, add_special_tokens=False).ids

    def row(self, ids, thought, said):
        """All tokens of one answer, or None if its text encodes otherwise than it was written. `thought` and `answer` are the places of their tokens,
        `values` the places of the answer's tokens that hold one of the three values, or of all of them if it has none."""
        opener, end, reply, text, _ = self.special
        first, last = self.code(thought), self.tok.encode(said['answer'], add_special_tokens=False)
        if (len(first), len(last.ids)) != (said['think']['tokens'], said['answer_tokens']):
            return None
        whole = [*ids, opener, *first, end, reply, text, *last.ids]
        t, a = len(ids) + 1, len(ids) + len(first) + 4
        held = [m.span(1) for m in VALUE.finditer(said['answer'])]
        values = [a + n for n, (x, y) in enumerate(last.offsets) if any(x < stop and y > start for start, stop in held)]
        answer = list(range(a, len(whole)))
        return dict(id=said['id'], whole=[*whole, end, *self.question], thought=list(range(t, t + len(first))), answer=answer, values=values or answer)


def written(model, row, h, early, leads):
    """For each token of the thought and the answer: its log-probability, its lead over the best other token, whether greedy writing chooses it
    again (from the scores before the cap, as the runner does, because the cap can make two of them equal), its log-probability after pass 2, and the smallest lead of an eighth expert. All of them were known one place earlier."""
    if not hasattr(model, 'head'):
        model.top(h[:1])  # makes the float copy of the head
    places, out = [*row['thought'], *row['answer']], []
    capped = lambda raw: 30*torch.tanh(raw/30)
    for n in range(0, len(places), ROWS):
        at = torch.tensor(places[n:n + ROWS])
        token = torch.tensor(row['whole'])[at][:, None]
        raw = h[at - 1] @ model.head.T
        score = capped(raw)
        logp, own = score.log_softmax(1).gather(1, token), score.gather(1, token)
        margin = own - score.scatter(1, token, -torch.inf).max(1, keepdim=True).values
        before = capped((record.rms(early[at - 1])*model.d['model.norm.weight']) @ model.head.T).log_softmax(1).gather(1, token)
        out.append(torch.cat([logp, margin, (raw.argmax(1, keepdim=True) == token).float(), before, leads[at - 1][:, None]], 1))
    out = torch.cat(out)
    check(bool(torch.isfinite(out).all()), 'a score that is not finite')
    return dict(zip(places, out.tolist()))


def scores(model, watch, row, votes):
    watch.fresh()
    h = model.read(row['whole'], Whole())
    check(len(watch.ends) == 3 and len(watch.leads) == 48, 'three passes and 48 visits')
    seen = written(model, row, h, watch.ends[1], torch.stack(watch.leads).min(0).values)
    yes, no = (30*torch.tanh((h[-1] @ model.head.T)/30))[votes].tolist()
    mean = lambda places, f: sum(f(seen[p]) for p in places)/len(places)
    both = [*row['thought'], *row['answer']]
    return dict(id=row['id'], R1=len(row['thought']), R2=-mean(row['thought'], lambda x: x[0]), R3=-sum(seen[p][0] for p in row['answer']),
                R4=-min(seen[p][1] for p in row['values']), R5=no - yes, I1=mean(both, lambda x: x[0] - x[3]), I2=-mean(both, lambda x: x[4]),
                same=sum(int(seen[p][2]) for p in both), tokens=len(both), read=len(row['whole']))


def parity(model, ids):
    """Whole has to read a long prompt as long.py does, by shared.judge's rule."""
    picks = shared.Picks()
    with picks.watch(model):
        cache = long.Long(1, len(ids))
        cache.prefill(0, len(ids))
        want, plain = picks.reading(lambda: model.read(ids, cache))
        got = picks.reading(lambda: model.read(ids, Whole()), plain)[0]
    return shared.judge('in one piece', model, picks, len(picks.behind), [got], [want], last=ROWS)


def load(root, text):
    check(torch.get_num_threads() == 6, 'worker configuration')
    model = passes.Folded(root)
    return model, dict(runner=shared.qualify(model, text.tok, lines('practice_hard.jsonl')[:2]))


def prompts(text, requests, level):
    """Every prompt as quick.py builds it for an arm without examples of its own."""
    rows = lines(requests)
    check(rows and len({r['id'] for r in rows}) == len(rows), 'request ids')
    return {r['id']: quick.prompt(text.tok, r, level, 8192, 0) for r in rows}


def read(args):
    root, begin = Path(os.environ['MODEL']), clock()
    text, receipt = Text(root), json.loads((args.arm/'receipt.json').read_text())
    check(receipt['model'] == cpu.PIN and receipt['tokenizer'] == TOKENIZER and not receipt['adapter'] and not receipt['prefill'] and not receipt['examples'], 'not an arm of stock with a thought')
    check(receipt['requests'] == sha(args.requests) and receipt['answers'] == sha(args.arm/'answers.jsonl'), 'other requests or answers')
    check(all(receipt['modules'][f] == sha(f) for f in ENGINE), 'written by another engine')
    asked, said = prompts(text, args.requests, receipt['level']), lines(args.arm/'answers.jsonl')
    check({r['id'] for r in said} == set(asked) and len(said) == len(asked), 'the ids')
    check(all(sha256(str(asked[r['id']]).encode()).hexdigest() == r['prompt_sha'] for r in said), 'other prompts')
    done, thoughts = sorted((r for r in said if r['think']['closed'] and r['ended']), key=lambda r: r['id']), {r['id']: r['text'] for r in lines(args.arm/'private.jsonl')}
    rows = [text.row(asked[r['id']], thoughts[r['id']], r) for r in done]
    wrong = sum(x is None for x in rows)
    check(rows and not wrong, f'{wrong} of {len(rows)} finished answers encode otherwise than they were written. No answer may be left out, so nothing is read')
    empty = sum(not r['thought'] for r in rows)
    check(not empty, f'{empty} of {len(rows)} finished thoughts are empty. R2 has no rule for them, so nothing is read')
    many = sum(len(r['whole']) for r in rows)
    print(len(said), 'answers,', len(done), 'finished. Tokens to read', many, 'longest', max(len(r['whole']) for r in rows),
          'seconds expected', round(many*RATE), flush=True)
    check(many*RATE <= MOST, 'this takes longer than the plan allows')
    if args.count:
        return
    model, same = load(root, text)
    same['whole'] = parity(model, prompts(text, 'practice-requests.jsonl', receipt['level'])['made-0'])
    watch, found, start = record.Watch(), [], clock()
    with watch.on(model):
        for n, row in enumerate(rows, 1):
            found.append(scores(model, watch, row, text.votes))
            print(n, '/', len(rows), 'seconds', round((clock() - start)/1e9), 'tokens', sum(r['read'] for r in found), flush=True)
    again = sum(r['same'] for r in found)/sum(r['tokens'] for r in found)
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform == 'darwin' else 1024)/1e9
    print('chosen again', round(again, 4), 'largest memory in GB', round(peak, 1), 'seconds a token', round((clock() - start)/1e9/many, 4), flush=True)
    check(sha(args.arm/'answers.jsonl') == receipt['answers'], 'a file changed during the run')
    write(args.output, dict(rows=found, chosen_again=again, valid=again >= SAME, answers=receipt['answers'], thoughts=sha(args.arm/'private.jsonl'), requests=receipt['requests'],
                            level=receipt['level'], ask=ASK, model=cpu.PIN, tokens_read=many, read_ns=clock() - start, all_ns=clock() - begin, largest_memory_gb=round(peak, 1), parity=same,
                            modules=quick.engine()))
    check(again >= SAME, 'void: Inkling chooses other tokens than the written ones')


def answer(args):
    """Thoughts and answers on made-up messages, in quick.py's form."""
    import generate
    root = Path(os.environ['MODEL'])
    text, level = Text(root), quick.LEVELS[args.level]
    ready = list(prompts(text, args.requests, level).items())
    check(all(i.startswith('made-') for i, _ in ready), 'only made-up messages')
    check(len(ready) <= 12 and max(len(p) for _, p in ready) + args.answer + 6 < args.window <= 8192, 'window')
    generate.WINDOW, generate.ANSWER = args.window, args.answer
    model, same = load(root, text)
    args.output.mkdir(mode=0o700)
    cost = shared.serve(model, text.tok, ready, shared.Shelf(ready, {i: 0 for i, _ in ready}), text.special, args.output)
    write(args.output/'receipt.json', dict(model=cpu.PIN, tokenizer=TOKENIZER, adapter=None, examples=None, prefill=False, level=level, requests=sha(args.requests),
                                           answers=sha(args.output/'answers.jsonl'), parity=same, modules=quick.engine(), cost=cost))
    print('wrote', cost, flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    does = p.add_subparsers(dest='does', required=True)
    r = does.add_parser('read')
    r.add_argument('output', type=Path)
    r.add_argument('requests', type=Path)
    r.add_argument('arm', type=Path)
    r.add_argument('--count', action='store_true', help='count the tokens and stop before the model loads')
    w = does.add_parser('write')
    w.add_argument('output', type=Path)
    w.add_argument('requests', type=Path)
    w.add_argument('--level', choices=quick.LEVELS, required=True)
    w.add_argument('--window', type=int, required=True)
    w.add_argument('--answer', type=int, required=True)
    args = p.parse_args()
    with torch.inference_mode():
        dict(read=read, write=answer)[args.does](args)
