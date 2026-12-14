"""Finite and exact checks on the branch-aware losses, using only fitting outputs."""
from pathlib import Path
import torch as t
import math,sys,json
from tokenizers import Tokenizer
from decision_loss import Branches,summary
from read_cases import need
from policy_data import inputs,TK,digest


def independent(trie,batch,z):
    """Direct probabilities at each prefix, with the two-way assignment normalized."""
    idx=trie.lookup
    totals=[]
    seen={}
    q=0
    first=[]
    for n,r in enumerate(batch):
        raw=tuple(r['goal'])
        losses=[]
        for j in range(len(raw)):
            choices={a[j] for a in trie.ids.values() if a[:j]==raw[:j]}
            if len(choices)==1:continue
            values=z[q]
            seen[n,j]=values
            den=sum(values[idx[a]].exp() for a in choices)
            losses.append(-(values[idx[raw[j]]].exp()/den).log())
            q+=1
        totals.append(t.stack(losses).sum()/len(losses))
    a,b=[r['goal'] for r in batch]
    d=(totals[0]+totals[1])/2
    if a==b:return d,d
    j=next(k for k,(x,y) in enumerate(zip(a,b)) if x!=y)
    matrix=[seen[n,j][[idx[a[j]],idx[b[j]]]].exp() for n in (0,1)]
    hit=matrix[0][0]*matrix[1][1]
    wrong=matrix[0][1]*matrix[1][0]
    return d,-(hit/(hit+wrong)).log()


def test(train):
    rng=t.Generator().manual_seed(319)
    maximum=0.
    for key,rows in train.items():
        c=Branches(rows)
        for i in range(4):
            for j in range(4):
                batch=[rows[i],rows[4+j]]
                plan,offset=c.pack(batch)
                z=t.randn((len(plan),len(c.lookup)),dtype=t.float64,generator=rng,requires_grad=True)
                d,r=c.costs(z,plan,offset)
                u,v=independent(c,batch,z)
                need(max(abs(d.item()-u.item()),abs(r.item()-v.item()))<1.e-12,'independent value')
                s=t.autograd.grad(d+r,z)[0]
                g=t.autograd.grad(u+v,z)[0]
                need(float((s-g).abs().max())<1.e-12,'independent slope')
                if i!=j:
                    b=t.randn(len(c.lookup),dtype=t.float64,generator=rng)
                    rr=c.costs(z.detach()+b,plan,offset)[1]
                    need(abs(rr.item()-r.item())<1e-12,'bias invariance')
                n=sum(len(p['goal']) for p in batch)
                h=t.randn(n,10,dtype=t.float64,generator=rng,requires_grad=True)
                head=t.randn(len(c.lookup),10,dtype=t.float64,generator=rng)
                move=t.randn(n,10,dtype=t.float64,generator=rng)
                def obj(x):return sum(c.aux(x,head,batch))
                slope=(t.autograd.grad(obj(h),h)[0]*move).sum().item()
                eps=1e-5
                secant=(obj(h.detach()+eps*move)-obj(h.detach()-eps*move)).item()/(2*eps)
                maximum=max(maximum,abs(secant-slope))
    need(maximum<1e-7,'capped finite difference')
    print('32 label pairs passed. Worst absolute derivative discrepancy',maximum,file=sys.stderr)


if __name__=='__main__':
    source=Path(sys.argv[1])
    need(digest(source.read_bytes())==TK,'tokenizer')
    tok=Tokenizer.from_file(str(source))
    _,train,_,manifest=inputs(tok)
    need(manifest==json.loads(Path('policies.json').read_bytes()),'data')
    test(train)
    print(json.dumps({k:Branches(rows).null() for k,rows in train.items()},sort_keys=True,indent=1))
