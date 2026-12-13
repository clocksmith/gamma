"""CPU rank-four recurrent fit. Tensor algebra also runs on miniature fixtures."""
import math
import torch as t

def initialize(w,g,rank=4,fraction=.01):
    """A=Vh, B=-eta U S. The induced matrix is the truncated negative gradient."""
    if w.shape!=g.shape or min(w.shape)<rank:raise ValueError('wrong site shape')
    if not t.isfinite(g).all() or g.norm()==0:raise ValueError('degenerate descent')
    with t.no_grad():
        u,s,vh=t.linalg.svd(g,full_matrices=False)
        a=vh[:rank].clone(memory_format=t.contiguous_format)
        scale=fraction*w.norm()/s[:rank].norm()
        b=(-scale*u[:,:rank]*s[:rank]).contiguous()
        change=b@a
        angle=(g*change).sum()
        if not angle<0:raise ValueError('not descent')
        ratio=float(change.norm()/w.norm())
        if abs(ratio-fraction)>1.e-5:raise ValueError('initial displacement')
        info=dict(relative=ratio,slope=float(angle),energy=float((s[:rank].norm()/s.norm())**2))
    return (a.requires_grad_(),b.requires_grad_()),info

def lr(step,total=25):
    if not 0<=step<total:raise ValueError
    # 25 nonzero updates. Step 25, beyond the last update, would have LR 0.
    return .005*(1+math.cos(math.pi*step/total))/2

def loss(ms,gold,total):
    return t.nn.functional.softplus(-gold*ms).sum()/total

def optimizer(params):
    return t.optim.Adam([p for pair in params.values() for p in pair],
                         lr=lr(0),weight_decay=.001,foreach=False)

def norms(params):
    out={}
    for i,pair in params.items():
        ns=[float(v.grad.norm()) for v in pair]
        if not all(math.isfinite(n) for n in ns):raise ArithmeticError
        out[i]=ns
    return out

def summarize(rows,ms):
    pairs={}
    correct=0
    values=[]
    for r,m in zip(rows,ms,strict=True):
        if not math.isfinite(m):raise ArithmeticError
        y=r['gold']=='YES'
        correct+=int((m>0)==y)
        pairs.setdefault(r['pair'],{})[y]=m
        x=-m if y else m
        values.append(max(0,x)+math.log1p(math.exp(-abs(x))))
    if len(rows)!=2*len(pairs):raise ValueError('incomplete contrasts')
    return dict(correct=correct,ordered=sum(d[True]>d[False] for d in pairs.values()),
                complete=sum(d[True]>0>=d[False] for d in pairs.values()),
                loss=math.fsum(values)/len(values))
