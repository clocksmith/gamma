"""Questions that open with the same text, such as one database's tables: read that text once for each arm, then copy it.

A server with a prompt cache does the same. Every prompt keeps exactly the tokens it had. The shared part is the longest run of first tokens
that all questions of a group have in common, and the rest of each prompt is read one token at a time beside the other questions of its batch.
The record of a batch has the fields of generate.serve. Its `steps` count only what is written, as there, so runs of both kinds compare.
"""
from hashlib import sha256

import torch

import generate
from common import check, clock, log
from long import Long


def common(prompts):
    """How many first tokens all prompts share. At least one token of each prompt is left to read."""
    most = min(map(len, prompts)) - 1
    return next((n for n in range(most) if len({p[n] for p in prompts}) > 1), most)


def grouped(rows, mark):
    """The rows with those of one opening side by side, and each row's opening: the user's text up to the last `mark`."""
    check(all(mark in r['messages'][-1]['content'] for r in rows), 'a question without the mark')
    opens = {r['id']: r['messages'][-1]['content'].rsplit(mark, 1)[0] for r in rows}
    order = list(dict.fromkeys(opens.values()))
    return sorted(rows, key=lambda r: order.index(opens[r['id']])), {i: order.index(text) for i, text in opens.items()}


class Opening:
    """One reading of the shared tokens, kept in a cache of one lane."""

    def __init__(self, model, ids):
        begin = clock()
        cache = Long(1, len(ids))
        cache.prefill(0, len(ids))
        model.read(ids, cache)
        self.length, self.kv, self.history = len(ids), cache.kv, cache.history
        self.ns = clock() - begin


def lanes(starts, window):
    """A cache in which each lane has already read its own opening. The openings may differ in length."""
    cache = Long(len(starts), window)
    for s, one in starts[0].kv.items():
        cache.kv[s] = one.new_zeros((2, len(starts), 8, window, 128))
        for j, x in enumerate(starts):
            cache.kv[s][:, j, :, :x.length] = x.kv[s][:, 0]
    cache.history = {c: torch.cat([x.history[c] for x in starts]) for c in starts[0].history}
    cache.length[:] = torch.tensor([x.length for x in starts])
    return cache


class Shelf:
    """The openings of one arm. An opening is read when a batch first needs it and dropped when a batch no longer does."""

    def __init__(self, ready, group):
        self.group, self.kept, self.read_tokens = group, {}, 0
        self.cut = {g: common([ids for i, ids in ready if group[i] == g]) for g in {group[i] for i, _ in ready}}
        check(min(self.cut.values()) > 0, 'a group that shares nothing')

    def take(self, model, batch):
        need = {self.group[i]: ids for i, ids in batch}
        self.kept = {g: x for g, x in self.kept.items() if g in need}
        for g, ids in need.items():
            if g not in self.kept:
                self.kept[g] = Opening(model, ids[:self.cut[g]])
                self.read_tokens += self.cut[g]
        return [self.kept[self.group[i]] for i, _ in batch]


def ends(ready, group):
    """The prompts to try before a run: one of the group with the shortest prompts and one of the group with the longest, or the only group's."""
    first = sorted({group[i]: (i, ids) for i, ids in sorted(ready, key=lambda x: -len(x[1]))}.values(), key=lambda x: len(x[1]))
    return [first[0], first[-1]] if len(first) > 1 else first


def warm(model, shelf, batch):
    """Two prompts read from copied openings must give the next tokens of a plain reading of each."""
    starts, wants = shelf.take(model, batch), []
    for start, (_, ids) in zip(starts, batch):
        cache = Long(1, len(ids))
        cache.prefill(0, len(ids))
        wants.append(model.read(ids, cache)[start.length:])
    cache, got = lanes(starts, max(len(ids) for _, ids in batch) + 1), [[] for _ in batch]
    rests = [list(ids[x.length:]) for x, (_, ids) in zip(starts, batch)]
    while live := [j for j, rest in enumerate(rests) if rest]:
        cache.step(live)
        for j, h in zip(live, model.read([rests[j].pop(0) for j in live], cache)):
            got[j].append(h)
    got = [torch.stack(x) for x in got]
    gap = max(float((a - b).abs().max()) for a, b in zip(got, wants))
    check(gap < 1e-2 and all(model.top(a) == model.top(b) for a, b in zip(got, wants)), f'shared parity {gap}')
    return gap


def serve(model, tok, batch, shelf, special, out):
    opener, end, reply, text, stop = special
    begin, most = clock(), generate.ANSWER
    starts = shelf.take(model, batch)
    cache, rows = lanes(starts, generate.WINDOW), []
    for start, (rid, ids) in zip(starts, batch):
        rows.append(dict(id=rid, ids=ids, thought=[], answer=[], closed=None, ended=None, steps=0, stage='ask', feed=list(ids[start.length:]),
                         asked=len(ids) - start.length, room=generate.WINDOW - len(ids) - most - 6))
    timer = clock()
    while live := [j for j, x in enumerate(rows) if x['stage'] != 'done']:
        cache.step(live)
        tops = model.top(model.read([rows[j]['feed'].pop(0) for j in live], cache))
        for j, token in zip(live, tops):
            x = rows[j]
            x['steps'] += x['stage'] != 'ask'
            if x['feed']:
                continue
            if x['stage'] == 'ask':
                x.update(stage='think', feed=[token]) if token == opener else x.update(stage='open', feed=[text])
            elif x['stage'] == 'think':
                if token == end or len(x['thought']) == x['room']:
                    x.update(closed=token == end, stage='open', feed=[end, reply, text])
                else:
                    x['thought'].append(token)
                    x['feed'] = [token]
            elif token in (end, stop) or len(x['answer']) == most:
                x.update(ended=token in (end, stop), stage='done')
            else:
                x['answer'].append(token)
                x['feed'] = [token]
    wall = clock() - timer
    fed = sum(x['steps'] + x['asked'] for x in rows)
    for x in rows:
        log(out/'private.jsonl', dict(id=x['id'], text=tok.decode(x['thought'], skip_special_tokens=False)))
        log(out/'answers.jsonl', dict(
            id=x['id'], answer=tok.decode(x['answer'], skip_special_tokens=False), ended=x['ended'], answer_tokens=len(x['answer']),
            prompt_tokens=len(x['ids']), shared_tokens=len(x['ids']) - x['asked'], prompt_sha=sha256(str(x['ids']).encode()).hexdigest(),
            think=dict(started=x['closed'] is not None, closed=bool(x['closed']), tokens=len(x['thought']), room=x['room']),
            steps=x['steps'], wall_ns=wall * (x['steps'] + x['asked']) // fed))
    return dict(requests=len(rows), steps=sum(x['steps'] for x in rows), asked=sum(x['asked'] for x in rows), decode_ns=wall, prefill_ns=timer - begin)
