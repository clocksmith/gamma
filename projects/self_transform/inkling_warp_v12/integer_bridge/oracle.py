"""Independent offline reference for all direct active destinations, one row block at a time.

There is no C call here. Construct candidate lists by enumerating the entire
bounded source alphabet. The live implementation does not import this file.
"""
from __future__ import annotations
import hashlib,json,sys,time,resource
from pathlib import Path
from collections import Counter
import numpy as np

N=2304
D=3072
STEP=32
KEYS='HCVD'
MASKS=[''.join(t for i,t in enumerate(KEYS) if m&(1<<i)) for m in range(16)]
SITES=('11','17','23')
FULL=np.arange(0x3f81,dtype='<u2')
SIGNED=np.r_[FULL,FULL+32768]
LOW,HIGH=-30,-8


def need(b,reason):
    if not b:raise ValueError(reason)


def read(p):return json.loads(Path(p).read_bytes())
def sha(x):return hashlib.sha256(memoryview(x).cast('B')).hexdigest()
def floats(v):return (v.astype('<u4')<<16).view('<f4')


def derive():
    """Make a lookup solely from the published source alphabet."""
    tab=[]
    summary=[]
    for e in range(LOW,HIGH+1):
        u=floats(SIGNED).astype('d')/(2.**e)
        mark=np.rint(u).astype('i8')
        n=np.abs(mark)
        big=n>=256
        need(np.array_equal(u[big],mark[big]) and not (n[big]%2).any(),'carrier')
        need(np.array_equal(mark[n>128],u[n>128]),'exact')
        # For each of the 32514 possible starting words compute the ordinal
        # using a stable sort. Positive words precede negative words at zero.
        order=np.argsort(mark,kind='stable')
        unique,inv,count=np.unique(mark,return_inverse=True,return_counts=True)
        sizes=count[inv]
        width=np.ceil(np.log2(sizes)).astype('i4')
        left=np.cumsum(count)-count
        ordinal=np.zeros(len(u),dtype='u2')
        ordinal[order]=np.arange(len(u))-np.repeat(left,count)
        check=SIGNED[order[left[inv]+ordinal]]
        need(np.array_equal(check,SIGNED) and not width[big].any() and
             np.array_equal(width[n>128],np.zeros_like(width[n>128])),'preimages')
        need((width<=15).all() and (ordinal<(1<<width)).all(),'width')
        slots=np.zeros((65536,2),dtype='u2')
        slots[SIGNED,0]=width
        slots[SIGNED,1]=ordinal
        tab.append(slots)
        summary.append(dict(e=e,grid=int(big.sum()),zero=int((mark==0).sum()),single=int((sizes==1).sum()),
                       fields=sha(slots[SIGNED]),maxbits=int(width.max())))
    return np.stack(tab),summary


def row_codes(words,tab):
    """Minimize the dyadic step subject to a fixed base-only maximum."""
    x=floats(words).astype('d')
    peaks=np.max(np.abs(x),axis=1)
    levels=np.arange(LOW-1,HIGH+1,dtype='i4')
    limits=np.ldexp(24576.,levels)
    e=levels[np.searchsorted(limits,peaks)]
    need(e.min()>=LOW and e.max()<=HIGH and np.all(peaks<=1.),'scale')
    scale=np.ldexp(1.,e[:,None])
    q=np.rint(x/scale).astype('i4')
    v=q.copy()
    spare=[]
    used=[]
    changes=[]
    for j,r in enumerate(q):
        w=tab[e[j]-LOW,words[j]]
        pos=np.flatnonzero(w[:,0])
        lengths=w[pos,0]
        m=int(lengths.sum())
        bits=w[pos,1]
        offsets=np.arange(15,dtype='u2')
        ordered=((bits[:,None]>>offsets)&1)[offsets<lengths[:,None]]
        places=np.flatnonzero(np.abs(r)>=256)
        need(len(ordered)==m and len(places)>=m,'capacity')
        occupied=places[:m]
        v[j,occupied]+=np.sign(r[occupied])*ordered
        spare.append(len(places)-m)
        used.append(m)
        changes.append(int(ordered.sum()))
    need(np.max(np.abs(v))<=24577 and np.max(np.abs(v*scale-x)/scale)<=1,'source error')
    return e.astype('i1'),scale,q,v,np.array(list(zip(spare,used,changes,strict=True)),dtype='<u2')


def adapters():
    parsed={}
    for line in Path('../float_merge/PLAN.md').read_text().splitlines():
        f=[x.strip() for x in line.split('|')]
        if len(f)==5 and f[1] in tuple(KEYS):
            data=(Path('..')/f[2]).read_bytes()
            need(hashlib.sha256(data).hexdigest()==f[3],'adapter')
            parsed[f[1]]=np.frombuffer(data,'<f4',offset=16,count=3*21504).reshape(3,-1)
    need(list(parsed)==list(KEYS),'packet order')
    return parsed


def delta(parts,site,start):
    values={}
    for label,w in parts.items():
        left=w[site,:12288].reshape(4,D)
        right=w[site,12288:].reshape(N,4)[start:start+STEP]
        d=np.zeros((STEP,D),dtype='<f4')
        for b,a in zip(right.T,left,strict=True):d+=np.outer(b,a)
        values[label]=d
    return values


def site_stream(site,label,tab,parts):
    canonical=read('../narrow_merge/direct.json')
    reference=read('../float_merge/measured.json')['states']
    refs={mask:{key:hashlib.sha256() for key in ('grid','carried','target','half')} for mask in MASKS}
    norms={mask:Counter() for mask in MASKS}
    source=hashlib.sha256()
    scales=hashlib.sha256()
    fields=hashlib.sha256()
    book=Counter()
    stats=[]
    lower,upper=0,0
    conventional_lost=0
    for r in range(0,N,STEP):
        words=np.frombuffer(sys.stdin.buffer.read(STEP*D*2),'<u2').reshape(STEP,D)
        source.update(words)
        raw=floats(words)
        powers,s,q,v,rows=row_codes(words,tab)
        scales.update(powers)
        fields.update(rows)
        book.update(powers.tolist())
        stats.append(rows)
        recon=(q*s).astype('f4').view('u4')>>16
        conventional_lost+=int(np.count_nonzero(recon!=words))
        f=delta(parts,site,r)
        g={k:np.rint(d.astype('d')/s).astype('i4') for k,d in f.items()}
        lower=min(lower,int((np.minimum(q,v)+sum(np.minimum(d,0) for d in g.values())).min()))
        upper=max(upper,int((np.maximum(q,v)+sum(np.maximum(d,0) for d in g.values())).max()))
        need(-32768<=lower and upper<=32767,'extrema')
        for mask,t in refs.items():
            diff=np.zeros_like(raw)
            change=np.zeros_like(q)
            for k in mask:
                diff+=f[k]
                change+=g[k]
            target=np.where(diff==0,raw,raw+diff)
            half=target.astype('<f2')
            ordinary=(q+change).astype('<i2')
            active=(v+change).astype('<i2')
            t['target'].update(target)
            t['half'].update(half)
            t['grid'].update(ordinary)
            t['carried'].update(active)
            rec=norms[mask]
            rec['signal']+=float(np.square(diff.astype('d')).sum())
            for k,value in (('half',half.astype('d')),('grid',ordinary*s),('carried',active*s)):
                res=target-value
                rec[k]+=float(np.square(res).sum())
                rec[k+'_max']=max(rec[k+'_max'],float(np.abs(res).max()))
    block=np.concatenate(stats)
    digests={m:{k:h.hexdigest() for k,h in a.items()} for m,a in refs.items()}
    need(source.hexdigest()==canonical['roots'][label],'BF16 input')
    for name in MASKS[1:]:
        need(digests[name]['target']==reference[name][label]['hashes']['ordinary'],'FP32 reference')
        need(digests[name]['half']==canonical['sites'][label][name]['fp16']['ordinary'],'FP16 reference')
    return dict(source=source.hexdigest(),shifts=scales.hexdigest(),row_ledger=fields.hexdigest(),
                histogram=dict(book),min_margin=int(block[:,0].min()),index_bits=int(block[:,1].sum()),
                max_bits=int(block[:,1].max()),changed=int(block[:,2].sum()),lost=conventional_lost,
                low=lower,high=upper,targets=digests,norms=norms)


def oracle():
    start=time.monotonic()
    tab,alphabet=derive()
    parts=adapters()
    sites={}
    for index,layer in enumerate(SITES):
        sites[layer]=site_stream(index,layer,tab,parts)
        print('checked layer',layer,file=sys.stderr,flush=True)
    need(not sys.stdin.buffer.read(1),'trailing bytes')
    return dict(sites=sites,alphabet=alphabet,rows=N*3,cols=D,block=STEP,numpy=np.__version__,
                seconds=time.monotonic()-start,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__=='__main__':
    need(sys.argv[1:] in (['--alphabet'],['--stream']),'mode')
    obj=oracle() if sys.argv[1]=='--stream' else derive()[1]
    print(json.dumps(obj,sort_keys=True,indent=1,allow_nan=False))
