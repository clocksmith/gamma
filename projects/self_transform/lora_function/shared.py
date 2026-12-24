"""Questions that open with the same text, such as one database's tables: read that text once for each arm, then copy it.

A server with a prompt cache does the same. Every prompt keeps exactly the tokens it had. The shared part is the longest run of first tokens
that all questions of a group have in common, and the rest of each prompt is read one token at a time beside the other questions of its batch.
The record of a batch has the fields of generate.serve. Its `steps` count only what is written, as there, so runs of both kinds compare.
"""
from contextlib import contextmanager
from hashlib import sha256

import torch

import cpu
import generate
from common import check, clock, log
from incremental import Cache
from inkling import encode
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


def room(model, starts, window):
    """lanes(), or for the GPU's reader its own cache for any number of lanes. Only that reader has `follow`."""
    if not hasattr(model, 'follow'):
        return lanes(starts, window)
    from device import Wide
    return Wide(starts, window)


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


TIE, SHARE = 1e-3, 1e-3  # as in device_check.py: how far behind another expert may score, and how many of the picks may differ


class Picks:
    """Stands in for torch inside cpu.py. It writes down the eight experts of every token, or hands out given ones and how far behind they score."""

    def __init__(self):
        self.seen, self.given, self.behind = [], None, []

    def __getattr__(self, name):
        return getattr(torch, name)

    def argsort(self, score, **how):
        order = torch.argsort(score, **how)
        if self.given is None:
            self.seen.append(order[:, :8])
            return order
        given = self.given.pop(0)
        self.behind.append(score.gather(1, order[:, 7:8])[:, 0] - score.gather(1, given).min(1).values)
        return given

    @contextmanager
    def watch(self, model):
        """Every choice of experts goes through `argsort` above. The GPU's reader has a hook for that. In cpu.py this object takes torch's place."""
        gpu, kept = hasattr(model, 'follow'), cpu.t
        if gpu:
            model.follow = lambda visit, own, score: self.argsort(score, descending=True, stable=True)[:, :8]
        else:
            cpu.t = self
        try:
            yield self
        finally:
            cpu.t = kept
            if gpu:
                model.follow = None

    def reading(self, read, given=None):
        """What `read` returns, and the picks it made if it was given none."""
        self.seen, self.given = [], None if given is None else list(given)
        out = read()
        check(not self.given, 'a reading that skipped experts')
        return out, self.seen


def judge(name, model, picks, before, got, wants, last=0):
    """Two readings of the same prompts, one whole and one in pieces that was given the whole one's experts.

    Two experts can score so nearly alike that rounding decides between them, and one such pick can move every later token. So the pieces use
    the whole reading's experts. Their own choice may differ only between experts that score within TIE, and seldom. `before` is how many of
    the picks came before the first single token. They are counted apart, because they are far more. `last` limits the next tokens compared.
    """
    gap = max(float((a - b).abs().max()) for a, b in zip(got, wants))
    parts = [torch.cat([x.flatten() for x in part] or [torch.zeros(1)]) for part in (picks.behind[:before], picks.behind[before:])]
    widest, share = max(float(x.max()) for x in parts), [float((x > 0).float().mean()) for x in parts]
    print(name, 'gap', gap, 'picks that differ', [f'{int((x > 0).sum())} of {len(x)}' for x in parts], 'widest', widest, flush=True)
    check(gap < 1e-2 and widest < TIE and max(share) <= SHARE and all(model.top(a[-last:]) == model.top(b[-last:]) for a, b in zip(got, wants)), f'{name} parity {gap} {widest} {share}')
    return gap


def qualify(model, tok, rows):
    """passes.qualify with judge's rule: three passes must equal the pinned reader, and two prompts read in pieces must equal a whole reading.

    The pinned reader is C code for the CPU. A GPU's reader is held against the CPU's saved readings instead (quick.py's `reads`).
    """
    base = [encode(tok, r)[0] for r in rows[:2]]
    three = None if hasattr(model, 'follow') else max(float((model.read(ids) - model.pinned(ids)).abs().max()) for ids in base)
    check(model.passes == 3 and (three is None or three < 1e-4), f'three passes {three}')
    picks = Picks()
    with picks.watch(model):
        wants, plain = zip(*(picks.reading(lambda: model.read(ids)) for ids in base))
        cache, seen = Cache(len(base), max(map(len, base)) + 1), []
        for j, ids in enumerate(base):
            cache.prefill(j, len(ids) - 6)
            seen.append([picks.reading(lambda: model.read(ids[:-6], cache), [x[:-6] for x in plain[j]])[0]])
        before = len(picks.behind)
        for k in range(6, 0, -1):
            cache.step(list(range(len(base))))
            given = [torch.stack([x[-k] for x in visit]) for visit in zip(*plain)]
            for j, h in enumerate(picks.reading(lambda: model.read([ids[-k] for ids in base], cache), given)[0]):
                seen[j].append(h[None])
    return dict(three_pass=three, cached=judge('cached', model, picks, before, [torch.cat(x) for x in seen], wants, last=6), positions=6, lanes=len(base))


def warm(model, shelf, batch):
    """Two prompts read from copied openings must give the next tokens of a plain reading of each, by judge's rule."""
    picks, starts, wants, plain = Picks(), [], [], []
    with picks.watch(model):
        for i, ids in batch:
            cache = Long(1, len(ids))
            cache.prefill(0, len(ids))
            whole, seen = picks.reading(lambda: model.read(ids, cache))
            start = picks.reading(lambda: shelf.take(model, [(i, ids)])[0], [x[:shelf.cut[shelf.group[i]]] for x in seen])[0]
            starts.append(start)
            wants.append(whole[start.length:])
            plain.append(seen)
        before = len(picks.behind)
        cache, got, at = room(model, starts, max(len(ids) for _, ids in batch) + 1), [[] for _ in batch], [x.length for x in starts]
        while live := [j for j, (_, ids) in enumerate(batch) if at[j] < len(ids)]:
            cache.step(live)
            given = [torch.stack([x[at[j]] for j, x in zip(live, visit)]) for visit in zip(*(plain[j] for j in live))]
            for j, h in zip(live, picks.reading(lambda: model.read([batch[j][1][at[j]] for j in live], cache), given)[0]):
                got[j].append(h)
                at[j] += 1
    return judge('shared', model, picks, before, [torch.stack(x) for x in got], wants)


def serve(model, tok, batch, shelf, special, out):
    opener, end, reply, text, stop = special
    begin, most = clock(), generate.ANSWER
    starts = shelf.take(model, batch)
    cache, rows = room(model, starts, generate.WINDOW), []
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
