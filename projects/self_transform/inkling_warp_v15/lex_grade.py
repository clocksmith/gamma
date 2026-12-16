"""Grade the worker's expanded programs on the original open, labeled development inputs."""
from pathlib import Path
import json
import sys

import numpy as np
import torch as t
from desks import DESKS,inputs,key
from field_data import states
from ranges import packed,infer
from lex_code import unpack,D
from lex_fit import get
from lex_report import check


def load(root,event):
    d,r=event['desk'],event['rule']
    dest=root/(r+'-'+d)
    blob=get(dest.with_suffix('.packet'),event['packet'])
    a,b,mu,p,code,rule=unpack(blob)
    assert a==DESKS[d].split() and r==rule and len(blob)==event['size']
    data=get(dest.with_suffix('.map'),event['decoded'])
    assert len(data)==event['size_map']
    w=t.from_numpy(np.frombuffer(data,dtype='<f4').copy())
    p['choose']=w[:2*D*len(a)].reshape(2*D,len(a))
    p['read']=w[2*D*len(a):].reshape(D,5*(1+len(b)))
    assert all(t.isfinite(x).all() for x in [mu,*p.values()])
    return mu,p,a,b


def main(source,features,root):
    offers=check(root.name)
    tasks={d:[(d,r) for r in q] for d,f,v,q in inputs(source)}
    h=states(source,features)
    answers={q['case']:q for q in json.loads((source/'slot-judge.json').read_bytes())['dev']}
    for event in offers:
        d=event['desk']
        mu,p,a,b=load(root,event)
        z,_=packed(tasks[d],h,mu)
        predictions=infer(z,tasks[d],p,a,b,.5)
        rows=[]
        for (_,r),(k,v) in zip(tasks[d],predictions,strict=True):
            assert k in a and 1<=len(v)<=4 and all(m in b and q in r['text'] for m,q in v)
            ref=answers[r['case']]
            rows.append([key(r['case']),int(k==ref['action']),int(v==ref['args']),key([k,v])])
        yield [event['packet'],rows]


if __name__=='__main__':
    t.set_num_threads(1)
    print(json.dumps(list(main(*map(Path,sys.argv[1:]))),separators=(',',':')))
