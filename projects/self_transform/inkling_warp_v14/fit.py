"""Fit the real teacher's conditional responses. No reserved case or generated answer enters this script."""
import gc
import json
import math
from pathlib import Path
import sys
import time

import torch as t
from basis import ARMS, AXIS, DIAGNOSTICS, MODE, SEED, Target, initial, params
from common import SHAPES, check, emit, runtime, sha
from packet import ANCHORS, RAW, WAVE, encode, decode


def capture_hashes(source):
    lines = [json.loads(r) for r in (source/'events.jsonl').read_text().splitlines()]
    check((source/'status').read_text().strip() == '0', 'incomplete teacher')
    check(any(r.get('event') == 'teacher' and r.get('sha') ==
              'c2a0cc61a1473847873effa26e0f58f3a0f58a36b454cb45c452ade8627b28c4'
              for r in lines), 'teacher identity')
    seen = {(r['split'],r['site']): r['sha'] for r in lines if r.get('event') == 'target'}
    check(len(seen) == 144, 'capture count')
    return seen


def fit(family, sites, arm, epochs=18):
    start = time.perf_counter()
    for s in sites:
        s.prepare(arm)
    r,g = initial(family, arm)
    r.requires_grad_(arm != 'columns')
    g.requires_grad_()
    beta = t.full((len(sites),), .3, requires_grad=True)
    unit = t.tensor([s.unit for s in sites])
    optim = t.optim.Adam([r,g,beta], lr=.045, eps=1.e-10, foreach=False)
    gen = t.Generator().manual_seed(SEED)
    best = math.inf
    for ep in range(epochs):
        errors = []
        for indices in t.randperm(len(sites), generator=gen).split(4):
            optim.zero_grad(set_to_none=True)
            rq,gq = params(r, g, arm)
            gain = unit * beta
            loss = 0.
            for i in indices.tolist():
                q = sites[i]
                x,y = q.x[ep%6::6], q.y[ep%6::6]
                pred = q.response(x, rq, gq, gain[i], arm)
                loss = loss + (pred-y).square().sum() / y.square().sum()
            loss = loss/len(indices)
            loss.backward()
            optim.step()
            if arm in ('fixed','canonical'):
                with t.no_grad():
                    g[:ANCHORS] = 0
            errors.append(loss.item())
        if (ep+1)%6 and ep+1 != epochs:
            continue
        with t.no_grad():
            rq,gq = params(r, g, arm)
            gain = beta*unit
            val = []
            for i,s in enumerate(sites):
                p = s.response(s.v, rq, gq, gain[i], arm)
                val.append(float((p-s.z).square().sum() / s.z.square().sum()))
            metric = sum(val)/len(val)
            check(math.isfinite(metric), 'failed convergence')
            emit(event='epoch', family=family, arm=arm, epoch=ep+1, train=sum(errors)/len(errors),
                 error=metric, seconds=round(time.perf_counter()-start, 3))
            if metric < best:
                best = metric
                selected = (r.detach().clone(),g.detach().clone()),gain.tolist(),val,ep+1
    return selected


def packet(arm, fitted, metadata):
    check(arm not in DIAGNOSTICS, 'local control')
    mode, axis = MODE.get(arm, WAVE), AXIS.get(arm, RAW)
    blocks = [fitted[i][0] for i in range(3)]
    m,n = SHAPES[-1]
    blocks.append((t.zeros((4,m)),t.zeros((4,n))) if arm=='q2' else (t.zeros(m),t.zeros(n)))
    sets = [(0., 8, 1, 1)] * 96
    for f in range(3):
        for j, a in enumerate(fitted[f][1]):
            sets[j*4+f] = (a,*metadata[4*j+f],1)
    return encode(mode, axis, blocks, sets)


def main(folder, out):
    runtime('st14_activation', 'teacher_capture')
    hashes = capture_hashes(folder)
    starts = time.perf_counter()
    metadata = {}
    chosen = {k:{} for k in ARMS}
    for family in (1, 2, 0):
        sites = [Target(i, folder, hashes) for i in range(family,96,4)]
        metadata.update({s.i:(s.shift, round(s.sigma * 8388608)) for s in sites})
        emit(event='features', family=family, count=len(sites), train=sum(len(q.x) for q in sites),
             val=sum(len(q.v) for q in sites), units=[s.unit for s in sites])
        for arm in ARMS:
            result = fit(family, sites, arm)
            chosen[arm][family] = result
            emit(event='selected', family=family, arm=arm, epoch=result[3],
                 errors=result[2], mean=sum(result[2])/24, seconds=round(time.perf_counter()-starts,3))
        del sites
        gc.collect()
    for arm in ARMS:
        if arm in DIAGNOSTICS:
            continue
        blob = packet(arm, chosen[arm], metadata)
        with (out/(arm+'.bin')).open('xb') as f:
            f.write(blob)
        p = decode(blob)
        emit(event='packet', arm=arm, digest=sha(blob), size=len(blob),
             zero_gain=[i for i,z in enumerate(p.sites) if not z[0] and i%4!=3])
    emit(event='fit_done', seconds=time.perf_counter()-starts)


if __name__ == '__main__':
    main(Path(sys.argv[1]), Path(sys.argv[2]))
