"""Causal target traces and the first derivative of full-vocabulary capped loss."""
from __future__ import annotations
import hashlib,math
import torch as t
import torch.nn.functional as F
from read_cases import need,pin
from corpus import STOP


def trace(rows):
    """Rows contain a prompt and a terminated target. No END enters as a prefix."""
    from run import Paths
    seq=[z['ids']+z['goal'][:-1] for z in rows]
    need(max(map(len,seq))<=512 and sum(map(len,seq))<=900,'token limit')
    tree=Paths(seq)
    positions=[]
    answers=[]
    for r,full,j in zip(rows,seq,tree.ends,strict=True):
        goal=r['goal']
        need(len(r['ids'])>0 and goal[-1]==STOP and STOP not in goal[:-1],'termination')
        path=t.where(tree.dist[j]>=0)[0]
        need([tree.ids[k] for k in path.tolist()]==full,'order')
        offset=len(r['ids'])-1
        take=path[offset:]
        need(len(take)==len(goal),'shape')
        for k_idx,idx in enumerate(take.tolist()):
            need([tree.ids[k] for k in t.where(tree.dist[idx]>=0)[0].tolist()]==r['ids']+goal[:k_idx],
                 'answer entered its own context')
        positions.extend(take.tolist())
        answers.extend(goal)
    tree.ends=positions
    return tree,t.tensor(answers,dtype=t.long),len(answers)


def order(rows,epoch,width=1):
    need(0<=epoch<=3 and 1<=width<=8,'order')
    def key(z):return hashlib.sha256(('IW12/gen/'+str(epoch)+'/'+z['case']).encode()).digest()
    ordered=sorted(rows,key=key)
    for j in range(0,len(rows),width):yield ordered[j:j+width]


@t.no_grad()
def pass_vjp(h,head,target,tile=4096):
    """The vectors of the frozen output head are constant on every training task."""
    n=len(h)
    need(h.ndim==2 and 1<=n<=512 and h.size(1)==head.size(1) and h.dtype==t.float32,'head inputs')
    need(target.shape==(n,) and 0<=int(target.min()) and int(target.max())<len(head),'label')
    logits=t.empty((n,len(head)),dtype=t.float32)
    for lo in range(0,len(head),tile):
        x=head[lo:lo+tile].float()
        z=h@x.T
        z.div_(30).tanh_().mul_(30)
        logits[:,lo:lo+len(x)]=z
    need(bool(t.isfinite(logits).all()),'finite vocabulary')
    correct=int((logits.argmax(1)==target).sum())
    loss=F.cross_entropy(logits,target)
    p=F.softmax(logits,1)
    p[t.arange(n),target]-=1.
    p.div_(n)
    adj=t.zeros_like(h)
    for lo in range(0,len(head),tile):
        x=head[lo:lo+tile].float()
        a=(logits[:,lo:lo+len(x)]/30).square().neg_().add_(1.)
        a.mul_(p[:,lo:lo+len(x)])
        adj.addmm_(a,x)
    need(bool(t.isfinite(adj).all()),'head VJP')
    return loss,correct,adj


def objective(m):
    head=m.d['lm_head.weight']
    need(head.shape==(200058,2304) and not head.requires_grad,'frozen head')
    def loss(h,answers):
        val,n,slope=pass_vjp(h,head,answers)
        # Exact first derivative of the capped cross-entropy, no higher derivatives.
        return val+((h-h.detach())*slope).sum(),n
    return loss


def compare(m,h,target):
    # One independent reference block on the actual model. No altered word is kept.
    k=min(4,len(h))
    with t.enable_grad():
        x=h[:k].detach().clone().requires_grad_()
        y=m.logits(x)
        g=F.cross_entropy(y,target[:k])
        dx=t.autograd.grad(g,x)[0]
    loss,hits,v=pass_vjp(x.detach(),m.d['lm_head.weight'],target[:k])
    err=float(t.linalg.vector_norm(v-dx)/dx.norm().clamp_min(1.e-10))
    need(math.isfinite(err) and err<1.e-4 and abs(float(g.detach())-float(loss))<1.e-4 and
         hits==int((y.detach().argmax(1)==target[:k]).sum()),'cross-entropy VJP check')
    return dict(points=k,loss=float(loss),relative=err,maximum=float((v-dx).abs().max()))


@t.no_grad()
def fit_results(m,rows,overlays=()):
    import backprop as bp
    from run import model
    records=[]
    for items in order(rows,0,2):
        model.guard(32)
        tree,target,count=trace(items)
        h=bp.features(m,tree,overlays)
        v,hits,_=pass_vjp(h,m.d['lm_head.weight'],target)
        records.append(dict(cases=[r['case'] for r in items],n=count,hits=hits,loss=float(v)))
    return dict(hits=sum(q['hits'] for q in records),n=sum(q['n'] for q in records),
                loss=sum(q['n']*q['loss'] for q in records)/sum(q['n'] for q in records),batches=records)
