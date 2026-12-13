"""Frozen paired optimization on public data. Start each arm from verified fitting logits."""
import json,time
from pathlib import Path
from run import initialize,emit,train,encode,Paths,sites,t,data
import fit as original
import solver,objective

ARMS=('profile','paired')
OUT=Path('params')

def fit(m,name,p,rows,arm,start,guard,fp):
    t0=time.monotonic()
    params={i:tuple(x.clone().requires_grad_() for x in start[i]) for i in sites}
    raw=original.checksum(original.raw(params))
    if raw!=guard['sha']:raise RuntimeError('different initial byte sequence')
    opt=t.optim.Adam([v for i in sites for v in params[i]],lr=.0005,foreach=False)
    pairs=objective.index(rows)
    emit('init',task=name,arm=arm,sha=raw,tokens=p.total,nodes=len(p.ids))
    with t.enable_grad():
        for step in range(25):
            t1=time.monotonic()
            opt.zero_grad(set_to_none=True)
            ms=p.margins(m,[params])
            if step==0 and {r['id']:x for r,x in zip(rows,ms.tolist(),strict=True)}!=guard['scores']:
                raise RuntimeError('different logits at identical state')
            if step in (0,3):original.record(fp,name,arm,rows,ms,step)
            ms.retain_grad()
            t2=time.monotonic()
            loss,b=objective.evaluate(arm,ms,pairs)
            obj_s=time.monotonic()-t2
            loss.backward()
            errors=objective.check_grad(arm,ms.grad,pairs)
            norms=solver.norms(params)
            opt.step()
            emit('update',task=name,arm=arm,step=step,objective_seconds=obj_s,
                 loss=float(loss.detach()),offset=b,grads=norms,seconds=time.monotonic()-t1,
                 optimizer_bytes=original.update_count(opt),margins=ms.detach().tolist(),**errors)
    t1=time.monotonic()
    with t.no_grad():
        ms=p.margins(m,[params])
    original.record(fp,name,arm,rows,ms,25)
    b=original.raw(params)
    if len(b)!=258048:raise RuntimeError('bad endpoint shape')
    path=OUT/(name+'-'+arm+'.f32')
    with path.open('xb') as f:f.write(b)
    emit('fitted',task=name,arm=arm,bytes=len(b),sha=original.checksum(b),
         seconds=time.monotonic()-t0,final_seconds=time.monotonic()-t1,
         **solver.summarize(rows,ms.tolist()))
    m.active=[]
    return original.checksum(b)

def main():
    guard=data('gate')
    if guard['eligible'] is not True or not (0<guard['total']<2*guard['common']):
        raise RuntimeError('trigger declined')
    start=time.monotonic()
    if tuple(sites)!=(11,17,23) or list(train)!=['intake','appeal','release']:
        raise RuntimeError('unexpected tasks or sites')
    OUT.mkdir()
    m=initialize()
    manifest={}
    with Path('fits.jsonl').open('x') as fp:
        for j,(name,rows) in enumerate(train.items()):
            p=Paths([encode(name,r['flags'],0) for r in rows])
            state=original.random_start(314+j)
            manifest[name]={}
            for arm in (ARMS[::-1] if j%2 else ARMS):
                manifest[name][arm]=fit(m,name,p,rows,arm,state,guard['inputs'][name],fp)
    path=OUT/'sha.json'
    with path.open('x') as f:print(json.dumps(manifest,indent=2),file=f)
    emit('sealed',seconds=time.monotonic()-start,manifest=original.checksum(path.read_bytes()))
    original.ARMS=ARMS
    original.evaluate(m,manifest)
    emit('done',seconds=time.monotonic()-start)

if __name__=='__main__':main()
