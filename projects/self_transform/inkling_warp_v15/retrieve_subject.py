"""Select demonstrations by the operations and argument types a question is likely to need.

The held requests arrive as text, domain and opaque ID. Support annotations are
used only to retrieve already available demonstrations. Always charge the
ordinary checkpoint pass and the live support representations.
"""
import json
from pathlib import Path
import sys
import numpy as np
from scipy.special import softmax
from threadpoolctl import threadpool_limits

from desks import DESKS,INPUT,index,key
from field_data import states

DOM={a:d for d,group in DESKS.items() for a in group.split()}


def select(train,queries,h):
    items=train+[r for d,r in queries]
    rows=[h[r['case']] for r in items]
    nt=len(train)
    tags=[[t[2:] if t!='O' else t for t in x['tags']] for x in train]
    words=np.concatenate([x[1:] for x in rows])
    ends=np.stack([x[0] for x in rows])
    sizes=np.array([len(x)-1 for x in rows])
    offsets=np.cumsum(sizes)-sizes
    ns=sum(map(len,tags))
    assert ns==offsets[nt]
    assert all(n==len(r['text'].split()) for n,r in zip(sizes,items,strict=True))

    def center(array,count):
        x=array-array[:count].mean(0)
        return x/np.maximum(np.linalg.norm(x,axis=1,keepdims=True),1.e-9)

    sentence=center(ends,nt)
    context=center(words,ns)
    mean=center(np.add.reduceat(context,offsets,axis=0)/sizes[:,None],nt)
    score=.5*(sentence[nt:]@sentence[:nt].T+mean[nt:]@mean[:nt].T)
    flat=np.concatenate(tags)
    names=sorted(set(flat))
    target=(flat[:,None]==np.array(names)[None,:]).astype(np.float32)
    weights=softmax(10*(context[ns:]@context[:ns].T),axis=1)
    u=weights@target
    parts=np.split(u,np.cumsum(sizes[nt:])[:-1])
    importance=np.stack([1.-np.prod(1.-z,axis=0)for z in parts])
    importance[:,names.index('O')]=0
    offers=np.array([[c in set(ll)for c in names]for ll in tags],np.float32)
    for i,(d,r) in enumerate(queries):
        ids=[j for j,x in enumerate(train) if DOM[x['action']]==d]
        assert len(ids) in (30,36)
        actions=np.array([train[j]['action']for j in ids])
        same=(actions[:,None]==actions[None,:]).astype(float)
        base=score[i,ids]
        action=same@softmax(8*base)
        missing=importance[i].copy()
        choose=[]
        for k in range(4):
            values=base+action+1.5*offers[ids]@missing
            values[choose]=-100.
            j=int(values.argmax())
            choose.append(j)
            action*=1.-same[j]
            missing*=1.-offers[ids[j]]
        assert len(set(choose))==4
        yield [train[ids[j]] for j in choose]


def fitgroups(dataset,f):
    support,validation=[],[]
    for a in DOM:
        group=sorted((r for r in dataset['fit'] if r['action']==a),key=lambda r:key(['desks-v1',r['case']]))
        assert len(group)==8
        support.extend(q for i,q in enumerate(group) if i//2!=f)
        validation.extend(group[2*f:2*f+2])
    assert len(support)==192 and len(validation)==64
    return support,validation


def examples(tr,queries,h):
    finder={d:index([r for r in tr if DOM[r['action']]==d]) for d in DESKS}
    for (d,r),choices in zip(queries,select(tr,queries,h),strict=True):
        block=finder[d](r)[:8]
        assert len({x['case'] for x in choices})==4 and r['case'] not in {x['case'] for x in tr}
        yield {'near':block[:4],'eight':block,'subject':choices}


def covered(r,rows):
    a=r['action']
    names=[k for k,v in r['args']]
    present={k for x in rows for k,v in x['args']}
    action=any(x['action']==a for x in rows)
    together=any(x['action']==a and [k for k,v in x['args']]==names for x in rows)
    return np.array([action,set(names)<=present and action,together],int)


def prepare(folder,features,tokenizer,source,output):
    from hashlib import sha256
    from tokenizers import Tokenizer
    from desks import USER,END,MODEL,TOKEN
    from desk_serve import load
    ds=json.loads((folder/'slot-inputs.json').read_bytes())
    assert key(ds)==INPUT and all(sorted(q)==['case','ids','text'] for q in ds['dev'])
    h=states(folder,features)
    folds=[]
    for f in range(4):
        tr,val=fitgroups(ds,f)
        queries=[(DOM[q['action']],dict(case=q['case'],text=q['text'])) for q in val]
        rows=list(examples(tr,queries,h))
        folds.append({m:sum(covered(q,z[m]) for q,z in zip(val,rows,strict=True)).tolist()
                      for m in ('near','eight','subject')})
    assert f==3
    tasks=load(source)
    assert sha256(tokenizer.read_bytes()).hexdigest()==TOKEN
    t=Tokenizer.from_file(str(tokenizer))
    encode=lambda s:t.encode(s,add_special_tokens=False).ids
    ask=lambda q:encode(USER+q['text']+END+MODEL)
    by={q['case']:q for q in ds['dev']}
    queries=[(d,by[q['case']])for d in DESKS for q in tasks[d]['dev']['catalog']]
    assert len(queries)==len({q['case'] for d,q in queries})==128
    result={d:{'eight':[],'subject':[]}for d in DESKS}
    for (d,q),groups in zip(queries,examples(tr,queries,h),strict=True):
        rows=tasks[d]['dev']
        j=len(result[d]['subject'])
        old=rows['catalog'][j]
        suffix=ask(q)
        assert old['case']==q['case'] and old['ids'][-len(suffix):]==suffix
        for name,shots in groups.items():
            a=old['ids'][:-len(suffix)]
            for x in shots:
                assert DOM[x['action']]==d and x['goal']==encode(x['target']+END)
                a+=ask(x)+x['goal']
            item=dict(case=q['case'],ids=a+suffix)
            assert len(item['ids'])+48<=1024
            if name=='near':
                assert item==rows['near'][j]
            else:
                result[d][name].append(item)
    b=(json.dumps(result,sort_keys=True,separators=(',',':'))+'\n').encode()
    with output.open('xb') as file:file.write(b)
    meta={'folds':folds,'sha':sha256(b).hexdigest(),'bytes':len(b),
          'support_B':sum(h[r['case']].nbytes for r in tr),
          'query_B':sum(h[q['case']].nbytes for d,q in queries),
          'request_tokens':sum(len(q['ids'])for d,q in queries),
          'fit_tokens':sum(len(q['ids'])for q in tr)}
    for m in ('eight','subject'):
        sizes=[len(q['ids'])for d in DESKS for q in result[d][m]]
        meta[m]=[min(sizes),max(sizes),sum(sizes)]
    print(json.dumps(meta,sort_keys=True,separators=(',',':')))


if __name__=='__main__':
    with threadpool_limits(limits=1):
        prepare(*map(Path,sys.argv[1:]))
