"""In-memory counterfactuals on confirmed labels. No scoring key or invocation of the model."""
from pathlib import Path
from collections import Counter
from time import perf_counter_ns as clock
import sys,resource
START=clock()
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'readout'))
from learn import inputs,fit,identity,roles,advise,receipt,table,sources
from prepare import read,canonical,digest,save

MODE='plain'
KINDS=('calibrated','terminal','change8','lora4')


def arrange(group,k):
    seq=[r['after']for r in group]
    n=len(group)
    assert k=='swap' or type(k)==int and 0<=k<n
    dist=[s[::-1]for s in seq]if k=='swap'else seq[k:]+seq[:k]
    assert (Counter(s[::-1]for s in dist)if k=='swap'else Counter(dist))==Counter(seq)
    return [dict(r,after=s)for r,s in zip(group,dist,strict=True)]


def compute(rows,obs,test,fresh,h,k,method,normal):
    answers={}
    pins={}
    size=0
    fits,uses={},{}
    for job in sorted(set(r['job']for r in rows)):
        t=clock()
        g=[i for i,r in enumerate(rows)if r['job']==job]
        z=obs[g]
        group=arrange([rows[i]for i in g],k)
        used={}
        for p in roles(MODE,method):
            a=identity(MODE,job,p,method,receipt(MODE,group,z,p))
            raw=fit(a,z,group,h)
            x=digest(raw)
            if k==0:
                assert x==normal['files'][job][p]['sha256']
                assert len(raw)==normal['files'][job][p]['bytes']
            used[p]=(a,raw,x)
            pins[(job+'-'+p)]=x
            size+=len(raw)
        fits[job]=clock()-t
        t=clock()
        for i,r in enumerate(test):
            if r['job']!=job:continue
            got=''.join(advise(*v,fresh[i:i+1],h)[0] for v in used.values())
            assert got in ('00','10','01','11')
            answers[r['id']]=got[::-1]if k=='swap'else got
        uses[job]=clock()-t
    assert len(answers)==len(test)and size==normal['bytes']
    return dict(answers=answers,files=digest(canonical(pins)),bytes=size),dict(fit_ns=fits,use_ns=uses)


def run(path,weights,output,timing):
    a,rows,obs,teaching=inputs(path/'divide','before')
    b,test,fresh,queue=inputs(path/'divide','after')
    assert a==b==MODE
    fit_path=path/'fit'/'lessons.json'
    original=read(fit_path)
    applied=read(path/'after'/'advice.json')
    assert digest(fit_path.read_bytes())==applied['input_fit']
    assert original['sources']==applied['sources']==sources()
    assert original['part']==teaching and applied['part']==queue
    assert original['mode']==applied['mode']==MODE and all('after'not in r for r in test)
    n=16 if len(rows)==320 else 2
    jobs=sorted({r['job']for r in rows})
    by={j:Counter(r['after']for r in rows if r['job']==j)for j in jobs}
    assert all(sum(v.values())==n for v in by.values())
    assert (len(jobs),len(test))in ((20,160),(2,2))
    mode={j:min(v,key=lambda k:(-v[k],k))for j,v in by.items()}
    h=table(weights)
    prep=clock()-START
    samples={}
    costs={}
    for method in KINDS:
        samples[method]={}
        costs[method]={}
        for k in [*range(n),'swap']:
            result,extra=compute(rows,obs,test,fresh,h,k,method,original['results'][method])
            if k==0:
                assert result['answers']==applied['results'][method]['answers']
            samples[method][str(k)]=result
            costs[method][str(k)]=extra
    out=dict(n=n,pin=applied['input_fit'],teacher=teaching,requests=queue,
             methods=samples,modal={r['id']:mode[r['job']]for r in test})
    pin=save(output,out)
    end=clock()-START
    save(timing,dict(pin=pin,prep_ns=prep,measured_ns=end,methods=costs,
            peak=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss*(1 if sys.platform=='darwin'else 1024)))
    print('histories',n,'per project, methods',len(samples),'predictions',len(test)*(len(samples)*(n+1)+1),
          'seconds',round(end/1e9,3),pin)


if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions')
    run(*map(Path,sys.argv[1:5]))
