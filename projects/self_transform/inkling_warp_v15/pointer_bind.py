"""Activate a pass-specific program at a user turn, with no lookahead."""
from contextlib import contextmanager
import torch as t
from call_language import USER,BAR,EQ
from pointer_code import plans
from mask import check


def stages(xs):
    # Token responsible for predicting the next symbol. The first new user
    # marker is included. A prior example used in a prompt is never adapted.
    start=len(xs)-1-xs[::-1].index(USER)
    check(xs[-2:]==[200001,200004],'query')
    return [-1]*start+[0]*(len(xs)-start-1)+[1]


def after(phase,x):
    return 2 if x==BAR else 3 if x==EQ else phase


def scatter(paths,items,goals):
    mask=t.full((len(paths.ids),),-2,dtype=t.long)
    for item,end in zip(items,goals,strict=True):
        v=stages(item['ids'])
        for tok in item.get('goal',[])[:-1]:
            v.append(after(v[-1],tok))
        nodes=t.where(paths.dist[end]>=0)[0]
        check(len(nodes)==len(v),'path')
        z=t.tensor(v)
        check(bool(((mask[nodes]==-2)|(mask[nodes]==z)).all()),'inconsistent history')
        mask[nodes]=z
    check(int(mask.min())>=-1,'coverage')
    return mask


@contextmanager
def enabled(session,kind,state,forced=None,wrapped=False):
    stream=session.serve
    at=session.model.attention
    check('read' not in vars(at) and 'verify' not in vars(at) and
          all((k in vars(stream))==wrapped for k in ('advance','prefill')),'occupied')
    read,verify=at.read,at.verify
    inc,pre=stream.advance,stream.prefill
    _,plan=plans(kind)
    names=set(q[1] for q in plan)
    pairs,gains=state
    turns=[]
    prompt=None
    mask=forced
    active=None
    calls=0
    total=dict(forwards=0,changed_rows=0,earlier_rows=0)
    def prefill(seqs,lim):
        nonlocal prompt
        prompt=[dict(ids=a) for a in seqs]
        turns[:]=[1]*len(seqs)
        try:return pre(seqs,lim)
        finally:prompt=None
    def advance(lanes,ids):
        nonlocal mask
        for j,x in zip(lanes,ids,strict=True):turns[j]=after(turns[j],x)
        mask=t.tensor([turns[i] for i in lanes])
        try:return inc(lanes,ids)
        finally:mask=forced
    def adapt(x,layer,name):
        nonlocal active,calls
        y=read(x,layer,name)
        if name not in names:return y
        if calls==0:
            if prompt is not None:
                p=session.model.history.tree
                use=scatter(p,prompt,p.ends)
            elif mask is None:
                # Unstructured factual prompts exercise the program on every row.
                use=t.zeros(len(x),dtype=t.long)
                use[session.model.conv.__self__.ends]=1
            else:use=mask
            check(len(use)==len(x) and -1<=int(use.min()) and int(use.max())<=3,'phases')
            rows=t.where(use>=0)[0]
            phases=use[rows] if len(gains)>1 else t.zeros_like(rows)
            active=rows,phases
            total['changed_rows']+=len(rows)
            total['earlier_rows']+=len(x)-len(rows)
        i,k,j=plan[calls]
        check(i==layer and name==k,'visit order')
        rows,phase=active
        u,v=pairs[j]
        scale=gains[:,calls].index_select(0,phase)
        calls+=1
        d=x.index_select(0,rows)@v
        return y.index_add(0,rows,(scale*d)[:,None]*u)
    def finish():
        nonlocal calls,active
        result=verify()
        check(calls==len(plan),'missing visit')
        total['forwards']+=1
        calls=0
        active=None
        return result
    try:
        at.read,at.verify=adapt,finish
        stream.prefill,stream.advance=prefill,advance
        yield total
    finally:
        del at.read,at.verify
        if wrapped:stream.advance,stream.prefill=inc,pre
        else:del stream.advance,stream.prefill
        check(not hasattr(session.model,'history'),'live suffix')
