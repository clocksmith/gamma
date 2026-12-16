"""Expected on-policy update for a sequence score, with four i.i.d. samples.

Only rewards that are constant after the first failed exact prefix are supported.
No importance reuse, per-token normalization, clipping ratio or fitted critic.
"""
from functools import lru_cache
from itertools import product

import torch as t
import torch.nn.functional as F


@lru_cache(maxsize=8)
def table(levels):
    if not 2<=levels<=6:raise ValueError('reward levels')
    # The first exact prefix ends at the operation. The last includes EOS.
    # Rewards increase in equal steps. Their overall scale cancels out.
    parts=t.arange(levels,dtype=t.float64)
    cols=t.cartesian_prod(parts,parts,parts,parts)
    avg=cols.mean(dim=1)
    var=cols.var(dim=1,correction=0)
    afirst=(cols[:,0]-avg)/var.clamp(min=1e-15).sqrt()
    afirst[var==0]=0.
    return afirst.view(*([levels]*4))


def coefficients(q):
    # Average the standardized credit for one fixed draw over the other three.
    p=q.detach()
    other=p[:,None,None]*p[None,:,None]*p[None,None,:]
    return (table(len(q))*other).sum(dim=(1,2,3))


def masses(logprob,ends):
    # Probability of failing in each consecutive prefix interval, then succeeding.
    assert ends and ends[-1]==len(logprob) and list(ends)==sorted(ends)
    logc=t.cat([logprob.new_zeros(1),logprob.cumsum(0)[list(i-1 for i in ends)]])
    return t.cat([logc[:-1].exp()*(-t.expm1(logc[1:]-logc[:-1])),logc[-1:].exp()])


def credit(logprob,ends):
    q=masses(logprob.double(),ends)
    assert t.isfinite(q).all() and q.min()>=0 and abs(q.sum().item()-1)<1e-10
    a=coefficients(q)
    # The scalar value itself cancels. Only its gradient is the update.
    return -(a*q).sum(),float(q[-1].detach()),1-float(q.detach().pow(4).sum())


def verify():
    """Direct enumeration over complete sampled strings, including wrong continuations."""
    maximum=0.
    draws=0
    for n in (1,2,3):
        # A binary tree. Right is correct all the way down. After a wrong turn
        # even the logits are different, as they would be in real generation.
        x=t.linspace(-1.,2.,2**n-1,dtype=t.float64,requires_grad=True)
        for prefix in (False,True):
            policy=t.stack([F.logsigmoid(-x),F.logsigmoid(x)],dim=1)
            leaves=list(product((0,1),repeat=n))
            score=[];logps=[]
            for seq in leaves:
                i=k=0
                u=x.new_zeros(())
                for j,bit in enumerate(seq):
                    u=u+policy[i,bit]
                    if bit and k==j:k+=1
                    i=2*i+1+bit
                score.append(k if prefix else int(k==n))
                logps.append(u)
            v=t.stack(logps)
            group=t.tensor(list(product(range(len(leaves)),repeat=4)))
            draws+=len(group)
            r=t.tensor(score,dtype=t.float64)[group]
            adv=(r-r.mean(1,keepdim=True))/r.std(1,correction=0,keepdim=True).clamp(min=1.e-14)
            prob=v.detach()[group].sum(1).exp()
            direct=-((adv*v[group]).mean(1)*prob).sum()
            exact=credit(policy[[2**(i+1)-2 for i in range(n)],1],list(range(1,n+1)) if prefix else [n])[0]
            lhs=t.autograd.grad(direct,x,retain_graph=True)[0]
            rhs=t.autograd.grad(exact,x)[0]
            maximum=max(maximum,float((lhs-rhs).abs().max()))
    for width in range(2,7):
        # Check all supported level counts, including exactly zero mass bins.
        a=t.linspace(-5.,3.,width,dtype=t.float64).softmax(0)
        assert abs((coefficients(a)*a).sum().item())<1.e-12
        b=a*0;b[-1]=1.
        assert coefficients(b)[-1]==0
    assert maximum<1.e-12
    return draws,maximum


if __name__=='__main__':
    t.set_num_threads(1)
    print(verify())
