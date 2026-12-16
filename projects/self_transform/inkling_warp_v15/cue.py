"""M7. Rank-one response ceilings from fixed prefix interventions. No fitting."""
from time import perf_counter
import resource
import math
import torch as t

from mask import check,runtime,emit,attach,rows,Resident,source,sha
from live import packet,groups
from common import NAMES,raw
from sidecar import coefficients
from mediation import TRACE


def make(tok,kind):
    from corpus import PREFACE,USER,END,MODEL
    if kind!='cycle':
        return rows(tok,'dev',shots=kind=='examples')
    demo=packet('train')[:4]
    results=packet('train',True)
    text=PREFACE+''.join(USER+q['prompt']+END+MODEL+results[demo[(i+1)%4]['id']]+END
                         for i,q in enumerate(demo))
    return [dict(case=q['id'],ids=tok.encode(text+USER+q['prompt']+END+MODEL,
                add_special_tokens=False).ids) for q in packet('dev')]


def trace(session,examples):
    from run_policy import trie
    s=session.serve
    a=s.read
    read=a.read
    check('read' not in vars(a),'overlay')
    keys=[]
    data=[[] for _ in range(3)]
    for b in groups(examples):
        tree=trie(list(b.values()))
        keys.extend(b)
        taps=[]
        def see(x,i,name):
            y=read(x,i,name)
            if name in NAMES[:3]:
                q,f=divmod(len(taps),3)
                check(i==TRACE[q] and name==NAMES[f],'visit')
                taps.append(y[tree.ends].clone())
            return y
        a.read=see
        try:
            s.set([],False)
            try:
                s.m.dist=tree.dist
                s.m.conv=tree.conv
                z=s.forward(tree.ids,tree.ends)
                check(len(taps)==144 and t.isfinite(z).all(),'response')
            finally:
                s.clear()
        finally:
            del a.read
        for f in range(3):
            data[f].append(t.stack(taps[f::3],1))
    check(len(keys)==len(set(keys))==16,'cases')
    index=[keys.index(k) for k in sorted(keys)]
    return [t.cat(v)[index] for v in data]


def walsh(x):
    width=1<<(x.shape[-1]-1).bit_length()
    z=t.nn.functional.pad(x,(0,width-x.shape[-1]))
    size=1
    while size<width:
        a,b=z.reshape(len(z),-1,2,size).unbind(2)
        z=t.stack((a+b,a-b),2)
        size*=2
    return z.reshape(len(x),width)/math.sqrt(x.shape[-1])


def axis(x):
    val,v=t.linalg.eigh(x@x.T)
    check(val[-1]>0,'zero response')
    return v[:,-1]@x/val[-1].sqrt()


def analyze(d,r,seed):
    a,b=[z.double().flatten(0,1) for z in d.chunk(2)]
    h=axis(a)
    which=int(walsh(a).square().sum(0).argmax())
    w=walsh(b)[:,which].square().sum()
    x=b.square().sum()
    check(x>0,'response')
    rng=t.Generator().manual_seed(seed)
    rand=t.nn.functional.normalize(t.randn(20,b.shape[1],generator=rng,dtype=t.float64))
    random=(b@rand.T).square().sum(0).median()
    energy=lambda q:float((b@q).square().sum())
    u=energy(axis(b))
    site=0.
    for i in range(24):
        y=b.reshape(8,48,-1)[:,[j for j,q in enumerate(TRACE) if q==i]].reshape(-1,b.shape[1])
        site+=float(t.linalg.eigvalsh(y@y.T)[-1])
    return dict(den=float(x),ceiling=u,site_ceiling=site,half=energy(h),
                packet=energy(r.double()/r.double().norm()),walsh=float(w),random=float(random))


def main():
    runtime('st15_cue','dev-prompts,train-for-shots')
    start=perf_counter()
    tok=attach()
    s=Resident(tok)
    values={}
    signatures={}
    for kind in ('plain','examples','cycle','repeat'):
        inp=make(tok,'examples' if kind=='repeat' else kind)
        y=trace(s,inp)
        sig=[sha(raw(v.contiguous())) for v in y]
        if kind=='repeat':
            check(sig==signatures['examples'],'repeat')
        values[kind]=y
        signatures[kind]=sig
        emit(event='trace',kind=kind,digest=sig,tokens=sum(len(q['ids']) for q in inp),
             shapes=[list(v.shape) for v in y])
    vec,_=coefficients(source(),False)
    for name,a,b in [('prompt','examples','plain'),('mismatch','cycle','plain'),('pairing','examples','cycle')]:
        for j,(_,r) in enumerate(vec):
            y=values[a][j]-values[b][j]
            emit(event='bound',comparison=name,family='QKV'[j],**analyze(y,r,151921+j))
    s.verify('cue',full=True)
    peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    check(peak<52*2**20 and perf_counter()-start<20*60,'limit')
    emit(event='complete',seconds=perf_counter()-start,peak_kib=peak)


if __name__=='__main__':
    main()
