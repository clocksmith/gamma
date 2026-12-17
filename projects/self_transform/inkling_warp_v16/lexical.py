"""Incremental text baselines and a causal retrieval index. No neural network."""
from __future__ import annotations
import json
import math
import re
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
from chronology import order, packed, PERSONAL


def features(text):
    words = re.findall(r"[\w']+", text.casefold().replace("’","'"))
    out=Counter("w:"+w for w in words)
    out.update("b:"+w+' '+v for w,v in zip(words, words[1:]))
    for w in words:
        w='^'+w+'$'
        out.update("c:"+w[i:i+k] for k in (3,4,5) for i in range(len(w)-k+1))
    return out


def neighbors(history, text):
    """Word/phrase/character TF-IDF with vocabulary fit only on previous turns."""
    n=len(history)
    if not n:
        return [], np.empty((0,0))
    terms=[features(ex['text']) for ex in history]
    count=Counter(tok for row in terms for tok in row)
    index={k:i for i,k in enumerate(sorted(count))}
    x=np.zeros((n+1,len(count)),float)
    for i,row in enumerate(terms+[features(text)]):
        for key,tf in row.items():
            if key in index:
                x[i,index[key]]=(1+math.log(tf))*(1+math.log((1+n)/(1+count[key])))*(0.5 if key.startswith("c:") else 1.)
    x/=np.linalg.norm(x,axis=1,keepdims=True).clip(min=1e-12)
    k=x@x.T
    return np.argsort(-k[-1,:-1],kind='stable').tolist(),k


def decide(earlier, text):
    """Score absent feedback as an uninformative prior."""
    v=np.array([[2*int(c)-1 for c in x['after']] for x in earlier],float).reshape(-1,2)
    n=len(earlier)
    near,k=neighbors(earlier,text)
    raw={'frequency':v.sum(0)/(n+2),'nearest':v[near[0]] if n else np.zeros(2)}
    raw['four']=k[-1,near[:4]]@v[near[:4]] if n else np.zeros(2)
    mu=raw['frequency']
    for reg in (.1, 1.):
        raw['ridge'+str(reg)]=mu + k[-1,:-1]@np.linalg.solve(k[:-1,:-1]+reg*np.eye(n),v-mu) if n else mu
    return raw,near


def answers(y):
    return ''.join('1' if t>0 else '0' for t in y)


def run(stream,out):
    history=defaultdict(list)
    combined={}
    misses=Counter()
    records=[]
    methods=['frequency','nearest','four','ridge0.1','ridge1.0']
    for row,(turn,job,x) in zip(stream,order(),strict=True):
        assert (turn,job,x)==(row['turn'],row['job'],row['id'])
        before=time.perf_counter_ns()
        past=history[job]
        assert len(past)==min(PERSONAL,turn)
        raw,ranking=decide(past,row['text'])
        assert list(raw)==methods
        choices={k:answers(v) for k,v in raw.items()}
        # Global selection across all prior feedback, never future outcomes.
        pick=min(methods,key=lambda k:(misses[k],methods.index(k)))
        choices['online']=choices[pick]
        keys=[past[i]['id'] for i in ranking]
        if turn<PERSONAL:
            for k in methods:
                misses[k]+=int(choices[k]!=row['after'])
            past.append(row)
        else:
            assert 'after' not in row
        row_ns=time.perf_counter_ns()-before
        records.append((x,choices,pick,keys,row_ns))
    for k in methods+['online']:
        combined[k]={x:choices[k] for x,choices,_,_,_ in records}
    out.mkdir(exist_ok=False)
    for name,data in [('predictions',combined),('retrieval',{x:rank for x,_,_,rank,_ in records}),
                      ('selection',{x:pick for x,_,pick,_,_ in records}),('ns',{x:ns for x,_,_,_,ns in records})]:
        (out/(name+'.json')).write_bytes(packed(data))
    print('requests',len(records),'feedback',sum(map(len,history.values())),
        'total ms',sum(x[-1] for x in records)/1e6,'extra state bytes',len(packed(dict(history))))


if __name__=='__main__':
    if not __debug__:raise SystemExit("Enable assertions")
    run(json.loads(Path(sys.argv[1]).read_bytes()),Path(sys.argv[2]))
