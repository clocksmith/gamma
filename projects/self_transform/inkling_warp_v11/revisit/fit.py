"""Separate v10 optimizer diagnostic. No v11 cases, validation access or selection during fitting."""
import time,json,hashlib,math
from pathlib import Path
from run import initialize,emit,train,encode,Paths,sites,t,data
import solver

ARMS=('continued','schedule','svd','both')
WEIGHT='self_attn.o_proj.linear.weight'
OUT=Path('params')
WIDTH=3072
HEIGHT=2304
RANK=4

def checksum(b):
    return hashlib.sha256(b).hexdigest()

def raw(params):
    return b''.join(x.detach().contiguous().numpy().tobytes() for i in sites for x in params[i])

def random_start(seed):
    t.manual_seed(seed)
    return {i:(t.randn(RANK,WIDTH)/math.sqrt(WIDTH),t.zeros(HEIGHT,RANK)) for i in sites}

def record(fp,task,arm,rows,ms,step=None):
    assert ms.shape==(len(rows),) and t.isfinite(ms).all()
    for r,y in zip(rows,ms.detach().tolist(),strict=True):
        v=dict(id=r['id'],arm=arm,margin=y)
        if step is not None:v['step']=step
        print(json.dumps(v,allow_nan=False),file=fp)
    fp.flush()

def initial_svd(m,name,p,y):
    t0=time.monotonic()
    w={i:m.layers[i][WEIGHT] for i in sites}
    for x in w.values():
        assert x.shape==(HEIGHT,WIDTH) and x.grad is None and x.is_leaf
        x.requires_grad_(True)
    with t.enable_grad():
        scores=p.margins(m,[])
        obj=t.nn.functional.softplus(-y*scores).mean()
        obj.backward()
    elapsed=time.monotonic()-t0
    emit('gradient',task=name,seconds=elapsed,nodes=len(p.ids),loss=float(obj.detach()),
         norms=[float(x.grad.norm()) for x in w.values()],tokens=p.total)
    start={}
    for i,x in w.items():
        t1=time.monotonic()
        x.requires_grad_(False)
        factors,diag=solver.initialize(x,x.grad)
        x.grad=None
        start[i]=tuple(v.detach() for v in factors)
        emit('site',task=name,layer=i,seconds=time.monotonic()-t1,**diag)
    return start

def update_count(optimizer):
    return sum(x.numel()*x.element_size() for d in optimizer.state.values()
               for x in d.values() if isinstance(x,t.Tensor))

def fit(m,name,p,y,rows,arm,init,fp):
    start=time.monotonic()
    params={i:tuple(v.clone().requires_grad_() for v in init[i]) for i in sites}
    scheduled=arm in ('both','schedule')
    opt=t.optim.Adam([v for i in sites for v in params[i]],lr=.005 if scheduled else .0005,
                      weight_decay=.001 if scheduled else 0,foreach=False)
    emit('init',task=name,arm=arm,sha=checksum(raw(params)))
    with t.enable_grad():
        for step in range(25):
            t0=time.monotonic()
            eta=solver.lr(step) if scheduled else .0005
            opt.param_groups[0]['lr']=eta
            opt.zero_grad(set_to_none=True)
            margin=p.margins(m,[params])
            loss=t.nn.functional.softplus(-y*margin).mean()
            if step in (0,3):
                record(fp,name,arm,rows,margin,step)
            loss.backward()
            norms=solver.norms(params)
            opt.step()
            if step==2:
                b=raw(params)
                if arm=='continued' and b!=Path(name+'.f32').read_bytes():
                    emit('mismatch',task=name,sha=checksum(b))
                    raise RuntimeError('archived three-step state differs')
                emit('step3',task=name,arm=arm,sha=checksum(b))
            emit('update',task=name,arm=arm,step=step,lr=eta,
                 seconds=time.monotonic()-t0,grads=norms,loss=float(loss.detach()),
                 optimizer_bytes=update_count(opt),margins=margin.detach().tolist())
    t0=time.monotonic()
    with t.no_grad():
        margin=p.margins(m,[params])
    record(fp,name,arm,rows,margin,25)
    b=raw(params)
    assert len(b)==len(sites)*(HEIGHT+WIDTH)*RANK*4
    with (OUT/(name+'-'+arm+'.f32')).open('xb') as f:f.write(b)
    emit('fitted',task=name,arm=arm,bytes=len(b),sha=checksum(b),
         seconds=time.monotonic()-start,final_seconds=time.monotonic()-t0,
         **solver.summarize(rows,margin.tolist()))
    m.active=[]
    return checksum(b)

def load(name,arm,manifest):
    path=OUT/(name+'-'+arm+'.f32')
    assert checksum(path.read_bytes())==manifest[name][arm]
    buf=t.from_file(str(path),size=len(sites)*RANK*(HEIGHT+WIDTH))
    return {i:(r[:RANK*WIDTH].view(RANK,WIDTH),r[RANK*WIDTH:].view(HEIGHT,RANK))
            for i,r in zip(sites,buf.view(len(sites),-1),strict=True)}

def evaluate(m,manifest):
    valid=data('validation')
    with Path('results.jsonl').open('x') as fp:
        for name,rows in valid.items():
            p=Paths([encode(name,r['flags'],0) for r in rows])
            for arm in ARMS:
                start=time.monotonic()
                adapters=[load(n,arm,manifest) for n in name.split('+')]
                scores=p.margins(m,adapters)
                record(fp,name,arm,rows,scores)
                emit('validation',task=name,arm=arm,nodes=len(p.ids),tokens=p.total,
                     seconds=time.monotonic()-start)
                m.active=[]

def main():
    start=time.monotonic()
    OUT.mkdir()
    m=initialize()
    assert tuple(sites)==(11,17,23) and list(train)==['intake','appeal','release']
    manifest={}
    with Path('fits.jsonl').open('x') as fp:
        for j,(name,rows) in enumerate(train.items()):
            assert len(rows)==8
            p=Paths([encode(name,r['flags'],0) for r in rows])
            y=t.tensor([1 if r['gold']=='YES' else -1 for r in rows])
            starts=(random_start(314+j),initial_svd(m,name,p,y))
            manifest[name]={}
            for arm in ARMS[j:]+ARMS[:j]:
                mat=starts[int(arm in ('svd','both'))]
                manifest[name][arm]=fit(m,name,p,y,rows,arm,mat,fp)
    with (OUT/'sha.json').open('x') as f:print(json.dumps(manifest,indent=2),file=f)
    emit('sealed',seconds=time.monotonic()-start,manifest=checksum((OUT/'sha.json').read_bytes()))
    evaluate(m,manifest)
    emit('done',seconds=time.monotonic()-start)

if __name__=='__main__':main()
