"""Full-width synthetic integration, without adapter requests or the model."""
import torch as t
import numpy as np
import measure as m

def smoke():
    m.bm.header=m.expanded_header
    t.set_num_threads(1)
    t.set_grad_enabled(False)
    t.manual_seed(1721)
    q=t.randint(-16384,16385,(m.H,m.W),dtype=t.int16)
    s=t.full((m.H,1),2.**-18)
    a,b=(t.randn(16,m.W)*.005,t.randn(m.H,16)*.005)
    real=b.double()@a.double()
    code=(q+m.cx.round_at(real/s)).short()
    record=dict(direct={'apply':{'state':{'codes':{'model.layers.4.'+m.cx.MOD:m.sha(code)}}}},
                distance=[dict(name=m.cx.MOD,layer=4,published_ss=float(real.square().sum()))])
    ref=m.sha(q,s)
    v=m.one(4,(q.numpy(),s.numpy(),ref,'synthetic'),1,dict(alpha=16,rank=16,repo='test',commit='test'),{},
            (a,b),record,None,None)
    assert ref==m.sha(q,s) and tuple(v['arms'])==m.ARMS and v['bounds']['target']>0
    assert all(arm['packet_bytes']==21760 for arm in v['arms'].values())
    print('Synthetic site 4, five deployed pairs matched, all five inverses passed')
if __name__=='__main__':smoke()
