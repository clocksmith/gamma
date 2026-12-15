"""A tiny differentiable model with shared sites and a rank-one overlay.
This test exercises autograd and aggregation, never the performance of Inkling."""
import json
import torch as t
from torch.nn.functional import cross_entropy
import probe as z

class Toy:
    def __init__(self):
        self.layers={i:{z.bp.O:.3*t.randn(12,12)} for i in z.rf.SITES}
        self.attention=z.bp.SiteCalls(self)
        self.d={'lm_head.weight':t.randn(23,12)}

    def hidden(self,ids):
        x=ids
        for i in z.bp.TRACE:
            x=(x+.2*self.attention.read(x,i,z.bp.O)).tanh()
        return x

    def logits(self,h):
        return self.d['lm_head.weight'].matmul(h.T).T

class Tree:
    dist=None
    conv=None
    ends=list(range(17))
    def __init__(self):self.ids=t.randn(17,12)

def mock(h,head,y):
    with t.no_grad():
        logits=h@head.T
        grad=logits.softmax(1)
        grad[t.arange(len(y)),y]-=1.
        return cross_entropy(logits,y),int((logits.argmax(1)==y).sum()),(grad@head)/len(y)

def run():
    t.set_grad_enabled(False)
    t.manual_seed(1022)
    frozen=json.loads(json.dumps(z.rf.metrics(t.arange(32,0,-1,dtype=t.float64))))['captured']
    current=z.rf.metrics(t.arange(32,0,-1,dtype=t.float64))['captured']
    assert z.same_spectrum(current,frozen)
    for k in z.rf.RANKS:
        f=dict(frozen)
        f[str(k)]+=0.00011
        assert not z.same_spectrum(current,f)
        del f[str(k)]
        assert not z.same_spectrum(current,f)
    z.cost.pass_vjp=mock
    w=Toy()
    tree=Tree()
    labels=t.arange(17)
    roles=['value']*12+['delimiter']*4+['stop']
    traces=[]
    for overlay in ([],[{i:(t.randn(1,12),t.randn(12,1)) for i in z.rf.SITES}]):
        g,s,loss,values,hits,check=z.pass_one(w,tree,labels,roles,overlay,True)
        for k in z.rf.SITES:
            a=z.component(g[k],s[k])
            assert abs(1.-a['share']-a['content']/a['denominator'])<1e-4
        # Compute an independent hidden and vocabulary path for the two gradients.
        with t.enable_grad():
            params={k:v.clone().requires_grad_() for k,v in w.attention.layers.items()}
            u=tree.ids
            for i in z.bp.TRACE:
                mat=params[i]
                if overlay:
                    a,b=overlay[0][i]
                    mat=mat+b@a
                u=(u+.2*u@mat.T).tanh()
            l=cross_entropy(w.logits(u),labels,reduction='none')
            for goal,actual in ((l.mean(),g),(l[12:].sum()/len(roles),s)):
                grads=t.autograd.grad(goal,list(params.values()),retain_graph=True)
                for expected,key in zip(grads,params,strict=True):
                    assert t.allclose(expected,actual[key],rtol=5e-5,atol=1e-7)
        traces.append(check)
    return dict(tested=len(traces),roles=len(roles),sites=z.bp.TRACE,
                closure=max(v for rec in traces for v in rec['closure'].values()))

if __name__=='__main__':print(json.dumps(run(),sort_keys=True))
