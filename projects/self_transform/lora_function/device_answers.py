"""Can whole answers from the GPU be trusted? shared.serve, quick.py's own loop, answers practice prompts on both computers, and every difference is traced.

usage: device_answers.py FOLDER PROMPTS.jsonl --adapter FOLDER --part cpu|free|held|faults|trace|back [--arm stock|lora] [--sets SET...] [--round FOLDER] [--gigabytes N]
`cpu` answers as one arm, stock or the LoRA, and keeps a tape: every token read, the state after it, and the twelve best experts of each choice with
their scores. `free` does the same on the GPU, with tests 4 and 5 below. Neither sees the other's files, so their order is free. `held` does test 1
and `faults` test 6 on the GPU, with the CPU's tapes. `trace` does test 2 and loads no model. `back` does test 3 on the CPU.
The first three SETS are twelve prompts that are answered at once, as with quick.py's --prefill; four of them with a thought first, which is cut
off when its room is full; and four whose answers pass position 1,024. Two more were added before the third run: `wide`, prompts of 250 to 1,000
tokens with answers up to 300, in 12 and 4 lanes, and `real`, a round's own sizes: prompts of 250 to 1,700 tokens, effort low with the thought left
to the model, answers up to 1,024 and a window of 3,800. `far` was added before the fourth run, for a round with prompts of 1,822 tokens and a
window of 4,641: one prompt of that length with a long answer beside two short ones, at effort high. `shown` came last. In a practice round the arm `few` had
another text than the CPU for two of eight prompts, and no set held prompts with solved examples. These are the same eight with the same examples,
in the CPU's 4 lanes and in the GPU's 3.
`taught` was added after them: no set answered after an opening that is long and holds solved examples, as one arm of the planned round has. That arm
is stock's, so this set is run with --arm stock.

In the third run the GPU's cache grew with the answers, and `real` ran in 5 lanes and in 1. A round of quick.py then ran out of memory while it grew.
Since then the cache takes its whole window at once. So nothing here shows any more that a cache can grow, and the two faults that broke a growing
cache are gone. For the fourth run `real` has the 3 lanes of the round that is planned, which round_room.py measured.

Equal text is not a fair demand. Two experts can score within a millionth of each other, rounding then picks one, and all later states follow it. A
test that shrugs at every difference would pass a broken reader. So the rules, written before the first run, with device_check.py's limits, are:
1. Held: the GPU serves the prompts with the CPU's experts and next tokens, and writes down its own. In each question its states are near the
   CPU's (LIMIT, HALF, NEARLY), its experts differ in at most SHARE of the choices and only where both computers score the two within TIE, and its
   next token is the CPU's at every place, unless the CPU had the two within NEAR.
2. Free: the GPU answers alone, in 12, 4 and 1 lanes (4 and 1 for the small sets). Either the text is the CPU's, or a cause stands before the first
   other token: a choice of experts that differs, or a near tie between the two tokens. Every choice that no earlier one can have changed has to be a
   tie on both computers, with no score of its experts moved by more than 2 TIE, and up to the first of them the states are within LIMIT. The lane
   counts are compared with each other by the same rule.
   Alone this rule is weak: after one tie it excuses any later text. Rules 1 and 3 cover what it excuses.
3. Back: each GPU text that is not the CPU's, be it only in the last token, is read by the CPU with the GPU's experts. By rule 1 the CPU then has to
   choose that text too, unless the CPU had the two tokens within NEAR.
4. A run that nobody watches gives the same records as the watched one, in 12 and in 4 lanes, and stock gives the same records again after the LoRA.
   In the real set that run is a whole round of quick.py on the same prompts (--round).
5. After the LoRA the 144 attention matrices have the bytes they had before.
6. Faults planted on purpose are caught, each by the rule named beside it.
7. The new sets reach what they are for, in each arm: at least four answers of the real set and one of the far set have LENGTHY tokens, one of them
   after a prompt past 1,024, and if a thought was started there, one ended by itself. A set that falls short has shown less.
8. Written before the fourth run: the other way of taking memory changes nothing else. bits.py repeats the LoRA's `wide` of the third run, whose
   tapes have to come out bit for bit. If they do not, what the GPU did in runs 2 and 3 says nothing about the new cache.
A failure stays a failure. The limits are not moved after a run.
"""
import argparse
from contextlib import contextmanager, nullcontext
import json
import os
from pathlib import Path
import types
from unittest import mock

from tokenizers import Tokenizer
import torch

import adapter
import cpu
import device
from device_check import LIMIT, NEAR, TIE, judge, passed, two, unlike
import generate
import passes
from common import check, clock, sha, write
from cost import marks
import quick
import shared
import think

DEEP, WIDE = 12, 9.  # experts kept of each choice, and the lead given to a pick that is not among them
MARK, LENGTHY = 'Question: ', 300
SETS = dict(answers=dict(ids=('club', 'rule', 'shed'), level='none', think=False, window=480, answer=100, lanes=(12, 4, 1)),  # the ids start so
            thoughts=dict(ids=('rule',), level='none', think=True, window=280, answer=100, lanes=(4, 1)),
            long=dict(ids=('long',), level='none', think=False, window=1180, answer=100, lanes=(4, 1)),
            wide=dict(ids=('shed', 'long', 'mid'), level='none', think=False, window=1500, answer=300, lanes=(12, 4)),
            real=dict(ids=('big', 'mid', 'small'), level='low', think=True, window=3800, answer=1024, lanes=(3,)),
            far=dict(ids=('far', 'shed-1', 'shed-3'), level='high', think=True, window=4641, answer=1024, lanes=(3,)),
            shown=dict(ids=('club', 'rule'), level='none', think=False, window=800, answer=100, lanes=(4, 3), examples='practice_examples.jsonl'),
            taught=dict(ids=('long-1', 'long-2', 'long-3'), level='none', think=True, window=3934, answer=1024, lanes=(3,), examples='practice_taught.jsonl'))
LONG = dict(real=4, far=1)  # how many answers of LENGTHY tokens a set needs


class Tape(shared.Picks):
    """What a reader does while questions are served. With `other`, another reader's tape, it uses the experts and next tokens on that one."""

    def __init__(self, model, shelf, other=None):
        super().__init__()
        self.model, self.shelf, self.other, self.plain, self.first = model, shelf, other, model.read, model.top
        self.opened, self.steps, self.tops, self.batch, self.now, self.at, self.hold = {}, {}, {}, [], [], [], None

    def argsort(self, score, **how):
        best = score.sort(dim=1, descending=True, stable=True)
        self.now.append((best.indices[:, :DEEP], best.values[:, :DEEP]))
        return best.indices if self.hold is None else self.hold[len(self.now) - 1]

    def read(self, ids, cache):
        self.now, self.at = [], [] if cache.select is not None else [self.batch[j][0] for j in cache.live.tolist()]
        # A token's place is counted here and not taken from the cache, which may be what is wrong.
        places = [self.shelf.cut[self.shelf.group[i]] + len(self.steps[i]) for i in self.at]
        if self.other is not None:
            self.places = places
            whole = None if self.at else next(x for x in self.other.values() if x['ids'][:len(ids)] == list(ids))
            self.hold = (torch.stack([self.other[i]['picks'][:, p] for i, p in zip(self.at, places)], 1) if self.at else whole['picks'][:, :len(ids)]).to(self.shelf.where).long()
        h = self.plain(ids, cache)
        kept, *ranks = h.cpu(), *(torch.stack(x).cpu() for x in zip(*self.now))  # the tape of a long batch would not fit beside its cache
        if not self.at:
            self.opened[tuple(ids)] = kept, *ranks
        for n, i in enumerate(self.at):
            self.steps[i].append((ids[n], kept[n], *(x[:, n] for x in ranks)))
        return h

    def top(self, h):
        best = self.first(h)
        for i, token in zip(self.at, best, strict=True):
            self.tops[i].append(token)
        return best if self.other is None else [self.other[i]['top'][p] for i, p in zip(self.at, self.places)]

    def serve(self, tok, ready, lanes, special, out):
        with self.watch(self.model), mock.patch.object(self.model, 'read', self.read), mock.patch.object(self.model, 'top', self.top):
            for n in range(0, len(ready), lanes):
                self.batch = ready[n:n + lanes]
                for i, _ in self.batch:
                    self.steps[i], self.tops[i] = [], []
                shared.serve(self.model, tok, self.batch, self.shelf, special, out)
        done = {}
        for i, ids in ready:
            cut = self.shelf.cut[self.shelf.group[i]]
            (h, *ranks), steps = self.opened[tuple(ids[:cut])], self.steps[i]
            state = torch.cat([h, torch.stack([x[1] for x in steps])])
            rank, score = (torch.cat([r, torch.stack([x[k] for x in steps], 1)], 1) for k, r in zip((2, 3), ranks))
            best = two(self.model, state.to(self.shelf.where))
            top = best['top'][:cut] + self.tops[i]
            done[i] = dict(ids=list(ids[:cut]) + [x[0] for x in steps], state=state, rank=rank.to(torch.uint8), score=score, picks=rank[:, :, :8].to(torch.uint8), margins=score[:, :, 7] - score[:, :, 8],
                           top=top, second=[b if a == t else a for t, a, b in zip(top, best['top'], best['second'])], lead=best['lead'], asked=len(ids))
        return done


def behind(one, picks):
    """How much worse the given picks score than the reader's own eighth, for each visit and token."""
    at = one['rank'][:, :, None, :] == picks[:, :, :, None]
    theirs = torch.where(at.any(3), (one['score'][:, :, None] * at).sum(3), -torch.inf).min(2).values
    return (one['score'][:, :, 7] - theirs).clamp(min=0, max=WIDE)


def moved(one, got, at):
    """How far the scores of the experts that only one of the two chose lie apart, at each of the places `at`."""
    def spread(x):
        rank, score, picks = (x[k][at] for k in ('rank', 'score', 'picks'))
        empty = torch.full((len(rank), 256), -WIDE, device=score.device)
        return empty.scatter(1, rank.long(), score), torch.zeros_like(empty).scatter(1, picks.long(), 1.)
    (a, mine), (b, theirs) = spread(one), spread(got)
    return torch.where(mine != theirs, (a - b).abs(), 0.).max(1).values.clamp(max=WIDE)


def held(one, got):
    """Rule 1, for one question. `one` is the tape whose experts and tokens `got` used."""
    n = len(got['ids'])
    check(got['ids'] == one['ids'][:n] and n == len(one['ids']), 'the held run read other tokens')
    seen = judge(one, got['state'], got['top'], got['picks'].long(), behind(got, one['picks']))
    return dict(ok=passed(seen), tokens=n, **{k: v for k, v in seen.items() if k != 'where'})


def roots(other):
    """The differing choices, (visits, tokens), that no other can have caused: none at this token or before it on an earlier visit."""
    reach = other.int().cummax(1).values.cummax(0).values
    return other & (torch.cat([torch.zeros_like(reach[:1]), reach[:-1]]) == 0)


def trace(one, got):
    """Rule 2, for one question."""
    a, b = (x['ids'] + x['top'][-1:] for x in (one, got))
    same = None if a == b else next((k for k, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b)))
    n = len(one['ids']) if same is None else same
    one, got = ({k: v[:, :n] if k in ('rank', 'score', 'picks') else v for k, v in x.items()} for x in (one, got))
    other = unlike(got['picks'].long(), one['picks'])
    first = roots(other)
    leads = torch.stack([behind(one, got['picks'])[first], behind(got, one['picks'])[first], moved(one, got, first) / 2]).max(0).values
    places = first.nonzero()[:, 1]
    calm = int(other.any(0).nonzero()[0]) if other.any() else n
    gap = float((got['state'][:calm] - one['state'][:calm]).abs().max()) if calm else 0.
    tie = same is not None and same < min(len(a), len(b)) and one['lead'][same - 1] < NEAR and b[same] == one['second'][same - 1]
    cause = None if same is None else 'experts' if len(places) and int(places.min()) < same else 'tokens' if tie else 'NONE'
    return dict(ok=cause != 'NONE' and gap < LIMIT and bool((leads < TIE).all()), text_same=same is None, cause=cause, first_other_token=None if same is None else same - one['asked'],
                first_other_pick=calm - one['asked'] if calm < n else None, ties=[[int(v), int(t) - one['asked'], float(x)] for (v, t), x in zip(first.nonzero()[:6], leads)], gap_before=gap)


def upto(tape, n):
    """A copy of a tape's first `n` tokens."""
    return {k: v if k == 'asked' else v[:, :n] if k in ('rank', 'score', 'picks', 'margins') else v[:n] for k, v in tape.items()}


def unread(known, tapes):
    """The texts of each lane count that are not the CPU's, each once: (lanes, id). The last token was never fed, so `ids` alone does not hold it."""
    def text(x):
        return tuple(x['ids'] + x['top'][-1:])
    seen, found = {(i, text(x)) for i, x in known.items()}, []
    for lanes, tape in tapes.items():
        for i, x in tape.items():
            if (i, text(x)) not in seen:
                seen.add((i, text(x)))
                found.append((lanes, i))
    return found


def chosen(tape, own, got):
    """Rule 3, for one text of the GPU's, `tape`. `got` is the CPU's reading of it, and `own` the CPU's next tokens and leads, which alone excuse one."""
    return held({**tape, **own}, {**got, 'top': tape['top']})


def records(folder):
    """What a run wrote, without its times."""
    lines = [json.loads(x) for name in ('answers.jsonl', 'private.jsonl') for x in (folder/name).read_text().splitlines()]
    return [{k: v for k, v in x.items() if k != 'wall_ns'} for x in lines]


class Bench:
    """One loaded reader, the prompts, and a place for every run's files."""

    def __init__(self, args, model, where):
        root = Path(os.environ['MODEL'])
        self.tok, self.model, self.folder, self.where, self.notes, self.bad = Tokenizer.from_file(str(root/'tokenizer.json')), model, args.folder/'-'.join(filter(None, (args.part, args.arm, *args.sets))), where, [], []
        self.rows, self.sets = [json.loads(x) for x in args.prompts.read_text().splitlines()], args.sets or list(SETS)
        self.folder.mkdir(mode=0o700)

    def use(self, name):
        """Turns to one of the SETS. The most lanes it is served in is `self.lanes`."""
        one = SETS[name]
        special = [self.tok.token_to_id(x) for x in (think.THINK, think.END, think.MODEL, think.TEXT, quick.STOP)]
        rows, self.group = shared.grouped([r for r in self.rows if r['id'].startswith(one['ids'])], MARK)
        shown = [json.loads(x) for x in Path(one['examples']).read_text().splitlines()] if 'examples' in one else ()
        self.ready = [(r['id'], quick.prompt(self.tok, r, quick.LEVELS[one['level']], one['window'], one['answer'], shown)) for r in rows]
        self.set, self.special, self.lanes = name, special if one['think'] else marks(special, '0'), one['lanes'][0]
        generate.WINDOW, generate.ANSWER = one['window'], one['answer']
        return one['lanes']

    def shelf(self):
        shelf = shared.Shelf(self.ready, self.group)
        shelf.where = self.where
        return shelf

    def note(self, ok, what, **seen):
        """A line of the log. `ok` is None for a number that nothing is asked of."""
        self.notes.append(dict(what=what, ok=None if ok is None else bool(ok), **seen))
        self.bad.extend([what] if ok is not None and not ok else [])
        print(json.dumps(self.notes[-1]), flush=True)

    def tape(self, name, lanes, other=None, cache=None):
        """`cache` stands in for the GPU's own cache."""
        (self.folder/name).mkdir()
        begin = clock()
        with mock.patch.object(shared, 'room', lambda model, starts, window: cache(starts, window)) if cache else nullcontext():
            out = Tape(self.model, self.shelf(), other).serve(self.tok, self.ready, lanes, self.special, self.folder/name)
        self.note(None, f'taped {name}, {lanes} lanes', seconds=round((clock() - begin) / 1e9, 1), tokens=sum(len(x['ids']) for x in out.values()), longest=max(len(x['ids']) for x in out.values()))
        return out

    def fault(self, name, other, cache=None):
        """Rule 1 has to fail in a run with something broken."""
        tape = self.tape(name.replace(' ', '-'), self.lanes, other, cache)
        bad = [i for i, _ in self.ready if not held(other[i], tape[i])['ok']]
        self.note(bad, 'fault, rule 1: ' + name, questions_that_fail=bad)

    def opened(self):
        """Every opening of the set, read with the weights as they are now."""
        shelf = self.shelf()
        return {g: shared.Opening(self.model, ids[:shelf.cut[g]]) for g, ids in {self.group[i]: ids for i, ids in self.ready}.items()}

    def alone(self, name, lanes):
        """The loop as quick.py calls it, with no tape."""
        (self.folder/name).mkdir()
        shelf, begin = self.shelf(), clock()
        found = [shared.serve(self.model, self.tok, self.ready[n:n + lanes], shelf, self.special, self.folder/name) for n in range(0, len(self.ready), lanes)]
        self.note(None, f'ran {name}, {lanes} lanes', seconds=round((clock() - begin) / 1e9, 1), steps=sum(x['steps'] for x in found), asked=sum(x['asked'] for x in found), once=shelf.read_tokens)
        return records(self.folder/name)

    def traced(self, what, one, got):
        for i, _ in self.ready:
            seen = trace(one[i], got[i])
            self.note(seen.pop('ok'), what, id=i, **seen)

    def held(self, what, one, got):
        for i, _ in self.ready:
            seen = held(one[i], got[i])
            self.note(seen.pop('ok'), what, id=i, **seen)

    def close(self, **more):
        here = Path(__file__).resolve().parent
        write(self.folder/'receipt.json', dict(ok=not self.bad, bad=self.bad, limits=dict(LIMIT=LIMIT, TIE=TIE, NEAR=NEAR), torch=torch.__version__, threads=torch.get_num_threads(), notes=self.notes,
                                               modules={f.name: sha(f) for f in sorted(here.glob('*.py'))}, **more))
        print('FAILED' if self.bad else 'passed', flush=True)
        raise SystemExit(bool(self.bad))


def on_cpu(args, lora):
    bench, tapes, arm = Bench(args, passes.Folded(Path(os.environ['MODEL'])), 'cpu'), {}, args.arm
    with adapter.Installed(bench.model.layers, lora if arm == 'lora' else {}):
        for name in bench.sets:
            bench.use(name)
            bench.note(None, f'copied openings, {arm} {name}', gap=shared.warm(bench.model, bench.shelf(), shared.ends(bench.ready, bench.group)))
            tapes[f'{arm} {name}'] = bench.tape(f'{arm}-{name}', bench.lanes)
        torch.save(dict(pin=cpu.PIN, tapes=tapes), args.folder/f'cpu-{arm}.pt')
        if arm == 'stock' and 'answers' in bench.sets:  # how far the CPU agrees with itself
            bench.use('answers')
            bench.ready = bench.ready[:4]
            bench.traced('rule 2: stock answers, the CPU in 4 lanes against 12', tapes['stock answers'], bench.tape('stock-answers-4', 4))
    bench.close(saved=sha(args.folder/f'cpu-{arm}.pt'))


def arms_of(args):
    return (args.arm,) if args.arm else ('stock', 'lora')


def tapes_of(args):
    """The CPU's tapes, by arm and set."""
    known = {}
    for arm in arms_of(args):
        one = torch.load(args.folder/f'cpu-{arm}.pt', map_location='cpu')
        check(one['pin'] == cpu.PIN, 'the CPU read another model')
        known |= one['tapes']
    return known


def on_device(args, lora):
    """The GPU's reader, the CPU's tapes unless this is a free run, and the LoRA on the GPU."""
    known = {} if args.part == 'free' else tapes_of(args)
    torch.cuda.set_per_process_memory_fraction(args.gigabytes * 1e9 / torch.cuda.get_device_properties(0).total_memory)
    lora = {k: tuple(x.to('cuda') for x in ab) for k, ab in lora.items()}
    torch.set_default_device('cuda')
    bench = Bench(args, device.Reader(Path(os.environ['MODEL']), 'cuda'), 'cuda')
    for name in bench.sets:
        bench.use(name)
        check(all(tape[i]['ids'][:len(ids)] == ids for key, tape in known.items() if key.endswith(name) for i, ids in bench.ready), 'the CPU read other prompts')
    return bench, known, lora


@contextmanager
def handed(swap):
    """The shelf reads its own openings and then hands out what `swap` makes of them and the batch."""
    take = shared.Shelf.take
    with mock.patch.object(shared.Shelf, 'take', lambda self, model, batch: swap(take(self, model, batch), batch)):
        yield


class Crossed(device.Wide):
    """After twenty steps the first lane holds the second lane's cache."""
    steps = 0

    def step(self, rows):
        super().step(rows)
        self.steps += 1
        if self.steps == 20:
            for x in self.kv.values():
                x[:, 0] = x[:, 1]
            for x in self.history.values():
                x[0] = x[1]


class Late(device.Wide):
    """The first lane goes on one position too late."""

    def __init__(self, starts, maximum):
        super().__init__(starts, maximum)
        self.length[0] += 1


def faults(args, lora):
    """Rule 6. Every fault has to be caught by the rule in its name."""
    bench, cpus, lora = on_device(args, lora)
    start = quick.every(bench.model.layers)
    for name, plant in dict(answers=faults_of_weights_and_lanes, wide=faults_of_openings).items():
        if name in bench.sets:
            bench.use(name)
            plant(bench, cpus, lora, start)
            bench.note(quick.every(bench.model.layers) == start, f'rule 5: the stock weights after the faults of {name}')
            bench.held(f'rule 1: stock {name} after the faults', cpus['stock ' + name], bench.tape(f'{name}-held-after-the-faults', bench.lanes, cpus['stock ' + name]))
    bench.close(weights=start)


def faults_of_openings(bench, cpus, lora, start):
    stock, other = cpus['stock wide'], cpus['lora wide']
    cut = bench.shelf().cut
    (first, _), (last, ids) = bench.ready[0], bench.ready[-1]
    short, long = cut[bench.group[first]], cut[bench.group[last]]
    check(short < long, 'the last lane needs a longer opening than the first')  # a wrong opening of another length stops the round by itself
    wrong = shared.Opening(bench.model, ids[long - short:long])
    with handed(lambda own, batch: [wrong, *own[1:]]):
        bench.fault('a lane opens with as much text of another group', stock)
    plain = bench.opened()
    with adapter.Installed(bench.model.layers, lora):
        changed = bench.opened()
        with handed(lambda own, batch: [plain[bench.group[i]] for i, _ in batch]):
            bench.fault('the lora goes on from openings that stock read', other)
    with handed(lambda own, batch: [changed[bench.group[i]] for i, _ in batch]):
        bench.fault('stock goes on from openings that the lora read', stock)


def faults_of_weights_and_lanes(bench, cpus, lora, start):
    model, layers = bench.model, bench.model.layers
    watched = bench.tape('no-fault', 12)
    left = {k: v for k, v in lora.items() if k == (12, 'q_proj.linear')}
    with adapter.Installed(layers, left):
        bench.note(quick.every(layers) != start, 'fault, rule 5: one matrix of the LoRA stays in')
        bench.fault('one matrix of the lora stays in', cpus['stock answers'])
    with mock.patch.dict(layers[12]):
        for (block, site), (a, b) in left.items():
            key = f'self_attn.{site}.weight'
            layers[block][key] = layers[block][key] + b @ a - b @ a
        bench.note(quick.every(layers) != start, 'fault, rule 5: the LoRA is subtracted, not taken out')
    bench.fault('the lora was never put in', cpus['lora answers'])
    bench.fault('a lane gets anothers cache', cpus['stock answers'], Crossed)
    bench.fault('a lane starts one position late', cpus['stock answers'], Late)
    # One token of the first answer is the second best. Against the GPU's own tape no tie can excuse it.
    rid, ids = bench.ready[0]
    at, plain, calls = len(ids) - shared.common([x for i, x in bench.ready if bench.group[i] == bench.group[rid]]) + 10, model.top, []

    def worse(h):
        calls.append(1)
        best = plain(h)
        return [int((h[0] @ model.head.T).topk(2).indices[1]), *best[1:]] if len(calls) == at else best
    with mock.patch.object(model, 'top', worse):
        seen = trace(watched[rid], bench.tape('one-worse-token', 12)[rid])
    bench.note(not seen.pop('ok'), 'fault, rule 2: one worse token', **seen)
    with mock.patch.object(model, 'choose', lambda score: type(model).choose(model, score) if model.follow else torch.argsort(score, descending=True, stable=True)[:, 1:9]):
        bench.note(bench.alone('worse-experts-when-nobody-watches', 12) != records(bench.folder/'no-fault'), 'fault, rule 4: worse experts when nobody watches')


def free(args, lora):
    """The GPU answers alone. The CPU's tapes are not opened."""
    bench, _, lora = on_device(args, lora)
    layers, arm, sets = bench.model.layers, args.arm, bench.sets
    start, stock, again = quick.every(layers), [dict(x) for x in layers], arm == 'lora' and 'answers' in sets
    if again:
        bench.use('answers')
        before = bench.alone('stock-before', 12)
    with adapter.Installed(layers, lora if arm == 'lora' else {}):
        bench.note((quick.every(layers) == start) == (arm == 'stock'), 'the weights are those of ' + arm)
        for name in sets:
            counts, tapes = bench.use(name), {}
            bench.note(None, f'copied openings, {arm} {name}', gap=shared.warm(bench.model, bench.shelf(), shared.ends(bench.ready, bench.group)))
            for lanes in counts:
                file = f'{arm}-{name}-{lanes}'
                rows = bench.alone(file, lanes) if lanes > 1 and name != 'real' else None  # one lane takes as long as all the others together
                tapes[lanes] = bench.tape(file + '-watched', lanes)
                if rows:
                    bench.note(rows == records(bench.folder/(file + '-watched')), f'rule 4: {arm} {name}, watched or not, {lanes} lanes')
            if name in LONG:
                said = [x for x in records(bench.folder/f'{arm}-{name}-{counts[-1]}-watched') if 'answer' in x]
                lengthy = [x for x in said if x['answer_tokens'] >= LENGTHY]
                thoughts = [x['think'] for x in said if x['think']['started']]
                bench.note(len(lengthy) >= LONG[name] and any(x['prompt_tokens'] > 1024 for x in lengthy) and (not thoughts or any(x['closed'] for x in thoughts)), f'rule 7: long answers and thoughts, {arm} {name}',
                           answers={x['id']: [x['prompt_tokens'], x['answer_tokens'], x['ended']] for x in said}, thoughts=len(thoughts), ended_by_themselves=sum(x['closed'] for x in thoughts), longest_thought=max((x['tokens'] for x in thoughts), default=0))
            torch.save(tapes, args.folder/f'free-{arm}-{name}.pt')
    bench.note(quick.every(layers) == start and all(x[k] is stock[i][k] for i, x in enumerate(layers) for k in x), f'rule 5: the stock weights after {arm}')
    if again:
        bench.use('answers')
        bench.note(bench.alone('stock-again', 12) == before, 'rule 4: stock again, after the LoRA')
        said = [{x['id']: x['answer'] for x in rows if 'answer' in x} for rows in (before, records(bench.folder/'lora-answers-12'))]
        bench.note(None, 'answers the LoRA changes', count=sum(said[0][i] != said[1][i] for i in said[0]), of=len(said[0]))
    bench.close(weights=start, peak_gigabytes=dict(allocated=round(torch.cuda.max_memory_allocated() / 1e9, 1), reserved=round(torch.cuda.max_memory_reserved() / 1e9, 1)))


def follow(args, lora):
    bench, cpus, lora = on_device(args, lora)
    start = quick.every(bench.model.layers)
    for arm in arms_of(args):
        with adapter.Installed(bench.model.layers, lora if arm == 'lora' else {}):
            for name in bench.sets:
                bench.use(name)
                bench.held(f'rule 1: {arm} {name}', cpus[f'{arm} {name}'], bench.tape(f'{arm}-{name}-held', bench.lanes, cpus[f'{arm} {name}']))
    bench.note(quick.every(bench.model.layers) == start, 'rule 5: the stock weights after the held runs')
    bench.close(weights=start)


def compare(args, _):
    """Rule 2 from the files, and the texts that `back` has to read."""
    bench, cpus, texts = Bench(args, None, 'cpu'), tapes_of(args), []
    for arm in arms_of(args):
        for name in bench.sets:
            counts, known, tapes = bench.use(name), cpus[f'{arm} {name}'], torch.load(args.folder/f'free-{arm}-{name}.pt', map_location='cpu')
            check(set(tapes) == set(counts), 'a lane count is missing')
            for lanes in counts:
                bench.traced(f'rule 2: {arm} {name}, the GPU in {lanes} lanes against the CPU', known, tapes[lanes])
            for lanes in counts[:-1]:
                bench.traced(f'rule 2: {arm} {name}, the GPU in {lanes} lanes against {counts[-1]}', tapes[counts[-1]], tapes[lanes])
            texts += [dict(arm=arm, set=name, lanes=lanes, id=i, tape=tapes[lanes][i]) for lanes, i in unread(known, tapes)]
            if args.round and name == 'real':
                same = records(args.round/arm) == records(next(args.folder.glob(f'free-{arm}-*/{arm}-real-{counts[0]}-watched')))
                bench.note(same, f'rule 4: {arm} real, quick.py\'s own round against the watched run')
    # The longest answer of the last tapes too, so that `back` always has something to read and to plant its faults in.
    i, tape = max(tapes[counts[-1]].items(), key=lambda x: len(x[1]['ids']) - x[1]['asked'])
    texts.append(dict(arm=arm, set=name, lanes=counts[-1], id=i, tape=tape))
    torch.save(texts, args.folder/'back.pt')
    bench.close(texts=len(texts), read={f.name: sha(f) for f in sorted(args.folder.glob('*.pt'))})


def on_cpu_again(args, lora):
    texts = torch.load(args.folder/'back.pt', map_location='cpu')
    bench = Bench(args, passes.Folded(Path(os.environ['MODEL'])), 'cpu')

    def along(x):
        """The CPU reads a whole text at once, with the GPU's experts."""
        tape = Tape(bench.model, types.SimpleNamespace(where='cpu'), {x['id']: x['tape']})
        with tape.watch(bench.model):
            cache = shared.Long(1, len(x['tape']['ids']))
            cache.prefill(0, len(x['tape']['ids']))
            state = tape.read(x['tape']['ids'], cache)
        _, rank, score = tape.opened[tuple(x['tape']['ids'])]
        return chosen(x['tape'], two(bench.model, state), dict(ids=x['tape']['ids'], state=state, rank=rank, score=score, picks=rank[:, :, :8]))
    for arm, pairs in dict(stock={}, lora=lora).items():
        with adapter.Installed(bench.model.layers, pairs):
            for x in texts:
                if x['arm'] == arm:
                    seen = along(x)
                    bench.note(seen.pop('ok'), 'rule 3: the CPU chooses the text of the GPU', arm=arm, set=x['set'], lanes=x['lanes'], id=x['id'], **seen)
            if arm == texts[-1]['arm']:  # the last text again, with the second best token at one place, and then with only its last token worse
                clear = [k for k in range(x['tape']['asked'] + 2, len(x['tape']['ids']) - 1) if x['tape']['lead'][k] >= 2 * NEAR]
                fed, last = upto(x['tape'], len(x['tape']['ids'])), upto(x['tape'], clear[-1] + 1)
                fed['top'][clear[0]] = fed['ids'][clear[0] + 1] = fed['second'][clear[0]]
                last['top'][-1] = last['second'][-1]
                for what, one in (('one worse token', fed), ('only the last token is worse', last)):
                    seen = along(dict(id=x['id'], tape=one))
                    bench.note(not seen.pop('ok'), 'fault, rule 3: ' + what, **seen)
    bench.close(read=sha(args.folder/'back.pt'))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('folder', type=Path)
    p.add_argument('prompts', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--part', choices=('cpu', 'free', 'held', 'faults', 'trace', 'back'), required=True)
    p.add_argument('--arm', choices=('stock', 'lora'), help='cpu and free run one arm at a time. held, trace and back run both without it')
    p.add_argument('--sets', nargs='+', choices=SETS, default=[], help='instead of all of them')
    p.add_argument('--round', type=Path, help="for trace: what quick.py wrote for the real set's prompts")
    p.add_argument('--gigabytes', type=float, default=quick.MOST, help='the most GPU memory it may take')
    a = p.parse_args()
    check((a.arm or a.part not in ('cpu', 'free')) and not (a.arm and a.part == 'faults') and (not a.round or a.part == 'trace'), 'one arm for cpu and free, both for faults')
    a.folder.mkdir(mode=0o700, exist_ok=True)
    with torch.inference_mode():
        dict(cpu=on_cpu, free=free, held=follow, faults=faults, trace=compare, back=on_cpu_again)[a.part](a, quick.pairs(a.adapter)[0])
