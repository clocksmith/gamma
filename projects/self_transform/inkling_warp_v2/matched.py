"""Reuse the frozen tail by extending its cache and replacing only the trial loop."""
from pathlib import Path
import hashlib
import torch as t

source = Path('tail_probe.py').read_bytes()
assert hashlib.sha256(source).hexdigest() == '6197d82733ae208a31a362d51899b896c731620dd6e12b832be3ed1f79c8d713'
source = source.decode().split('    rng = t.Generator()')[0]
mark = '    for row in data.splitlines()[:4]:'
assert source.count(mark)==1
source = source.replace(mark, '''
    query = []
    for line in Path('strict-range-string/evaluation.jsonl').read_bytes().splitlines():
        ex = json.loads(line)
        if ex['suite'] != 'task': continue
        x = json.loads(ex['messages'][1]['content'])
        target = json.dumps(f"bytes={x['offset']}-{x['offset']+x['storedBytes']-1}")
        ex['messages'].append(dict(role='assistant', content=target))
        query.append(json.dumps(ex))
    assert len(query)==24
    for row in data.splitlines()[:4] + query[:4]:''')
source = source.replace('    w = m.layers[23]', '''
    train, held = cache[:4], cache[4:]
    cache = train
    labels = [t.tensor(sum(g, [])) for g in (goals[:4],goals[4:])]
    w = m.layers[23]''').replace('y = t.tensor(sum(goals, []))', 'y = labels[0]')
source += '''
    cache,y=held,labels[1]
    unseen,_,routes,_=execute(W)
    report("query", loss=unseen.mean().item(), tokens=len(y))
    u,k = [t.stack(v) for v in zip(*vectors)]
    assert len(u)==12
    for seed in [None] + list(range(1789368711,1789368775)):
        keys = k if seed is None else t.randn(k.shape, generator=t.Generator().manual_seed(seed))
        d=F.normalize(u).T @ F.normalize(keys)
        d/=d.double().norm()
        unit=d.double().norm().item()
        assert abs(unit-1)<1e-5

        def slope(expected):
            with ad.dual_level():
                L,_,r,_=execute(ad.make_dual(W,d))
                value,grad=ad.unpack_dual(L.mean())
                assert t.isclose(value,expected.mean(),atol=1e-5)
                return grad.item()
        cache,y=train,labels[0]
        train_slope=slope(loss)
        grid=[(0,loss.mean().item(),0)]
        for radius in [1/64,1/16,1/4,1,4]:
            s = radius if train_slope <= 0 else -radius
            L,_,r,_=execute(W+s*d)
            changes=(ids.sort(-1).values != r.sort(-1).values).any(-1).sum().item()
            grid.append((s,L.mean().item(),changes))
        step,best,_=min(grid,key=lambda x:x[1])
        cache,y=held,labels[1]
        q_slope=slope(unseen)
        q_loss,_,r,_=execute(W+step*d)
        report('direction', seed=seed, norm=unit, train_slope=train_slope, grid=grid, step=step,
               query_slope=q_slope, query_loss=q_loss.mean().item(),
               changed=(routes.sort(-1).values!=r.sort(-1).values).any(-1).sum().item(),
               per_row=[l.mean().item() for l in q_loss.split([r[-1] for r in held])])
    report('done', directions=65, cloud=0)
'''
if __name__ == '__main__':
    assert __debug__
    scope = {}
    exec(compile(source,'matched_tail.py','exec'),scope)
    with t.no_grad():
        scope['main']()
