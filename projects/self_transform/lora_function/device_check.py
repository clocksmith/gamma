"""Does device.py read as the CPU does, with and without a LoRA? Run it first on the CPU, which saves its readings, then on the GPU.

usage: device_check.py SAVED.pt REQUESTS.jsonl EXAMPLES.jsonl --adapter FOLDER --device cpu|cuda [--level LEVEL]
A block picks eight experts for each token. Where the eighth and the ninth score nearly the same, the two computers may pick differently, and
the rest of the text then drifts apart although neither reading is wrong. A check that excuses such drift would excuse a broken reader too. So
the CPU also saves its picks, and the GPU has to pass all of these:
1. Following the CPU's picks, every last state is near the CPU's (LIMIT, and tighter for half and for 99 in 100 tokens). Every next token is the
   same, unless the CPU itself scored the two within NEAR.
2. On the way, the GPU's own picks differ from the CPU's at most 1 time in 1,000, and only between experts that score within TIE on both.
   TIE was 1e-4 and the share 1 in 100 until the first run, which failed on one pick with a lead of 3.2e-4, at a token that is sensitive on the
   CPU too: adding the same eight experts in the opposite order moved the CPU's own lead there from 1.6e-4 to 2.4e-4, and the GPU rounds about
   three times as coarsely. The broken readers that change picks part by 0.06 and more, and in 2 of 100 picks and more.
3. Left to itself, the reader repeats exactly, picks as it does when watched, and is as near to the CPU up to the first token it picks for differently.
4. Twelve different prompts side by side, some passing position 1,024 and with the cache growing, give what each gives alone, picks followed.
   Three of them, one past 1,024, are compared with the CPU itself and follow its picks.
5. Readers broken on purpose fail: the router's bias, a 4-bit and an 8-bit expert, a convolution, the output
   head, the unwatched pick and the growing cache.
The prompts are the shortest and the longest of quick.py's requests, with and without the examples.
"""
import argparse
import json
import os
from pathlib import Path
import types

from tokenizers import Tokenizer
import torch

import adapter
import cpu
import passes
from common import check, sha, write
from long import Long
from quick import LEVELS, pairs, prompt

LANES, LIMIT, HALF, NEARLY, BESIDE = 12, 5e-2, 1e-3, 1e-2, 5e-3  # the last states' largest gap: any token, half, 99 in 100, and in a lane
TIE, SHARE, NEAR, MOST = 1e-3, 1e-3, 1e-2, 34e9  # leads between experts, picks that may differ, leads between tokens, bytes of GPU memory


def prompts(tok, requests, examples, level):
    """Every request without and with the examples, each kind sorted by length."""
    rows, shown = ([json.loads(x) for x in p.read_text().splitlines()] for p in (requests, examples))
    return [sorted((prompt(tok, r, LEVELS[level], 8192, 1, given) for r in rows), key=len) for given in ((), shown)]


def read(model, ids):
    cache = Long(1, len(ids))
    cache.prefill(0, len(ids))
    return model.read(ids, cache), types.SimpleNamespace(length=len(ids), kv=cache.kv, history=cache.history)


def two(model, h):
    """The best and second next token after each state, and by how much the first wins."""
    model.top(h[:1])  # makes the float copy of the head
    best = torch.cat([(part @ model.head.T).topk(2, dim=1).values for part in h.split(256)]), torch.cat([(part @ model.head.T).topk(2, dim=1).indices for part in h.split(256)])
    return dict(top=best[1][:, 0].tolist(), second=best[1][:, 1].tolist(), lead=(best[0][:, 0] - best[0][:, 1]).tolist())


def apart(got, want):
    """At how many places the next token is wrong, and at how many it is the other half of a near tie in `want`, which never comes from the reader under test."""
    other = [k for k, (a, b) in enumerate(zip(got, want['top'], strict=True)) if a != b]
    ties = [k for k in other if got[k] == want['second'][k] and want['lead'][k] < NEAR]
    return len(other) - len(ties), len(ties)


class Kept(passes.Folded):
    """The CPU's reader, which also keeps each pick and by how much the eighth expert beat the ninth."""

    def moe(self, x, w, i):
        best = (torch.sigmoid(x @ w['mlp.gate.weight'].T) + w['mlp.gate.e_score_correction_bias']).sort(dim=1, descending=True, stable=True)
        self.picks.append(best.indices[:, :8].to(torch.uint8))
        self.margins.append(best.values[:, 7] - best.values[:, 8])
        return super().moe(x, w, i)


def save(root, arms, asks, path):
    model, out = Kept(root), {}
    for name, lora in arms.items():
        out[name] = []
        with adapter.Installed(model.layers, lora):
            for ids in asks:
                model.picks, model.margins = [], []
                h = read(model, ids)[0]
                out[name].append(dict(state=h, **two(model, h), picks=torch.stack(model.picks), margins=torch.stack(model.margins)))
                print(name, len(ids), 'tokens read', flush=True)
    torch.save(dict(pin=cpu.PIN, asks=asks, arms=out), path)


def behind(score, mine, given):
    """How much worse the given picks score than the reader's own, for each token."""
    return score.gather(1, mine).min(1).values - score.gather(1, given).min(1).values


def watched(model, ids, picks=None):
    """A reading that uses the given picks, or its own. Also its own picks, and how far behind the given ones score."""
    own, loss = [], []

    def follow(visit, mine, score):
        given = mine if picks is None else picks[visit]
        own.append(mine)
        loss.append(behind(score, mine, given))
        return given
    model.follow = follow
    try:
        h = read(model, ids)
    finally:
        model.follow = None
    return h, torch.stack(own), torch.stack(loss)


def unlike(own, picks):
    return (own.sort(2).values != picks.long().sort(2).values).any(2)


def judge(one, h, got, own, loss):
    """What tests 1 and 2 find. All tensors are on the CPU."""
    check(own.shape == one['picks'].shape, 'another number of visits')
    far, other = (h - one['state']).abs().max(1).values, unlike(own, one['picks'])
    wrong, ties = apart(got, one)
    return dict(gap=float(far.max()), half=float(far.median()), nearly=float(far.quantile(.99)), tokens_differ=wrong, near_ties=ties,
                other_picks=int(other.sum()), share=float(other.float().mean()), where=[[int(v), int(t), float(one['margins'][v, t]), float(loss[v, t])] for v, t in other.nonzero()[:8]], widest=float(max(one['margins'][other].max(), loss[other].max())) if other.any() else 0.)


def passed(seen):
    return (seen['gap'] < LIMIT and seen['half'] < HALF and seen['nearly'] < NEARLY and not seen['tokens_differ'] and seen['share'] <= SHARE and seen['widest'] < TIE)


def compare(model, ids, one):
    (h, _), own, loss = watched(model, ids, one['picks'].to(model.device).long())
    return judge(one, h.cpu(), model.top(h), own.cpu(), loss.cpu())


def alone(model, ids, one):
    """Test 3."""
    free = read(model, ids)[0]
    (h, _), own, _ = watched(model, ids)
    other = unlike(own.cpu(), one['picks']).any(0).nonzero().view(-1)
    first, far = int(other[0]) if len(other) else len(ids), (free.cpu() - one['state']).abs().max(1).values
    return dict(repeats=bool(torch.equal(free, read(model, ids)[0])), as_watched=bool(torch.equal(free, h)), first_other_pick=first,
                gap_before=float(far[:first].max()) if first else 0., gap_all=float(far.max()))


def steady(seen):
    return seen['repeats'] and seen['as_watched'] and seen['gap_before'] < LIMIT


def crossing(plain, shown):
    """Five prompts that end a little past 1,024 and seven shorter ones, with how much of each is read beforehand. Three are the CPU's own."""
    over = [plain[-1]] + [p for p in plain[:-1] + shown if 1060 <= len(p) <= 1100][:4]
    rest = [p for p in plain[1:] + shown[1:] if len(p) < 1030]
    rest = [plain[0], shown[0]] + [rest[k * (len(rest) - 1) // 4] for k in range(5)]
    asks, cuts = over + rest, [1016 + j for j in range(5)] + [len(p) - 6 - 5 * j for j, p in enumerate(rest)]
    left = [len(p) - cut for p, cut in zip(asks, cuts)]
    check(len({tuple(p) for p in asks}) == LANES and min(cuts) > 0 and min(left) > 0 and 1060 <= len(over[0]) <= 1100, 'prompts for the lanes')
    check(min(left[:5]) > max(left[5:]), 'the lanes past 1,024 have to end last')
    return asks, cuts


def abreast(model, asks, cuts, wide, known):
    """Test 4: each lane's largest gap from the prompt's own reading, how many next tokens differ, and how far behind the followed picks score.

    `known` holds the CPU's readings by prompt. A lane with such a prompt is compared with it, and any other with the GPU's reading of it alone.
    """
    import device
    torch.cuda.empty_cache()
    whole, picks, starts, loss, parted = [], [], [], [], []
    for ids, cut in zip(asks, cuts):
        one = known.get(tuple(ids))
        if one is None:
            (h, _), own, _ = watched(model, ids)
            one = dict(state=h, **two(model, h), picks=own)
        whole.append({k: one[k][cut:] for k in ('state', 'top', 'second', 'lead')})
        picks.append(one['picks'].to(model.device).long())
        starts.append(watched(model, ids[:cut], picks[-1][:, :cut])[0][1])
    grow, device.GROW = device.GROW, 8
    try:
        cache = wide(starts, max(map(len, asks)) + 1)
        del starts
        room, seen, at = cache.room, [[] for _ in asks], list(cuts)

        def follow(visit, mine, score):
            given = torch.stack([picks[j][visit, at[j]] for j in live])
            loss.append(behind(score, mine, given))
            parted.append(unlike(mine[None], given[None])[0])
            return given
        model.follow = follow
        while live := [j for j, ids in enumerate(asks) if at[j] < len(ids)]:
            cache.step(live)
            for j, h in zip(live, model.read([asks[j][at[j]] for j in live], cache)):
                seen[j].append(h)
                at[j] += 1
        check(cache.room > room, 'the cache never grew')
    finally:
        device.GROW, model.follow = grow, None
    seen, by_cpu = [torch.stack(x) for x in seen], [tuple(ids) in known for ids in asks]
    tokens = [apart(model.top(h), one) for h, one in zip(seen, whole)]
    return dict(lanes=len(asks), lengths=[len(x) for x in asks], by_cpu=by_cpu, gaps=[round(float((h.cpu() - one['state'].cpu()).abs().max()), 5) for h, one in zip(seen, whole)],
                tokens=sum(map(len, seen)), tokens_differ=sum(x for x, _ in tokens), near_ties=sum(x for _, x in tokens),
                share=float(torch.cat(parted).float().mean()), widest=float(torch.cat(loss).max()))


def level(seen):
    near = all(gap < (NEARLY if cpus else BESIDE) for gap, cpus in zip(seen['gaps'], seen['by_cpu']))
    return near and sum(seen['by_cpu']) == 3 and not seen['tokens_differ'] and seen['share'] <= SHARE and seen['widest'] < TIE


def broken(model, ids, one, lanes, known):
    """Readers broken on purpose, each with the test that has to fail. An expert is one that the prompt uses most."""
    import device
    four, eight = model.layers[12], model.layers[20]  # visits 12, 24 and 36, and visit 44
    used = [int(torch.bincount(one['picks'][v].long().view(-1).cpu()).argmax()) for v in (12, 44)]
    scale, conv, bias = 'mlp.experts.down_proj_scale', 'post_mlp_convolution.conv1d.weight', 'mlp.gate.e_score_correction_bias'

    def changed(w, key, make):
        stock = w[key]
        w[key] = make(stock.clone())
        try:
            return compare(model, ids, one)
        finally:
            w[key] = stock

    def dead(x):
        x[used[0]] = 0
        return x

    def double(x):
        x[used[1]] += 1  # a power of 2
        return x

    class Shifted(device.Wide):
        """A cache whose old positions move by one when it grows."""

        def step(self, rows):
            room = self.room
            super().step(rows)
            if self.room > room:
                for s in list(self.kv):  # one at a time, because a second copy of the cache would not fit
                    self.kv[s] = self.kv.pop(s).roll(1, 3)
    for name, w, key, make in (('router_bias', four, bias, torch.zeros_like), ('four_bit_expert', four, scale, dead), ('eight_bit_expert', eight, scale, double),
                               ('convolution', four, conv, torch.zeros_like)):
        seen = changed(w, key, make)
        yield name, passed(seen), seen
    stock = model.head
    model.head = -stock
    try:
        seen = compare(model, ids, one)
    finally:
        model.head = stock
    yield 'output_head', passed(seen), seen
    model.choose = lambda score: type(model).choose(model, score) if model.follow else torch.argsort(score, descending=True, stable=True)[:, 1:9]
    try:
        seen = alone(model, ids, one)
    finally:
        del model.choose
    yield 'unwatched_pick', steady(seen), seen
    seen = abreast(model, *lanes, Shifted, known)
    yield 'growing_cache', level(seen), seen


@torch.inference_mode()
def execute(a):
    root = Path(os.environ['MODEL'])
    plain, shown = prompts(Tokenizer.from_file(str(root/'tokenizer.json')), a.requests, a.examples, a.level)
    asks, arms = [plain[0], plain[-1], shown[0], shown[-1]], dict(stock={}, lora=pairs(a.adapter)[0])
    if a.device == 'cpu':
        return save(root, arms, asks, a.saved)
    import device
    want = torch.load(a.saved, map_location='cpu')
    check(want['pin'] == cpu.PIN and want['asks'] == asks and set(want['arms']) == set(arms), 'the CPU read other prompts')
    torch.cuda.set_per_process_memory_fraction(MOST / torch.cuda.get_device_properties(0).total_memory)
    arms = {name: {k: tuple(x.to(a.device) for x in ab) for k, ab in lora.items()} for name, lora in arms.items()}
    torch.set_default_device(a.device)
    model, bad, found = device.Reader(root, a.device), [], []

    def note(ok, **seen):
        found.append(dict(ok=bool(ok), **seen))
        bad.extend([] if ok else [seen])
        print(json.dumps(found[-1]), flush=True)
    lanes = crossing(plain, shown)
    for name, lora in arms.items():
        known = {tuple(ids): one for ids, one in zip(asks, want['arms'][name])}
        with adapter.Installed(model.layers, lora):
            for ids, one in zip(asks, want['arms'][name]):
                seen, free = compare(model, ids, one), alone(model, ids, one)
                note(passed(seen) and steady(free), arm=name, prompt=len(ids), **seen, **free)
            seen = abreast(model, *lanes, device.Wide, known)
            note(level(seen), arm=name, **seen)
    for name, fooled, seen in broken(model, asks[0], want['arms']['stock'][0], lanes, {tuple(ids): one for ids, one in zip(asks, want['arms']['stock'])}):
        note(not fooled, broken=name, **seen)
    note(passed(compare(model, asks[0], want['arms']['stock'][0])), arm='stock again, after the faults')
    here = Path(__file__).resolve().parent
    write(a.saved.with_suffix('.json'), dict(ok=not bad, model=cpu.PIN, limits=[LIMIT, HALF, NEARLY, BESIDE, TIE, SHARE, NEAR], saved=sha(a.saved), adapter=sha(a.adapter/'adapter_model.safetensors'),
          modules={f: sha(here/f) for f in ('device.py', 'device_check.py', 'passes.py', 'long.py', 'cpu.py', 'adapter.py')}, torch=torch.__version__, found=found,
          peak_gigabytes=round(torch.cuda.max_memory_reserved() / 1e9, 1)))
    print('FAILED' if bad else 'the GPU reads as the CPU does', flush=True)
    raise SystemExit(bool(bad))


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('saved', type=Path)
    p.add_argument('requests', type=Path)
    p.add_argument('examples', type=Path)
    p.add_argument('--adapter', type=Path, required=True)
    p.add_argument('--device', choices=('cpu', 'cuda'), required=True)
    p.add_argument('--level', choices=LEVELS, default='none')
    execute(p.parse_args())
