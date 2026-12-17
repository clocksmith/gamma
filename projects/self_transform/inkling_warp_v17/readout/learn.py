"""A locked stream of confirmed feedback followed by read-only application."""
from time import perf_counter_ns as now
START=now()
from pathlib import Path
import os,platform,resource,sys
for var in 'VECLIB_MAXIMUM_THREADS OPENBLAS_NUM_THREADS OMP_NUM_THREADS MKL_NUM_THREADS'.split():
    os.environ[var]='1'
import numpy as np
from extract import table,read,save,M,N,ROW_PIN,ids
from prepare import digest,canonical,unique
from model import advise,fit,roles,kinds,identity,ROLES,UNIQUE_ROLES


def inputs(root,part):
    assert part in ['before','after']
    book=read(root/'parity.json')
    assert book['mismatches']==0 and book['delta']<.0002 and book['rows']==ROW_PIN
    mode=book['mode']
    path=root/part
    rows=read(path/'queue.json')
    assert digest((path/'queue.json').read_bytes())==book[part]['queue']
    data=(path/'observations.raw').read_bytes()
    assert digest(data)==book[part]['trace']
    obs=np.frombuffer(data,dtype='<f4').reshape(len(rows),2 if mode=='alone' else 1,N,M)
    assert np.isfinite(obs).all()
    assert len({x['id'] for x in rows})==len(rows)
    teaching=part=='before'
    toy=rows[0]['id'].startswith('try-')
    assert [x['i']for x in rows]==list(range(0 if teaching else (4 if toy else 320),
                                           (4 if teaching else 6) if toy else (320 if teaching else 480)))
    assert all(('after'in x)==teaching and x['prediction']in ['00','01','10','11'] for x in rows)
    if not toy:
        assert len({q['job']for q in rows})==20
        assert [x['id'] for x in rows]==(ids()[:320] if teaching else ids()[320:])
        assert all(x['job']==x['id'][:3] for x in rows)
    return mode,rows,obs,book[part]


def receipt(mode,group,obs,role):
    j=slice(0,1) if mode!='alone' or role=='A' else slice(1,2)
    idx=0 if role=='A' else 1
    log=[[r['id'],r['after']if role=='AB'else r['after'][idx]]for r in group]
    return digest(canonical([ROW_PIN,log,digest(obs[:,j].tobytes())]))


def record(p,addr,raw):
    pin=digest(raw)
    assert not p.is_symlink()
    temp=p.with_suffix('.part')
    with temp.open('xb')as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    temp.replace(p)
    assert digest(p.read_bytes())==pin
    return dict(address=addr,sha256=pin,bytes=len(raw),name=p.name)


def vote(files,root,mode,k,j,x,h,only=None):
    group=roles(mode,k)if only is None else [only]
    out={}
    for role in group:
        entry=files[j][role]
        name=f'{j}-{role}.skill'
        assert entry['name']==name
        addr=identity(mode,j,role,k,entry['address']['root'])
        assert entry['address']==addr
        data=(root/name).read_bytes()
        assert len(data)==entry['bytes']
        out[role]=advise(addr,data,entry['sha256'],x,h)
    return ''.join(v[0]for v in out.values()),out


def train(mode,k,rows,x,h,target):
    t0=now()
    file=target/k
    file.mkdir()
    old,files,answers,learn,apply,updates={},{},{},{},{},{}
    for i,r in enumerate(rows):
        j,t=r['job'],r['id']
        before=now()
        if j in files:
            ans,_=vote(files,file,mode,k,j,x[i:i+1],h)
        else:
            ans=r['prediction']
        answers[t]=ans
        apply[t]=now()-before
        before=now()
        take=old.setdefault(j,[])
        take.append(i)
        v=x[take]
        group=[rows[a]for a in take]
        parts={}
        for role in roles(mode,k):
            a=identity(mode,j,role,k,receipt(mode,group,v,role))
            p=fit(a,v,group,h)
            parts[role]=record(file/f'{j}-{role}.skill',a,p)
        files[j]=parts
        updates[t]=digest(canonical(parts))
        learn[j]=learn.get(j,0)+(now()-before)
    assert {len(s)for s in old.values()}in ({2},{16})
    n=sum(p['bytes']for entry in files.values()for p in entry.values())
    assert n==sum(p.stat().st_size for p in file.iterdir())
    return dict(mode=mode,kind=k,files=files,bytes=n,answers=answers,updates=updates,
                update_ns=learn,use_ns=apply,total_ns=now()-t0)


def infer(mode,k,rows,x,h,target,book):
    t0=now()
    file=target/k
    files=book['files']
    assert mode==book['mode'] and k==book['kind']
    assert len(rows)==len(files)*(1 if len(rows)==2 else 8)
    answers,signs,times={},{},{}
    for i,r in enumerate(rows):
        t=now()
        key=r['id']
        answers[key],signs[key]=vote(files,file,mode,k,r['job'],x[i:i+1],h)
        times[key]=now()-t
    final=now()
    removed=0
    if roles(mode,k)==ROLES:
        for keep in ROLES:
            # Caller sees only the surviving role entry. No partner data enters the calculation.
            left={j:{keep:b[keep]}for j,b in files.items()}
            for i in range(len(rows)-1,-1,-1):
                r=rows[i]
                ans,out=vote(left,file,mode,k,r['job'],x[i:i+1],h,only=keep)
                assert out[keep]==signs[r['id']][keep]
                removed+=1
    return dict(answers=answers,scores=digest(canonical(signs)),use_ns=times,apply_total_ns=final-t0,
                role_checks=removed,isolated_prompt=bool(removed and mode in UNIQUE_ROLES),recheck_ns=now()-final)


def run(task,root,weights,target,fitted=None,pin=None):
    assert task in ['learn','predict'] and (task=='predict')==(fitted is not None)
    source=Path(root)
    target=Path(target)
    target.mkdir()
    teaching=task=='learn'
    mode,rows,x,part=inputs(source,'before' if teaching else 'after')
    h=table(Path(weights))
    book=None
    if not teaching:
        fitted=Path(fitted)
        mark=fitted/'lessons.json'
        assert digest(mark.read_bytes())==pin
        book=read(mark)
        assert book['mode']==mode and book['part']==read(source/'parity.json')['before']
        assert book['sources']==sources()
    begin=now()
    results={}
    for k in kinds(mode):
        results[k]=train(mode,k,rows,x,h,target) if teaching else infer(mode,k,rows,x,h,fitted,book['results'][k])
    total=now()-START
    metrics=dict(mode=mode,part=part,shape=list(x.shape),trace_bytes=x.nbytes,queue_bytes=len(canonical(rows)),
                 host=platform.machine(),OS=sys.platform,python=sys.version,numpy=np.__version__,task=task,
                 preparation_ns=begin-START,total_ns=total,sources=sources(),input_fit=pin,results=results,
                 maxrss_bytes=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin'else 1024))
    out='lessons.json'if teaching else 'advice.json'
    mark=save(target/out,metrics)
    print(mode,task,len(rows),len(results),round(total/1.e9,3),mark)
    return mark


def sources():
    here=Path(__file__).resolve().parent
    return {n:digest((here/n).read_bytes())for n in ['extract.py','learn.py','model.py','../runner/prepare.py']}


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run(*sys.argv[1:])
