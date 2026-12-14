"""Combined training and serving paths on small generated graphs."""
from types import SimpleNamespace
import os
import torch as t
import backprop as b
import program12 as cl
import factor12
from derivative import Schema


class Fake:
    def __init__(self,n):
        self.layers=[{b.O:t.randn(n,n)/n**.5} for i in range(24)]
        self.attention=b.SiteCalls(self)

    def hidden(self,x):
        h=x
        for j in b.TRACE:
            h=(self.attention.read(h,j,b.O)+.2*h).tanh()
        return h


def main():
    t.manual_seed(209583)
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    m=Fake(24)
    x=t.randn(12,24)
    y=t.randn(12,24)
    tree=SimpleNamespace(dist=None,conv=None,ends=list(range(12)),ids=x)
    objective=lambda h,j=0:((h-y).square().mean(),0)
    u,v,info=b.gradient_start(m,[(tree,0,12)],objective)
    cl.require([q['calls'] for q in info['taps'].values()]==[3,3,1],'occurrences')
    for byte in (True,False):
        l=b.LowRank(u,2 if byte else 4,byte)
        results=[l.update(m,tree,objective,k) for k in range(8)]
        cl.require(results[-1]['loss']<results[0]['loss'],'training')
    start={j:(t.randn(2304,4),t.tensor([4.,3.,2.,1.]),t.randn(4,3072),.04) for j in b.SITES}
    for byte in (True,False):
        l=b.LowRank(start,2 if byte else 4,byte)
        code=factor12.pack(l)
        cl.require(len(code)==(32352 if byte else 258096),'serialization')
        loaded=factor12.unpack(code)
        for j,pair in l.current().items():
            cl.require(all(t.equal(a,w) for a,w in zip(pair,loaded[j])),'round trip')
    # Full widths, reduced row count. This test combines the kernel, taps, inverse, and parameter step.
    h=96
    class Production:
        def __init__(self):
            self.layers=[{b.O:t.randint(-100000,100000,(h,cl.W)).float()/cl.GRID}
                         if j in b.SITES else {} for j in range(24)]
            self.attention=b.SiteCalls(self)
        def hidden(self,x):
            for j in b.TRACE:
                x=self.attention.read(x,j,b.O).tanh().repeat(1,32)
            return x[:,:h]
    m=Production()
    rt=cl.Runtime({j:q.numpy() for j,q in m.attention.layers.items()},os.environ['LIFT'],mini=True)
    tree.ids=t.randn(8,3072)
    tree.ends=list(range(8))
    y=t.randn(8,h)
    adj,old,_,taps=b.full_grad(m,tree,objective,True)
    for mode in range(5):
        options={i:Schema(i,j,mode) for j,i in enumerate(b.SITES)}
        l=b.Lifting(m,start,options)
        l.start(m,adj)
        oldcode=l.packet()
        check=l.update(m,rt,tree,objective,0)
        cl.require(check['grad']>0 and l.packet()!=oldcode,'coefficient step')
        cl.require(rt.sha==rt.root and not rt.active and cl.anchors(rt.matrices)==rt.root,'exact return')
    print('Shared gradients, both serialized factor types and five exact train/apply/invert steps passed.')


if __name__=='__main__':main()
