"""One causal question per output position. Duplicate the current token, never its history."""
from time import perf_counter
import json
import resource
import torch as t

from mask import check,sha,emit,source,attach,runtime,Resident
from live import packet
from common import raw,NAMES
from visits import TRACE,scale,coefficients
from mediation import routing


def fresh():
    names='orbit lever ruby arch harbor dune grove ladder reed ivory wave leaf honey winter grovelet hill'.split()
    for i,name in enumerate(names):
        c=2+i%5
        op,condition=[('>', 'exceeds'),('<','is less than'),('>=','is at least'),('<=','is at most')][i%4]
        u,v=('a','b') if i<8 else ('b','a')
        first,yes=[(f'{u} + {c}',f'{u} plus {c}'),(f'{v} - {c}',f'{v} minus {c}'),
                   (f'{u} * {v}',f'the product of {u} and {v}'),(f'{c}',str(c))][i//4]
        second,no=(f'{v} + {u}',f'{v} plus {u}') if i%3 else (f'{v} - {u}',f'{v} minus {u}')
        prompt=(f'Implement {name} in Hemlock. It takes two integers a and b, in that order. '
                f'When {u} {condition} {v}, return {yes}. In all other cases return {no}. '
                'Return only this function, without fences, comments or examples.')
        answer=(f'fn {name}(a, b) {{\n    if ({u} {op} {v}) {{ return {first}; }}\n'
                f'    return {second};\n}}')
        yield prompt,answer


def inputs(tok):
    from corpus import PREFACE,USER,END,MODEL,STOP
    enc=lambda s:tok.encode(s,add_special_tokens=False).ids
    old=packet('train',True)
    prior=[(r['prompt'],old[r['id']]) for r in packet('train')]
    future=list(fresh())
    check(len(prior)==len(future)==16 and len({q.split('(')[0] for _,q in prior+future})==32,'panels')
    for panel,items in [('reference',prior),('new',future)]:
        for case,(q,a) in enumerate(items):
            check(q.count('Hemlock')==1 and a.startswith('fn '),'syntax')
            for lang,x,y in [('H',q,a),('J',q.replace('Hemlock','JavaScript'),'function '+a[3:])]:
                prefix=enc(PREFACE+USER+x+END+MODEL)
                goal=enc(y+END)
                check(goal[-1]==STOP and STOP not in goal[:-1] and len(goal)<=96,'answer')
                # Body starts only after reading an opening brace.
                cut=next(i+1 for i,k in enumerate(goal) if '{' in tok.decode([k]))
                yield dict(panel=panel,case=case,lang=lang,prefix=prefix,goal=goal,cut=cut)


def branch(p,ends,copies):
    """Return distinct leaves that copy each read position. All edges point into the base tree."""
    old=len(p.ids)
    m=len(ends)*copies
    n=old+m
    check(n<=900 and n>old,'paths')
    src=t.tensor(ends).repeat(copies)
    leaves=t.arange(old,n)
    dist=t.full((n,n),-1,dtype=p.dist.dtype)
    dist[:old,:old]=p.dist
    dist[old:,:old]=p.dist[src]
    dist[leaves,src]=-1
    dist[leaves,leaves]=0
    p.dist=dist
    p.ids.extend([p.ids[i] for i in src.tolist()])
    p.prev=[(t.cat((ix,ix[src] if lag else leaves)),t.cat([mask,mask[src]]))
            for lag,(ix,mask) in enumerate(p.prev)]
    check((p.dist[leaves,:old]!=0).all() and (p.dist[:old,old:]<0).all(),'isolation')
    return leaves.view(copies,-1)


class Sensor:
    def __init__(self,indices):
        self.site=0
        self.indices=indices
        self.routes=None

    def select(self,i,scores,ids,w):
        check(i==TRACE[self.site],'order')
        if self.site==5:
            self.routes=ids[self.indices].clone()
        return ids

    def mix(self,i,w):
        self.site+=1
        return w


def evaluate(run,ex,validate,lex):
    from run_policy import trie
    start=perf_counter()
    seq=ex['prefix']+ex['goal'][:-1]
    p=trie([seq])
    n=len(ex['goal'])
    ends=list(range(len(seq)-n,len(seq)))
    extra=branch(p,ends,2 if validate else 1)
    active=extra[0]
    take=ends+extra.flatten().tolist()
    s=run.serve
    at=s.read
    read=at.read
    tap=0
    vec,coeff=coefficients(source(),False)
    def partial(x,i,name):
        nonlocal tap
        y=read(x,i,name)
        if name in NAMES[:3]:
            slot,f=divmod(tap,3)
            check(slot<48 and i==TRACE[slot] and name==NAMES[f],'tap')
            tap+=1
            # The first six calls are untouched. No future or other leaf can read this row.
            c=coeff[4*i+f]*scale('e101',slot,f) if slot>=6 else 0.
            if c:
                col,row=vec[f]
                dst=y.index_select(0,active)
                dst.addr_(t.mv(x.index_select(0,active),col),row,alpha=c)
                y.index_copy_(0,active,dst)
        return y
    obs=Sensor(take)
    check('read' not in vars(at),'overlay')
    with routing(run,obs):
        at.read=partial
        try:
            s.set([],False)
            try:
                s.m.dist=p.dist
                s.m.conv=p.conv
                z=s.forward(p.ids,take).reshape(-1,n,200058)
            finally:
                s.clear()
        finally:
            del at.read
    check(tap==144 and obs.site==48,'forward')
    r=obs.routes.reshape(-1,n,8)
    check(t.equal(r,r[:1].expand_as(r)),'sensor changed before action')
    shadow=None
    if validate:
        shadow=dict(delta=float((z[2]-z[0]).abs().max()),top=int((z[2].argmax(1)!=z[0].argmax(1)).sum()))
        emit(event='neutral',**shadow)
        check(shadow['delta']<=.05 and not shadow['top'],'neutral leaf')
    goal=t.tensor(ex['goal'])
    z=z[:2]
    loss=z.logsumexp(2)-z[:,t.arange(n),goal]
    hit=z.argmax(2)==goal[None]
    check(t.isfinite(loss).all(),'loss')
    return dict(case=ex['case'],panel=ex['panel'],lang=ex['lang'],n=n,cut=ex['cut'],
                nodes=len(p.ids),sensor=r[0].tolist(),leaf_check=shadow,
                logits=sha(raw(z)),last=[lex[i] for i in seq[-n:]],loss=loss.tolist(),hit=hit.int().tolist(),
                seconds=perf_counter()-start)


def main():
    runtime('st15_twigs','train-prompts,train-answers,fresh-pairs-v1')
    start=perf_counter()
    tok=attach()
    items=list(inputs(tok))
    emit(event='plan',count=len(items),packet=sha(source()),
         inputs=sha(json.dumps(items,sort_keys=True).encode()))
    lex={}
    for ex in items:
        for k in ex['prefix'][-1:]+ex['goal'][:-1]:lex.setdefault(k,len(lex))
    s=Resident(tok)
    for k,x in enumerate(items+[items[0]]):
        row=evaluate(s,x,not k%16,lex)
        if k==0:first=row['logits']
        if k==len(items):check(first==row['logits'],'replication')
        emit(event='contrast' if k<len(items) else 'repeat',**row)
        check(perf_counter()-start<45*60 and resource.getrusage(resource.RUSAGE_SELF).ru_maxrss<52*2**20,'budget')
    s.verify('twigs',full=True)
    emit(event='complete',seconds=perf_counter()-start,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    main()
