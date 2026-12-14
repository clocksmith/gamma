"""Rendering controls for the exact same sealed numerical comparison.
Evaluate all states on affected groups. An unaffected group is already exact.
"""
import json,sys
from pathlib import Path
import numpy as np
from owner import menus,library,ORDERS
from oracle import Relevant
import cells_range as fixed
from labels import need,gs,G,LIMIT,HOME,rendered
from handoff import receive
import expect

DIRECT=(7,3,1)

def check_all():
    counts=[]
    old=fixed.WORDS
    for b in DIRECT:
        lookup=fixed.enum(b)[1]
        z=lookup[old>>16]
        p=1<<b
        code=z[:,0]*p+z[:,1]
        word=(code/(G*p)).astype('f4')
        need(np.unique(word).size==len(old),'constant collision')
        token=(word.astype('f8')*(G*p)).astype('i8')
        n=(token+p//2)//p
        need(np.array_equal(code,token) and np.array_equal(old,fixed.store(b,n,token-n*p)),'constant inverse')
        counts.append(len(old))
    return counts


def external(f):
    """Repeatedly shorten individual failed coordinates. The decoder gets a map."""
    b=np.full(f.src.shape,7,dtype='i1')
    low=np.array([0,0,0,1,0,0,0,3],dtype='i1')
    for _ in range(9):
        nr=np.empty(b.shape+(2,),dtype='i8')
        for width in DIRECT:
            mask=b==width
            nr[mask]=fixed.enum(width)[1][f.src[mask]]
        n,r=nr[:,:,0],nr[:,:,1]
        orders={'':n}
        any_failed=np.zeros(b.shape,dtype=bool)
        marked=np.zeros(len(b),dtype=bool)
        for key in ORDERS:
            z=orders[key]=f.apply(orders[key[:-1]],key[-1])
            fail=~fixed.good(b,z,r)
            any_failed|=fail&~marked[:,None]
            marked|=fail.any(axis=1)
        if not marked.any():return b,n,r
        need((b[any_failed]>1).all(),'shortest bound')
        b[any_failed]=low[b[any_failed]]
    raise ValueError('shortening did not end')


def benchmark(f,site,menu):
    groups=len(f.rows)
    initial={k:(np.full(f.src.shape,k,dtype='i1'),*fixed.enum(k)[1][f.src].transpose(2,0,1)) for k in DIRECT}
    initial['tags']=f.pick()[:3]
    initial['map']=external(f)
    selected=initial['map'][0]
    need(((selected==7)|(f.initial!=0)).all(),'no shortening of coarse')
    truths={'':f.ideal}
    states={k:{'':v[1]} for k,v in initial.items()}
    accum={k:dict(invalid=np.zeros(groups,dtype=bool),sse=np.zeros(groups),worst=np.zeros(groups),
                  null=np.zeros(groups,dtype='i8'),cross=np.zeros(groups,dtype='i8')) for k in initial}
    for key in ORDERS:
        z=truths[key]=f.apply(truths[key[:-1]],key[-1])
        expected=f.raw.astype('f8')+(z-f.ideal)/G
        for kind,(b,n,r) in initial.items():
            bank=states[kind]
            center=bank[key]=f.apply(bank[key[:-1]],key[-1])
            valid=fixed.good(b,center,r)
            # Refusals disqualify the corresponding unit over the entire menu.
            item=accum[kind]
            item['invalid']|=~valid.all(axis=1)
            p=1<<b.astype('i8')
            shown=rendered(np.where(valid,center,0),r,b)
            k=shown.view('f4').astype('f8')*(G*p)
            i=k.astype('i8')
            need((i==k).all() and ((i+p//2)//p==np.where(valid,center,0)).all() and
                 np.array_equal(i-np.where(valid,center,0)*p,r),'decoded live coordinate')
            err=shown.view('f4')-expected
            item['sse']+=(err*err).sum(axis=1)
            item['worst']=np.maximum(item['worst'],abs(err).max(axis=1))
            item['null']+=((shown!=f.raw.view('u4'))&(z==f.ideal)).sum(axis=1)
            item['cross']+=((shown^f.raw.view('u4'))>>31).sum(axis=1,dtype='i8')
    for key in ('tags','map',1):need(not accum[key]['invalid'].any(),'invalid method')
    for arm,k in (('tags','tags'),('direct1',1)):
        source=[x['tags'] if k=='tags' else x['fixed'][arm] for x in site['orders'].values()]
        need(np.isclose(accum[k]['sse'].sum(),sum(x['squared'] for x in source),rtol=1e-9,atol=1e-19),'prior check')
    ids=np.arange(groups)
    def gather(selection):
        values={key:np.stack([accum[k][key] for k in DIRECT])[selection,ids] for key in accum[1]}
        return summarize(values)
    def summarize(values):
        misses=int(values['invalid'].sum())
        if misses:return dict(misses=misses)
        return dict(error=float(values['sse'].sum()),maximum=float(values['worst'].max()),
                    zero=int(values['null'].sum()),crossed=int(values['cross'].sum()))
    out={str(k):summarize(v) for k,v in accum.items()}
    for name,buckets,total in [('unit',ids,groups),('band',(f.cols[:,0]//768)*24+(f.cols[:,0]%128)*24//128,96),
                               ('site',np.zeros(groups,dtype=int),1)]:
        sums=np.stack([np.bincount(buckets,weights=np.where(accum[k]['invalid'],np.inf,accum[k]['sse']),
                                 minlength=total) for k in DIRECT])
        choice=np.argmin(sums,axis=0)
        got=gather(choice[buckets])
        used=np.bincount(buckets,minlength=total)>0
        got['allocation']=[int((used&(choice==i)).sum()) for i in range(3)]
        got['unused']=int((~used).sum())
        need('misses' not in got,'bad oracle')
        out[name]=got
    out['map']['lowered']=int((selected!=7).sum())
    return out


def shared(weight,ops):
    # Only on the first menu. Unaffected groups are exact for all methods.
    arr=Relevant(weight,ops)
    shifted=0
    for lo in range(0,len(weight),48):
        raw=weight[lo:lo+48]
        ok=np.ones(raw.shape,dtype=bool)
        ia,iz=np.searchsorted(arr.rows,[lo,lo+len(raw)])
        use=ok.copy()
        use[arr.rows[ia:iz,None]-lo,arr.cols[ia:iz]]=False
        use.reshape(len(raw),8,3,128)[:,:,2]=False
        before=np.floor(raw.astype('f8')*G+.5).astype('i8')
        def count(prefix,n):
            total=0
            for i,op in enumerate(ops):
                letter='ABC'[i]
                if letter in prefix:continue
                cur=n.copy()
                expect.group(cur,ok,op,lo)
                total+=int((((cur<0)!=(before<0))&use).sum())
                if len(prefix)<2:total+=count(prefix+letter,cur)
            return total
        shifted+=count('',before)
    return shifted


def score(data):
    counts=check_all()
    base=[json.loads(s) for s in (HOME/'matrices.jsonl').read_text().splitlines()]
    need(gs.anchors(data)==base[0]['root'],'matrix identity')
    experiments={}
    for (key,p),old in zip(menus().items(),base):
        need(old['menu']==key and [gs.sha(x).hex() for x in p]==old['packets'],'packets')
        per={}
        for i,x in data.items():
            ops=library(p)[i]
            per[str(i)]=benchmark(Relevant(x,ops),old['reports'][str(i)],key)
        common=sum(shared(x,library(p)[i]) for i,x in data.items()) if key=='learned' else None
        experiments[key]=dict(sites=per,other_signs=common)
    return dict(scalar=counts,tests=experiments)


if __name__=='__main__':
    source=receive(sys.stdin.buffer,json.loads((HOME.parent/'response/domain.json').read_text()))
    print(json.dumps(score(source),sort_keys=True,allow_nan=False,indent=2))
