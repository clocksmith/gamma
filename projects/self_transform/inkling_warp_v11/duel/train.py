"""Two rank-four controls on the owner-authorized development roster. No holdout path."""
from pathlib import Path
import sys,json,math,hashlib,time,gc
import torch as t
from batches import GROUPS,ARMS,SITES,WEIGHT,batch,budget,PIN
from recurrent import solver,cache

HEIGHT=2304
WIDTH=3072
RANK=4

def digest(data):
    return hashlib.sha256(data).hexdigest()
def bytes_of(x):
    return x.detach().contiguous().numpy().tobytes()
def packed(params):
    return b''.join(bytes_of(q) for i in SITES for q in params[i])
def decode(path,expected):
    raw=path.read_bytes()
    if len(raw)!=len(SITES)*RANK*(WIDTH+HEIGHT)*4 or digest(raw)!=expected:
        raise RuntimeError('bad adapter')
    x=t.frombuffer(bytearray(raw),dtype=t.float32).view(len(SITES),-1)
    return {i:(v[:RANK*WIDTH].view(RANK,WIDTH),v[RANK*WIDTH:].view(HEIGHT,RANK)) for i,v in zip(SITES,x,strict=True)}
def weight_hash(m):
    return [digest(bytes_of(m.layers[i][WEIGHT])) for i in SITES]
def plain(seed):
    gen=t.Generator().manual_seed(seed)
    return {i:(t.randn(RANK,WIDTH,generator=gen)/math.sqrt(WIDTH),t.zeros(HEIGHT,RANK)) for i in SITES}
def svd(w,g):
    if not t.isfinite(g).all() or not g.norm()>0:raise ArithmeticError('degenerate gradient')
    u,s,v=t.linalg.svd(g,full_matrices=False)
    a=v[:RANK].clone(memory_format=t.contiguous_format)
    den=w.double().norm()
    factor=.01*float(den/s[:RANK].double().norm())
    b=-(factor*u[:,:RANK]*s[:RANK]).contiguous()
    change=b@a
    ratio=float(change.double().norm()/den)
    inner=float((change.double()*g).sum())
    if abs(ratio-.01)>1e-5 or not inner<0:raise ArithmeticError('gradient scaling')
    return (a,b),dict(fraction=ratio,slope=inner,gradient_energy=float(s[:RANK].double().square().sum()/s.double().square().sum()))
def blocks(panel,split,tokenizer,Paths):
    result=[]
    for rows,seqs,n in batch(panel,split,tokenizer):
        p=Paths(seqs)
        if n!=len(p.ids):raise ValueError('prefix count')
        result.append((rows,p))
    return result
def clear(m):
    m.active=[]
    m._resume=m._capture=m._anchor=m._taps=None
    m._save_prefix=False
def forward(m,p,params=None,prefix=None,capture=False,taps=False):
    clear(m)
    m._save_prefix=capture
    m._resume=prefix
    if taps:m._taps=[]
    return p.margins(m,[params] if params is not None else [])
def backward(m,rows,p,params=None,prefix=None,capture=False,taps=False):
    ms=forward(m,p,params,prefix,capture,taps)
    y=t.tensor([1 if row['gold']=='YES' else -1 for row in rows])
    obj=solver.loss(ms,y,48)
    if not t.isfinite(obj):raise ArithmeticError('nonfinite objective')
    obj.backward()
    return ms.detach()

def prepare(m,fit,emit):
    """Build the data-dependent initializer and reuse only prefixes before any editable site."""
    started=time.monotonic()
    weights={i:m.layers[i][WEIGHT] for i in SITES}
    with t.enable_grad():
        for w in weights.values():
            if w.grad is not None or w.requires_grad or not w.is_leaf:raise RuntimeError('wrong initial state')
            w.requires_grad_(True)
        rows,p=fit[0]
        ms=backward(m,rows,p,capture=True)
        saved={i:w.grad for i,w in weights.items()}
        for w in weights.values():w.grad=None
        repeat=backward(m,rows,p,prefix=m._capture)
        mx=float((ms-repeat).abs().max())
        if mx>1.e-5 or not t.equal(ms>0,repeat>0):raise ArithmeticError('prefix changed logits')
        deltas=[]
        for i,w in weights.items():
            t.testing.assert_close(saved[i],w.grad,atol=1e-6,rtol=1e-5)
            deltas.append(float((saved[i]-w.grad).abs().max()))
            w.grad=None
        del saved
        emit('parity',max_margin=mx,max_grad=deltas,seconds=time.monotonic()-started)
        prefixes=[]
        terms=[t.zeros_like(weights[i]) for i in (17,17,17,23)]
        initial=[]
        cache_s=0.
        for k,(rs,p) in enumerate(fit):
            start=time.monotonic()
            ms=backward(m,rs,p,capture=True,taps=True)
            initial.extend(ms.tolist())
            prefixes.append(m._capture)
            if [z[0] for z in m._taps]!=[17,17,17,23]:raise AssertionError('site count')
            for term,(_,key,y) in zip(terms,m._taps,strict=True):
                term.addmm_(y.grad.T,key)
            clear(m)
            elapsed=time.monotonic()-start
            cache_s+=elapsed
            emit('derivative',batch=k,seconds=elapsed,n=len(rs),nodes=len(p.ids),tokens=p.total)
        rows=[r for rs,_ in fit for r in rs]
        if len(rows)!=48:raise ValueError('wrong fit size')
        base_diff=max(abs(q-r['base']) for q,r in zip(initial,rows,strict=True))
        changes=sum((q>0)!=(r['base']>0) for q,r in zip(initial,rows,strict=True))
        # Context rows are identical. A different tree layout may change floating reductions.
        emit('basis',scores=initial,cache_bytes=sum(map(cache.storage_bytes,prefixes)),
             partial_batch_gap=base_diff,partial_batch_decision_changes=changes,
             derivatives=[float(x.double().norm()) for x in terms],
             gradient_norms=[float(w.grad.double().norm()) for w in weights.values()],
             seconds=cache_s,**solver.summarize(rows,initial))
        grads=(sum(terms[:3]),terms[3])
        for g,w in zip(grads,weights.values(),strict=True):
            t.testing.assert_close(w.grad,g,rtol=2.e-4,atol=1.e-5)
            w.requires_grad_(False)
        del terms,grads
    params={}
    with t.no_grad():
        for i,w in weights.items():
            start=time.monotonic()
            params[i],info=svd(w,w.grad)
            w.grad=None
            emit('svd',layer=i,seconds=time.monotonic()-start,**info)
    return prefixes,params

def save_rows(fp,rows,values,group,arm,step=None):
    for row,v in zip(rows,values,strict=True):
        rec=dict(id=row['id'],group=group,arm=arm,margin=v)
        if step is not None:rec['step']=step
        print(json.dumps(rec,allow_nan=False),file=fp)
    fp.flush()
def fit_arm(m,fit,prefixes,group,arm,initial,out,fp,emit):
    start=time.monotonic()
    params={i:tuple(u.detach().clone().requires_grad_() for u in initial[i]) for i in SITES}
    rows=[r for rs,_ in fit for r in rs]
    if arm not in ARMS:raise ValueError(arm)
    if arm=='svd_lora':opt=solver.optimizer(params)
    else:opt=t.optim.Adam([v for pair in params.values() for v in pair],lr=.0005,foreach=False)
    emit('train',arm=arm,init_sha=digest(packed(params)))
    save_rows(fp,rows,[r['base'] for r in rows],group,arm,0)
    with t.enable_grad():
        for step in range(25):
            before=time.monotonic()
            eta=solver.lr(step) if arm=='svd_lora' else .0005
            opt.param_groups[0]['lr']=eta
            opt.zero_grad(set_to_none=True)
            values=[]
            for (rs,p),prefix in zip(fit,prefixes,strict=True):
                values.extend(backward(m,rs,p,params,prefix).tolist())
            norms=solver.norms(params)
            opt.step()
            adam=sum(x.numel()*x.element_size() for d in opt.state.values()
                     for x in d.values() if isinstance(x,t.Tensor))
            emit('update',arm=arm,step=step,lr=eta,scores=values,norms=norms,
                 optimizer_bytes=adam,seconds=time.monotonic()-before,**solver.summarize(rows,values))
    before=time.monotonic()
    values=[]
    with t.no_grad():
        for (rs,p),prefix in zip(fit,prefixes,strict=True):
            values.extend(forward(m,p,params,prefix).tolist())
    payload=packed(params)
    if len(payload)!=len(SITES)*RANK*(HEIGHT+WIDTH)*4:raise AssertionError('size')
    if not all(t.isfinite(v).all() for u in params.values() for v in u):raise ArithmeticError('bad endpoint')
    with (out/(arm+'.f32')).open('xb') as file:file.write(payload)
    save_rows(fp,rows,values,group,arm,25)
    emit('fit',arm=arm,seconds=time.monotonic()-start,final_seconds=time.monotonic()-before,
         bytes=len(payload),sha=digest(payload),**solver.summarize(rows,values))
    clear(m)
    return digest(payload)

def validate(m,group,dev,sha,out,emit):
    rows=[r for rs,_ in dev for r in rs]
    with (out/'results.jsonl').open('x') as fp,t.no_grad():
        for arm in ('q16',*ARMS):
            start=time.monotonic()
            params=None if arm=='q16' else decode(out/(arm+'.f32'),sha[arm])
            vals=[v for _,p in dev for v in forward(m,p,params).tolist()]
            save_rows(fp,rows,vals,group,arm)
            emit('evaluated',arm=arm,n=len(vals),seconds=time.monotonic()-start)
    clear(m)

def go(group):
    if group not in GROUPS:raise ValueError('outside development roster')
    data=json.loads(Path('panels.json').read_text())
    from run import model,tokenizer,root,initialize,Paths,emit
    from precision import set_precision
    if digest((root/'tokenizer.json').read_bytes())!=PIN:raise ValueError('tokenizer')
    if json.loads(Path('layout.json').read_text())!=budget(data,tokenizer):raise ValueError('input drift')
    out=Path('runs')/group
    out.mkdir()
    start=time.monotonic()
    m=initialize()
    m.__class__=cache.install(model)
    set_precision(m,'fp16')
    set_precision(m,'q16')
    hash0=weight_hash(m)
    emit('begin',group=group,sha=hash0,seconds=time.monotonic()-start)
    fit=blocks(data[group],'fit',tokenizer,Paths)
    prefixes,svd_params=prepare(m,fit,emit)
    j=GROUPS.index(group)
    order=ARMS if j%2==0 else ARMS[::-1]
    params={'svd_lora':svd_params,'plain_lora':plain(5140+j)}
    sha={}
    with (out/'fits.jsonl').open('x') as fp:
        for arm in order:
            sha[arm]=fit_arm(m,fit,prefixes,group,arm,params[arm],out,fp,emit)
    with (out/'locked.json').open('x') as fp:print(json.dumps(sha,sort_keys=True,indent=2),file=fp)
    emit('sealed',sha=digest((out/'locked.json').read_bytes()),seconds=time.monotonic()-start)
    del prefixes,fit,params,svd_params
    gc.collect()
    if hash0!=weight_hash(m):raise RuntimeError('base changed')
    dev=blocks(data[group],'val',tokenizer,Paths)
    validate(m,group,dev,sha,out,emit)
    if hash0!=weight_hash(m):raise RuntimeError('base changed after validation')
    emit('done',group=group,sha=hash0,seconds=time.monotonic()-start)

if __name__=='__main__':go(sys.argv[1])
