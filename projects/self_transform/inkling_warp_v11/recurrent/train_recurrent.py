"""Conditional CPU control. Execution requires the entire four-task eligibility gate."""
import json,sys,time,hashlib
from pathlib import Path
from recurrent import cache,solver
from score import score,decode,read_lines,TASKS
import torch as t

def eligible():
    report=score(decode(Path('data.json').read_text()),read_lines(Path('margins.jsonl')))
    if report!=decode(Path('verdict.json').read_text()):raise SystemExit('wrong enrollment receipt')
    if not report['eligible_to_train']:raise SystemExit('Gate 0 failed. No Inkling fitting.')
    return report

def fit_one(m,name,dest):
    from run import Paths,emit
    from screen import batches,weight
    blocks=[(rows,Paths(seqs)) for rows,seqs,n in batches(name,'fit',limit=360)]
    train_rows=[r for block,p in blocks for r in block]
    if len(train_rows)!=48:raise ValueError('fit count')
    w={i:m.layers[i][weight] for i in (17,23)}
    caches=[]
    def forward(p,params,save=False,prefix=None):
        m._save_prefix=save
        m._resume=prefix
        out=p.margins(m,[params] if params else [])
        if save:caches.append(m._capture)
        return out
    def update(block,p,params,prefix=None,save=False):
        y=t.tensor([1 if r['gold']=='YES' else -1 for r in block])
        ms=forward(p,params,save,prefix)
        obj=solver.loss(ms,y,48)
        obj.backward()
        return ms.detach().tolist()
    def check_grad(m0,m1,g,g1):
        if max(abs(x-y) for x,y in zip(m0,m1,strict=True))>1.e-5:raise ArithmeticError('cache logits')
        for i in w:
            t.testing.assert_close(g[i],g1[i],atol=1e-6,rtol=1e-5)
    # A dedicated correctness probe on a fitting batch. Clear gradients
    # before full-batch optimization. Include both paths in accounted time.
    t0=time.monotonic()
    for v in w.values():v.requires_grad_()
    group,p=blocks[0]
    ms=update(group,p,None,save=True)
    direct={i:v.grad for i,v in w.items()}
    for v in w.values():v.grad=None
    repeat=update(group,p,None,caches.pop())
    check_grad(ms,repeat,direct,{i:v.grad for i,v in w.items()})
    del direct
    for v in w.values():v.grad=None
    emit('prefix_parity',task=name,rows=len(ms),seconds=time.monotonic()-t0)
    t0=time.monotonic()
    pass_grads=[t.zeros_like(w[i]) for i in (17,17,17,23)]
    initial=[]
    for batch,(group,p) in enumerate(blocks):
        m._taps=[]
        initial.extend(update(group,p,None,save=True))
        if [x[0] for x in m._taps]!=[17,17,17,23]:raise AssertionError
        for j,(_,key,y) in enumerate(m._taps):
            pass_grads[j].addmm_(y.grad.T,key)
        m._taps=None
        emit('dense_batch',task=name,batch=batch,nodes=len(p.ids),elapsed=time.monotonic()-t0)
    # Gate gradients include every use at all positions, not just end-token taps.
    for i,g in [(17,sum(pass_grads[:3])),(23,pass_grads[3])]:
        t.testing.assert_close(w[i].grad,g,rtol=2.e-4,atol=1.e-5)
    emit('initial',task=name,seconds=time.monotonic()-t0,cache_bytes=sum(map(cache.storage_bytes,caches)),
         use_norms=[float(g.norm()) for g in pass_grads],shared_norms=[float(v.grad.norm()) for v in w.values()],
         margins=initial,**solver.summarize(train_rows,initial))
    del pass_grads
    t0=time.monotonic()
    params={}
    for i,v in w.items():
        v.requires_grad_(False)
        params[i],diag=solver.initialize(v,v.grad)
        v.grad=None
        emit('svd',task=name,site=i,elapsed=time.monotonic()-t0,**diag)
    opt=solver.optimizer(params)
    for step in range(25):
        t0=time.monotonic()
        rate=solver.lr(step)
        opt.param_groups[0]['lr']=rate
        opt.zero_grad(set_to_none=True)
        margins=[]
        for (group,p),prefix in zip(blocks,caches,strict=True):
            margins.extend(update(group,p,params,prefix))
        ns=solver.norms(params)
        if step==0 and any(min(v)<=0 for v in ns.values()):raise ArithmeticError('inactive factor')
        opt.step()
        emit('update',step=step,task=name,lr=rate,grads=ns,seconds=time.monotonic()-t0,
             margins=margins,**solver.summarize(train_rows,margins))
    # Score fitting records again after the final optimizer update.
    t0=time.monotonic()
    with t.no_grad():
        margins=[]
        for (group,p),prefix in zip(blocks,caches,strict=True):
            margins.extend(forward(p,params,prefix=prefix).tolist())
    val=solver.summarize(train_rows,margins)
    payload=b''.join(v.detach().contiguous().numpy().tobytes() for pair in params.values() for v in pair)
    with (dest/(name+'.f32')).open('xb') as f:f.write(payload)
    ok=val['loss']<.35 and val['ordered']>=22
    emit('endpoint',task=name,seconds=time.monotonic()-t0,margins=margins,ids=[r['id'] for r in train_rows],
         sha=hashlib.sha256(payload).hexdigest(),bytes=len(payload),converged=ok,**val)
    m.active=[]
    m._capture=m._anchor=m._resume=None
    return ok

def main():
    eligible()
    from run import model,root,emit
    from screen import set_precision
    dest=Path('train_out')
    dest.mkdir()
    m=cache.install(model)(root)
    m.head=m.d['lm_head.weight'][[146946,145914]].half().float()
    set_precision(m,'fp16')
    set_precision(m,'q16')
    with t.enable_grad():
        for task in TASKS:
            if not fit_one(m,task,dest):
                emit('retired',failed=task)
                return
    # This runner never evaluates a trained state against validation or blind data.
    emit('fit_gate_passed')
if __name__=='__main__':main()
