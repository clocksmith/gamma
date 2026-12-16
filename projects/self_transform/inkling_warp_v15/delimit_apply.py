"""Outside upper-cost check. Only the scoring invocation reads the open judge."""
import json
import sys
from pathlib import Path
from hashlib import sha256
import torch as t
from threadpoolctl import threadpool_limits
from delimit import key,split,profiles,prepare,alternatives,infer
from delimit_folds import FIXED
from desks import INPUT,JUDGE,DESKS
from recount import read

def assignments(p):
    assert sha256(p.read_bytes()).hexdigest()=='115e656fc05a1a4bdc4c7fdf1ea4173b2a0fa6ef2e95ec32554cbd71ac6dff54'
    desk=read(p)
    return {key(r['case']):d for d,q in desk.items() for r in q['dev']['catalog']}


def predict(folder,features,study,dispatch):
    source=read(folder/'slot-inputs.json')
    assert key(source)==INPUT
    train,val=split(folder)
    queries=source['dev']
    assert all(set(x)=={'case','text','ids'} for x in queries)
    domain=assignments(dispatch)
    train+=val
    out={}
    prepared={d:prepare(train,queries,h) for d,h in profiles(folder,features,study).items()}
    for family,data in alternatives(prepared):
        rows={}
        for q,z in zip(queries,data,strict=True):
            i=key(q['case'])
            rows[i]=infer(z,prepared[6][1],domain[i],FIXED[family])
        cost=sum(x[2] for d,x in prepared.items() if family=='split' or d==(6 if family=='early' else 48))
        out[family]=dict(answers=rows,array_cost=cost)
    return out


def grade(folder,path,dispatch):
    paper=read(folder/'slot-judge.json')
    assert key(paper)==JUDGE
    table={key(q['case']):q for q in paper['dev']}
    domain=assignments(dispatch)
    results={}
    p=read(path)
    assert p.keys()==FIXED.keys()
    for f,x in p.items():
        choices=x['answers']
        assert choices.keys()==table.keys()==domain.keys()
        r=[]
        for i,(a,pairs) in sorted(choices.items()):
            q=table[i]
            assert a in DESKS[domain[i]].split() and 1<=len(pairs)<=4
            words=q['text'].split()
            for role,w in pairs:
                parts=w.split()
                pos=next(j for j in range(len(words)) if words[j:j+len(parts)]==parts)
                words=words[pos+len(parts):]
            u=int(a==q['action'])
            v=int([p[1] for p in pairs]==[p[1] for p in q['args']])
            k=int(pairs==q['args'])
            r.append([i,domain[i],u,v,k,u*k,key([a,pairs])])
        results[f]=dict(marks=r,dense=x['array_cost'])
    return dict(sha=sha256(path.read_bytes()).hexdigest(),data=results)


if __name__=='__main__':
    assert __debug__
    t.set_num_threads(1)
    with threadpool_limits(1):
        op=sys.argv[1]
        assert op in ('fit','grade')
        value=dict(fit=predict,grade=grade)[op](*map(Path,sys.argv[2:]))
        print(json.dumps(value,separators=(',',':'),sort_keys=True))
