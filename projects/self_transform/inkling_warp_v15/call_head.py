"""At inference only the typed output and the terminal hidden vector can affect a correction."""
from contextlib import contextmanager
from hashlib import sha256
import struct
import torch as t

from mask import check
from common import raw
from call_language import END,MAX,trace

DIM=2304
R=3
HEADER=struct.Struct('<4sBBHHH')
MODES={'plain':(1,1),'values':(1,5),'context':(74,1),'focused':(74,5)}


def pack(schema,mode,params):
    n,_=MODES[mode]
    u,w,g=params
    check(u.shape==w.shape==(R,DIM) and g.shape==(n,R,R),'shape')
    header=HEADER.pack(b'CAL1',list(MODES).index(mode),R,DIM,n,len(schema))
    blob=header+schema
    for a in (u,w):
        blob+=bytes(raw(a.round().clamp(-127,127).to(t.int8).contiguous()))
    blob+=bytes(raw(g.to(t.float16).contiguous()))
    check(len(blob)+32<=16384 and all(t.isfinite(x).all() for x in params),'packet')
    return blob+sha256(blob).digest()


def unpack(schema,mode,b):
    size=MODES[mode][0]
    k=HEADER.size+len(schema)
    l=R*DIM
    check(len(b)==k+2*l+size*R*R*2+32,'bytes')
    u,w=t.frombuffer(bytearray(b[k:k+2*l]),dtype=t.int8).float().view(2,R,DIM)
    g=t.frombuffer(bytearray(b[k+2*l:-32]),dtype=t.float16).float().view(size,R,R)
    check(pack(schema,mode,(u,w,g))==b,'program')
    return u,w,g


def step(h,params,state):
    if params is None:return h
    u,w,g=params
    # Same sequence of scalar reductions for every lane, including a single replay.
    x=t.stack([(h*q).sum(-1) for q in u],1)/(32*48)
    if len(g)==1:
        matrix=g.expand(len(h),R,R)
    else:
        matrix=g[0]+.5*(g[state[:,0]]+g[state[:,1]])
    mix=(x[:,:,None]*matrix).sum(1)
    z=h
    for j in range(R):z=z+mix[:,j,None]*(w[j]/32)
    return z


def bucket(language,desk,items,h,y):
    q=[r for item in items for r in trace(language,desk,item)]
    check(len(h)==len(y)==len(q) and y.tolist()==sum([r['goal'] for r in items],[]),'align')
    eligible=[i for i,(_,choices,_) in enumerate(q) if len(choices)>1]
    check(eligible,'no decisions')
    templates,options,copy=zip(*(q[i] for i in eligible))
    labels=[c.index(int(y[i])) for c,i in zip(options,eligible,strict=True)]
    ids=t.nn.utils.rnn.pad_sequence([t.tensor(o) for o in options],True,-1)
    return h[eligible].contiguous(),t.tensor(templates),ids,t.tensor(labels),t.tensor(copy)


def objective(batch,params,head,strength,compare=None):
    h,state,ids,y,is_copy=batch
    z=step(h,params,state)
    rows=ids.clamp_min(0)
    vectors=head[rows.reshape(-1)].float().reshape(*rows.shape,DIM)
    logits=30*t.tanh((vectors*z[:,None]).sum(-1)/30)
    logits=logits.masked_fill(ids<0,-t.inf)
    if compare is not None:
        # Check real capped full-vocabulary outputs with the decision mask.
        baseline=compare(z.detach()).gather(1,rows)
        err=float((baseline-logits.detach())[ids>=0].abs().max())
        check(err<.001 and t.isfinite(logits[ids>=0]).all(),'head comparison')
    weights=1+(strength-1)*is_copy.float()
    loss=t.nn.functional.cross_entropy(logits,y,reduction='none')
    hits=(logits.argmax(1)==y)
    return (loss*weights).sum()/weights.sum(),int(hits.sum()),len(y),int(hits[is_copy].sum()),int(is_copy.sum())


@contextmanager
def decoder(run,language,domain,params):
    """Constrain generation only. For factual probes leave all tokens eligible."""
    s=run.serve
    check(all(k not in vars(s) for k in ('prefill','advance')) and
          'logits' not in vars(s.m) and not hasattr(s.m,'history'),'in use')
    pre=s.prefill
    inc=s.advance
    project=s.m.logits
    contexts=[]
    active=[]
    def prefill(seqs,lim):
        check(lim==MAX,'limit')
        contexts[:]=[language.start(domain,x) for x in seqs]
        active[:]=contexts
        try:return pre(seqs,lim)
        finally:active.clear()
    def advance(lanes,ids):
        for k,x in zip(lanes,ids,strict=True):contexts[k].feed(x)
        active[:]=[contexts[k] for k in lanes]
        try:return inc(lanes,ids)
        finally:active.clear()
    def apply(h):
        check(not active or len(h)==len(active),'history')
        if active:
            state=t.tensor([p.gates() for p in active])
        else:
            initial=4+list(language.actions).index(domain)
            state=t.tensor([[1,initial]]*len(h))
        raw=project(step(h,params,state))
        if not active:return raw
        # Keep finite tensors for the pinned stream audit. Capped logits are in [-30,30].
        z=t.full_like(raw,-1.e5)
        for i,p in enumerate(active):
            options=p.allowed()
            z[i,options]=raw[i,options]
        return z
    try:
        s.prefill,s.advance,s.m.logits=prefill,advance,apply
        yield
    finally:
        del s.prefill,s.advance,s.m.logits
        check(not active and not hasattr(s.m,'history'),'cache survived')
