"""PLAN.md's screen: six ways for stock Inkling to answer the same requests, taking turns batch by batch in one process.

usage: screen.py OUT QUESTIONS.jsonl [--count]
Every arm has a fixed opening (instructions, and for some the tool list and solved examples) and then the request. The opening is read once
for each arm and copied into all twelve lanes, as a server with a cached prompt would do. The request is then read one token at a time.
Runs from the folder that holds the reader's files and tools.py. No answer key enters this process.
"""
import argparse
from hashlib import sha256
import json
import os
from pathlib import Path
import sys
import time

from tokenizers import Tokenizer
import torch

import cpu
import passes
import think
import tools
from common import check, clock, log, sha, write
from inkling import TOKENIZER
from long import Long

# name: (tool list, solved examples, may think). Level 0 is the model's own setting for no thought, and the answer is opened for it.
ARMS = {'bare': (None, False, False), 'three': (None, True, False), 'short': ('short', False, False), 'short3': ('short', True, False), 'full3': ('full', True, False), 'think': ('short', True, True)}
LANES, ANSWER, THOUGHT = 12, 384, 1200
STOP = '<|content_model_end_sampling|>'


def rotation(batch):
    k, names = batch % len(ARMS), list(ARMS)
    return names[k:] + names[:k]


def opening(arm):
    """Everything before the request. It ends inside the user's turn, on a special token, so the request's tokens do not depend on it."""
    listed, solved, thinks = ARMS[arm]
    # The form of a call comes after the list, so that it is as near to the request in every arm. Most blocks see only the latest 1,024 tokens.
    system = ('The tools:\n\n' + dict(short=tools.short, full=tools.listing)[listed]() + '\n\n' if listed else '') + tools.FORM
    ask = '<|message_user|>' + think.TEXT
    shown = ''.join(ask + q + think.END + (think.MODEL + think.THINK + thought + think.END if thinks else '') + think.MODEL + think.TEXT + tools.written(calls) + think.END + STOP
                    for q, thought, calls in tools.EXAMPLES) if solved else ''
    return ('<|message_system|>' + think.TEXT + system + think.END + '<|message_system|>' + think.TEXT
            + 'Thinking effort level: ' + ('0.2' if thinks else '0') + think.END + shown + ask)


def closing(arm):
    return think.END + think.MODEL + ('' if ARMS[arm][2] else think.TEXT)


def split(tok, arm, ask):
    """The tokens of the opening and of the rest. Together they are the tokens of the whole prompt."""
    check('<|' not in ask, 'a request holds a special token')
    first, rest = (tok.encode(s, add_special_tokens=False).ids for s in (opening(arm), ask + closing(arm)))
    whole = opening(arm) + ask + closing(arm)
    check(tok.encode(whole, add_special_tokens=False).ids == first + rest and tok.decode(first + rest, skip_special_tokens=False) == whole, 'split of ' + arm)
    return first, rest


class Opening:
    """One reading of an arm's opening, kept in one lane's room and copied into every lane of a batch."""

    def __init__(self, model, ids):
        begin = clock()
        cache = Long(1, len(ids))
        cache.prefill(0, len(ids))
        model.read(ids, cache)
        self.length, self.kv, self.history = len(ids), cache.kv, cache.history
        self.ns = clock() - begin

    def bytes(self):
        return sum(x.nbytes for x in (*self.kv.values(), *self.history.values()))

    def lanes(self, count, window):
        cache, n = Long(count, window), self.length
        for s, kept in self.kv.items():
            cache.kv[s] = kept.new_zeros((2, count, 8, window, 128))
            cache.kv[s][:, :, :, :n] = kept
        cache.history = {c: h.repeat(count, 1, 1) for c, h in self.history.items()}
        cache.length[:] = n
        return cache


def serve(model, tok, start, batch, special, out, thinks):
    opener, end, reply, text, stop = special
    begin = clock()
    cache = start.lanes(len(batch), start.length + max(len(ids) for _, ids in batch) + (THOUGHT if thinks else 0) + ANSWER + 6)
    lanes = [dict(id=rid, ids=ids, feed=list(ids), stage='ask', thought=[], answer=[], closed=None, ended=None, steps=0) for rid, ids in batch]
    copied = clock()
    while live := [j for j, x in enumerate(lanes) if x['stage'] != 'done']:
        cache.step(live)
        tops = model.top(model.read([lanes[j]['feed'].pop(0) for j in live], cache))
        for j, token in zip(live, tops):
            x = lanes[j]
            x['steps'] += 1
            if x['feed']:
                continue
            if x['stage'] == 'ask':
                if x['ids'][-1] == text:
                    x['stage'] = 'write'
                elif token == opener:
                    x.update(stage='think', feed=[token])
                    continue
                else:
                    x.update(stage='write', feed=[text])
                    continue
            if x['stage'] == 'think':
                if token == end or len(x['thought']) == THOUGHT:
                    x.update(closed=token == end, stage='write', feed=[end, reply, text])
                else:
                    x['thought'].append(token)
                    x['feed'] = [token]
            elif token in (end, stop) or len(x['answer']) == ANSWER:
                x.update(ended=token in (end, stop), stage='done')
            else:
                x['answer'].append(token)
                x['feed'] = [token]
    done = clock()
    for x in lanes:
        log(out/'private.jsonl', dict(id=x['id'], text=tok.decode(x['thought'], skip_special_tokens=False)))
        log(out/'answers.jsonl', dict(id=x['id'], answer=tok.decode(x['answer'], skip_special_tokens=False), ended=x['ended'], request_tokens=len(x['ids']),
                                      thought_tokens=len(x['thought']), thought_closed=x['closed'], answer_tokens=len(x['answer']), steps=x['steps']))
    return dict(requests=len(lanes), steps=sum(x['steps'] for x in lanes), copy_ns=copied - begin, serve_ns=done - copied)


def warm(model, ids, start):
    """A request read from the copied opening must give the same next tokens as one plain reading of the whole prompt."""
    first, rest = ids
    cache = Long(1, len(first + rest))
    cache.prefill(0, len(first + rest))
    want = model.read(first + rest, cache)[-len(rest):]
    cache, got = start.lanes(2, len(first + rest)), []
    for i in rest:
        cache.step([0, 1])
        got.append(model.read([i, i], cache))
    gap = max(float((torch.stack([h[j] for h in got]) - want).abs().max()) for j in (0, 1))
    check(gap < 1e-2 and model.top(torch.stack([h[1] for h in got])) == model.top(want), f'warm parity {gap}')
    return gap


@torch.inference_mode()
def execute(args):
    check(torch.get_num_threads() == 6, 'worker configuration')
    root = Path(os.environ['MODEL'])
    check(sha(root/'tokenizer.json') == TOKENIZER, 'tokenizer')
    tok = Tokenizer.from_file(str(root/'tokenizer.json'))
    special = [tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, STOP)]
    check(all(x is not None for x in special), 'special tokens')
    rows = [json.loads(x) for x in args.questions.read_text().splitlines()]
    check(rows and len({r['id'] for r in rows}) == len(rows) and all(set(r) == {'id', 'ask'} for r in rows), 'questions hold an id and a request')
    check(not {q for q, _, _ in tools.EXAMPLES} & {r['ask'] for r in rows}, 'an example is one of the questions')
    ready = {a: [(r['id'], split(tok, a, r['ask'])) for r in rows] for a in ARMS}
    first = {a: ready[a][0][1][0] for a in ARMS}
    print(len(rows), 'questions, openings', {a: len(x) for a, x in first.items()}, 'longest request', max(len(x[1]) for _, x in ready['bare']), flush=True)
    if args.count:
        return
    here, data = Path(__file__).resolve().parent, sha(args.questions)
    cpu.guard(60)
    args.output.mkdir(mode=0o700)
    model = passes.Folded(root)
    checks = [json.loads(x) for x in Path('practice_hard.jsonl').read_text().splitlines()[:2]]
    parity = passes.qualify(model, tok, checks)
    start, gaps, spent, steps, orders = {}, {}, dict.fromkeys(ARMS, 0), dict.fromkeys(ARMS, 0), []
    for a in ARMS:
        (args.output/a).mkdir(mode=0o700)
        start[a] = Opening(model, first[a])
        gaps[a] = warm(model, ready[a][0][1], start[a]) if a in ('three', 'think') else None  # one short opening and one long
        print(a, 'opening read in', round(start[a].ns/1e9, 1), 's, gap', gaps[a], flush=True)
    for n in range(0, len(rows), LANES):
        orders.append(rotation(n // LANES))
        for a in orders[-1]:
            record = serve(model, tok, start[a], [(rid, x[1]) for rid, x in ready[a][n:n + LANES]], special, args.output/a, ARMS[a][2])
            spent[a] += record['copy_ns'] + record['serve_ns']
            steps[a] += record['steps']
            log(args.output/a/'batches.jsonl', record)
            print(a, min(n + LANES, len(rows)), '/', len(rows), 'steps', steps[a], 'seconds', round(spent[a]/1e9), flush=True)
    files = {Path(m.__file__).resolve() for m in list(sys.modules.values()) if getattr(m, '__file__', None)} | {here/'expert.so'}
    check(data == sha(args.questions), 'the questions changed during the run')
    for a in ARMS:
        write(args.output/a/'receipt.json', dict(
            model=cpu.PIN, tokenizer=TOKENIZER, torch=torch.__version__, arm=a, listed=ARMS[a][0], solved=ARMS[a][1], thinks=ARMS[a][2], count=len(rows), data=data,
            answers=sha(args.output/a/'answers.jsonl'), batches=sha(args.output/a/'batches.jsonl'), opening_tokens=len(first[a]), opening_ns=start[a].ns, opening_bytes=start[a].bytes(),
            opening_sha=sha256(opening(a).encode()).hexdigest(), warm_gap=gaps[a], parity=parity, steps=steps[a], serve_ns=spent[a], orders=orders, lanes=LANES, threads=6,
            answer_cap=ANSWER, thought_cap=THOUGHT, modules={f.name: sha(f) for f in sorted(files) if f.parent == here and f.exists()}, cpu_seconds=time.process_time()))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('questions', type=Path)
    p.add_argument('--count', action='store_true', help='print the prompt sizes and stop before the model loads')
    execute(p.parse_args())
