"""Reuse the exact query-site derivative graph, adding an independent output tap."""
import inspect, math, time
import torch as t
import q17_graph as query,train
from recurrent import cache
from batches import WEIGHT
from lattice import need,sha

SLOTS=('query17','output17','output23')
SPLIT=(2,2,4)
WEIGHTS=((17,query.QNAME),(17,WEIGHT),(23,WEIGHT))
RADIUS=2*math.sqrt(128.)

def source(src):
    code=query.source(src)
    code=cache.replace_once(code,'if i in params:\n                A,B=params[i]\n                projected=',
                          'if "query17" in params:\n                A,B=params["query17"]\n                projected=')
    code=cache.replace_once(code,'self._taps.append((i,q.detach(),projected))',
                            'self._taps.append(("query17",q.detach(),projected))')
    code=cache.replace_once(code,'    heads = t.einsum(','''    if i==17 and self.recorder is not None:
        self.recorder(q,projected,att("q_proj.norm.scale"),queries,keys,scores,sink)
    heads = t.einsum(''')
    code=cache.replace_once(code,'''    if i==23:
        for params in self.active:
            if i in params:
                A,B=params[i]''','''    if i in (17,23):
        slot="output"+str(i)
        for params in self.active:
            if slot in params:
                A,B=params[slot]''')
    return cache.replace_once(code,'self._taps.append((i,key.detach(),attn))',
                              'self._taps.append((slot,key.detach(),attn))')

def install(api):
    methods={}
    exec(compile(source(api.src),'split-graph','exec'),vars(api),methods)
    class Split(api.Model):
        _save_prefix=False
        _resume=_taps=recorder=None
        hidden=methods['hidden']
        block=methods['block']
    return Split

def joint_params(weights):
    old={}
    result={}
    summary={}
    for (slot,w),rank,den in zip(weights.items(),SPLIT,[math.sqrt(2),math.sqrt(2),1.],strict=True):
        g=w.grad
        params,info=train.svd(w,g)
        if slot!='output17':
            old[17 if slot=='query17' else 23]=params
        a=params[0][:rank].contiguous()
        b=params[1][:,:rank].contiguous()
        if rank<4:
            b=b*(.01*float(w.double().norm())/(den*float(b.double().norm())))
        result[slot]=(a,b)
        change=b@a
        ratio=float(change.double().norm()/w.double().norm())
        dot=float((g.double()*change).sum())
        need(abs(ratio-.01/den)<1e-6 and dot<0,'initial displacement')
        summary[slot]=dict(rank=rank,movement=ratio,slope=dot)
        w.grad=None
    return result,old,summary

def prepare_and_fit():
    # Substitute only the site roster, gradient grouping and initializer in the
    # earlier, pinned full-batch trainer. Preserve the original branch separately.
    replace=cache.replace_once
    src=inspect.getsource(train.prepare)
    src=replace(src,'weights={i:m.layers[i][WEIGHT] for i in SITES}',
        'weights={slot:m.layers[i][name] for slot,(i,name) in zip(SITES,WEIGHTS,strict=True)}')
    src=replace(src,'for i in (17,17,17,23)','for i in USES')
    src=replace(src,'!=[17,17,17,23]','!=USES')
    src=replace(src,'grads=(sum(terms[:3]),terms[3])','grads=(sum(terms[:6:2]),sum(terms[1:6:2]),terms[-1])')
    src=src[:src.index('    params={}')] + '''    with t.no_grad():
        dual,old,info=joint_params(weights)
    emit('svd',initial=info)
    return prefixes,dual,old
'''
    template=inspect.getsource(train.fit_arm)
    template=replace(template,'len(SITES)*RANK*(HEIGHT+WIDTH)*4','172032')
    template=replace(template,"(arm+'.f32')","'joint.f32'")
    ns=dict(vars(train),SITES=SLOTS,USES=list(SLOTS[:2])*3+[SLOTS[2]],WEIGHTS=WEIGHTS,joint_params=joint_params)
    exec(compile(src+'\n'+inspect.getsource(train.packed)+'\n'+template,'joint-training','exec'),ns)
    return ns['prepare'],ns['fit_arm']

def decode(data):
    need(len(data)==172032,'size')
    buf=t.frombuffer(bytearray(data),dtype=t.float32)
    need(t.isfinite(buf).all(),'finite')
    pos=0
    out={}
    for i,r,h,w in zip(SLOTS,SPLIT,[3072,2304,2304],[2304,3072,3072],strict=True):
        a=buf[pos:pos+r*w].view(r,w)
        pos+=r*w
        b=buf[pos:pos+r*h].view(h,r)
        pos+=r*h
        out[i]=(a,b)
    need(pos==buf.numel(),'all coefficients')
    return out

def measure(raw,delta,queries,keys,scores,sink):
    d=raw.double()
    change=delta.double()
    n=d.norm(dim=-1)
    next_n=(d+change).norm(dim=-1)
    saturated=n>RADIUS
    moved=next_n>RADIUS
    radial=((d*change).sum(-1)/n.clamp_min(1e-30)).square()
    amount=change.square().sum(-1)
    threshold=t.where(saturated,radial,0.)
    dd=(amount-threshold).clamp_min(0)*(RADIUS/n.clamp_min(RADIUS)).square()
    cap=lambda x:x*(RADIUS/x.norm(dim=-1,keepdim=True).clamp_min(RADIUS))
    dq=cap(d+change)-cap(d)
    t.testing.assert_close(cap(d),queries.double(),atol=5e-6,rtol=1e-5)
    corr=t.einsum('bhd,shd->bhs',dq,keys.double())/math.sqrt(128.)
    # The original -infinity mask remains intact. The sink reads the unchanged pre-projection q.
    base=t.cat((scores.double(),sink.double()[:,:,None]),2)
    alt=t.cat((scores.double()+corr,sink.double()[:,:,None]),2)
    tv=.5*(base.softmax(-1)-alt.softmax(-1)).abs().sum(-1)
    return dict(heads=n.numel(),before=int(saturated.sum()),after=int(moved.sum()),entered=int((moved&~saturated).sum()),
                exited=int((saturated&~moved).sum()),boundary=int((n==RADIUS).sum()),raw_ss=float(amount.sum()),
                radial_ss=float(threshold.sum()),derivative_ss=float(dd.sum()),actual_ss=float(dq.square().sum()),
                winner_changes=int((base.argmax(-1)!=alt.argmax(-1)).sum()),tv=tv.flatten().tolist())

class Recorder:
    def __init__(self,ends,variants):
        self.ends=ends
        self.schemes=variants
        self.calls=[]
    def __call__(self,q,projected,scale,queries,keys,scores,sink):
        with t.no_grad():
            ids=self.ends
            z=projected[ids].view(-1,24,128)*scale
            results={}
            for tag,(a,b) in self.schemes.items():
                delta=((q[ids]@a.T)@b.T).view(-1,24,128)*scale
                results[tag]=measure(z,delta,queries[ids],keys,scores[ids],sink[ids])
            self.calls.append(results)
