"""Before building files for the public LoRA: do the stored expert weights predict its change, and do experts share it?

Only the target in PUBLIC.md is switched on: gate and up updates of the stem and coda experts. Twelve training requests
set every number and the other four score it. The validation requests are not opened. No answers are generated.

own       rescale each stock neuron's output by one free number, shared by all experts in the block. This is what an
          update proportional to the stored weights does, and it needs the real weights.
shuffled  the same with neurons paired at random. If it ties with own, the stored weights are not helping.
shared    one update for all experts in the block, at several ranks. The best an additive file can do without storing
          anything for each expert.
"""
from collections import defaultdict
import os
from pathlib import Path
import sys

import torch as t

import locate

ENDS = (*range(6), *range(18, 24))
SLOTS = ('gate_proj', 'up_proj')
RANKS = (1, 2, 4, 8, 16, 32, 64)


def record(session, items):
    """Inputs, routes, stock outputs and the LoRA's own change at six answer positions of every request."""
    from common import check
    from target_loss import trace
    overlay, seen = session.serve.public, defaultdict(list)
    original = overlay.more
    for start in range(0, len(items), 4):
        batch = items[start:start+4]
        tree, _, _ = trace(batch)
        select, offset = [], 0
        for row in batch:
            n = len(row['goal'])
            select.extend(tree.ends[offset + j*(n-1)//5] for j in range(6))
            offset += n

        def tap(out, a, ids, up, i, select=select):
            if not up or i not in ENDS:
                return original(out, a, ids, up, i)
            stock = out.view(len(ids), 8, 2304)[select].clone()
            result = original(out, a, ids, up, i)
            seen[i].append((a[select].clone(), ids[select].clone(), stock, result.view(len(ids), 8, 2304)[select] - stock))
            return result
        session.serve.set([], False)
        overlay.more = tap
        try:
            session.model.dist, session.model.conv = tree.dist, tree.conv
            session.serve.forward(tree.ids, tree.ends)
        finally:
            session.serve.clear()
            del overlay.more
    check(set(seen) == set(ENDS) and all(len(v) == len(items)//4 for v in seen.values()), 'missing block')
    return {i: [t.cat(z) for z in zip(*v, strict=True)] for i, v in seen.items()}


def left(guess, truth):
    return float((guess - truth).square().sum() / truth.square().sum())


def examine(x, ids, stock, change, pair, gen):
    """Error left on the last four requests by each idea, for one block and one input matrix."""
    cut = len(x)*3//4
    fit, held = slice(0, cut), slice(cut, None)

    def rescale(base):
        c = (base[fit]*change[fit]).sum((0, 1)) / base[fit].square().sum((0, 1)).clamp_min(1e-30)
        return left(base[held]*c, change[held])
    a, b = pair
    count = t.bincount(ids[fit].flatten(), minlength=128).float()
    common = t.einsum('e,eor,eri->oi', count/count.sum(), b, a)
    # Rank is cut where the fitting inputs have their energy, so each rank is the best one for these inputs.
    u, _, _ = t.linalg.svd(common @ x[fit].T, full_matrices=False)
    target = change[held]
    shared = {str(k): left((x[held] @ common.T @ u[:, :k] @ u[:, :k].T)[:, None].expand_as(target), target) for k in RANKS}
    shared['all'] = left((x[held] @ common.T)[:, None].expand_as(target), target)
    mean = change.mean(1, keepdim=True).expand_as(change)
    return dict(own=rescale(stock), shuffled=sum(rescale(stock[..., t.randperm(1152, generator=gen)]) for _ in range(10))/10,
                shared=shared, best_shared=left(mean[held], target), unseen=float((count[ids[held]] == 0).float().mean()),
                size=float(change.norm()/stock.norm()))


def main():
    from common import check, emit, runtime
    from live import Resident, attach, rows
    from play import stamps
    runtime('lora_function_experts', 'train-prompts.json')
    tok = attach()
    items = rows(tok, 'train')
    check(len(items) == 16, 'prompts')
    session = Resident(tok)
    initial = stamps(session.weights)
    gen = t.Generator().manual_seed(93)
    scores = []
    with session.teacher():
        check(session.facts()['sha'] == locate.TEACHER, 'public specialist')
        with locate.public(session, False, ENDS, SLOTS, False) as kept:
            emit(event='active', groups=kept, **session.facts())
            seen = record(session, items)
            experts = session.serve.public.experts
            for i, (x, ids, stock, change) in seen.items():
                for n, slot in enumerate(SLOTS):
                    check(float(change[..., n::2].norm()) > 0, 'no change')
                    z = examine(x, ids, stock[..., n::2], change[..., n::2], experts[i][slot], gen)
                    scores.append(z)
                    emit(event='block', layer=i, slot=slot, rows=len(x), **z)
    session.verify('experts', full=True)
    check(stamps(session.weights) == initial, 'undo')
    emit(event='mean', **{k: sum(z[k] for z in scores)/len(scores) for k in ('own', 'shuffled', 'best_shared', 'unseen', 'size')},
         shared={k: sum(z['shared'][k] for z in scores)/len(scores) for k in (*map(str, RANKS), 'all')})
    emit(event='complete', matrices=len(scores), **initial)


if __name__ == '__main__':
    os.environ.setdefault('PYTHONHASHSEED', '0')
    sys.path.insert(0, str(Path(locate.HERE.parent / 'inkling_warp_v14')))
    main()
